package main

import (
	"compress/gzip"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"testing/fstest"
)

func testStaticFS() fstest.MapFS {
	return fstest.MapFS{
		"index.html":                                {Data: []byte("<html>root</html>")},
		"en-US.html":                                {Data: []byte("<html>en-US</html>")},
		"zh-CN/index.html":                          {Data: []byte("<html>zh-CN</html>")},
		"404.html":                                  {Data: []byte("<html>not found</html>")},
		"_next/static/chunks/app.js":                {Data: []byte("console.log('ok')")},
		"codecs/avif/wasm/avif-enc/avif_enc.wasm":   {Data: []byte{0x00, 0x61, 0x73, 0x6d}},
		"codecs/imagequant/index.browser.mjs":       {Data: []byte("export default 1;")},
		"wasm/gif.wasm":                             {Data: []byte{0x00, 0x61, 0x73, 0x6d}},
		"robots.txt":                                {Data: []byte("User-agent: *\nAllow: /\n")},
	}
}

func TestStaticRoutingAndMimeTypes(t *testing.T) {
	handler := newStaticHandler(testStaticFS())

	cases := []struct {
		name        string
		method      string
		path        string
		wantStatus  int
		wantCT      string
		wantCache   string
		wantBodySub string
	}{
		{"root", http.MethodGet, "/", http.StatusOK, "text/html", "no-cache", "<html>root</html>"},
		{"locale without slash", http.MethodGet, "/en-US", http.StatusOK, "text/html", "no-cache", "<html>en-US</html>"},
		{"locale with slash", http.MethodGet, "/en-US/", http.StatusOK, "text/html", "no-cache", "<html>en-US</html>"},
		{"dir index locale", http.MethodGet, "/zh-CN/", http.StatusOK, "text/html", "no-cache", "<html>zh-CN</html>"},
		{"next static immutable", http.MethodGet, "/_next/static/chunks/app.js", http.StatusOK, "text/javascript", "immutable", "console.log"},
		{"wasm codec mime", http.MethodGet, "/codecs/avif/wasm/avif-enc/avif_enc.wasm", http.StatusOK, "application/wasm", "max-age=86400", ""},
		{"mjs codec mime", http.MethodGet, "/codecs/imagequant/index.browser.mjs", http.StatusOK, "text/javascript", "max-age=86400", "export default"},
		{"head root", http.MethodHead, "/", http.StatusOK, "text/html", "no-cache", ""},
		{"custom 404", http.MethodGet, "/nonexistent-route", http.StatusNotFound, "text/html", "no-cache", "<html>not found</html>"},
		{"method not allowed", http.MethodPost, "/", http.StatusMethodNotAllowed, "", "", ""},
	}

	for _, tc := range cases {
		t.Run(tc.name, func(t *testing.T) {
			req := httptest.NewRequest(tc.method, tc.path, nil)
			rec := httptest.NewRecorder()
			handler.ServeHTTP(rec, req)

			if rec.Code != tc.wantStatus {
				t.Fatalf("status=%d want=%d", rec.Code, tc.wantStatus)
			}
			if tc.wantCT != "" && !strings.Contains(rec.Header().Get("Content-Type"), tc.wantCT) {
				t.Fatalf("Content-Type=%q want substring %q", rec.Header().Get("Content-Type"), tc.wantCT)
			}
			if tc.wantCache != "" && !strings.Contains(rec.Header().Get("Cache-Control"), tc.wantCache) {
				t.Fatalf("Cache-Control=%q want substring %q", rec.Header().Get("Cache-Control"), tc.wantCache)
			}
			if tc.wantBodySub != "" && !strings.Contains(rec.Body.String(), tc.wantBodySub) {
				t.Fatalf("body=%q want substring %q", rec.Body.String(), tc.wantBodySub)
			}
		})
	}
}

func TestGzipCompressionForStaticAssets(t *testing.T) {
	largeJS := strings.Repeat("export const value = 'pic-smaller-compression-test';\n", 80)
	largeWasm := append([]byte{0x00, 0x61, 0x73, 0x6d}, []byte(strings.Repeat("ABCD1234", 300))...)
	fsys := fstest.MapFS{
		"_next/static/chunks/large.js": {Data: []byte(largeJS)},
		"wasm/large.wasm":              {Data: largeWasm},
		"tiny.js":                      {Data: []byte("console.log(1)")},
	}
	handler := newStaticHandler(fsys)

	for _, tc := range []struct {
		path   string
		wantCT string
		rawLen int
	}{
		{"/_next/static/chunks/large.js", "text/javascript", len(largeJS)},
		{"/wasm/large.wasm", "application/wasm", len(largeWasm)},
	} {
		t.Run(tc.path, func(t *testing.T) {
			req := httptest.NewRequest(http.MethodGet, tc.path, nil)
			req.Header.Set("Accept-Encoding", "gzip, deflate, br")
			rec := httptest.NewRecorder()
			handler.ServeHTTP(rec, req)

			if rec.Code != http.StatusOK {
				t.Fatalf("status=%d want=200", rec.Code)
			}
			if got := rec.Header().Get("Content-Encoding"); got != "gzip" {
				t.Fatalf("Content-Encoding=%q want=gzip", got)
			}
			if got := rec.Header().Get("Vary"); !strings.Contains(got, "Accept-Encoding") {
				t.Fatalf("Vary=%q missing Accept-Encoding", got)
			}
			if got := rec.Header().Get("Content-Type"); !strings.Contains(got, tc.wantCT) {
				t.Fatalf("Content-Type=%q want substring %q", got, tc.wantCT)
			}
			if rec.Body.Len() >= tc.rawLen {
				t.Fatalf("compressed len=%d not smaller than raw len=%d", rec.Body.Len(), tc.rawLen)
			}
			gr, err := gzip.NewReader(rec.Body)
			if err != nil {
				t.Fatalf("gzip.NewReader failed: %v", err)
			}
			defer gr.Close()
			if out, err := io.ReadAll(gr); err != nil || len(out) != tc.rawLen {
				t.Fatalf("decompressed len=%d err=%v want=%d", len(out), err, tc.rawLen)
			}
		})
	}

	// Clients refusing gzip must receive uncompressed body
	req := httptest.NewRequest(http.MethodGet, "/_next/static/chunks/large.js", nil)
	req.Header.Set("Accept-Encoding", "gzip;q=0")
	rec := httptest.NewRecorder()
	handler.ServeHTTP(rec, req)
	if got := rec.Header().Get("Content-Encoding"); got != "" {
		t.Fatalf("Content-Encoding=%q want empty for gzip;q=0", got)
	}
	if rec.Body.Len() != len(largeJS) {
		t.Fatalf("body len=%d want=%d", rec.Body.Len(), len(largeJS))
	}

	// Tiny assets (<1024 bytes) skip compression
	reqTiny := httptest.NewRequest(http.MethodGet, "/tiny.js", nil)
	reqTiny.Header.Set("Accept-Encoding", "gzip")
	recTiny := httptest.NewRecorder()
	handler.ServeHTTP(recTiny, reqTiny)
	if got := recTiny.Header().Get("Content-Encoding"); got != "" {
		t.Fatalf("tiny asset Content-Encoding=%q want empty", got)
	}
}

func TestRunHealthcheck(t *testing.T) {
	srv := httptest.NewServer(newStaticHandler(testStaticFS()))
	defer srv.Close()

	addr := strings.TrimPrefix(srv.URL, "http://")
	if code := runHealthcheck(addr); code != 0 {
		t.Fatalf("runHealthcheck(%q) = %d, want 0", addr, code)
	}
}
