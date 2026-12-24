//go:build !linux

package main

import (
	"os"
	"os/exec"
	"sync"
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

func registerSigChld() chan os.Signal {
	return nil
}

func startMultiChildWaiter(children []childSpec, _ <-chan os.Signal) (<-chan childExit, <-chan struct{}) {
	exitCh := make(chan childExit, len(children))
	doneCh := make(chan struct{})
	var wg sync.WaitGroup
	for _, c := range children {
		if c.cmd == nil {
			continue
		}
		wg.Add(1)
		go func(spec childSpec) {
			defer wg.Done()
			exitCh <- childExit{name: spec.name, err: spec.cmd.Wait()}
		}(c)
	}
	go func() {
		wg.Wait()
		close(doneCh)
	}()
	return exitCh, doneCh
}
