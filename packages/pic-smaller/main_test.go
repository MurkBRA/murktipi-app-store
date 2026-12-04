package main

import (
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

func TestRunHealthcheck(t *testing.T) {
	srv := httptest.NewServer(newStaticHandler(testStaticFS()))
	defer srv.Close()

	addr := strings.TrimPrefix(srv.URL, "http://")
	if code := runHealthcheck(addr); code != 0 {
		t.Fatalf("runHealthcheck(%q) = %d, want 0", addr, code)
	}
}
