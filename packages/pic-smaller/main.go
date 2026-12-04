package main

import (
	"bytes"
	"context"
	"errors"
	"io"
	"io/fs"
	"log"
	"mime"
	"net"
	"net/http"
	"os"
	"os/signal"
	"path"
	"path/filepath"
	"strings"
	"syscall"
	"time"
)

func init() {
	// Register explicit MIME types so FROM scratch (without /etc/mime.types)
	// always serves JS modules, CSS, and WebAssembly codecs accurately.
	for ext, typ := range map[string]string{
		".html":  "text/html; charset=utf-8",
		".js":    "text/javascript; charset=utf-8",
		".mjs":   "text/javascript; charset=utf-8",
		".css":   "text/css; charset=utf-8",
		".json":  "application/json; charset=utf-8",
		".map":   "application/json; charset=utf-8",
		".wasm":  "application/wasm",
		".svg":   "image/svg+xml",
		".png":   "image/png",
		".jpg":   "image/jpeg",
		".jpeg":  "image/jpeg",
		".webp":  "image/webp",
		".avif":  "image/avif",
		".gif":   "image/gif",
		".ico":   "image/x-icon",
		".xml":   "application/xml; charset=utf-8",
		".txt":   "text/plain; charset=utf-8",
		".woff2": "font/woff2",
		".woff":  "font/woff",
	} {
		_ = mime.AddExtensionType(ext, typ)
	}
}

func main() {
	listenAddr := envOr("LISTEN_ADDR", ":3000")
	if len(os.Args) > 1 && os.Args[1] == "-healthcheck" {
		os.Exit(runHealthcheck(listenAddr))
	}

	staticDir := envOr("STATIC_DIR", "/www")
	handler := newStaticHandler(os.DirFS(staticDir))

	srv := &http.Server{
		Addr:              listenAddr,
		Handler:           handler,
		ReadHeaderTimeout: 10 * time.Second,
	}

	go func() {
		log.Printf("Pic Smaller static server listening on %s (dir=%s)", listenAddr, staticDir)
		if err := srv.ListenAndServe(); err != nil && !errors.Is(err, http.ErrServerClosed) {
			log.Fatalf("server failed: %v", err)
		}
	}()

	stop := make(chan os.Signal, 1)
	signal.Notify(stop, syscall.SIGINT, syscall.SIGTERM)
	<-stop

	log.Println("Shutting down gracefully...")
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	_ = srv.Shutdown(ctx)
}

func newStaticHandler(root fs.FS) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.Method != http.MethodGet && r.Method != http.MethodHead {
			w.Header().Set("Allow", "GET, HEAD")
			http.Error(w, "Method Not Allowed", http.StatusMethodNotAllowed)
			return
		}

		w.Header().Set("X-Content-Type-Options", "nosniff")
		w.Header().Set("Referrer-Policy", "strict-origin-when-cross-origin")

		clean := strings.TrimPrefix(path.Clean("/"+r.URL.Path), "/")
		target, ok := resolveStaticFile(root, clean)
		if !ok {
			serveNotFound(root, w, r)
			return
		}

		serveFile(root, target, http.StatusOK, w, r)
	})
}

func resolveStaticFile(root fs.FS, clean string) (string, bool) {
	if clean == "" || clean == "." {
		if isRegularFile(root, "index.html") {
			return "index.html", true
		}
		return "", false
	}

	candidates := []string{
		clean,
		path.Join(clean, "index.html"),
		clean + ".html",
	}
	for _, candidate := range candidates {
		if isRegularFile(root, candidate) {
			return candidate, true
		}
	}
	return "", false
}

func isRegularFile(root fs.FS, name string) bool {
	if !fs.ValidPath(name) {
		return false
	}
	info, err := fs.Stat(root, name)
	return err == nil && !info.IsDir()
}

func serveFile(root fs.FS, name string, status int, w http.ResponseWriter, r *http.Request) {
	f, err := root.Open(name)
	if err != nil {
		http.Error(w, "Internal Server Error", http.StatusInternalServerError)
		return
	}
	defer f.Close()

	info, err := f.Stat()
	if err != nil {
		http.Error(w, "Internal Server Error", http.StatusInternalServerError)
		return
	}

	if ct := mime.TypeByExtension(strings.ToLower(filepath.Ext(name))); ct != "" {
		w.Header().Set("Content-Type", ct)
	}
	w.Header().Set("Cache-Control", cacheControlFor(name))

	if status != http.StatusOK {
		data, readErr := io.ReadAll(f)
		if readErr != nil {
			http.Error(w, "Not Found", http.StatusNotFound)
			return
		}
		w.WriteHeader(status)
		if r.Method != http.MethodHead {
			_, _ = w.Write(data)
		}
		return
	}

	if rs, ok := f.(io.ReadSeeker); ok {
		http.ServeContent(w, r, info.Name(), info.ModTime(), rs)
		return
	}
	data, readErr := io.ReadAll(f)
	if readErr != nil {
		http.Error(w, "Internal Server Error", http.StatusInternalServerError)
		return
	}
	http.ServeContent(w, r, info.Name(), info.ModTime(), bytes.NewReader(data))
}

func serveNotFound(root fs.FS, w http.ResponseWriter, r *http.Request) {
	if isRegularFile(root, "404.html") {
		serveFile(root, "404.html", http.StatusNotFound, w, r)
		return
	}
	http.NotFound(w, r)
}

func cacheControlFor(name string) string {
	switch {
	case strings.HasPrefix(name, "_next/static/"):
		return "public, max-age=31536000, immutable"
	case strings.HasPrefix(name, "codecs/"), strings.HasPrefix(name, "wasm/"):
		return "public, max-age=86400"
	case strings.HasSuffix(name, ".html"):
		return "no-cache"
	default:
		return "public, max-age=3600"
	}
}

func runHealthcheck(listenAddr string) int {
	host, port, err := net.SplitHostPort(listenAddr)
	if err != nil || port == "" {
		host = "127.0.0.1"
		port = "3000"
	}
	if host == "" || host == "0.0.0.0" || host == "::" {
		host = "127.0.0.1"
	}

	client := &http.Client{Timeout: 3 * time.Second}
	resp, err := client.Get("http://" + net.JoinHostPort(host, port) + "/")
	if err != nil {
		return 1
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return 1
	}
	return 0
}

func envOr(key, fallback string) string {
	if v := os.Getenv(key); v != "" {
		return v
	}
	return fallback
}
