\"\"\"
HardLock — Windows focus lock.
Fullscreen countdown, blocks common escape keys, resumes after reboot until end time.
Optional emergency password set only at lock start.
\"\"\"

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import messagebox, simpledialog

# Optional: better global hotkey blocking on Windows
try:
    import keyboard  # type: ignore

    HAS_KEYBOARD = True
except Exception:
    HAS_KEYBOARD = False


APP_NAME = "HardLock"
STATE_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / APP_NAME
STATE_FILE = STATE_DIR / "session.json"
STARTUP_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / (
    r"Microsoft\Windows\Start Menu\Programs\Startup"
)
STARTUP_BAT = STARTUP_DIR / "HardLock_resume.bat"


def _hash_pw(pw: str) -> str:
    return hashlib.sha256(pw.encode("utf-8")).hexdigest()


def load_session() -> dict | None:
    if not STATE_FILE.exists():
        return None
    try:
        data = json.loads(STATE_FILE.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or "end_unix" not in data:
            return None
        return data
    except Exception:
        return None


def save_session(end_unix: float, pw_hash: str | None) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "end_unix": end_unix,
        "pw_hash": pw_hash,
        "created": time.time(),
    }
    STATE_FILE.write_text(json.dumps(payload), encoding="utf-8")


def clear_session() -> None:
    try:
        if STATE_FILE.exists():
            STATE_FILE.unlink()
    except Exception:
        pass


def install_startup() -> None:
    """Current-user startup so lock can return after login."""
    try:
        STARTUP_DIR.mkdir(parents=True, exist_ok=True)
        exe = sys.executable
        script = str(Path(__file__).resolve())
        # pythonw preferred if available feel; use current interpreter
        line = f'@echo off\r\n\"{exe}\" \"{script}\" --resume\r\n'
        STARTUP_BAT.write_text(line, encoding="utf-8")
    except Exception:
        pass


def remove_startup() -> None:
    try:
        if STARTUP_BAT.exists():
            STARTUP_BAT.unlink()
    except Exception:
        pass


class HardLockApp:
    def __init__(self, end_unix: float, pw_hash: str | None):
        self.end_unix = end_unix
        self.pw_hash = pw_hash
        self.root = tk.Tk()
        self.root.title(APP_NAME)
        self.root.configure(bg="#0a0a0a")
        self.root.attributes("-fullscreen", True)
        self.root.attributes("-topmost", True)
        self.root.protocol("WM_DELETE_WINDOW", self._deny_close)

        # Capture focus aggressively
        self.root.focus_force()
        self.root.grab_set_global()

        self.label = tk.Label(
            self.root,
            text="HARDLOCK",
            font=("Segoe UI", 28, "bold"),
            fg="#666666",
            bg="#0a0a0a",
        )
        self.label.pack(pady=(80, 10))

        self.timer_lbl = tk.Label(
            self.root,
            text="00:00:00",
            font=("Consolas", 72, "bold"),
            fg="#f0f0f0",
            bg="#0a0a0a",
        )
        self.timer_lbl.pack(pady=20)

        self.sub = tk.Label(
            self.root,
            text="Stay with it. This screen unlocks when the timer ends.",
            font=("Segoe UI", 14),
            fg="#888888",
            bg="#0a0a0a",
        )
        self.sub.pack(pady=10)

        if self.pw_hash:
            self.hint = tk.Label(
                self.root,
                text="Emergency unlock: press Ctrl+Shift+U then enter password",
                font=("Segoe UI", 11),
                fg="#444444",
                bg="#0a0a0a",
            )
            self.hint.pack(side="bottom", pady=24)
            self.root.bind("<Control-Shift-U>", self._emergency)
            self.root.bind("<Control-Shift-u>", self._emergency)

        self._block_keys()
        self._tick()

    def _deny_close(self) -> None:
        # No ordinary close
        pass

    def _block_keys(self) -> None:
        # Tk-level: swallow common keys
        for seq in (
            "<Alt-F4>",
            "<Control-Escape>",
            "<Escape>",
            "<Super_L>",
            "<Super_R>",
        ):
            self.root.bind_all(seq, lambda e: "break")

        if HAS_KEYBOARD:
            # Best-effort global block (requires process alive)
            combos = [
                "alt+tab",
                "alt+shift+tab",
                "ctrl+esc",
                "windows",
                "windows+d",
                "windows+l",
                "windows+r",
                "windows+e",
                "windows+tab",
                "alt+f4",
                "ctrl+shift+esc",
            ]
            for c in combos:
                try:
                    keyboard.add_hotkey(c, lambda: None, suppress=True)
                except Exception:
                    pass

    def _remaining(self) -> float:
        return max(0.0, self.end_unix - time.time())

    def _fmt(self, secs: float) -> str:
        s = int(secs)
        h, s = divmod(s, 3600)
        m, s = divmod(s, 60)
        return f"{h:02d}:{m:02d}:{s:02d}"

    def _tick(self) -> None:
        left = self._remaining()
        self.timer_lbl.config(text=self._fmt(left))
        if left <= 0:
            self._unlock_clean()
            return
        # re-assert topmost occasionally
        try:
            self.root.attributes("-topmost", True)
            self.root.focus_force()
        except Exception:
            pass
        self.root.after(200, self._tick)

    def _emergency(self, _event=None) -> None:
        if not self.pw_hash:
            return
        pw = simpledialog.askstring("Emergency unlock", "Password:", show="*", parent=self.root)
        if pw is None:
            return
        if _hash_pw(pw) == self.pw_hash:
            self._unlock_clean()
        else:
            messagebox.showerror("HardLock", "Wrong password.", parent=self.root)

    def _unlock_clean(self) -> None:
        clear_session()
        remove_startup()
        if HAS_KEYBOARD:
            try:
                keyboard.unhook_all()
            except Exception:
                pass
        try:
            self.root.grab_release()
        except Exception:
            pass
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()


def prompt_new_session() -> tuple[float, str | None] | None:
    root = tk.Tk()
    root.withdraw()

    minutes = simpledialog.askinteger(
        APP_NAME,
        "Lock duration in minutes (e.g. 60):",
        minvalue=1,
        maxvalue=24 * 60,
        parent=root,
    )
    if not minutes:
        root.destroy()
        return None

    use_pw = messagebox.askyesno(
        APP_NAME,
        "Set an emergency password?\n\nYes = password can unlock early\nNo = only the timer can unlock",
        parent=root,
    )
    pw_hash = None
    if use_pw:
        pw1 = simpledialog.askstring(APP_NAME, "Emergency password:", show="*", parent=root)
        if not pw1:
            messagebox.showinfo(APP_NAME, "No password set. Timer-only unlock.", parent=root)
        else:
            pw2 = simpledialog.askstring(APP_NAME, "Confirm password:", show="*", parent=root)
            if pw1 != pw2:
                messagebox.showerror(APP_NAME, "Passwords did not match.", parent=root)
                root.destroy()
                return None
            pw_hash = _hash_pw(pw1)

    end_unix = time.time() + minutes * 60
    save_session(end_unix, pw_hash)
    install_startup()
    root.destroy()
    return end_unix, pw_hash


def main() -> None:
    resume = "--resume" in sys.argv
    session = load_session()

    if session and session["end_unix"] > time.time():
        end_unix = float(session["end_unix"])
        pw_hash = session.get("pw_hash")
        app = HardLockApp(end_unix, pw_hash)
        app.run()
        return

    if session and session["end_unix"] <= time.time():
        clear_session()
        remove_startup()

    if resume:
        # Startup launched us but no active session
        return

    result = prompt_new_session()
    if not result:
        return
    end_unix, pw_hash = result
    app = HardLockApp(end_unix, pw_hash)
    app.run()


if __name__ == "__main__":
    main()
