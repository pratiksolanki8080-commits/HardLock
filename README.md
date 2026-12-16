<div align="center">

# HardLock

**Windows focus lock with a real countdown and no easy escape.**

Fullscreen timer · blocks common shortcuts · survives reboot · optional emergency password

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Windows](https://img.shields.io/badge/Windows-10%2F11-blue.svg)]()

</div>

---

### What it does

You set a duration (e.g. 1 hour). HardLock:

1. Goes **fullscreen** with a large countdown  
2. Blocks the usual “get me out” keys (Alt+Tab, Win, Alt+F4, Ctrl+Esc, etc.)  
3. Stays **topmost** and refuses normal close  
4. Writes the **end timestamp** to disk so a restart/shutdown does **not** clear the session — on next login it comes back and continues until that time  
5. Unlocks **only** when the timer hits zero (or emergency password if you enabled one at start)

Built for people who need a hard focus session and will otherwise cheat themselves.

---

### Option chosen: emergency password (optional)

| Mode | Behavior |
|------|----------|
| **Default (recommended)** | No unlock UI. Timer must finish. |
| **Emergency password** | You set a password *before* lock. Only that password can unlock early. |

There is **no** hidden “hold Esc 5 seconds” or “type unlock”. If you didn’t set a password, you wait.

---

### Honest limits (read this)

No user-mode app can promise **zero** bypass on Windows. A determined person with admin rights can always:

- Boot **Safe Mode** / recovery and delete the state file or disable startup  
- Use another admin account  
- Hardware power-off long enough + offline system state (we minimize this; we can’t eliminate BIOS-level control)

HardLock closes **casual** loopholes: Task Manager shortcuts, Alt+Tab, killing via normal UI, “just restart and it’s gone”, etc.  
It is a **strong focus tool**, not a parental-control / kiosk security product and not malware-style persistence.

If you need truly unbreakable lock-down, you need OS policy (assigned access, MDM, firmware), not a desktop app.

---

### Quick start

```bash
git clone https://github.com/pratiksolanki8080-commits/HardLock
cd HardLock
pip install -r requirements.txt
python hardlock.py
```

Or build a one-file exe (optional):

```bash
pip install pyinstaller
pyinstaller --onefile --windowed --name HardLock hardlock.py
```

Then run `dist/HardLock.exe`.

**First run tips**
- Run as normal user is fine for focus use  
- For reboot resume: allow the app to create a Startup entry (it will offer)  
- Set emergency password only if you might need a real emergency exit  

---

### Features vs typical “LockIn” apps

| Feature | HardLock |
|---------|----------|
| Fullscreen countdown | Yes |
| Block Alt+Tab / Win / Alt+F4 / Ctrl+Esc | Yes |
| No casual unlock button | Yes |
| Persist across reboot (end time on disk + startup) | Yes |
| Optional emergency password | Yes |
| Clear “no admin = not unbreakable” honesty | Yes |

---

### How reboot resume works

1. On lock start, HardLock writes `%LOCALAPPDATA%/HardLock/session.json` with `end_unix`  
2. Registers a Current-User startup command to relaunch HardLock  
3. On launch, if `end_unix` is still in the future → immediately re-enter lock for the remaining time  
4. When time is up → delete session state and exit cleanly  

---

### Safety

- Only locks **your** session focus overlay; it does not encrypt files or change other users  
- Emergency password is hashed (never stored plain)  
- You can always recover via Safe Mode + deleting the HardLock folder under LocalAppData if you brick yourself — by design for a self-focus tool  

---

### Status

- [x] Fullscreen UI + countdown  
- [x] Low-level-ish hotkey blocking (Windows)  
- [x] Session persistence + startup resume  
- [x] Optional emergency password  
- [ ] Installer / signed release  
- [ ] Multi-monitor polish  

---

<div align="center">

**Pratik Solanki** · Built for hard focus  

**Set the time. Walk away. Come back when it’s done.**

</div>
