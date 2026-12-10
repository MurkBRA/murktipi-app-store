//go:build !linux

package main

import (
	"os/exec"
	"syscall"
)

func maybeDropPrivileges(_ string, _ string, _ func(string) string) error {
	return nil
}

func currentUIDGID() (int, int) {
	return -1, -1
}

func configureProcessGroup(_ *exec.Cmd) {}

func signalProcessGroup(cmd *exec.Cmd, sig syscall.Signal) {
	if cmd == nil || cmd.Process == nil {
		return
	}
	if sig == syscall.SIGKILL {
		_ = cmd.Process.Kill()
		return
	}
	_ = cmd.Process.Signal(sig)
}
