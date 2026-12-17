//go:build linux

package main

import (
	"fmt"
	"io/fs"
	"os"
	"path/filepath"
	"strings"
	"syscall"
)

// chownTree recursively sets ownership to uid:gid, skipping anything inside skipPrefix
// so per-plugin sandbox UIDs under /app/data/plugin-data/* are preserved.
func chownTree(root string, uid, gid int, skipPrefix string) error {
	cleanSkip := ""
	if skipPrefix != "" {
		cleanSkip = filepath.Clean(skipPrefix)
	}
	return filepath.WalkDir(root, func(p string, d fs.DirEntry, walkErr error) error {
		if walkErr != nil {
			return nil
		}
		if cleanSkip != "" && p != cleanSkip && isSubpath(p, cleanSkip) {
			if d.IsDir() {
				return filepath.SkipDir
			}
			return nil
		}
		var st syscall.Stat_t
		if err := syscall.Lstat(p, &st); err != nil {
			return nil
		}
		if int(st.Uid) != uid || int(st.Gid) != gid {
			if err := syscall.Lchown(p, uid, gid); err != nil {
				return nil
			}
		}
		return nil
	})
}

func execBinary(binaryPath string, argv []string, env []string) error {
	return syscall.Exec(binaryPath, argv, env)
}

func fileOwnerUID(path string) (uint32, uint32, error) {
	var st syscall.Stat_t
	if err := syscall.Stat(path, &st); err != nil {
		return 0, 0, err
	}
	return st.Uid, st.Gid, nil
}

func dropPrivsForExec(uid, gid uint32) error {
	if os.Geteuid() != 0 {
		return nil
	}
	if gid != 0 {
		if err := syscall.Setgid(int(gid)); err != nil {
			return fmt.Errorf("setgid(%d): %w", gid, err)
		}
	}
	if uid != 0 {
		if err := syscall.Setuid(int(uid)); err != nil {
			return fmt.Errorf("setuid(%d): %w", uid, err)
		}
	}
	return nil
}

func isSubpath(path, parent string) bool {
	rel, err := filepath.Rel(parent, path)
	if err != nil {
		return false
	}
	return rel != "." && rel != ".." && !strings.HasPrefix(rel, ".."+string(filepath.Separator))
}
