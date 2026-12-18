<div align="center">

# HardLock

**A Windows focus-session utility with a fullscreen countdown and relaunch recovery.**

[![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6?style=flat-square&logo=windows&logoColor=white)]()
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)]()
[![License: MIT](https://img.shields.io/badge/License-MIT-blue?style=flat-square)](LICENSE)

*Set a focus window. Reduce easy distractions. Return when the countdown ends.*

</div>

## Overview

HardLock is a local Windows utility for running a timed focus session. It displays a fullscreen countdown, blocks several common keyboard shortcuts during the session, and stores an end timestamp so it can restore the remaining session after relaunch.

## Features

- Fullscreen, topmost countdown window.
- Blocks selected common shortcuts during the focus session.
- Persists the planned end time locally.
- Can register a current-user startup entry to relaunch and restore an active session.
- Optional emergency password configured before the session begins.

## Quick start

```bash
git clone https://github.com/pratiksolanki8080-commits/HardLock
cd HardLock
python -m venv .venv

# Windows
.venv\\Scripts\\activate

pip install -r requirements.txt
python hardlock.py
```

Optional executable build:

```bash
pip install pyinstaller
pyinstaller --onefile --windowed --name HardLock hardlock.py
```

## Session recovery model

At session start, HardLock stores an end timestamp in the current user's local application data and may register a current-user startup entry. On a later launch, it checks whether the saved end time is still in the future and restores the remaining countdown.

## Important limitations

HardLock is a personal focus aid, **not an unbreakable lock, kiosk system, or security boundary**.

A normal user-mode Windows application cannot guarantee that a determined user with administrator or recovery access cannot stop or remove it. Safe Mode, recovery tools, another administrator account, or changes to startup configuration may bypass the intended focus session.

Use it only on a device and account you control. Do not rely on it to restrict another person's access or protect sensitive data.

## Roadmap

- Add setup and recovery tests.
- Improve multi-monitor behavior and accessibility.
- Add a signed installer and release workflow.
- Improve session-state validation and failure handling.

## Author

**Pratik Solanki** · [GitHub](https://github.com/pratiksolanki8080-commits) · [Email](mailto:pratiksolanki8080@gmail.com)

