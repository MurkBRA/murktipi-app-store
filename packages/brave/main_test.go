package main

import (
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"testing"
)

func TestResolveUIDGID(t *testing.T) {
	makeEnv := func(m map[string]string) func(string) string {
		return func(k string) string { return m[k] }
	}

	uid, gid, err := resolveUIDGID(makeEnv(map[string]string{}))
	if err != nil || uid != 65532 || gid != 65532 {
		t.Fatalf("default uid/gid = (%d,%d,%v), want (65532,65532,nil)", uid, gid, err)
	}

	uid, gid, err = resolveUIDGID(makeEnv(map[string]string{"PUID": "1000", "PGID": "1001"}))
	if err != nil || uid != 1000 || gid != 1001 {
		t.Fatalf("custom uid/gid = (%d,%d,%v), want (1000,1001,nil)", uid, gid, err)
	}

	uid, gid, err = resolveUIDGID(makeEnv(map[string]string{"PUID": "1000"}))
	if err != nil || uid != 1000 || gid != 1000 {
		t.Fatalf("puid-only = (%d,%d,%v), want (1000,1000,nil)", uid, gid, err)
	}

	if _, _, err := resolveUIDGID(makeEnv(map[string]string{"PUID": "-1"})); err == nil {
		t.Fatal("expected error for negative PUID")
	}
}

func TestBuildSelkiesConfigDefaultsAndAuth(t *testing.T) {
	envMap := map[string]string{}
	cfg := buildSelkiesConfig("/config", []string{"LD_PRELOAD=/opt/selkies/lib/selkies/preload/selkies_input_interposer.so"}, func(k string) string {
		return envMap[k]
	})

	if !slices.Contains(cfg.Args, "--public") || !slices.Contains(cfg.Args, "--port=3000") || !slices.Contains(cfg.Args, "--https-port=3001") {
		t.Fatalf("unexpected default args: %v", cfg.Args)
	}
	if slices.Contains(cfg.Args, "--enable-basic-auth=true") {
		t.Fatalf("basic auth must be disabled when PASSWORD is empty: %v", cfg.Args)
	}

	kv := make(map[string]string)
	for _, e := range cfg.Env {
		k, v, _ := strings.Cut(e, "=")
		kv[k] = v
	}
	if _, hasPreload := kv["LD_PRELOAD"]; hasPreload {
		t.Fatalf("expected selkies LD_PRELOAD interposer stripped, got %q", kv["LD_PRELOAD"])
	}
	if kv["SELKIES_AUDIO_ENABLED"] != "true" || kv["SELKIES_FILE_TRANSFERS"] != "upload,download" {
		t.Fatalf("audio/file transfer defaults missing: audio=%q files=%q", kv["SELKIES_AUDIO_ENABLED"], kv["SELKIES_FILE_TRANSFERS"])
	}
	if kv["PIXELFLUX_WAYLAND"] != "true" || kv["WAYLAND_DISPLAY"] != "wayland-0" || kv["XCURSOR_THEME"] != "Adwaita" {
		t.Fatalf("expected Wayland and Adwaita cursor theme defaults: %v", kv)
	}
	if kv["SELKIES_ENABLE_DUAL_MODE"] != "false" || kv["SELKIES_COMMAND_ENABLED"] != "true" || kv["SELKIES_APP_LOGS"] != "false" || kv["SELKIES_WM_DECORATIONS"] != "false" {
		t.Fatalf("unexpected Selkies defaults: dual=%q cmd=%q logs=%q decor=%q",
			kv["SELKIES_ENABLE_DUAL_MODE"], kv["SELKIES_COMMAND_ENABLED"], kv["SELKIES_APP_LOGS"], kv["SELKIES_WM_DECORATIONS"])
	}

	// WebRTC configuration should automatically enable dual mode and webrtc default
	rtcMap := map[string]string{"SELKIES_TURN_HOST": "turn.example.com"}
	cfgRTC := buildSelkiesConfig("/config", nil, func(k string) string { return rtcMap[k] })
	kvRTC := make(map[string]string)
	for _, e := range cfgRTC.Env {
		k, v, _ := strings.Cut(e, "=")
		kvRTC[k] = v
	}
	if kvRTC["SELKIES_MODE"] != "webrtc" || kvRTC["SELKIES_ENABLE_DUAL_MODE"] != "true" {
		t.Fatalf("expected WebRTC auto-enable: mode=%q dual=%q", kvRTC["SELKIES_MODE"], kvRTC["SELKIES_ENABLE_DUAL_MODE"])
	}

	// With PASSWORD + X11 mode + locale + theme + CLI flags
	envMap = map[string]string{
		"PASSWORD":          "s3cr3t",
		"CUSTOM_USER":       "alice",
		"PIXELFLUX_WAYLAND": "false",
		"LC_ALL":            "pt_BR.UTF-8",
		"TZ":                "America/Sao_Paulo",
		"GTK_THEME":         "Adwaita:dark",
		"BRAVE_CLI":         "--force-dark-mode",
	}
	baseEnv := []string{
		"TZ=America/Sao_Paulo",
		"GTK_THEME=Adwaita:dark",
		"BRAVE_CLI=--force-dark-mode",
	}
	cfgAuth := buildSelkiesConfig("/config", baseEnv, func(k string) string { return envMap[k] })
	if !slices.Contains(cfgAuth.Args, "--enable-basic-auth=true") {
		t.Fatalf("expected --enable-basic-auth=true when PASSWORD is set: %v", cfgAuth.Args)
	}
	kvAuth := make(map[string]string)
	for _, e := range cfgAuth.Env {
		k, v, _ := strings.Cut(e, "=")
		kvAuth[k] = v
	}
	if kvAuth["SELKIES_BASIC_AUTH_USER"] != "alice" || kvAuth["DISPLAY"] != ":1" {
		t.Fatalf("unexpected auth/x11 env: user=%q display=%q", kvAuth["SELKIES_BASIC_AUTH_USER"], kvAuth["DISPLAY"])
	}
	if kvAuth["LC_ALL"] != "pt_BR.UTF-8" || kvAuth["LANG"] != "pt_BR.UTF-8" || kvAuth["LANGUAGE"] != "pt_BR" {
		t.Fatalf("unexpected locale env: LC_ALL=%q LANG=%q LANGUAGE=%q", kvAuth["LC_ALL"], kvAuth["LANG"], kvAuth["LANGUAGE"])
	}
	if kvAuth["TZ"] != "America/Sao_Paulo" || kvAuth["GTK_THEME"] != "Adwaita:dark" || kvAuth["BRAVE_CLI"] != "--force-dark-mode" {
		t.Fatalf("unexpected runtime env: TZ=%q GTK_THEME=%q BRAVE_CLI=%q", kvAuth["TZ"], kvAuth["GTK_THEME"], kvAuth["BRAVE_CLI"])
	}
}

func TestPrepareConfigDirsSeedsAutostart(t *testing.T) {
	tmp := t.TempDir()
	defAuto := filepath.Join(tmp, "default-autostart")
	if err := os.WriteFile(defAuto, []byte("#!/bin/sh\nwrapped-brave\n"), 0o755); err != nil {
		t.Fatal(err)
	}

	cfgDir := filepath.Join(tmp, "config")
	if err := prepareConfigDirs(cfgDir, defAuto); err != nil {
		t.Fatalf("prepareConfigDirs: %v", err)
	}
	for _, sub := range []string{"labwc", "openbox"} {
		b, err := os.ReadFile(filepath.Join(cfgDir, ".config", sub, "autostart"))
		if err != nil || !strings.Contains(string(b), "wrapped-brave") {
			t.Fatalf("missing seeded %s/autostart: err=%v content=%q", sub, err, string(b))
		}
	}
}

func TestBuildSetprivArgs(t *testing.T) {
	noSupp := buildSetprivArgs("/usr/bin/setpriv", "/usr/local/bin/brave-supervisor", 65532, 65532, nil, []string{"-a"})
	if !slices.Contains(noSupp, "--clear-groups") || slices.ContainsFunc(noSupp, func(s string) bool { return strings.HasPrefix(s, "--groups=") }) {
		t.Fatalf("expected --clear-groups without supplementary GIDs: %v", noSupp)
	}
	withSupp := buildSetprivArgs("/usr/bin/setpriv", "/usr/local/bin/brave-supervisor", 65532, 65532, []int{992, 44, 992}, nil)
	if !slices.Contains(withSupp, "--groups=44,992") || slices.Contains(withSupp, "--clear-groups") {
		t.Fatalf("expected deduplicated sorted --groups=44,992 without --clear-groups: %v", withSupp)
	}
}

func TestApplyGPUDefaults(t *testing.T) {
	// Single non-NVIDIA render node on amd64 with iHD unavailable and i965 working
	env := map[string]string{}
	applyGPUDefaults(
		env,
		true,
		"amd64",
		[]string{"/dev/dri/renderD128"},
		func(p string) bool { return p == "/dev/dri/renderD128" },
		false,
		func(_ string, driver string) bool { return driver == "i965" },
	)
	if env["DRI_NODE"] != "/dev/dri/renderD128" || env["DRINODE"] != "/dev/dri/renderD128" || env["LIBVA_DRIVER_NAME"] != "i965" {
		t.Fatalf("unexpected single-GPU i965 env: %v", env)
	}

	// Single Intel GPU where iHD works: keep LIBVA_DRIVER_NAME unset
	envIHD := map[string]string{}
	applyGPUDefaults(
		envIHD,
		true,
		"amd64",
		[]string{"/dev/dri/renderD128"},
		func(p string) bool { return p == "/dev/dri/renderD128" },
		false,
		func(_ string, driver string) bool { return driver == "iHD" || driver == "i965" },
	)
	if envIHD["LIBVA_DRIVER_NAME"] != "" {
		t.Fatalf("expected LIBVA_DRIVER_NAME unset when iHD works, got %q", envIHD["LIBVA_DRIVER_NAME"])
	}

	// Multi-GPU sets AUTO_GPU/SELKIES_AUTO_GPU and skips pinning renderD128
	envMulti := map[string]string{}
	applyGPUDefaults(
		envMulti,
		true,
		"amd64",
		[]string{"/dev/dri/renderD128", "/dev/dri/renderD129"},
		func(p string) bool { return p == "/dev/dri/renderD128" || p == "/dev/dri/renderD129" },
		false,
		func(_ string, _ string) bool { return false },
	)
	if envMulti["DRI_NODE"] != "" || envMulti["AUTO_GPU"] != "true" || envMulti["SELKIES_AUTO_GPU"] != "true" {
		t.Fatalf("unexpected multi-GPU env: %v", envMulti)
	}

	// NVIDIA skips DRI_NODE pinning and i965 probing
	envNV := map[string]string{}
	applyGPUDefaults(
		envNV,
		true,
		"amd64",
		[]string{"/dev/dri/renderD128"},
		func(p string) bool { return p == "/dev/dri/renderD128" },
		true,
		func(_ string, _ string) bool { t.Fatal("should not probe VA-API when nvidia-smi exists"); return false },
	)
	if envNV["DRI_NODE"] != "" || envNV["DRINODE"] != "" {
		t.Fatalf("expected DRI_NODE/DRINODE unset for NVIDIA: %v", envNV)
	}
}

func TestRunHealthcheckAcceptsHTTPAndHTTPS(t *testing.T) {
	for _, status := range []int{http.StatusOK, http.StatusUnauthorized} {
		httpSrv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
			w.WriteHeader(status)
		}))
		httpsSrv := httptest.NewTLSServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
			w.WriteHeader(status)
		}))
		httpPort := strings.TrimPrefix(httpSrv.URL, "http://127.0.0.1:")
		httpsPort := strings.TrimPrefix(httpsSrv.URL, "https://127.0.0.1:")
		code := runHealthcheck(httpPort, httpsPort)
		httpSrv.Close()
		httpsSrv.Close()
		if code != 0 {
			t.Fatalf("status %d -> healthcheck code=%d, want 0", status, code)
		}
	}
}
