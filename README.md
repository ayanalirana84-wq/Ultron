# ◆ U.L.T.R.O.N — Windows Neural OS Assistant

> **A real-time, full-duplex voice, vision, and system-automation AI assistant engineered for Windows 10/11, powered by the Google Gemini Multimodal Live API.**

Created by **Ayan**.

![U.L.T.R.O.N HUD](Screenshot.png)

## ⚡ Overview

**U.L.T.R.O.N** turns a Windows PC into a voice- and vision-controlled cybernetic workstation. Built with Python, `google-genai` (Gemini Live API), Win32 native bindings, and a real-time Tkinter HUD, ULTRON listens continuously, speaks back with low-latency audio, inspects your screen on demand or at 1 FPS, remembers facts across sessions in `ultron_memory.json`, and controls Windows apps, files, hardware, and input devices.

The entire project ships in **two Python files (`setup.py` and `ultron.py`)**. Dependencies, `.env` configuration, `ultron_memory.json`, `Start_ULTRON.bat`, and the Desktop shortcut (`ULTRON.lnk`) are generated automatically on first setup or launch.

## ✨ Key Features

* **🎙️ Full-Duplex Real-Time Voice Core:** Bi-directional PCM audio streaming (`16kHz` input / `24kHz` output) with voice activity detection, pre-roll buffering, interruption handling, automatic stream recovery, and a toggleable **Echo Guard** to reduce speaker feedback.

* **🗣️ 6 Switchable Neural Voices:** Switch voices anytime via the HUD dropdown or voice command (`Charon`, `Orus`, `Fenrir`, `Kore`, `Puck`, `Aoede`).

* **👁️ Live Screen Vision:** Toggle continuous 1 FPS screen streaming or trigger a single screen capture (`see_screen`) so ULTRON can read code, errors, UI elements, or documents on screen.

* **🧠 Persistent Neural Memory Vault:** Stores and recalls facts, preferences, and notes in `ultron_memory.json`, with a built-in GUI Memory Vault window to add, view, or delete memories.

* **🖥️ Windows System & Automation Tools:**

  * **File & Code Manager:** Create, write, append, edit (`edit_replace`), read (with line ranges), rename, search, locate PC-wide, list, make directories, copy, move, delete (Recycle Bin or permanent), inspect file info, zip/unzip, open (default, VS Code, or Notepad), run (`.py`, `.ps1`, `.bat`, `.cmd`, `.js`, `.exe` in foreground or background), and close files/processes.

  * **App & Settings Launcher:** Checks installed apps via Start Menu (`Get-StartApps`), Registry (`App Paths` and `Uninstall`), and `.lnk` shortcuts, and launches apps, URLs, or `ms-settings:` URIs safely.

  * **Hardware & Power Control:** Reads or adjusts master volume and mute (`pycaw` with HID fallback), media keys (`playpause`, `nexttrack`, `prevtrack`), screen brightness, Recycle Bin cleanup, workstation lock, sleep, shutdown, restart, and shutdown cancel.

  * **Mouse, Touch, Keyboard, Clipboard & Popups:** Moves/clicks/drags/scrolls with the mouse, types Unicode/multiline text or presses keys/hotkeys, reads/writes clipboard text, injects native Win32 touch gestures (`tap`, `double_tap`, `long_press`, `swipe`, `pinch_in`, `pinch_out`), manages open windows, and lists, clicks buttons on, focuses, or dismisses Windows popups and notifications.

  * **Telemetry, Processes, Shell & Web:** Reports CPU, RAM, disk partitions, battery, network speeds, local IP, uptime, active window, resolution, Wi-Fi SSID, and GPU; lists/kills processes; runs PowerShell and CMD commands; and searches or fetches web pages.

* **🎛️ Cybernetic Reactor HUD:** Audio-reactive circular visualizer, live CPU/RAM/battery/network/active-window sidebar, one-click control buttons (`MIC`, `VISION`, `ECHO GUARD`, `MODE`, `MEMORY VAULT`, `RECONNECT`), voice selector, scrolling event log, and text command input.

## 📁 Repository Structure

```
├── ultron.py            # Main Gemini Live async core, WindowsCommander tools & Tkinter HUD
├── setup.py             # Dependency installer, profile/API wizard, model detector & launcher creator
├── Screenshot.png       # Live preview of the U.L.T.R.O.N Cybernetic Reactor HUD
└── README.md            # Project overview, setup guide, usage examples & safety notes
```

Auto-generated locally when running `setup.py` or `ultron.py` (do **not** commit these to GitHub):

* `.env` — Stores `GEMINI_API_KEY`, user profile, model, voice, and echo guard settings.

* `ultron_memory.json` — Stores persistent memories across sessions.

* `Start_ULTRON.bat` & `Desktop/ULTRON.lnk` — One-click Windows launchers created by `setup.py`.

## 🛠️ Prerequisites

* **OS:** Windows 10 or Windows 11 (Python 3.10+ required; runs on Windows natively with Win32 APIs).

* **Python:** Python **3.10** or newer.

* **Audio Hardware:** Microphone and speakers or headphones.

* **API Key:** A Google Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey).

## 🚀 Installation & Usage Guide

### 1. Download or Clone the Repository

```
git clone https://github.com/YOUR_USERNAME/ULTRON-AI-Assistant.git
cd ULTRON-AI-Assistant
```

Or download the ZIP archive from GitHub and extract it to a folder on your PC.

### 2. Run the Setup Wizard (`setup.py`)

```
python setup.py
```

`setup.py` runs five steps:

1. Upgrades `pip` and installs/updates required packages (`google-genai`, `sounddevice`, `numpy`, `psutil`, `pyautogui`, `pygetwindow`, `pyperclip`, `mss`, `Pillow`, `python-dotenv`, `pycaw`, `comtypes`, `screen-brightness-control`, `pywin32`).

2. Sets up your user name and role (`Ayan` sets developer mode; any other name sets operator mode).

3. Prompts for your `GEMINI_API_KEY`, probes accessible Gemini Live models, selects your voice (`1`–`6`, default `Charon`), and configures `Echo Guard`.

4. Checks default Windows microphone and speaker devices.

5. Writes `.env`, syncs `ultron_memory.json`, creates `Start_ULTRON.bat`, and creates `ULTRON.lnk` on your Desktop.

### 3. Start ULTRON (`ultron.py`)

```
python ultron.py
```

You can also double-click **`Start_ULTRON.bat`** or the **`ULTRON`** Desktop shortcut. If `.env` does not have a `GEMINI_API_KEY` yet, `ultron.py` opens popup dialogs to ask for your name and API key and saves `.env` automatically.

## 💬 Example Voice & Text Commands

* **System & Hardware:** *"Set volume to 50%"*, *"Mute my mic"*, *"Set brightness to 40"*, *"Check my CPU, RAM, and battery"*.

* **Apps & Windows:** *"Open Notepad"*, *"Check if Chrome is installed"*, *"List open windows"*, *"Dismiss that popup"*.

* **Files & Scripts:** *"Create a file on my Desktop called `note.txt` with 'Hello ULTRON'"*, *"Find `report.pdf` on my PC"*, *"Run `script.py` on my Desktop"*.

* **Vision & Web:** *"Turn on live vision and tell me what window is active"*, *"Search the web for Python asyncio docs"*.

* **Memory & Assistant Controls:** *"Remember that my favorite voice is Charon"*, *"Switch voice to Orus"*, *"Put ULTRON in standby mode"*, *"Clear the log"*.

## ⚠️ Safety & Security Notice

* **System Access:** ULTRON can execute PowerShell/CMD commands, modify/delete files, terminate processes, and control mouse, keyboard, touch, and power actions. Use caution with destructive commands.

* **Failsafe:** `pyautogui.FAILSAFE` is enabled—moving the mouse quickly to a screen corner can interrupt pointer automation.

* **Keep Secrets Private:** Never upload `.env` or `ultron_memory.json` to a public repository, as `.env` contains your `GEMINI_API_KEY` and `ultron_memory.json` stores saved personal data.
