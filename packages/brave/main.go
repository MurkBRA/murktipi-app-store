package main

import (
	"crypto/tls"
	"fmt"
	"log"
	"net/http"
	"os"
	"os/exec"
	"os/signal"
	"path/filepath"
	"runtime"
	"slices"
	"strconv"
	"strings"
	"syscall"
	"time"
)

const (
	defaultNonRootUID = 65532
	defaultNonRootGID = 65532
	defaultConfigDir  = "/config"
	defaultAutostart  = "/defaults/autostart"
)

type selkiesConfig struct {
	Args []string
	Env  []string
}

func main() {
	if len(os.Args) > 1 && os.Args[1] == "-healthcheck" {
		os.Exit(runHealthcheck(envOr("CUSTOM_PORT", "3000"), envOr("CUSTOM_HTTPS_PORT", "3001")))
	}

	configDir := envOr("HOME", defaultConfigDir)
	if err := maybeDropPrivileges(configDir, defaultAutostart, os.Getenv); err != nil {
		log.Fatalf("[brave-supervisor] privilege drop failed: %v", err)
	}

	if uid, gid := currentUIDGID(); uid >= 0 {
		log.Printf("[brave-supervisor] Running as uid=%d gid=%d", uid, gid)
	}

	if err := prepareConfigDirs(configDir, defaultAutostart); err != nil {
		log.Fatalf("[brave-supervisor] config setup failed: %v", err)
	}

	cfg := buildSelkiesConfig(configDir, os.Environ(), os.Getenv)
	selkiesBin, err := exec.LookPath("selkies")
	if err != nil {
		selkiesBin = "/opt/selkies/bin/selkies"
	}

	cmd := exec.Command(selkiesBin, cfg.Args...)
	cmd.Env = cfg.Env
	cmd.Stdout = os.Stdout
	cmd.Stderr = os.Stderr
	configureProcessGroup(cmd)

	if err := cmd.Start(); err != nil {
		log.Fatalf("[brave-supervisor] failed to start selkies: %v", err)
	}
	log.Printf("[brave-supervisor] Started selkies session (pid=%d, port=%s, https=%s)",
		cmd.Process.Pid, envOr("CUSTOM_PORT", "3000"), envOr("CUSTOM_HTTPS_PORT", "3001"))

	waitCh := make(chan error, 1)
	go func() {
		waitCh <- cmd.Wait()
	}()

	sigCh := make(chan os.Signal, 2)
	signal.Notify(sigCh, syscall.SIGTERM, syscall.SIGINT)

	select {
	case sig := <-sigCh:
		log.Printf("[brave-supervisor] Received %s, shutting down gracefully...", sig)
		signalProcessGroup(cmd, syscall.SIGTERM)
		select {
		case <-waitCh:
			log.Printf("[brave-supervisor] Selkies exited cleanly")
		case <-time.After(6 * time.Second):
			log.Printf("[brave-supervisor] Graceful timeout elapsed; sending SIGKILL")
			signalProcessGroup(cmd, syscall.SIGKILL)
			<-waitCh
		}
		os.Exit(0)
	case err := <-waitCh:
		if err != nil {
			log.Fatalf("[brave-supervisor] selkies exited with error: %v", err)
		}
	}
}

func resolveUIDGID(getenv func(string) string) (int, int, error) {
	rawUID := strings.TrimSpace(getenv("PUID"))
	rawGID := strings.TrimSpace(getenv("PGID"))
	if rawUID == "" && rawGID == "" {
		return defaultNonRootUID, defaultNonRootGID, nil
	}
	var uid, gid int
	var err error
	if rawUID != "" {
		uid, err = strconv.Atoi(rawUID)
		if err != nil || uid < 0 {
			return 0, 0, fmt.Errorf("invalid PUID %q", rawUID)
		}
	}
	if rawGID != "" {
		gid, err = strconv.Atoi(rawGID)
		if err != nil || gid < 0 {
			return 0, 0, fmt.Errorf("invalid PGID %q", rawGID)
		}
	}
	if rawUID == "" {
		uid = gid
	}
	if rawGID == "" {
		gid = uid
	}
	return uid, gid, nil
}

func prepareConfigDirs(configDir string, defaultAutostartPath string) error {
	dirs := []struct {
		path string
		mode os.FileMode
	}{
		{configDir, 0o755},
		{filepath.Join(configDir, ".XDG"), 0o700},
		{filepath.Join(configDir, "ssl"), 0o755},
		{filepath.Join(configDir, "Desktop"), 0o755},
		{filepath.Join(configDir, "Downloads"), 0o755},
		{filepath.Join(configDir, ".cache"), 0o755},
		{filepath.Join(configDir, ".config", "labwc"), 0o755},
		{filepath.Join(configDir, ".config", "openbox"), 0o755},
	}
	for _, d := range dirs {
		if err := os.MkdirAll(d.path, d.mode); err != nil {
			return err
		}
		if d.mode == 0o700 {
			_ = os.Chmod(d.path, 0o700)
		}
	}

	// Clear stale autostart lock from previous container runs.
	_ = os.Remove(filepath.Join(configDir, ".XDG", "selkies-autostart.lock"))

	if data, err := os.ReadFile(defaultAutostartPath); err == nil {
		for _, sub := range []string{"labwc", "openbox"} {
			dst := filepath.Join(configDir, ".config", sub, "autostart")
			if _, statErr := os.Stat(dst); os.IsNotExist(statErr) {
				if writeErr := os.WriteFile(dst, data, 0o755); writeErr != nil {
					return writeErr
				}
			}
		}
	}
	return nil
}

func parseWaylandEnabled(getenv func(string) string) bool {
	raw := strings.TrimSpace(getenv("SELKIES_WAYLAND"))
	if raw != "" {
		raw = strings.SplitN(raw, "|", 2)[0]
	} else {
		raw = strings.TrimSpace(getenv("PIXELFLUX_WAYLAND"))
	}
	if raw == "" {
		return true
	}
	switch strings.ToLower(raw) {
	case "false", "0", "no", "off":
		return false
	default:
		return true
	}
}

func buildSelkiesConfig(configDir string, baseEnv []string, getenv func(string) string) selkiesConfig {
	port := strings.TrimSpace(getenv("CUSTOM_PORT"))
	if port == "" {
		port = "3000"
	}
	httpsPort := strings.TrimSpace(getenv("CUSTOM_HTTPS_PORT"))
	if httpsPort == "" {
		httpsPort = "3001"
	}

	xdgRuntime := filepath.Join(configDir, ".XDG")
	wayland := parseWaylandEnabled(getenv)
	password := getenv("PASSWORD")
	customUser := strings.TrimSpace(getenv("CUSTOM_USER"))
	if customUser == "" {
		customUser = "brave"
	}
	title := strings.TrimSpace(getenv("TITLE"))
	if title == "" {
		title = "Brave"
	}

	args := []string{
		"session",
		"--runtime-dir=" + xdgRuntime,
		"--session=/usr/local/bin/startwm",
		"--wayland-session=/usr/local/bin/startwm",
	}
	if strings.TrimSpace(getenv("SELKIES_ADDR")) == "" {
		if strings.EqualFold(strings.TrimSpace(getenv("DISABLE_IPV6")), "true") {
			args = append(args, "--addr=0.0.0.0")
		} else {
			args = append(args, "--public")
		}
	}
	if password != "" {
		args = append(args, "--enable-basic-auth=true")
	}
	args = append(args,
		"--port="+port,
		"--https-port="+httpsPort,
		"--https-cert="+filepath.Join(configDir, "ssl", "cert.pem"),
		"--https-key="+filepath.Join(configDir, "ssl", "cert.key"),
	)

	envMap := make(map[string]string, len(baseEnv)+24)
	for _, kv := range baseEnv {
		if k, v, ok := strings.Cut(kv, "="); ok {
			envMap[k] = v
		}
	}

	// Keep interposers out of the Selkies server process itself.
	if preload := stripSelkiesPreloads(envMap["LD_PRELOAD"]); preload == "" {
		delete(envMap, "LD_PRELOAD")
	} else {
		envMap["LD_PRELOAD"] = preload
	}

	setDefault := func(k, v string) {
		if _, exists := envMap[k]; !exists || envMap[k] == "" {
			envMap[k] = v
		}
	}

	envMap["HOME"] = configDir
	envMap["XDG_RUNTIME_DIR"] = xdgRuntime
	envMap["XAUTHORITY"] = filepath.Join(xdgRuntime, "Xauthority")
	envMap["PIXELFLUX_WAYLAND"] = strconv.FormatBool(wayland)
	if wayland {
		envMap["WAYLAND_DISPLAY"] = "wayland-0"
		envMap["DISPLAY"] = ":0"
		setDefault("SELKIES_WAYLAND_SOCKET_INDEX", "0")
	} else {
		delete(envMap, "WAYLAND_DISPLAY")
		envMap["DISPLAY"] = ":1"
	}

	setDefault("XDG_CONFIG_HOME", filepath.Join(configDir, ".config"))
	setDefault("XDG_CACHE_HOME", filepath.Join(configDir, ".cache"))
	setDefault("XCURSOR_THEME", "Adwaita")
	setDefault("SELKIES_WM", "true")
	setDefault("SELKIES_WM_DECORATIONS", "false")
	setDefault("SELKIES_APP_RESTART", "true")
	setDefault("SELKIES_APP_LOGS", "false")
	setDefault("SELKIES_COMMAND_ENABLED", "true")
	setDefault("SELKIES_AUDIO_ENABLED", "true")
	setDefault("SELKIES_FILE_TRANSFERS", "upload,download")
	setDefault("SELKIES_UI_SIDEBAR_SHOW_FILES", "true")
	setDefault("SELKIES_ENABLE_CLIPBOARD", "true")
	setDefault("SELKIES_UI_TITLE", title)
	setDefault("SELKIES_UI_ICON", "/usr/share/selkies/www/icon.png")
	setDefault("SELKIES_ALLOWED_ORIGINS", "*")
	setDefault("SELKIES_ENCODER", "h264enc,h265enc,vp8enc,vp9enc,av1enc,jpeg")
	setDefault("SELKIES_RATE_CONTROL_MODE", "crf,cbr")
	setDefault("SELKIES_VIDEO_STREAMING_MODE", "false")
	setDefault("SELKIES_QUARANTINE_XDG", "off")
	setDefault("SELKIES_INTERPOSER", "/opt/selkies/lib/selkies/preload/selkies_input_interposer.so")
	setDefault("SELKIES_WEBCAM_INTERPOSER", "/opt/selkies/lib/selkies/preload/selkies_v4l2_interposer.so")
	setDefault("FAKE_UDEV_LIB", "/opt/selkies/lib/selkies/preload/libudev.so.1.0.0-fake")
	setDefault("NO_AT_BRIDGE", "1")
	setDefault("__GL_SYNC_TO_VBLANK", "0")

	if isWebRTCConfigured(getenv) {
		setDefault("SELKIES_MODE", "webrtc")
		setDefault("SELKIES_ENABLE_DUAL_MODE", "true")
	} else {
		setDefault("SELKIES_ENABLE_DUAL_MODE", "false")
	}

	renderNodes, _ := filepath.Glob("/dev/dri/renderD*")
	slices.Sort(renderNodes)
	_, nvidiaErr := exec.LookPath("nvidia-smi")
	applyGPUDefaults(envMap, wayland, runtime.GOARCH, renderNodes, pathExists, nvidiaErr == nil, probeVAAPIDriver)

	if lcAll := strings.TrimSpace(getenv("LC_ALL")); lcAll != "" {
		envMap["LC_ALL"] = lcAll
		setDefault("LANG", lcAll)
		if langBase := stripUTF8Suffix(lcAll); langBase != "" {
			setDefault("LANGUAGE", langBase)
		}
	}

	if password != "" {
		envMap["SELKIES_ENABLE_BASIC_AUTH"] = "true"
		setDefault("SELKIES_BASIC_AUTH_USER", customUser)
	} else {
		setDefault("SELKIES_ENABLE_BASIC_AUTH", "false")
	}

	outEnv := make([]string, 0, len(envMap))
	for k, v := range envMap {
		outEnv = append(outEnv, k+"="+v)
	}
	return selkiesConfig{Args: args, Env: outEnv}
}

var webrtcEnvVars = []string{
	"SELKIES_RTC_CONFIG_JSON",
	"SELKIES_TURN_REST_URI",
	"SELKIES_TURN_REST_API_KEY",
	"SELKIES_TURN_REST_USERNAME",
	"SELKIES_TURN_HOST",
	"SELKIES_TURN_PORT",
	"SELKIES_TURN_PROTOCOL",
	"SELKIES_TURN_TLS",
	"SELKIES_TURN_SHARED_SECRET",
	"SELKIES_TURN_USERNAME",
	"SELKIES_TURN_PASSWORD",
	"SELKIES_STUN_HOST",
	"SELKIES_STUN_PORT",
	"SELKIES_WEBRTC_PUBLIC_IP",
	"SELKIES_ENABLE_CLOUDFLARE_TURN",
	"SELKIES_CLOUDFLARE_TURN_TOKEN_ID",
	"SELKIES_CLOUDFLARE_TURN_API_TOKEN",
}

func isWebRTCConfigured(getenv func(string) string) bool {
	if strings.EqualFold(strings.TrimSpace(getenv("SELKIES_MODE")), "webrtc") {
		return true
	}
	for _, k := range webrtcEnvVars {
		if strings.TrimSpace(getenv(k)) != "" {
			return true
		}
	}
	return false
}

func applyGPUDefaults(
	envMap map[string]string,
	wayland bool,
	goarch string,
	renderNodes []string,
	exists func(string) bool,
	hasNvidia bool,
	probeVA func(device, driver string) bool,
) {
	if len(renderNodes) == 0 {
		return
	}

	setIfUnset := func(k, v string) {
		if strings.TrimSpace(envMap[k]) == "" {
			envMap[k] = v
		}
	}

	if !hasNvidia && exists("/dev/dri/renderD128") && !exists("/dev/dri/renderD129") {
		if strings.TrimSpace(envMap["DRI_NODE"]) == "" && strings.TrimSpace(envMap["SELKIES_ENCODE_DRI"]) == "" {
			envMap["DRI_NODE"] = "/dev/dri/renderD128"
		}
		if wayland && strings.TrimSpace(envMap["DRINODE"]) == "" && strings.TrimSpace(envMap["SELKIES_RENDER_DRI"]) == "" {
			envMap["DRINODE"] = "/dev/dri/renderD128"
		}
	}

	if goarch == "amd64" &&
		strings.TrimSpace(envMap["AUTO_GPU"]) == "" &&
		strings.TrimSpace(envMap["SELKIES_AUTO_GPU"]) == "" &&
		strings.TrimSpace(envMap["DRI_NODE"]) == "" &&
		strings.TrimSpace(envMap["DRINODE"]) == "" &&
		strings.TrimSpace(envMap["SELKIES_ENCODE_DRI"]) == "" &&
		strings.TrimSpace(envMap["SELKIES_RENDER_DRI"]) == "" {
		setIfUnset("AUTO_GPU", "true")
		setIfUnset("SELKIES_AUTO_GPU", "true")
	}

	if goarch == "amd64" && !hasNvidia && strings.TrimSpace(envMap["LIBVA_DRIVER_NAME"]) == "" && probeVA != nil {
		encDev := strings.TrimSpace(envMap["SELKIES_ENCODE_DRI"])
		if encDev == "" {
			encDev = strings.TrimSpace(envMap["DRI_NODE"])
		}
		if encDev == "" && (strings.EqualFold(envMap["AUTO_GPU"], "true") || strings.EqualFold(envMap["SELKIES_AUTO_GPU"], "true")) {
			encDev = renderNodes[0]
		}
		if encDev != "" && !probeVA(encDev, "iHD") && probeVA(encDev, "i965") {
			envMap["LIBVA_DRIVER_NAME"] = "i965"
		}
	}
}

func pathExists(p string) bool {
	_, err := os.Stat(p)
	return err == nil
}

func probeVAAPIDriver(device, driver string) bool {
	vainfoBin, err := exec.LookPath("vainfo")
	if err != nil {
		return false
	}
	cmd := exec.Command(vainfoBin, "--display", "drm", "--device", device)
	cmd.Env = append(os.Environ(), "LIBVA_DRIVER_NAME="+driver)
	return cmd.Run() == nil
}

func dedupeSortedGIDs(gids []int) []int {
	if len(gids) == 0 {
		return nil
	}
	cp := slices.Clone(gids)
	slices.Sort(cp)
	return slices.Compact(cp)
}

func buildSetprivArgs(setprivBin, exe string, uid, gid int, suppGIDs []int, extraArgs []string) []string {
	argv := []string{
		setprivBin,
		fmt.Sprintf("--reuid=%d", uid),
		fmt.Sprintf("--regid=%d", gid),
	}
	cleaned := dedupeSortedGIDs(suppGIDs)
	if len(cleaned) > 0 {
		parts := make([]string, len(cleaned))
		for i, g := range cleaned {
			parts[i] = strconv.Itoa(g)
		}
		argv = append(argv, "--groups="+strings.Join(parts, ","))
	} else {
		argv = append(argv, "--clear-groups")
	}
	argv = append(argv, exe)
	return append(argv, extraArgs...)
}

func stripSelkiesPreloads(raw string) string {
	if raw == "" {
		return ""
	}
	var kept []string
	for _, part := range strings.Split(raw, ":") {
		p := strings.TrimSpace(part)
		if p == "" || strings.Contains(p, "selkies_") || strings.Contains(p, "libudev.so.1.0.0-fake") {
			continue
		}
		kept = append(kept, p)
	}
	return strings.Join(kept, ":")
}

func stripUTF8Suffix(locale string) string {
	lower := strings.ToLower(locale)
	for _, suffix := range []string{".utf-8", ".utf8"} {
		if strings.HasSuffix(lower, suffix) {
			return locale[:len(locale)-len(suffix)]
		}
	}
	return locale
}

func runHealthcheck(httpPort, httpsPort string) int {
	if httpPort != "" && httpPort != "0" {
		if !probeEndpoint("http://127.0.0.1:"+httpPort+"/", false) {
			return 1
		}
	}
	if httpsPort != "" && httpsPort != "0" {
		if !probeEndpoint("https://127.0.0.1:"+httpsPort+"/", true) {
			return 1
		}
	}
	return 0
}

func probeEndpoint(rawURL string, insecureTLS bool) bool {
	tr := &http.Transport{}
	if insecureTLS {
		// Loopback-only probe against Selkies' auto-generated self-signed TLS certificate.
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
	switch resp.StatusCode {
	case http.StatusOK, http.StatusUnauthorized, http.StatusMovedPermanently, http.StatusFound, http.StatusTemporaryRedirect, http.StatusPermanentRedirect:
		return true
	default:
		return false
	}
}

func envOr(key, fallback string) string {
	if v := strings.TrimSpace(os.Getenv(key)); v != "" {
		return v
	}
	return fallback
}
