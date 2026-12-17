//go:build !linux

package main

import (
	"fmt"
	"os"
	"path/filepath"
	"strings"
)

func chownTree(_ string, _, _ int, _ string) error {
	return nil
}

func execBinary(binaryPath string, _ []string, _ []string) error {
	return fmt.Errorf("exec %s unsupported on this platform", binaryPath)
}

func fileOwnerUID(_ string) (uint32, uint32, error) {
	return uint32(os.Getuid()), uint32(os.Getgid()), nil
}

func dropPrivsForExec(_, _ uint32) error {
	return nil
}

func isSubpath(path, parent string) bool {
	rel, err := filepath.Rel(parent, path)
	if err != nil {
		return false
	}
	return rel != "." && !strings.HasPrefix(rel, "..")
}
