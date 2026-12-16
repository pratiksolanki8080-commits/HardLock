"""
HardLock - Windows focus lock.
Fullscreen countdown, blocks common escape keys, resumes after reboot until end time.
Optional emergency password set only at lock start.
"""

from __future__ import annotations

import ctypes
import hashlib
import json
import os
import sys
import time
import traceback
import tkinter as tk
from datetime import datetime
from pathlib import Path

try:
    import winreg
except ImportError:
    winreg = None  # type: ignore

# Optional: global hotkey blocking on Windows
try:
    import keyboard  # type: ignore

    HAS_KEYBOARD = True
except Exception:
    HAS_KEYBOARD = False


APP_NAME = "HardLock"
STATE_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / APP_NAME
STATE_FILE = STATE_DIR / "session.json"
LOG_FILE = STATE_DIR / "error.log"
STARTUP_REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
LEGACY_STARTUP_BAT = (
    Path(os.environ.get("APPDATA", str(Path.home())))
    / r"Microsoft\Windows\Start Menu\Programs\Startup"
    / "HardLock_resume.bat"
)


def _hash_pw(pw: str) -> str:
    return hashlib.sha256(pw.encode("utf-8")).hexdigest()


def _show_fatal_error(details: str) -> None:
    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        LOG_FILE.write_text(details, encoding="utf-8")
    except Exception:
        pass
    try:
        if sys.platform == "win32":
            ctypes.windll.user32.MessageBoxW(
                0,
                f"HardLock hit an error and could not start:\n\n{details}\n\nSaved to: {LOG_FILE}",
                f"{APP_NAME} Error",
                0x10,
            )
    except Exception:
        pass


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


def _startup_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --resume'
    exe_path = Path(sys.executable)
    pythonw = exe_path.with_name("pythonw.exe")
    runner = str(pythonw if pythonw.exists() else exe_path)
    script = str(Path(__file__).resolve())
    return f'"{runner}" "{script}" --resume'


def install_startup() -> None:
    """Register current-user Run key so lock resumes after reboot."""
    if winreg is None:
        return
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            STARTUP_REG_PATH,
            0,
            winreg.KEY_SET_VALUE,
        ) as key:
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, _startup_command())
    except Exception:
        pass


def remove_startup() -> None:
    if winreg is not None:
        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                STARTUP_REG_PATH,
                0,
                winreg.KEY_SET_VALUE,
            ) as key:
                winreg.DeleteValue(key, APP_NAME)
        except Exception:
            pass
    try:
        if LEGACY_STARTUP_BAT.exists():
            LEGACY_STARTUP_BAT.unlink()
    except Exception:
        pass


class SetupWindow:
    def __init__(self) -> None:
        self.result: tuple[float, str | None, bool] | None = None
        self.root = tk.Tk()
        self.root.title(APP_NAME)
        self.root.configure(bg="#111114")
        self.root.resizable(False, False)

        width, height = 420, 540
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        x = max(0, (screen_w - width) // 2)
        y = max(0, (screen_h - height) // 2)
        self.root.geometry(f"{width}x{height}+{x}+{y}")

        self.root.lift()
        self.root.attributes("-topmost", True)
        self.root.after(250, lambda: self.root.attributes("-topmost", False))
        self.root.focus_force()

        tk.Label(
            self.root,
            text="HARDLOCK",
            font=("Segoe UI", 22, "bold"),
            fg="#f5f5f5",
            bg="#111114",
        ).pack(pady=(24, 4))

        tk.Label(
            self.root,
            text="Set your focus timer. No easy escape until it ends.",
            font=("Segoe UI", 10),
            fg="#9a9aa6",
            bg="#111114",
        ).pack(pady=(0, 18))

        dur_frame = tk.Frame(self.root, bg="#111114")
        dur_frame.pack(fill="x", padx=32)

        tk.Label(
            dur_frame,
            text="Duration (minutes):",
            font=("Segoe UI", 10, "bold"),
            fg="#e4e4e7",
            bg="#111114",
        ).pack(anchor="w")

        self.minutes_var = tk.StringVar(value="60")
        self.minutes_entry = tk.Entry(
            dur_frame,
            textvariable=self.minutes_var,
            font=("Consolas", 14),
            bg="#1c1c22",
            fg="#ffffff",
            insertbackground="#ffffff",
            relief="flat",
            highlightthickness=1,
            highlightbackground="#33333d",
            highlightcolor="#4f8cff",
        )
        self.minutes_entry.pack(fill="x", pady=(6, 8), ipady=6)
        self.minutes_entry.select_range(0, tk.END)
        self.minutes_entry.focus_set()

        presets = tk.Frame(dur_frame, bg="#111114")
        presets.pack(fill="x", pady=(0, 14))
        for label, mins in (("1m Test", 1), ("25m", 25), ("60m", 60), ("120m", 120)):
            tk.Button(
                presets,
                text=label,
                command=lambda m=mins: self.minutes_var.set(str(m)),
                font=("Segoe UI", 9),
                bg="#23232b",
                fg="#e4e4e7",
                activebackground="#32323d",
                activeforeground="#ffffff",
                relief="flat",
                cursor="hand2",
                padx=8,
                pady=4,
            ).pack(side="left", padx=(0, 6))

        self.resume_var = tk.BooleanVar(value=True)
        tk.Checkbutton(
            self.root,
            text="Resume lock automatically after reboot",
            variable=self.resume_var,
            font=("Segoe UI", 10),
            fg="#d4d4dc",
            bg="#111114",
            selectcolor="#1c1c22",
            activebackground="#111114",
            activeforeground="#ffffff",
        ).pack(anchor="w", padx=32, pady=(2, 4))

        self.use_pw_var = tk.BooleanVar(value=False)
        tk.Checkbutton(
            self.root,
            text="Enable optional emergency unlock password",
            variable=self.use_pw_var,
            command=self._toggle_pw_fields,
            font=("Segoe UI", 10),
            fg="#d4d4dc",
            bg="#111114",
            selectcolor="#1c1c22",
            activebackground="#111114",
            activeforeground="#ffffff",
        ).pack(anchor="w", padx=32, pady=(2, 8))

        self.pw_frame = tk.Frame(self.root, bg="#111114")
        tk.Label(
            self.pw_frame,
            text="Emergency password:",
            font=("Segoe UI", 9),
            fg="#a1a1aa",
            bg="#111114",
        ).pack(anchor="w")
        self.pw1_var = tk.StringVar()
        tk.Entry(
            self.pw_frame,
            textvariable=self.pw1_var,
            show="*",
            font=("Segoe UI", 11),
            bg="#1c1c22",
            fg="#ffffff",
            insertbackground="#ffffff",
            relief="flat",
            highlightthickness=1,
            highlightbackground="#33333d",
        ).pack(fill="x", pady=(4, 8), ipady=4)

        tk.Label(
            self.pw_frame,
            text="Confirm password:",
            font=("Segoe UI", 9),
            fg="#a1a1aa",
            bg="#111114",
        ).pack(anchor="w")
        self.pw2_var = tk.StringVar()
        tk.Entry(
            self.pw_frame,
            textvariable=self.pw2_var,
            show="*",
            font=("Segoe UI", 11),
            bg="#1c1c22",
            fg="#ffffff",
            insertbackground="#ffffff",
            relief="flat",
            highlightthickness=1,
            highlightbackground="#33333d",
        ).pack(fill="x", pady=(4, 4), ipady=4)

        self.err_lbl = tk.Label(
            self.root,
            text="",
            font=("Segoe UI", 9),
            fg="#ff6b6b",
            bg="#111114",
        )
        self.err_lbl.pack(pady=(6, 4))

        self.start_btn = tk.Button(
            self.root,
            text="START HARDLOCK",
            command=self._submit,
            font=("Segoe UI", 11, "bold"),
            bg="#e11d48",
            fg="#ffffff",
            activebackground="#be123c",
            activeforeground="#ffffff",
            relief="flat",
            cursor="hand2",
            pady=10,
        )
        self.start_btn.pack(side="bottom", fill="x", padx=32, pady=24)
        self.root.bind("<Return>", lambda _e: self._submit())

    def _toggle_pw_fields(self) -> None:
        if self.use_pw_var.get():
            self.pw_frame.pack(fill="x", padx=32, pady=(0, 4), before=self.err_lbl)
        else:
            self.pw_frame.pack_forget()
            self.pw1_var.set("")
            self.pw2_var.set("")

    def _submit(self) -> None:
        raw = self.minutes_var.get().strip()
        try:
            minutes = int(raw)
        except ValueError:
            self.err_lbl.config(text="Enter a whole number of minutes (1 to 1440).")
            return
        if minutes < 1 or minutes > 24 * 60:
            self.err_lbl.config(text="Duration must be between 1 and 1440 minutes.")
            return

        pw_hash = None
        if self.use_pw_var.get():
            pw1 = self.pw1_var.get()
            pw2 = self.pw2_var.get()
            if not pw1:
                self.err_lbl.config(text="Enter an emergency password or uncheck the box.")
                return
            if pw1 != pw2:
                self.err_lbl.config(text="Passwords do not match.")
                return
            pw_hash = _hash_pw(pw1)

        end_unix = time.time() + minutes * 60
        self.result = (end_unix, pw_hash, self.resume_var.get())
        self.root.destroy()

    def run(self) -> tuple[float, str | None, bool] | None:
        self.root.mainloop()
        return self.result


class HardLockApp:
    def __init__(self, end_unix: float, pw_hash: str | None):
        self.end_unix = end_unix
        self.pw_hash = pw_hash
        self._unlocking = False
        self._emergency_open = False

        self.root = tk.Tk()
        self.root.title(APP_NAME)
        self.root.configure(bg="#0a0a0a")
        self.root.attributes("-fullscreen", True)
        self.root.attributes("-topmost", True)
        self.root.protocol("WM_DELETE_WINDOW", self._deny_close)

        center = tk.Frame(self.root, bg="#0a0a0a")
        center.pack(expand=True)

        tk.Label(
            center,
            text="HARDLOCK",
            font=("Segoe UI", 28, "bold"),
            fg="#666666",
            bg="#0a0a0a",
        ).pack(pady=(0, 10))

        self.timer_lbl = tk.Label(
            center,
            text="00:00:00",
            font=("Consolas", 72, "bold"),
            fg="#f0f0f0",
            bg="#0a0a0a",
        )
        self.timer_lbl.pack(pady=16)

        end_str = datetime.fromtimestamp(self.end_unix).strftime("%I:%M %p")
        tk.Label(
            center,
            text=f"Stay with it. Unlocks at {end_str}.",
            font=("Segoe UI", 14),
            fg="#888888",
            bg="#0a0a0a",
        ).pack(pady=8)

        if self.pw_hash:
            self.emerg_container = tk.Frame(self.root, bg="#0a0a0a")
            self.emerg_container.pack(side="bottom", pady=28)

            self.hint = tk.Label(
                self.emerg_container,
                text="Emergency unlock: press Ctrl+Shift+U",
                font=("Segoe UI", 11),
                fg="#444444",
                bg="#0a0a0a",
            )
            self.hint.pack()

            self.emerg_box = tk.Frame(self.emerg_container, bg="#16161a", padx=16, pady=12)
            self.emerg_pw_var = tk.StringVar()
            self.emerg_entry = tk.Entry(
                self.emerg_box,
                textvariable=self.emerg_pw_var,
                show="*",
                width=24,
                font=("Segoe UI", 12),
                bg="#222228",
                fg="#ffffff",
                insertbackground="#ffffff",
                relief="flat",
            )
            self.emerg_entry.pack(side="left", padx=(0, 8), ipady=4)
            self.emerg_entry.bind("<Return>", lambda _e: self._check_emergency_pw())

            tk.Button(
                self.emerg_box,
                text="Unlock",
                command=self._check_emergency_pw,
                font=("Segoe UI", 10, "bold"),
                bg="#e11d48",
                fg="#ffffff",
                relief="flat",
                padx=12,
                pady=4,
            ).pack(side="left", padx=(0, 6))

            tk.Button(
                self.emerg_box,
                text="Cancel",
                command=self._hide_emergency,
                font=("Segoe UI", 10),
                bg="#2b2b34",
                fg="#d4d4dc",
                relief="flat",
                padx=10,
                pady=4,
            ).pack(side="left")

            self.emerg_status = tk.Label(
                self.emerg_container,
                text="",
                font=("Segoe UI", 10),
                fg="#ff6b6b",
                bg="#0a0a0a",
            )
            self.emerg_status.pack(pady=(6, 0))

            self.root.bind_all("<Control-Shift-U>", self._show_emergency)
            self.root.bind_all("<Control-Shift-u>", self._show_emergency)

        self.root.update_idletasks()
        self.root.update()
        try:
            self.root.focus_force()
            self.root.grab_set()
        except Exception:
            pass

        self._block_keys()
        self._tick()

    def _deny_close(self) -> None:
        pass

    def _block_keys(self) -> None:
        for seq in (
            "<Alt-F4>",
            "<Control-Escape>",
            "<Escape>",
            "<Super_L>",
            "<Super_R>",
        ):
            self.root.bind_all(seq, lambda _e: "break")

        if HAS_KEYBOARD:
            for key_name in ("left windows", "right windows"):
                try:
                    keyboard.block_key(key_name)
                except Exception:
                    pass
            combos = [
                "alt+tab",
                "alt+shift+tab",
                "ctrl+esc",
                "windows+d",
                "windows+l",
                "windows+r",
                "windows+e",
                "windows+tab",
                "alt+f4",
                "ctrl+shift+esc",
            ]
            for combo in combos:
                try:
                    keyboard.add_hotkey(combo, lambda: None, suppress=True)
                except Exception:
                    pass

    def _show_emergency(self, _event=None) -> str:
        if not self.pw_hash:
            return "break"
        self._emergency_open = True
        self.emerg_pw_var.set("")
        self.emerg_status.config(text="")
        self.hint.pack_forget()
        self.emerg_box.pack()
        self.emerg_entry.focus_set()
        return "break"

    def _hide_emergency(self) -> None:
        self._emergency_open = False
        self.emerg_box.pack_forget()
        self.emerg_status.config(text="")
        self.hint.pack()
        self.root.focus_force()

    def _check_emergency_pw(self) -> None:
        if not self.pw_hash:
            return
        pw = self.emerg_pw_var.get()
        if _hash_pw(pw) == self.pw_hash:
            self._unlock_clean()
        else:
            self.emerg_pw_var.set("")
            self.emerg_status.config(text="Wrong password.")
            self.emerg_entry.focus_set()

    def _remaining(self) -> float:
        return max(0.0, self.end_unix - time.time())

    def _fmt(self, secs: float) -> str:
        s = int(secs)
        h, s = divmod(s, 3600)
        m, s = divmod(s, 60)
        return f"{h:02d}:{m:02d}:{s:02d}"

    def _tick(self) -> None:
        if self._unlocking:
            return
        left = self._remaining()
        self.timer_lbl.config(text=self._fmt(left))
        if left <= 0:
            self._unlock_clean()
            return
        try:
            self.root.attributes("-topmost", True)
            if not self._emergency_open:
                self.root.focus_force()
        except Exception:
            pass
        self.root.after(250, self._tick)

    def _unlock_clean(self) -> None:
        if self._unlocking:
            return
        self._unlocking = True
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


def main() -> None:
    resume = "--resume" in sys.argv
    session = load_session()

    if session and float(session["end_unix"]) > time.time():
        end_unix = float(session["end_unix"])
        pw_hash = session.get("pw_hash")
        HardLockApp(end_unix, pw_hash).run()
        return

    if session and float(session["end_unix"]) <= time.time():
        clear_session()
        remove_startup()

    if resume:
        return

    result = SetupWindow().run()
    if not result:
        return
    end_unix, pw_hash, enable_startup = result
    save_session(end_unix, pw_hash)
    if enable_startup:
        install_startup()
    else:
        remove_startup()
    HardLockApp(end_unix, pw_hash).run()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        _show_fatal_error(traceback.format_exc())
