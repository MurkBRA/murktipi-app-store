package main

import (
	"crypto/tls"
	"errors"
	"fmt"
	"io"
	"io/fs"
	"log"
	"net/http"
	"os"
	"os/exec"
	"os/signal"
	"path/filepath"
	"strings"
	"syscall"
	"time"
)

type childSpec struct {
	name string
	cmd  *exec.Cmd
}

type childExit struct {
	name string
	err  error
}

const (
	defaultPapercutUID   = 65532
	defaultPapercutGID   = 65532
	defaultCupsDir       = "/etc/cups"
	defaultCupsOrigDir   = "/etc/cups.orig"
	defaultPapercutRoot  = "/home/papercut/pc-mobility-print"
	defaultPapercutData  = "/home/papercut/pc-mobility-print/data"
	defaultMobilityPort  = "9163"
	defaultMobilityHTTPS = "9164"
	defaultCupsPort      = "631"
	defaultDNSPort       = "9153"
)

func main() {
	if len(os.Args) > 1 && os.Args[1] == "-healthcheck" {
		os.Exit(runHealthcheck(
			envOr("MOBILITY_PORT", defaultMobilityPort),
			envOr("CUPS_PORT_INTERNAL", defaultCupsPort),
		))
	}

	cupsDir := envOr("CUPS_CONFIG_DIR", defaultCupsDir)
	cupsOrigDir := envOr("CUPS_ORIG_DIR", defaultCupsOrigDir)
	papercutRoot := envOr("PAPERCUT_ROOT", defaultPapercutRoot)
	papercutData := envOr("PAPERCUT_DATA_DIR", defaultPapercutData)

	if err := seedCupsConfigIfEmpty(cupsDir, cupsOrigDir); err != nil {
		log.Fatalf("[mobility-print-supervisor] failed to seed CUPS config: %v", err)
	}
	if err := ensureRuntimeDirs(papercutData); err != nil {
		log.Fatalf("[mobility-print-supervisor] failed to prepare data directories: %v", err)
	}
	if err := deployCustomCerts(cupsDir, papercutData, currentHostname()); err != nil {
		log.Printf("[mobility-print-supervisor] warning: custom cert deployment failed: %v", err)
	}
	if err := configureCupsAdmin(os.Getenv("CUPS_ADMIN_USER"), os.Getenv("CUPS_ADMIN_PASSWORD")); err != nil {
		log.Printf("[mobility-print-supervisor] warning: CUPS admin setup failed: %v", err)
	}
	if err := chownTree(papercutData, defaultPapercutUID, defaultPapercutGID); err != nil {
		log.Printf("[mobility-print-supervisor] warning: chown %s failed: %v", papercutData, err)
	}

	mobilityBin, err := findMobilityBinary(papercutRoot)
	if err != nil {
		log.Fatalf("[mobility-print-supervisor] %v", err)
	}

	chldCh := registerSigChld()
	cupsCmd := exec.Command("/usr/sbin/cupsd", "-F")
	cupsCmd.Stdout = os.Stdout
	cupsCmd.Stderr = os.Stderr
	configureProcessGroup(cupsCmd)

	if err := cupsCmd.Start(); err != nil {
		log.Fatalf("[mobility-print-supervisor] failed to start cupsd: %v", err)
	}
	log.Printf("[mobility-print-supervisor] Started cupsd (pid=%d)", cupsCmd.Process.Pid)

	// Wait briefly for CUPS to initialize its socket before launching Mobility Print.
	waitForEndpoint("http://127.0.0.1:"+defaultCupsPort+"/", false, 10*time.Second)

	dnsPort := envOr("MOBILITY_DNS_PORT", defaultDNSPort)
	mobilityArgs := []string{
		"-dataDir=" + papercutData,
		"-pclog.dev",
		"-dnsPort=" + dnsPort,
	}
	mobilityCmd := exec.Command(mobilityBin, mobilityArgs...)
	mobilityCmd.Dir = papercutRoot
	mobilityCmd.Env = buildPapercutEnv(os.Environ(), "/home/papercut")
	mobilityCmd.Stdout = os.Stdout
	mobilityCmd.Stderr = os.Stderr
	configurePapercutProcess(mobilityCmd, defaultPapercutUID, defaultPapercutGID)

	if err := mobilityCmd.Start(); err != nil {
		signalProcessGroup(cupsCmd, syscall.SIGTERM)
		_, cupsDone := startMultiChildWaiter([]childSpec{{name: "cupsd", cmd: cupsCmd}}, chldCh)
		select {
		case <-cupsDone:
		case <-time.After(5 * time.Second):
			signalProcessGroup(cupsCmd, syscall.SIGKILL)
			<-cupsDone
		}
		log.Fatalf("[mobility-print-supervisor] failed to start mobility-print: %v", err)
	}
	log.Printf("[mobility-print-supervisor] Started mobility-print as uid=%d gid=%d (pid=%d, bin=%s)",
		defaultPapercutUID, defaultPapercutGID, mobilityCmd.Process.Pid, mobilityBin)

	exitCh, allExited := startMultiChildWaiter([]childSpec{
		{name: "cupsd", cmd: cupsCmd},
		{name: "mobility-print", cmd: mobilityCmd},
	}, chldCh)

	sigCh := make(chan os.Signal, 2)
	signal.Notify(sigCh, syscall.SIGTERM, syscall.SIGINT)

	shutdownAll := func() {
		signalProcessGroup(mobilityCmd, syscall.SIGTERM)
		signalProcessGroup(cupsCmd, syscall.SIGTERM)
		select {
		case <-allExited:
			log.Printf("[mobility-print-supervisor] All services exited cleanly")
		case <-time.After(6 * time.Second):
			log.Printf("[mobility-print-supervisor] Graceful timeout elapsed; sending SIGKILL")
			signalProcessGroup(mobilityCmd, syscall.SIGKILL)
			signalProcessGroup(cupsCmd, syscall.SIGKILL)
			<-allExited
		}
	}

	select {
	case sig := <-sigCh:
		log.Printf("[mobility-print-supervisor] Received %s, shutting down gracefully...", sig)
		shutdownAll()
		os.Exit(0)
	case res := <-exitCh:
		log.Printf("[mobility-print-supervisor] Process %s exited unexpectedly (err=%v); stopping peer...", res.name, res.err)
		shutdownAll()
		os.Exit(1)
	}
}

func seedCupsConfigIfEmpty(cupsDir, origDir string) error {
	if err := os.MkdirAll(cupsDir, 0o755); err != nil {
		return err
	}
	entries, err := os.ReadDir(cupsDir)
	if err != nil {
		return err
	}
	if len(entries) > 0 {
		return nil
	}
	if _, err := os.Stat(origDir); errors.Is(err, os.ErrNotExist) {
		return nil
	}
	log.Printf("[mobility-print-supervisor] Seeding empty %s from %s", cupsDir, origDir)
	return copyTree(origDir, cupsDir)
}

func ensureRuntimeDirs(papercutData string) error {
	dirs := []struct {
		path string
		mode os.FileMode
	}{
		{papercutData, 0o755},
		{filepath.Join(papercutData, "logs"), 0o755},
		{"/var/spool/cups", 0o710},
		{"/var/cache/cups", 0o775},
		{"/var/spool/cups-pdf/ANONYMOUS", 0o1777},
		{"/run/cups", 0o755},
	}
	for _, d := range dirs {
		if err := os.MkdirAll(d.path, d.mode); err != nil {
			// Best-effort for system paths during unit tests on non-root hosts.
			if strings.HasPrefix(d.path, papercutData) {
				return err
			}
		}
	}
	return nil
}

func deployCustomCerts(cupsDir, papercutData, hostname string) error {
	sslDir := filepath.Join(cupsDir, "ssl")
	ownCrt := filepath.Join(sslDir, "own.crt")
	ownKey := filepath.Join(sslDir, "own.key")

	if !fileExists(ownCrt) || !fileExists(ownKey) {
		return nil
	}
	if hostname == "" {
		hostname = "localhost"
	}

	log.Printf("[mobility-print-supervisor] Deploying custom SSL certificates for %s", hostname)
	copies := []struct {
		src  string
		dst  string
		mode os.FileMode
	}{
		{ownCrt, filepath.Join(sslDir, hostname+".crt"), 0o644},
		{ownKey, filepath.Join(sslDir, hostname+".key"), 0o600},
		{ownCrt, filepath.Join(papercutData, "tls.cer"), 0o644},
		{ownKey, filepath.Join(papercutData, "tls.pem"), 0o600},
	}
	for _, c := range copies {
		if err := copyFile(c.src, c.dst, c.mode); err != nil {
			return err
		}
	}

	// Clean up stale hostname certs while keeping own.* and current hostname.*
	entries, err := os.ReadDir(sslDir)
	if err == nil {
		for _, e := range entries {
			if e.IsDir() {
				continue
			}
			n := e.Name()
			if strings.HasPrefix(n, "own.") || strings.HasPrefix(n, hostname+".") {
				continue
			}
			_ = os.Remove(filepath.Join(sslDir, n))
		}
	}
	return nil
}

func findMobilityBinary(papercutRoot string) (string, error) {
	matches, err := filepath.Glob(filepath.Join(papercutRoot, "v*", "mobility-print"))
	if err != nil {
		return "", fmt.Errorf("glob mobility-print: %w", err)
	}
	for _, m := range matches {
		if info, statErr := os.Stat(m); statErr == nil && !info.IsDir() {
			return m, nil
		}
	}
	return "", fmt.Errorf("mobility-print binary not found under %s/v*/mobility-print", papercutRoot)
}

func buildPapercutEnv(baseEnv []string, homeDir string) []string {
	envMap := make(map[string]string, len(baseEnv)+4)
	for _, kv := range baseEnv {
		if k, v, ok := strings.Cut(kv, "="); ok {
			envMap[k] = v
		}
	}
	envMap["HOME"] = homeDir
	envMap["USER"] = "papercut"
	envMap["LOGNAME"] = "papercut"
	delete(envMap, "CUPS_ADMIN_PASSWORD")

	out := make([]string, 0, len(envMap))
	for k, v := range envMap {
		out = append(out, k+"="+v)
	}
	return out
}

func runHealthcheck(mobilityPort, cupsPort string) int {
	if mobilityPort == "" {
		mobilityPort = defaultMobilityPort
	}
	if cupsPort == "" {
		cupsPort = defaultCupsPort
	}
	if !probeEndpoint("http://127.0.0.1:"+mobilityPort+"/", false) {
		return 1
	}
	if !probeEndpoint("http://127.0.0.1:"+cupsPort+"/", false) {
		return 1
	}
	return 0
}

func waitForEndpoint(rawURL string, insecureTLS bool, timeout time.Duration) {
	deadline := time.Now().Add(timeout)
	for time.Now().Before(deadline) {
		if probeEndpoint(rawURL, insecureTLS) {
			return
		}
		time.Sleep(250 * time.Millisecond)
	}
}

func probeEndpoint(rawURL string, insecureTLS bool) bool {
	tr := &http.Transport{}
	if insecureTLS {
		tr.TLSClientConfig = &tls.Config{InsecureSkipVerify: true} //nolint:gosec
	}
	client := &http.Client{
		Timeout:   3 * time.Second,
		Transport: tr,
		CheckRedirect: func(_ *http.Request, _ []*http.Request) error {
			return http.ErrUseLastResponse
		},
	}
	resp, err := client.Get(rawURL)
	if err != nil {
		return false
	}
	defer resp.Body.Close()
	return resp.StatusCode >= 200 && resp.StatusCode < 500
}

func copyTree(src, dst string) error {
	return filepath.WalkDir(src, func(p string, d fs.DirEntry, err error) error {
		if err != nil {
			return err
		}
		rel, err := filepath.Rel(src, p)
		if err != nil {
			return err
		}
		target := filepath.Join(dst, rel)
		info, err := d.Info()
		if err != nil {
			return err
		}
		if d.IsDir() {
			return os.MkdirAll(target, info.Mode().Perm())
		}
		if info.Mode()&os.ModeSymlink != 0 {
			link, err := os.Readlink(p)
			if err != nil {
				return err
			}
			_ = os.Remove(target)
			return os.Symlink(link, target)
		}
		return copyFile(p, target, info.Mode().Perm())
	})
}

func copyFile(src, dst string, mode os.FileMode) error {
	if err := os.MkdirAll(filepath.Dir(dst), 0o755); err != nil {
		return err
	}
	in, err := os.Open(src)
	if err != nil {
		return err
	}
	defer in.Close()

	out, err := os.OpenFile(dst, os.O_CREATE|os.O_WRONLY|os.O_TRUNC, mode)
	if err != nil {
		return err
	}
	if _, err := io.Copy(out, in); err != nil {
		_ = out.Close()
		return err
	}
	return out.Close()
}

func fileExists(p string) bool {
	info, err := os.Stat(p)
	return err == nil && !info.IsDir()
}

func currentHostname() string {
	h, err := os.Hostname()
	if err != nil {
		return "localhost"
	}
	return strings.TrimSpace(h)
}

func envOr(key, fallback string) string {
	if v := strings.TrimSpace(os.Getenv(key)); v != "" {
		return v
	}
	return fallback
}
