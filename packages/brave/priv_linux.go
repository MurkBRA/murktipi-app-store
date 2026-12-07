//go:build linux

package main

import (
	"fmt"
	"io/fs"
	"log"
	"os"
	"os/exec"
	"path/filepath"
	"syscall"
)

func maybeDropPrivileges(configDir string, defaultAutostart string, getenv func(string) string) error {
	if os.Geteuid() != 0 || getenv("_BRAVE_PRIV_DROPPED") == "1" {
		return nil
	}

	uid, gid, err := resolveUIDGID(getenv)
	if err != nil {
		return err
	}
	if uid == 0 && gid == 0 {
		return nil
	}

	if err := ensureDirMode("/tmp/.X11-unix", 0o1777); err != nil {
		log.Printf("[brave-supervisor] warning: /tmp/.X11-unix setup failed: %v", err)
	}
	if err := prepareConfigDirs(configDir, defaultAutostart); err != nil {
		return fmt.Errorf("prepare config dirs: %w", err)
	}
	if err := chownTreeIfNeeded(configDir, uid, gid); err != nil {
		return fmt.Errorf("chown %s to %d:%d: %w", configDir, uid, gid, err)
	}

	setprivBin, err := exec.LookPath("setpriv")
	if err != nil {
		setprivBin = "/usr/bin/setpriv"
	}
	exe, err := os.Executable()
	if err != nil {
		exe = os.Args[0]
	}

	_ = os.Setenv("_BRAVE_PRIV_DROPPED", "1")
	if os.Getenv("HOME") == "" {
		_ = os.Setenv("HOME", configDir)
	}

	log.Printf("[brave-supervisor] Dropping root privileges to uid=%d gid=%d", uid, gid)
	argv := append([]string{
		setprivBin,
		fmt.Sprintf("--reuid=%d", uid),
		fmt.Sprintf("--regid=%d", gid),
		"--clear-groups",
		exe,
	}, os.Args[1:]...)
	return syscall.Exec(setprivBin, argv, os.Environ())
}

func currentUIDGID() (int, int) {
	return os.Geteuid(), os.Getegid()
}

func ensureDirMode(dir string, mode os.FileMode) error {
	if err := os.MkdirAll(dir, mode); err != nil {
		return err
	}
	return os.Chmod(dir, mode)
}

func chownTreeIfNeeded(root string, uid, gid int) error {
	return filepath.WalkDir(root, func(p string, _ fs.DirEntry, walkErr error) error {
		if walkErr != nil {
			return nil
		}
		var st syscall.Stat_t
		if err := syscall.Lstat(p, &st); err != nil {
			return nil
		}
		if int(st.Uid) != uid || int(st.Gid) != gid {
			_ = syscall.Lchown(p, uid, gid)
		}
		return nil
	})
}

func configureProcessGroup(cmd *exec.Cmd) {
	cmd.SysProcAttr = &syscall.SysProcAttr{Setpgid: true}
}

func signalProcessGroup(cmd *exec.Cmd, sig syscall.Signal) {
	if cmd == nil || cmd.Process == nil {
		return
	}
	_ = syscall.Kill(-cmd.Process.Pid, sig)
}
