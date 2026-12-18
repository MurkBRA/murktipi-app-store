package main

import (
	"bufio"
	"crypto/rand"
	"crypto/rsa"
	"crypto/tls"
	"crypto/x509"
	"crypto/x509/pkix"
	"encoding/json"
	"encoding/pem"
	"errors"
	"fmt"
	"io"
	"io/fs"
	"log"
	"math/big"
	"net"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"strconv"
	"strings"
	"time"
)

const (
	defaultUID          = 65532
	defaultGID          = 65532
	defaultPort         = "8080"
	defaultSSLPort      = "8443"
	defaultBackendPort  = "30001"
	defaultAppDir       = "/app"
	defaultDataDir      = "/app/data"
	defaultHTMLDir      = "/app/html"
	defaultNginxTmpDir  = "/tmp/nginx"
	defaultNodeBin      = "/usr/local/bin/node"
	defaultNginxBin     = "nginx"
	certRenewThreshold  = 30 * 24 * time.Hour
	supervisorSelfPath  = "/usr/local/bin/termix-supervisor"
	launcherRelPath     = "dist/backend/backend/plugins/sandbox/launcher/main.js"
	starterRelPath      = "dist/backend/backend/starter.js"
	recoveryRelPath     = "dist/backend/backend/recovery/cli.js"
	recoveryFallbackRel = "dist/backend/recovery/cli.js"
)

var (
	envKeyRegex   = regexp.MustCompile(`^[A-Za-z_][A-Za-z0-9_]*$`)
	proxyTokenRe  = regexp.MustCompile(`^[0-9a-fA-F:./]+$`)
	basePathRe    = regexp.MustCompile(`^/[A-Za-z0-9_./~-]*$`)
	redirectBlock = regexp.MustCompile(`(?s)# BEGIN HTTP_REDIRECT_SERVER.*?# END HTTP_REDIRECT_SERVER\r?\n?`)
	trustedBlock  = regexp.MustCompile(`(?s)# BEGIN TRUSTED_PROXIES.*?# END TRUSTED_PROXIES`)
)

func main() {
	base := filepath.Base(os.Args[0])
	switch {
	case base == "termix-health" || (len(os.Args) > 1 && os.Args[1] == "-healthcheck"):
		os.Exit(runHealthcheck())
	case base == "termix-recover":
		if err := runRecover(os.Args[1:]); err != nil {
			log.Fatalf("[termix-recover] %v", err)
		}
	case len(os.Args) > 1 && os.Args[1] == "-recover":
		if err := runRecover(os.Args[2:]); err != nil {
			log.Fatalf("[termix-recover] %v", err)
		}
	case (len(os.Args) > 1 && os.Args[1] == "--phase2") || os.Getenv("TERMIX_PLUGIN_LAUNCHER") == "1" || os.Geteuid() != 0:
		if err := runPhase2(); err != nil {
			log.Fatalf("[termix-supervisor] %v", err)
		}
	default:
		if err := runPhase1(); err != nil {
			log.Fatalf("[termix-supervisor] %v", err)
		}
	}
}

func runPhase1() error {
	appDir := envOr("TERMIX_APP_DIR", defaultAppDir)
	dataDir := envOr("DATA_DIR", defaultDataDir)
	uploadsDir := filepath.Join(appDir, "uploads")
	htmlDir := filepath.Join(appDir, "html")

	puid := parseIDEnv("PUID", defaultUID)
	pgid := parseIDEnv("PGID", defaultGID)

	for _, dir := range []string{dataDir, uploadsDir, defaultNginxTmpDir} {
		if err := os.MkdirAll(dir, 0o755); err != nil {
			return fmt.Errorf("create %s: %w", dir, err)
		}
	}

	if puid == 0 {
		log.Printf("Running as root (PUID=0, PGID=%d)", pgid)
	} else {
		log.Printf("Setting up user permissions (PUID: %d, PGID: %d)...", puid, pgid)
	}

	// Preserve per-plugin UIDs under /app/data/plugin-data/*; launcher repairs those itself.
	_ = chownTree(dataDir, puid, pgid, filepath.Join(dataDir, "plugin-data"))
	_ = chownTree(uploadsDir, puid, pgid, "")
	_ = chownTree(defaultNginxTmpDir, puid, pgid, "")
	if isDirWritable(htmlDir) {
		_ = chownTree(htmlDir, puid, pgid, "")
	}

	if puid == 0 {
		_ = os.Setenv("TERMIX_LAUNCHER_UID", "0")
		_ = os.Setenv("TERMIX_LAUNCHER_GID", "0")
	} else {
		_ = os.Setenv("TERMIX_LAUNCHER_UID", strconv.Itoa(puid))
		_ = os.Setenv("TERMIX_LAUNCHER_GID", strconv.Itoa(pgid))
	}

	nodeBin := envOr("NODE_BIN", defaultNodeBin)
	launcherJS := filepath.Join(appDir, launcherRelPath)
	selfBin := resolveSelfBin()
	argv := []string{nodeBin, "--disable-sigusr1", launcherJS, selfBin, "--phase2"}
	return execBinary(nodeBin, argv, os.Environ())
}

func runPhase2() error {
	appDir := envOr("TERMIX_APP_DIR", defaultAppDir)
	dataDir := envOr("DATA_DIR", defaultDataDir)
	uploadsDir := filepath.Join(appDir, "uploads")

	loadPersistedDotEnv(filepath.Join(dataDir, ".env"))

	port := ensureDefaultEnv("PORT", defaultPort)
	enableSSL := ensureDefaultEnv("ENABLE_SSL", "false")
	sslPort := ensureDefaultEnv("SSL_PORT", defaultSSLPort)
	sslCertPath := ensureDefaultEnv("SSL_CERT_PATH", filepath.Join(dataDir, "ssl", "termix.crt"))
	sslKeyPath := ensureDefaultEnv("SSL_KEY_PATH", filepath.Join(dataDir, "ssl", "termix.key"))
	sslDomain := envOr("SSL_DOMAIN", "localhost")
	_ = os.Setenv("TERMIX_SSL_TERMINATED_BY_NGINX", "true")
	_ = os.Setenv("NODE_ENV", "production")

	if os.Getenv("VERSION") == "" {
		if ver := readPackageVersion(filepath.Join(appDir, "package.json")); ver != "" {
			_ = os.Setenv("VERSION", ver)
		}
	}

	if err := os.MkdirAll(dataDir, 0o755); err != nil {
		return fmt.Errorf("create data dir: %w", err)
	}
	if err := os.MkdirAll(uploadsDir, 0o755); err != nil {
		return fmt.Errorf("create uploads dir: %w", err)
	}
	if err := os.MkdirAll(defaultNginxTmpDir, 0o755); err != nil {
		return fmt.Errorf("create nginx tmp dir: %w", err)
	}
	_ = os.Chmod(uploadsDir, 0o755)
	applyDataPermissions(dataDir, os.Getenv("TERMIX_PLUGIN_LAUNCHER") == "1")

	if enableSSL == "true" {
		if err := ensureSelfSignedCert(sslCertPath, sslKeyPath, sslDomain, time.Now()); err != nil {
			return fmt.Errorf("ssl setup: %w", err)
		}
	}

	htmlDir := filepath.Join(appDir, "html")
	servedHTMLDir := htmlDir
	if !isDirWritable(htmlDir) {
		tmpHTML := "/tmp/html"
		_ = os.RemoveAll(tmpHTML)
		if err := prepareReadOnlyHTML(htmlDir, tmpHTML); err != nil {
			return fmt.Errorf("prepare html in %s: %w", tmpHTML, err)
		}
		servedHTMLDir = tmpHTML
	}

	tmplName := "nginx.conf.template"
	if enableSSL == "true" {
		tmplName = "nginx-https.conf.template"
	}
	tmplPath := filepath.Join(appDir, "nginx", tmplName)
	tmplBytes, err := os.ReadFile(tmplPath)
	if err != nil {
		return fmt.Errorf("read nginx template %s: %w", tmplPath, err)
	}

	rendered := renderNginxConfig(string(tmplBytes), nginxRenderOpts{
		Port:           port,
		SSLPort:        sslPort,
		SSLCertPath:    sslCertPath,
		SSLKeyPath:     sslKeyPath,
		EnableSSL:      enableSSL == "true",
		TrustedProxies: os.Getenv("TRUSTED_PROXIES"),
		HTMLDir:        servedHTMLDir,
		AppDir:         appDir,
	})
	nginxConfPath := filepath.Join(defaultNginxTmpDir, "nginx.conf")
	if err := os.WriteFile(nginxConfPath, []byte(rendered), 0o644); err != nil {
		return fmt.Errorf("write nginx.conf: %w", err)
	}

	if err := applyBasePath(servedHTMLDir, os.Getenv("BASE_PATH")); err != nil {
		return err
	}

	if err := os.Chdir(appDir); err != nil {
		return fmt.Errorf("chdir %s: %w", appDir, err)
	}

	nginxBin := envOr("NGINX_BIN", defaultNginxBin)
	nginxErrLog := filepath.Join(defaultNginxTmpDir, "error.log")
	log.Printf("Configuring web UI to run on port: %s (SSL=%s)", port, enableSSL)
	nginxCmd := exec.Command(nginxBin, "-e", nginxErrLog, "-c", nginxConfPath)
	nginxCmd.Stdout = os.Stdout
	nginxCmd.Stderr = os.Stderr
	if err := nginxCmd.Run(); err != nil {
		return fmt.Errorf("start nginx: %w", err)
	}

	nodeBin := envOr("NODE_BIN", defaultNodeBin)
	starterJS := filepath.Join(appDir, starterRelPath)
	// Exec directly so starter.js inherits NODE_CHANNEL_FD from launcher/main.js.
	return execBinary(nodeBin, []string{nodeBin, "--disable-sigusr1", starterJS}, os.Environ())
}

func runRecover(args []string) error {
	appDir := envOr("TERMIX_APP_DIR", defaultAppDir)
	dataDir := envOr("DATA_DIR", defaultDataDir)
	cliPath := filepath.Join(appDir, recoveryRelPath)
	if !fileExists(cliPath) {
		cliPath = filepath.Join(appDir, recoveryFallbackRel)
	}

	uid, gid, err := fileOwnerUID(dataDir)
	if err == nil && uid != 0 {
		if err := dropPrivsForExec(uid, gid); err != nil {
			return err
		}
	}

	nodeBin := envOr("NODE_BIN", defaultNodeBin)
	argv := append([]string{nodeBin, "--disable-sigusr1", cliPath}, args...)
	return execBinary(nodeBin, argv, os.Environ())
}

func runHealthcheck() int {
	backendURL := "http://127.0.0.1:" + defaultBackendPort + "/health"
	if !probeHealth(backendURL, false) {
		return 1
	}

	port := envOr("PORT", defaultPort)
	enableSSL := strings.EqualFold(os.Getenv("ENABLE_SSL"), "true")
	if enableSSL {
		sslPort := envOr("SSL_PORT", defaultSSLPort)
		if !probeHealth("https://127.0.0.1:"+sslPort+"/health", true) {
			return 1
		}
		return 0
	}
	if !probeHealth("http://127.0.0.1:"+port+"/health", false) {
		return 1
	}
	return 0
}

func probeHealth(rawURL string, insecureTLS bool) bool {
	tr := &http.Transport{}
	if insecureTLS {
		tr.TLSClientConfig = &tls.Config{InsecureSkipVerify: true} //nolint:gosec
	}
	client := &http.Client{
		Timeout:   4 * time.Second,
		Transport: tr,
	}
	resp, err := client.Get(rawURL)
	if err != nil {
		return false
	}
	defer resp.Body.Close()
	return resp.StatusCode >= 200 && resp.StatusCode < 300
}

// loadPersistedDotEnv loads variables from DATA_DIR/.env without overriding
// variables already explicitly supplied in the container environment.
func loadPersistedDotEnv(envPath string) {
	f, err := os.Open(envPath)
	if err != nil {
		return
	}
	defer f.Close()

	scanner := bufio.NewScanner(f)
	for scanner.Scan() {
		line := strings.TrimRight(scanner.Text(), "\r")
		trimmed := strings.TrimSpace(line)
		if trimmed == "" || strings.HasPrefix(trimmed, "#") {
			continue
		}
		if strings.HasPrefix(trimmed, "export ") {
			trimmed = strings.TrimSpace(strings.TrimPrefix(trimmed, "export "))
		}
		key, val, ok := strings.Cut(trimmed, "=")
		if !ok {
			continue
		}
		key = strings.TrimSpace(key)
		if !envKeyRegex.MatchString(key) {
			continue
		}
		if _, alreadySet := os.LookupEnv(key); alreadySet {
			continue
		}
		val = stripMatchingQuotes(val)
		_ = os.Setenv(key, val)
	}
}

func stripMatchingQuotes(v string) string {
	if len(v) >= 2 {
		if (v[0] == '"' && v[len(v)-1] == '"') || (v[0] == '\'' && v[len(v)-1] == '\'') {
			return v[1 : len(v)-1]
		}
	}
	return v
}

type nginxRenderOpts struct {
	Port           string
	SSLPort        string
	SSLCertPath    string
	SSLKeyPath     string
	EnableSSL      bool
	TrustedProxies string
	HTMLDir        string
	AppDir         string
}

func renderNginxConfig(template string, opts nginxRenderOpts) string {
	out := template
	replacements := []string{
		"${PORT}", opts.Port,
		"${SSL_PORT}", opts.SSLPort,
		"${SSL_CERT_PATH}", opts.SSLCertPath,
		"${SSL_KEY_PATH}", opts.SSLKeyPath,
	}
	out = strings.NewReplacer(replacements...).Replace(out)

	appDir := strings.TrimRight(opts.AppDir, "/")
	if appDir != "" && appDir != defaultAppDir {
		out = strings.ReplaceAll(out, "/app/", appDir+"/")
	}

	if proxies := formatTrustedProxies(opts.TrustedProxies); proxies != "" {
		out = trustedBlock.ReplaceAllString(out, strings.TrimRight(proxies, "\n"))
	}

	if opts.EnableSSL && opts.Port == opts.SSLPort {
		out = redirectBlock.ReplaceAllString(out, "")
	}

	if opts.HTMLDir != "" && opts.HTMLDir != defaultHTMLDir {
		out = strings.ReplaceAll(out, "root /app/html;", "root "+opts.HTMLDir+";")
	}

	return optimizeNginxConfig(out)
}

// optimizeNginxConfig injects upstream keepalive pooling for the Node backend
// and static open_file_cache/TCP tuning while preserving WebSocket upgrades.
func optimizeNginxConfig(cfg string) string {
	lines := strings.Split(cfg, "\n")

	if !strings.Contains(cfg, "open_file_cache") {
		tuned := make([]string, 0, len(lines)+5)
		for _, line := range lines {
			tuned = append(tuned, line)
			if strings.TrimSpace(line) == "sendfile on;" {
				indent := leadingWhitespace(line)
				tuned = append(tuned,
					indent+"tcp_nopush on;",
					indent+"tcp_nodelay on;",
					indent+"open_file_cache max=512 inactive=60s;",
					indent+"open_file_cache_valid 30s;",
					indent+"open_file_cache_min_uses 2;",
				)
			}
		}
		lines = tuned
	}

	if strings.Contains(cfg, "proxy_pass http://127.0.0.1:30001;") && !strings.Contains(cfg, "upstream termix_backend") {
		withUpstream := make([]string, 0, len(lines)+6)
		inserted := false
		for _, line := range lines {
			if !inserted && strings.TrimSpace(line) == "server {" {
				indent := leadingWhitespace(line)
				withUpstream = append(withUpstream,
					indent+"upstream termix_backend {",
					indent+"    server 127.0.0.1:30001;",
					indent+"    keepalive 32;",
					indent+"    keepalive_timeout 4s;",
					indent+"}",
					"",
				)
				inserted = true
			}
			withUpstream = append(withUpstream, line)
		}
		lines = withUpstream
	}

	out := make([]string, 0, len(lines))
	inLocation := false
	depth := 0
	var locBlock []string
	for _, line := range lines {
		trimmed := strings.TrimSpace(line)
		if !inLocation {
			if strings.HasPrefix(trimmed, "location ") && strings.HasSuffix(trimmed, "{") {
				inLocation = true
				depth = braceDelta(line)
				locBlock = append(locBlock[:0], line)
				if depth <= 0 {
					out = append(out, rewriteLocationBlock(locBlock)...)
					inLocation = false
					locBlock = nil
				}
				continue
			}
			out = append(out, line)
			continue
		}
		locBlock = append(locBlock, line)
		depth += braceDelta(line)
		if depth <= 0 {
			out = append(out, rewriteLocationBlock(locBlock)...)
			inLocation = false
			locBlock = nil
		}
	}
	if len(locBlock) > 0 {
		out = append(out, locBlock...)
	}

	return strings.Join(out, "\n")
}

func rewriteLocationBlock(block []string) []string {
	hasLegacyProxy := false
	hasConnHeader := false
	for _, line := range block {
		trimmed := strings.TrimSpace(line)
		if trimmed == "proxy_pass http://127.0.0.1:30001;" {
			hasLegacyProxy = true
		}
		if strings.HasPrefix(trimmed, "proxy_set_header Connection ") {
			hasConnHeader = true
		}
	}
	if !hasLegacyProxy {
		return block
	}

	hasHTTPVer := false
	for _, line := range block {
		if strings.TrimSpace(line) == "proxy_http_version 1.1;" {
			hasHTTPVer = true
			break
		}
	}

	out := make([]string, 0, len(block)+1)
	for _, line := range block {
		trimmed := strings.TrimSpace(line)
		if trimmed == "proxy_pass http://127.0.0.1:30001;" {
			line = strings.Replace(line, "http://127.0.0.1:30001", "http://termix_backend", 1)
			out = append(out, line)
			if !hasConnHeader && !hasHTTPVer {
				out = append(out, leadingWhitespace(line)+`proxy_set_header Connection "";`)
				hasConnHeader = true
			}
			continue
		}
		out = append(out, line)
		if !hasConnHeader && trimmed == "proxy_http_version 1.1;" {
			out = append(out, leadingWhitespace(line)+`proxy_set_header Connection "";`)
			hasConnHeader = true
		}
	}
	return out
}

func braceDelta(line string) int {
	return strings.Count(line, "{") - strings.Count(line, "}")
}

func leadingWhitespace(s string) string {
	for i, r := range s {
		if r != ' ' && r != '\t' {
			return s[:i]
		}
	}
	return s
}

func formatTrustedProxies(raw string) string {
	raw = strings.TrimSpace(raw)
	if raw == "" {
		return ""
	}
	var b strings.Builder
	for _, token := range strings.Fields(strings.ReplaceAll(raw, ",", " ")) {
		if !proxyTokenRe.MatchString(token) {
			log.Printf("Ignoring invalid TRUSTED_PROXIES entry: %s", token)
			continue
		}
		b.WriteString("    set_real_ip_from ")
		b.WriteString(token)
		b.WriteString(";\n")
	}
	return b.String()
}

func applyBasePath(htmlDir, rawBasePath string) error {
	clean := strings.TrimRight(rawBasePath, "/")
	if rawBasePath != "" {
		if clean == "" || !strings.HasPrefix(clean, "/") {
			return fmt.Errorf("BASE_PATH must start with /")
		}
		if !basePathRe.MatchString(clean) {
			return fmt.Errorf("BASE_PATH contains unsupported characters")
		}
	}

	for _, name := range [2]string{"index.html", "sw.js"} {
		p := filepath.Join(htmlDir, name)
		raw, readErr := os.ReadFile(p)
		if readErr != nil {
			if errors.Is(readErr, os.ErrNotExist) {
				continue
			}
			return readErr
		}
		text := string(raw)
		updated := text
		if name == "index.html" && clean != "" {
			updated = strings.ReplaceAll(
				updated,
				`name="termix-base-path" content=""`,
				fmt.Sprintf(`name="termix-base-path" content="%s"`, clean),
			)
		}
		if name == "sw.js" {
			updated = strings.ReplaceAll(updated, "__TERMIX_SW_BASE_PATH__", clean)
		}
		if updated != text {
			if writeErr := os.WriteFile(p, []byte(updated), 0o644); writeErr != nil {
				return writeErr
			}
		}
	}
	return nil
}

func applyDataPermissions(dataDir string, launcherMode bool) {
	if !launcherMode {
		_ = os.Chmod(dataDir, 0o755)
		return
	}
	_ = os.Chmod(dataDir, 0o711)
	entries, err := os.ReadDir(dataDir)
	if err != nil {
		return
	}
	for _, e := range entries {
		name := e.Name()
		if name == "plugins" || name == "plugin-data" {
			continue
		}
		p := filepath.Join(dataDir, name)
		_ = filepath.WalkDir(p, func(sub string, _ fs.DirEntry, walkErr error) error {
			if walkErr != nil {
				return nil
			}
			info, statErr := os.Lstat(sub)
			if statErr != nil || info.Mode()&os.ModeSymlink != 0 {
				return nil
			}
			_ = os.Chmod(sub, info.Mode().Perm()&^0o077)
			return nil
		})
	}
	pluginsDir := filepath.Join(dataDir, "plugins")
	if _, err := os.Stat(pluginsDir); err == nil {
		_ = filepath.WalkDir(pluginsDir, func(sub string, d fs.DirEntry, walkErr error) error {
			if walkErr != nil {
				return nil
			}
			info, statErr := os.Lstat(sub)
			if statErr != nil || info.Mode()&os.ModeSymlink != 0 {
				return nil
			}
			mode := info.Mode().Perm() | 0o444
			if d.IsDir() || (mode&0o111 != 0) {
				mode |= 0o111
			}
			_ = os.Chmod(sub, mode)
			return nil
		})
	}
}

func ensureSelfSignedCert(certPath, keyPath, domain string, now time.Time) error {
	if domain == "" {
		domain = "localhost"
	}
	if fileExists(certPath) && fileExists(keyPath) {
		if valid, selfSigned := inspectCertificate(certPath, now); valid {
			return nil
		} else if !selfSigned {
			log.Printf("WARNING: SSL certificate expires within 30 days and was not issued by Termix. Renew it.")
			return nil
		}
		log.Printf("Self-signed SSL certificate is expired or expiring soon, regenerating...")
		_ = os.Remove(certPath)
		_ = os.Remove(keyPath)
	}

	if err := os.MkdirAll(filepath.Dir(certPath), 0o755); err != nil {
		return err
	}
	if err := os.MkdirAll(filepath.Dir(keyPath), 0o755); err != nil {
		return err
	}

	priv, err := rsa.GenerateKey(rand.Reader, 2048)
	if err != nil {
		return fmt.Errorf("generate RSA key: %w", err)
	}
	serialLimit := new(big.Int).Lsh(big.NewInt(1), 128)
	serialNumber, err := rand.Int(rand.Reader, serialLimit)
	if err != nil {
		return fmt.Errorf("generate serial: %w", err)
	}

	tmpl := x509.Certificate{
		SerialNumber: serialNumber,
		Subject: pkix.Name{
			Country:            []string{"US"},
			Province:           []string{"State"},
			Locality:           []string{"City"},
			Organization:       []string{"Termix"},
			OrganizationalUnit: []string{"IT Department"},
			CommonName:         domain,
		},
		NotBefore:             now.Add(-time.Hour),
		NotAfter:              now.Add(365 * 24 * time.Hour),
		KeyUsage:              x509.KeyUsageKeyEncipherment | x509.KeyUsageDigitalSignature | x509.KeyUsageContentCommitment,
		ExtKeyUsage:           []x509.ExtKeyUsage{x509.ExtKeyUsageServerAuth},
		BasicConstraintsValid: true,
		DNSNames:              uniqueStrings([]string{domain, "localhost", "127.0.0.1"}),
		IPAddresses: []net.IP{
			net.ParseIP("127.0.0.1"),
			net.ParseIP("::1"),
			net.ParseIP("0.0.0.0"),
		},
	}

	derBytes, err := x509.CreateCertificate(rand.Reader, &tmpl, &tmpl, &priv.PublicKey, priv)
	if err != nil {
		return fmt.Errorf("create certificate: %w", err)
	}

	keyBytes := x509.MarshalPKCS1PrivateKey(priv)
	if err := os.WriteFile(keyPath, pem.EncodeToMemory(&pem.Block{Type: "RSA PRIVATE KEY", Bytes: keyBytes}), 0o600); err != nil {
		return fmt.Errorf("write key: %w", err)
	}
	if err := os.WriteFile(certPath, pem.EncodeToMemory(&pem.Block{Type: "CERTIFICATE", Bytes: derBytes}), 0o644); err != nil {
		return fmt.Errorf("write cert: %w", err)
	}
	log.Printf("SSL certificates generated successfully for domain: %s", domain)
	return nil
}

func inspectCertificate(certPath string, now time.Time) (valid bool, selfSigned bool) {
	raw, err := os.ReadFile(certPath)
	if err != nil {
		return false, true
	}
	block, _ := pem.Decode(raw)
	if block == nil {
		return false, true
	}
	cert, err := x509.ParseCertificate(block.Bytes)
	if err != nil {
		return false, true
	}
	selfSigned = cert.Subject.String() == cert.Issuer.String()
	valid = now.Add(certRenewThreshold).Before(cert.NotAfter)
	return valid, selfSigned
}

func readPackageVersion(pkgPath string) string {
	raw, err := os.ReadFile(pkgPath)
	if err != nil {
		return ""
	}
	var pkg struct {
		Version string `json:"version"`
	}
	if err := json.Unmarshal(raw, &pkg); err != nil {
		return ""
	}
	return strings.TrimSpace(pkg.Version)
}

// prepareReadOnlyHTML populates dst with symlinks to static assets in src and
// copies only index.html and sw.js so BASE_PATH rewriting avoids duplicating
// the static bundle in tmpfs.
func prepareReadOnlyHTML(src, dst string) error {
	if err := os.MkdirAll(dst, 0o755); err != nil {
		return err
	}
	entries, err := os.ReadDir(src)
	if err != nil {
		return err
	}
	for _, entry := range entries {
		name := entry.Name()
		srcPath := filepath.Join(src, name)
		dstPath := filepath.Join(dst, name)
		if name == "index.html" || name == "sw.js" {
			if err := copyFile(srcPath, dstPath, 0o644); err != nil {
				return err
			}
			continue
		}
		if err := os.Symlink(srcPath, dstPath); err != nil {
			return err
		}
	}
	return nil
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

func isDirWritable(dir string) bool {
	probe := filepath.Join(dir, ".write-test")
	if err := os.WriteFile(probe, []byte{}, 0o600); err != nil {
		return false
	}
	_ = os.Remove(probe)
	return true
}

func fileExists(p string) bool {
	info, err := os.Stat(p)
	return err == nil && !info.IsDir()
}

func parseIDEnv(key string, fallback int) int {
	raw := strings.TrimSpace(os.Getenv(key))
	if raw == "" {
		return fallback
	}
	id, err := strconv.Atoi(raw)
	if err != nil || id < 0 {
		return fallback
	}
	return id
}

func ensureDefaultEnv(key, fallback string) string {
	if v, ok := os.LookupEnv(key); ok && strings.TrimSpace(v) != "" {
		return v
	}
	_ = os.Setenv(key, fallback)
	return fallback
}

func envOr(key, fallback string) string {
	if v := strings.TrimSpace(os.Getenv(key)); v != "" {
		return v
	}
	return fallback
}

func resolveSelfBin() string {
	if exe, err := os.Executable(); err == nil && exe != "" {
		return exe
	}
	return supervisorSelfPath
}

func uniqueStrings(in []string) []string {
	seen := make(map[string]struct{}, len(in))
	out := make([]string, 0, len(in))
	for _, s := range in {
		if s == "" {
			continue
		}
		if _, ok := seen[s]; ok {
			continue
		}
		seen[s] = struct{}{}
		out = append(out, s)
	}
	return out
}
