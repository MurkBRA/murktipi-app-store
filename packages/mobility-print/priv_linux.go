//go:build linux

package main

import (
	"fmt"
	"io/fs"
	"log"
	"os"
	"os/exec"
	"os/signal"
	"os/user"
	"path/filepath"
	"strconv"
	"strings"
	"syscall"
	"time"
)

func configureProcessGroup(cmd *exec.Cmd) {
	cmd.SysProcAttr = &syscall.SysProcAttr{Setpgid: true}
}

func configurePapercutProcess(cmd *exec.Cmd, uid, gid uint32) {
	var groups []uint32
	for _, gname := range []string{"lp", "lpadmin"} {
		if g, err := user.LookupGroup(gname); err == nil {
			if id, parseErr := strconv.ParseUint(g.Gid, 10, 32); parseErr == nil {
				groups = append(groups, uint32(id))
			}
		}
	}
	cmd.SysProcAttr = &syscall.SysProcAttr{
		Setpgid: true,
		Credential: &syscall.Credential{
			Uid:    uid,
			Gid:    gid,
			Groups: groups,
		},
	}
}

func signalProcessGroup(cmd *exec.Cmd, sig syscall.Signal) {
	if cmd == nil || cmd.Process == nil {
		return
	}
	_ = syscall.Kill(-cmd.Process.Pid, sig)
}

func chownTree(root string, uid, gid int) error {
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

func configureCupsAdmin(rawUser, password string) error {
	if strings.TrimSpace(password) == "" {
		return nil
	}
	adminUser := strings.TrimSpace(rawUser)
	if adminUser == "" {
		adminUser = "admin"
	}
	// Reject unsafe usernames before passing to useradd/chpasswd.
	for _, r := range adminUser {
		if !((r >= 'a' && r <= 'z') || (r >= 'A' && r <= 'Z') || (r >= '0' && r <= '9') || r == '_' || r == '-' || r == '.') {
			return fmt.Errorf("invalid CUPS_ADMIN_USER %q", adminUser)
		}
	}

	if _, err := user.Lookup(adminUser); err != nil {
		addCmd := exec.Command("/usr/sbin/useradd", "-M", "-s", "/usr/sbin/nologin", "-G", "lpadmin", adminUser)
		if out, addErr := addCmd.CombinedOutput(); addErr != nil {
			return fmt.Errorf("useradd %s: %w (%s)", adminUser, addErr, strings.TrimSpace(string(out)))
		}
	} else if adminUser != "root" {
		modCmd := exec.Command("/usr/sbin/usermod", "-aG", "lpadmin", adminUser)
		if out, modErr := modCmd.CombinedOutput(); modErr != nil {
			log.Printf("[mobility-print-supervisor] warning: usermod -aG lpadmin %s failed: %v (%s)", adminUser, modErr, strings.TrimSpace(string(out)))
		}
	}

	pwCmd := exec.Command("/usr/sbin/chpasswd")
	pwCmd.Stdin = strings.NewReader(adminUser + ":" + password + "\n")
	if out, err := pwCmd.CombinedOutput(); err != nil {
		return fmt.Errorf("chpasswd %s: %w (%s)", adminUser, err, strings.TrimSpace(string(out)))
	}
	log.Printf("[mobility-print-supervisor] Configured CUPS admin user %q (group lpadmin)", adminUser)
	return nil
}

func registerSigChld() chan os.Signal {
	ch := make(chan os.Signal, 16)
	signal.Notify(ch, syscall.SIGCHLD)
	return ch
}

// startMultiChildWaiter owns all wait4(-1, WNOHANG) calls after child Start()
// so PID 1 reaps orphaned CUPS/Ghostscript/Mobility Print grandchildren without
// racing exec.Cmd.Wait on tracked processes.
func startMultiChildWaiter(children []childSpec, chldCh <-chan os.Signal) (<-chan childExit, <-chan struct{}) {
	tracked := make(map[int]string, len(children))
	for _, c := range children {
		if c.cmd != nil && c.cmd.Process != nil {
			tracked[c.cmd.Process.Pid] = c.name
		}
	}
	exitCh := make(chan childExit, len(tracked))
	doneCh := make(chan struct{})
	go func() {
		defer close(doneCh)
		waitAndReapChildren(tracked, exitCh, chldCh)
	}()
	return exitCh, doneCh
}

func waitAndReapChildren(tracked map[int]string, exitCh chan<- childExit, chldCh <-chan os.Signal) {
	for len(tracked) > 0 {
		for {
			var ws syscall.WaitStatus
			wpid, err := syscall.Wait4(-1, &ws, syscall.WNOHANG, nil)
			if err == syscall.EINTR {
				continue
			}
			if err == syscall.ECHILD || wpid <= 0 {
				break
			}
			if name, ok := tracked[wpid]; ok {
				delete(tracked, wpid)
				exitCh <- childExit{name: name, err: waitStatusErr(ws)}
			}
		}
		if len(tracked) == 0 {
			break
		}
		if chldCh == nil {
			time.Sleep(100 * time.Millisecond)
			continue
		}
		<-chldCh
	}
}

func waitStatusErr(ws syscall.WaitStatus) error {
	if ws.Exited() {
		if code := ws.ExitStatus(); code != 0 {
			return fmt.Errorf("exit status %d", code)
		}
		return nil
	}
	if ws.Signaled() {
		return fmt.Errorf("signal: %s", ws.Signal())
	}
	return nil
}
