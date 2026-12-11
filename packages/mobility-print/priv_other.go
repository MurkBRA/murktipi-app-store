//go:build !linux

package main

import (
	"os/exec"
	"syscall"
)

func configureProcessGroup(_ *exec.Cmd) {}

func configurePapercutProcess(_ *exec.Cmd, _, _ uint32) {}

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

func chownTree(_ string, _, _ int) error {
	return nil
}

func configureCupsAdmin(_, _ string) error {
	return nil
}
