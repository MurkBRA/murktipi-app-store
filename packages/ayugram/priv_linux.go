//go:build linux

package main

import (
	"fmt"
	"io/fs"
	"log"
	"os"
	"os/exec"
	"os/signal"
	"path/filepath"
	"strings"
	"syscall"
	"time"
)

func maybeDropPrivileges(configDir string, defaultAutostart string, getenv func(string) string) error {
	if os.Geteuid() != 0 || getenv("_AYUGRAM_PRIV_DROPPED") == "1" {
		return nil
	}

	uid, gid, err := resolveUIDGID(getenv)
	if err != nil {
		return err
	}
	if uid == 0 && gid == 0 {
		return nil
	}

	if err := ensureLocaleGenerated(getenv("LC_ALL")); err != nil {
		log.Printf("[ayugram-supervisor] warning: locale generation failed: %v", err)
	}
	if err := ensureDirMode("/tmp/.X11-unix", 0o1777); err != nil {
		log.Printf("[ayugram-supervisor] warning: /tmp/.X11-unix setup failed: %v", err)
	}
	if err := prepareConfigDirs(configDir, defaultAutostart); err != nil {
		return fmt.Errorf("prepare config dirs: %w", err)
	}
	if err := chownTreeIfNeeded(configDir, uid, gid); err != nil {
		return fmt.Errorf("chown %s to %d:%d: %w", configDir, uid, gid, err)
	}

	suppGIDs := prepareDeviceAccess([]string{"/dev/dri", "/dev/dvb"}, uid, gid)

	setprivBin, err := exec.LookPath("setpriv")
	if err != nil {
		setprivBin = "/usr/bin/setpriv"
	}
	exe, err := os.Executable()
	if err != nil {
		exe = os.Args[0]
	}

	_ = os.Setenv("_AYUGRAM_PRIV_DROPPED", "1")
	if os.Getenv("HOME") == "" {
		_ = os.Setenv("HOME", configDir)
	}

	if len(suppGIDs) > 0 {
		log.Printf("[ayugram-supervisor] Dropping root privileges to uid=%d gid=%d supp_gids=%v", uid, gid, suppGIDs)
	} else {
		log.Printf("[ayugram-supervisor] Dropping root privileges to uid=%d gid=%d", uid, gid)
	}
	argv := buildSetprivArgs(setprivBin, exe, uid, gid, suppGIDs, os.Args[1:])
	return syscall.Exec(setprivBin, argv, os.Environ())
}

// prepareDeviceAccess ensures character devices under /dev/dri and /dev/dvb
// are accessible to the non-root runtime user by adding non-root device GIDs
// as supplementary groups and ensuring group rw permissions when allowed.
func prepareDeviceAccess(roots []string, targetUID, targetGID int) []int {
	var suppGIDs []int
	for _, root := range roots {
		_ = filepath.WalkDir(root, func(p string, d fs.DirEntry, walkErr error) error {
			if walkErr != nil || d == nil || d.IsDir() {
				return nil
			}
			var st syscall.Stat_t
			if err := syscall.Stat(p, &st); err != nil {
				return nil
			}
			if (st.Mode & syscall.S_IFMT) != syscall.S_IFCHR {
				return nil
			}
			devUID := int(st.Uid)
			devGID := int(st.Gid)
			if devUID == targetUID {
				return nil
			}
			if devGID != 0 && devGID != targetGID {
				suppGIDs = append(suppGIDs, devGID)
			}
			if st.Mode&0o060 != 0o060 && st.Mode&0o006 != 0o006 {
				if devGID == 0 {
					log.Printf("[ayugram-supervisor] warning: %s is root-owned (mode=%#o) and not world rw; mount with video/render group or chmod", p, st.Mode&0o7777)
				} else if err := syscall.Chmod(p, (st.Mode&0o7777)|0o060); err != nil {
					log.Printf("[ayugram-supervisor] warning: failed to chmod g+rw %s: %v", p, err)
				} else {
					log.Printf("[ayugram-supervisor] Granted group rw on %s (gid=%d)", p, devGID)
				}
			}
			return nil
		})
	}
	return dedupeSortedGIDs(suppGIDs)
}

func ensureLocaleGenerated(raw string) error {
	lcAll := strings.TrimSpace(raw)
	if lcAll == "" || lcAll == "POSIX" || strings.HasPrefix(lcAll, "C") {
		return nil
	}
	wanted := strings.ToLower(stripUTF8Suffix(lcAll)) + ".utf8"
	if out, err := exec.Command("locale", "-a").Output(); err == nil {
		for _, line := range strings.Split(string(out), "\n") {
			if strings.EqualFold(strings.TrimSpace(line), wanted) || strings.EqualFold(strings.TrimSpace(line), lcAll) {
				return nil
			}
		}
	}
	base, _, _ := strings.Cut(lcAll, ".")
	if base == "" {
		return nil
	}
	log.Printf("[ayugram-supervisor] Generating requested locale %s", lcAll)
	cmd := exec.Command("localedef", "-i", base, "-c", "-f", "UTF-8", lcAll)
	if output, err := cmd.CombinedOutput(); err != nil {
		return fmt.Errorf("localedef %s: %w (%s)", lcAll, err, strings.TrimSpace(string(output)))
	}
	return nil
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

func registerSigChld() chan os.Signal {
	ch := make(chan os.Signal, 16)
	signal.Notify(ch, syscall.SIGCHLD)
	return ch
}

// startChildWaiter owns all wait4(-1, WNOHANG) calls after cmd.Start so PID 1
// reaps orphaned grandchildren without racing exec.Cmd.Wait on selkies.
func startChildWaiter(cmd *exec.Cmd, chldCh <-chan os.Signal) <-chan error {
	waitCh := make(chan error, 1)
	targetPID := cmd.Process.Pid
	go func() {
		waitCh <- waitAndReapChildren(targetPID, chldCh)
	}()
	return waitCh
}

func waitAndReapChildren(targetPID int, chldCh <-chan os.Signal) error {
	for {
		for {
			var ws syscall.WaitStatus
			wpid, err := syscall.Wait4(-1, &ws, syscall.WNOHANG, nil)
			if err == syscall.EINTR {
				continue
			}
			if err == syscall.ECHILD || wpid <= 0 {
				break
			}
			if wpid == targetPID {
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
		}
		if chldCh == nil {
			time.Sleep(100 * time.Millisecond)
			continue
		}
		<-chldCh
	}
}
