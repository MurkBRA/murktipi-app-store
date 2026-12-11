package main

import (
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func TestSeedCupsConfigIfEmpty(t *testing.T) {
	tmp := t.TempDir()
	origDir := filepath.Join(tmp, "cups.orig")
	cupsDir := filepath.Join(tmp, "cups")
	if err := os.MkdirAll(filepath.Join(origDir, "ssl"), 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(origDir, "cupsd.conf"), []byte("ServerAlias *\n"), 0o644); err != nil {
		t.Fatal(err)
	}

	if err := seedCupsConfigIfEmpty(cupsDir, origDir); err != nil {
		t.Fatalf("seedCupsConfigIfEmpty: %v", err)
	}
	got, err := os.ReadFile(filepath.Join(cupsDir, "cupsd.conf"))
	if err != nil || string(got) != "ServerAlias *\n" {
		t.Fatalf("seeded cupsd.conf = %q, err=%v", string(got), err)
	}

	// Must not overwrite existing custom cupsd.conf on subsequent starts.
	if err := os.WriteFile(filepath.Join(cupsDir, "cupsd.conf"), []byte("Custom\n"), 0o644); err != nil {
		t.Fatal(err)
	}
	if err := seedCupsConfigIfEmpty(cupsDir, origDir); err != nil {
		t.Fatalf("second seedCupsConfigIfEmpty: %v", err)
	}
	got, _ = os.ReadFile(filepath.Join(cupsDir, "cupsd.conf"))
	if string(got) != "Custom\n" {
		t.Fatalf("expected existing cupsd.conf preserved, got %q", string(got))
	}
}

func TestDeployCustomCerts(t *testing.T) {
	tmp := t.TempDir()
	cupsDir := filepath.Join(tmp, "cups")
	sslDir := filepath.Join(cupsDir, "ssl")
	dataDir := filepath.Join(tmp, "data")
	if err := os.MkdirAll(sslDir, 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.MkdirAll(dataDir, 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(sslDir, "own.crt"), []byte("CERT"), 0o644); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(sslDir, "own.key"), []byte("KEY"), 0o600); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(filepath.Join(sslDir, "oldhost.crt"), []byte("OLD"), 0o644); err != nil {
		t.Fatal(err)
	}

	if err := deployCustomCerts(cupsDir, dataDir, "printer.local"); err != nil {
		t.Fatalf("deployCustomCerts: %v", err)
	}
	for path, want := range map[string]string{
		filepath.Join(sslDir, "printer.local.crt"): "CERT",
		filepath.Join(sslDir, "printer.local.key"): "KEY",
		filepath.Join(dataDir, "tls.cer"):          "CERT",
		filepath.Join(dataDir, "tls.pem"):          "KEY",
	} {
		b, err := os.ReadFile(path)
		if err != nil || string(b) != want {
			t.Fatalf("file %s = (%q, %v), want %q", path, string(b), err, want)
		}
	}
	if _, err := os.Stat(filepath.Join(sslDir, "oldhost.crt")); !os.IsNotExist(err) {
		t.Fatalf("expected stale cert oldhost.crt removed")
	}
}

func TestFindMobilityBinaryAndSanitizedEnv(t *testing.T) {
	tmp := t.TempDir()
	binPath := filepath.Join(tmp, "v2026-09-28-0415", "mobility-print")
	if err := os.MkdirAll(filepath.Dir(binPath), 0o755); err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(binPath, []byte("bin"), 0o755); err != nil {
		t.Fatal(err)
	}
	found, err := findMobilityBinary(tmp)
	if err != nil || found != binPath {
		t.Fatalf("findMobilityBinary = (%q, %v), want %q", found, err, binPath)
	}

	env := buildPapercutEnv([]string{"TZ=UTC", "CUPS_ADMIN_PASSWORD=supersecret"}, "/home/papercut")
	kv := make(map[string]string)
	for _, e := range env {
		k, v, _ := strings.Cut(e, "=")
		kv[k] = v
	}
	if _, leaked := kv["CUPS_ADMIN_PASSWORD"]; leaked {
		t.Fatalf("CUPS_ADMIN_PASSWORD must be stripped from mobility-print child env")
	}
	if kv["HOME"] != "/home/papercut" || kv["USER"] != "papercut" {
		t.Fatalf("unexpected papercut env: %v", kv)
	}
}

func TestRunHealthcheckRequiresBothMobilityAndCups(t *testing.T) {
	mobSrv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		w.WriteHeader(http.StatusFound)
	}))
	defer mobSrv.Close()
	cupsSrv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		w.WriteHeader(http.StatusOK)
	}))
	defer cupsSrv.Close()

	mobPort := strings.TrimPrefix(mobSrv.URL, "http://127.0.0.1:")
	cupsPort := strings.TrimPrefix(cupsSrv.URL, "http://127.0.0.1:")
	if code := runHealthcheck(mobPort, cupsPort); code != 0 {
		t.Fatalf("expected healthcheck 0, got %d", code)
	}
	if code := runHealthcheck("1", cupsPort); code == 0 {
		t.Fatalf("expected non-zero healthcheck when mobility port unreachable")
	}
}
