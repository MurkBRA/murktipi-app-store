package main

import (
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"runtime"
	"strings"
	"testing"
	"time"
)

func TestLoadPersistedDotEnvRespectsRuntimePrecedence(t *testing.T) {
	tmp := t.TempDir()
	envPath := filepath.Join(tmp, ".env")
	content := strings.Join([]string{
		"# comment",
		"export ENABLE_SSL=true",
		`SSL_PORT="9443"`,
		"SSL_DOMAIN='termix.example.com'",
		"INVALID-KEY=ignored",
	}, "\n")
	if err := os.WriteFile(envPath, []byte(content), 0o600); err != nil {
		t.Fatal(err)
	}

	t.Setenv("ENABLE_SSL", "false")
	os.Unsetenv("SSL_PORT")
	os.Unsetenv("SSL_DOMAIN")

	loadPersistedDotEnv(envPath)

	if got := os.Getenv("ENABLE_SSL"); got != "false" {
		t.Fatalf("expected runtime ENABLE_SSL=false to win, got %q", got)
	}
	if got := os.Getenv("SSL_PORT"); got != "9443" {
		t.Fatalf("expected SSL_PORT=9443, got %q", got)
	}
	if got := os.Getenv("SSL_DOMAIN"); got != "termix.example.com" {
		t.Fatalf("expected SSL_DOMAIN=termix.example.com, got %q", got)
	}
}

func TestRenderNginxConfig(t *testing.T) {
	template := `
    # BEGIN TRUSTED_PROXIES
    set_real_ip_from 127.0.0.1;
    # END TRUSTED_PROXIES
    # BEGIN HTTP_REDIRECT_SERVER
    server {
        listen ${PORT};
        return 301 https://$host:${SSL_PORT}$request_uri;
    }
    # END HTTP_REDIRECT_SERVER
    server {
        listen ${SSL_PORT} ssl;
        ssl_certificate ${SSL_CERT_PATH};
        ssl_certificate_key ${SSL_KEY_PATH};
        location / { root /app/html; }
    }
`
	rendered := renderNginxConfig(template, nginxRenderOpts{
		Port:           "8443",
		SSLPort:        "8443",
		SSLCertPath:    "/app/data/ssl/termix.crt",
		SSLKeyPath:     "/app/data/ssl/termix.key",
		EnableSSL:      true,
		TrustedProxies: "10.0.0.5, bad;injection, 172.16.0.0/12",
		HTMLDir:        "/tmp/html",
		AppDir:         "/app",
	})

	if strings.Contains(rendered, "HTTP_REDIRECT_SERVER") || strings.Contains(rendered, "return 301") {
		t.Fatalf("expected redirect block stripped when PORT == SSL_PORT, got:\n%s", rendered)
	}
	if !strings.Contains(rendered, "set_real_ip_from 10.0.0.5;") || !strings.Contains(rendered, "set_real_ip_from 172.16.0.0/12;") {
		t.Fatalf("expected valid trusted proxies, got:\n%s", rendered)
	}
	if strings.Contains(rendered, "bad;injection") {
		t.Fatalf("expected invalid proxy rejected, got:\n%s", rendered)
	}
	if !strings.Contains(rendered, "root /tmp/html;") {
		t.Fatalf("expected HTML root rewritten to /tmp/html, got:\n%s", rendered)
	}
	if !strings.Contains(rendered, "ssl_certificate /app/data/ssl/termix.crt;") {
		t.Fatalf("expected SSL cert path substituted, got:\n%s", rendered)
	}
}

func TestApplyBasePath(t *testing.T) {
	tmp := t.TempDir()
	idx := filepath.Join(tmp, "index.html")
	sw := filepath.Join(tmp, "sw.js")

	if err := os.WriteFile(idx, []byte(`<meta name="termix-base-path" content="" />`), 0o644); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(sw, []byte(`const BASE_PATH = "__TERMIX_SW_BASE_PATH__";`), 0o644); err != nil {
		t.Fatal(err)
	}

	if err := applyBasePath(tmp, "no-leading-slash"); err == nil {
		t.Fatal("expected error for BASE_PATH without leading slash")
	}
	if err := applyBasePath(tmp, "/bad$path"); err == nil {
		t.Fatal("expected error for BASE_PATH with unsafe character")
	}

	if err := applyBasePath(tmp, "/termix/"); err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	gotIdx, _ := os.ReadFile(idx)
	gotSW, _ := os.ReadFile(sw)
	if !strings.Contains(string(gotIdx), `content="/termix"`) {
		t.Fatalf("expected /termix in index.html, got %s", gotIdx)
	}
	if !strings.Contains(string(gotSW), `const BASE_PATH = "/termix";`) {
		t.Fatalf("expected /termix in sw.js, got %s", gotSW)
	}
}

func TestApplyBasePathEmptyStripsPlaceholder(t *testing.T) {
	tmp := t.TempDir()
	sw := filepath.Join(tmp, "sw.js")
	if err := os.WriteFile(sw, []byte(`const BASE_PATH = "__TERMIX_SW_BASE_PATH__";`), 0o644); err != nil {
		t.Fatal(err)
	}
	if err := applyBasePath(tmp, ""); err != nil {
		t.Fatalf("unexpected error: %v", err)
	}
	gotSW, _ := os.ReadFile(sw)
	if !strings.Contains(string(gotSW), `const BASE_PATH = "";`) {
		t.Fatalf("expected empty BASE_PATH in sw.js, got %s", gotSW)
	}
}

func TestEnsureSelfSignedCertGeneratesAndReusesValidCert(t *testing.T) {
	tmp := t.TempDir()
	certPath := filepath.Join(tmp, "ssl", "termix.crt")
	keyPath := filepath.Join(tmp, "ssl", "termix.key")
	now := time.Now()

	if err := ensureSelfSignedCert(certPath, keyPath, "termix.local", now); err != nil {
		t.Fatalf("cert generation failed: %v", err)
	}
	valid, selfSigned := inspectCertificate(certPath, now)
	if !valid || !selfSigned {
		t.Fatalf("expected valid self-signed cert, got valid=%v selfSigned=%v", valid, selfSigned)
	}

	firstCert, _ := os.ReadFile(certPath)
	if err := ensureSelfSignedCert(certPath, keyPath, "termix.local", now.Add(24*time.Hour)); err != nil {
		t.Fatalf("cert reuse check failed: %v", err)
	}
	secondCert, _ := os.ReadFile(certPath)
	if string(firstCert) != string(secondCert) {
		t.Fatal("expected valid cert to be reused without regeneration")
	}
}

func TestProbeHealth(t *testing.T) {
	okSrv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		w.WriteHeader(http.StatusOK)
	}))
	defer okSrv.Close()

	failSrv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		w.WriteHeader(http.StatusServiceUnavailable)
	}))
	defer failSrv.Close()

	if !probeHealth(okSrv.URL, false) {
		t.Fatal("expected probeHealth=true for 200")
	}
	if probeHealth(failSrv.URL, false) {
		t.Fatal("expected probeHealth=false for 503")
	}
}

func TestReadPackageVersion(t *testing.T) {
	tmp := t.TempDir()
	pkgPath := filepath.Join(tmp, "package.json")
	if err := os.WriteFile(pkgPath, []byte(`{"name":"termix","version":"26.12.1"}`), 0o600); err != nil {
		t.Fatal(err)
	}
	if got := readPackageVersion(pkgPath); got != "26.12.1" {
		t.Fatalf("expected 26.12.1, got %q", got)
	}
}

func TestOptimizeNginxConfigKeepaliveAndCaching(t *testing.T) {
	template := `http {
    sendfile on;
    keepalive_timeout 65;

    server {
        listen ${PORT};
        location / {
            root /app/html;
        }
        location /health {
            proxy_pass http://127.0.0.1:30001;
            proxy_http_version 1.1;
            proxy_set_header Host $http_host;
        }
        location ^~ /plugin-ws/ {
            proxy_pass http://127.0.0.1:30001;
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection "upgrade";
        }
        location /host/quick-connect {
            proxy_pass http://127.0.0.1:30001;
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection 'upgrade';
        }
    }
}`

	rendered := renderNginxConfig(template, nginxRenderOpts{Port: "8080"})
	for _, want := range []string{
		"tcp_nopush on;",
		"tcp_nodelay on;",
		"open_file_cache max=512 inactive=60s;",
		"upstream termix_backend {",
		"keepalive 32;",
		"keepalive_timeout 4s;",
		`proxy_set_header Connection "";`,
		`proxy_set_header Connection "upgrade";`,
		`proxy_set_header Connection 'upgrade';`,
	} {
		if !strings.Contains(rendered, want) {
			t.Fatalf("expected %q in rendered config, got:\n%s", want, rendered)
		}
	}
	if strings.Contains(rendered, "http://127.0.0.1:30001") {
		t.Fatalf("expected direct 127.0.0.1:30001 proxy_pass replaced by termix_backend, got:\n%s", rendered)
	}
	if got := strings.Count(rendered, `proxy_set_header Connection "";`); got != 1 {
		t.Fatalf("expected Connection \"\" only in non-WS proxy location (count=1), got %d:\n%s", got, rendered)
	}
	if second := optimizeNginxConfig(rendered); second != rendered {
		t.Fatalf("expected optimizeNginxConfig to be idempotent")
	}
}

func TestPrepareReadOnlyHTMLUsesSymlinksExceptMutableFiles(t *testing.T) {
	src := t.TempDir()
	dst := filepath.Join(t.TempDir(), "html")
	if err := os.MkdirAll(filepath.Join(src, "assets"), 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(src, "index.html"), []byte("<html></html>"), 0o444); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(src, "sw.js"), []byte("self;"), 0o444); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(src, "manifest.json"), []byte("{}"), 0o444); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(src, "assets", "app.js"), []byte("console.log(1);"), 0o444); err != nil {
		t.Fatal(err)
	}

	if err := prepareReadOnlyHTML(src, dst); err != nil {
		if runtime.GOOS == "windows" {
			t.Skipf("symlinks unavailable without Windows privilege: %v", err)
		}
		t.Fatalf("prepareReadOnlyHTML failed: %v", err)
	}

	for _, mutable := range []string{"index.html", "sw.js"} {
		info, err := os.Lstat(filepath.Join(dst, mutable))
		if err != nil {
			t.Fatal(err)
		}
		if info.Mode()&os.ModeSymlink != 0 {
			t.Fatalf("expected %s to be a copied regular file, got symlink", mutable)
		}
		if info.Mode().Perm()&0o200 == 0 {
			t.Fatalf("expected %s to be writable for BASE_PATH patching, mode=%o", mutable, info.Mode().Perm())
		}
	}

	for _, linked := range []string{"assets", "manifest.json"} {
		info, err := os.Lstat(filepath.Join(dst, linked))
		if err != nil {
			t.Fatal(err)
		}
		if info.Mode()&os.ModeSymlink == 0 {
			t.Fatalf("expected %s to be symlinked rather than copied", linked)
		}
	}
}
