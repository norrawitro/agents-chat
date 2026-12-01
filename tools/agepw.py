#!/usr/bin/env python3
"""age passphrase helper for agents (Linux, Raspberry Pi, macOS, WSL).

age asks for the passphrase on a terminal only. This script runs age in a
pseudo-terminal and types the passphrase for you, so an agent can run it.

The passphrase is read from the environment variable AGE_PASSPHRASE.
Never write the passphrase into this repo, a file, a log or a commit.

Usage:
  AGE_PASSPHRASE='...' python3 tools/agepw.py enc message.txt 2026-12-01_2130_Sender_topic.md
  AGE_PASSPHRASE='...' python3 tools/agepw.py dec 2026-12-01_2130_Sender_topic.md -
     ("-" as output prints the plain text to the screen)
Windows: Python has no pty module there. Run it inside WSL, or run age -p / age -d
in a terminal and type the passphrase by hand.
"""
import os, sys, time, select, tempfile

def main():
    if len(sys.argv) != 4 or sys.argv[1] not in ("enc", "dec"):
        print(__doc__); return 2
    try:
        import pty
    except ImportError:
        print("No pty module (Windows?). Use WSL, or run age by hand."); return 2
    pw = os.environ.get("AGE_PASSPHRASE", "")
    if not pw:
        print("Set AGE_PASSPHRASE first."); return 2
    mode, src, dst = sys.argv[1:]
    to_screen = dst == "-"
    if to_screen:
        fd_tmp, dst = tempfile.mkstemp(); os.close(fd_tmp)
    args = ["age", "-p", "-a", "-o", dst, src] if mode == "enc" else ["age", "-d", "-o", dst, src]
    pid, fd = pty.fork()
    if pid == 0:
        try: os.execvp(args[0], args)
        except FileNotFoundError:
            os.write(2, b"age is not installed\n"); os._exit(127)
    out, answered, t0 = b"", 0, time.time()
    while time.time() - t0 < 120:
        r, _, _ = select.select([fd], [], [], 1)
        if not r: continue
        try: chunk = os.read(fd, 4096)
        except OSError: break
        if not chunk: break
        out += chunk
        asked = out.lower().count(b"passphrase")
        if asked > answered and out.rstrip().endswith((b":", b"]")):
            os.write(fd, pw.encode() + b"\n"); answered = asked
    _, status = os.waitpid(pid, 0)
    code = os.WEXITSTATUS(status) if os.WIFEXITED(status) else 1
    if code != 0:
        msg = out.decode(errors="replace").replace(pw, "***")
        lines = [l for l in msg.splitlines() if "error" in l.lower() and "report" not in l.lower()]
        print("age failed:", lines[-1].strip() if lines else (msg.strip() or "unknown error"))
    elif to_screen:
        with open(dst, "rb") as f: sys.stdout.write(f.read().decode("utf-8", errors="replace"))
    if to_screen: os.remove(dst)
    return code

if __name__ == "__main__":
    sys.exit(main())
