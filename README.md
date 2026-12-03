# ◆ U.L.T.R.O.N — Windows Neural OS Assistant

> **A real-time, full-duplex voice, vision, and system-automation AI assistant engineered for Windows 10/11, powered by the Google Gemini Multimodal Live API.**

Created by **Ayan**.

---

## ⚡ Overview

**U.L.T.R.O.N** transforms a Windows PC into a voice- and vision-controlled cybernetic workstation. Built with Python, `google-genai` (Gemini Live API), Win32 native bindings, and a custom real-time Tkinter HUD, ULTRON listens continuously, responds with ultra-low latency audio, sees your screen on demand or at 1 FPS, remembers facts across sessions, and directly controls Windows applications, files, hardware, and input devices.

Everything is **self-contained in just two Python files (`setup.py` and `ultron.py`)**—dependencies, configuration files (`.env`), persistent memory (`ultron_memory.json`), and one-click Windows launchers (`Start_ULTRON.bat`) are all generated automatically on first run.

---

## ✨ Key Features

* **🎙️ Full-Duplex Real-Time Voice Core:** Bi-directional PCM audio streaming (`16kHz` input / `24kHz` output) with voice activity detection, pre-roll buffering, interruption handling, and built-in **Echo Guard** to prevent speaker feedback loops.
* **🗣️ 6 Switchable Neural Voices:** Switch voices anytime via the HUD dropdown or by speaking (`Charon`, `Orus`, `Fenrir`, `Kore`, `Puck`, `Aoede`).
* **👁️ Live Screen Vision:** Toggle real-time 1 FPS screen streaming or trigger instant screen captures (`see_screen`) so ULTRON can inspect code, errors, documents, or UI elements.
* **🧠 Persistent Neural Memory Vault:** Automatically saves and recalls user preferences, facts, and project notes in `ultron_memory.json`, complete with a built-in GUI Memory Vault editor.
* **🖥️ Complete Windows OS Automation:**
  * **File & Code Manager:** Create, read, edit, rename, zip/unzip, delete (Recycle Bin or permanent), locate PC-wide, and execute `.py`, `.ps1`, `.bat`, `.js`, or `.exe` files.
  * **Smart App & Settings Launcher:** Scans Start Menu, Registry `App Paths`, UWP `AppsFolder`, and shortcuts to launch apps, URLs, or `ms-settings:` URIs without error popups.
  * **Hardware & Power Control:** Adjust system volume (`pycaw` + HID fallback), media playback, screen brightness, Recycle Bin, Lock, Sleep, Restart, and Shutdown.
  * **Input & Window Control:** Mouse clicks/drags, clipboard sync, Unicode-safe keyboard typing, Win32 native touch gesture injection (`InitializeTouchInjection`), window management, and automatic dialog/popup dismissal.
  * **Shell & Telemetry:** Real-time CPU, RAM, Disk, Battery, GPU, Wi-Fi, and Network monitoring alongside PowerShell and CMD execution.
* **🎛️ Cybernetic Reactor HUD:** Live audio-reactive circular visualizer, real-time telemetry sidebar, text command bar, and one-click control toggles.

---

## 🛠️ Requirements

* **OS:** Windows 10 or Windows 11
* **Python:** Python **3.10** or higher
* **Hardware:** Working Microphone & Speakers/Headphones
* **API Key:** A free **Google Gemini API Key** from [Google AI Studio](https://aistudio.google.com/apikey)

---

## 🚀 Installation & Usage Guide

### 1. Download / Clone the Repository
```bash
git clone [https://github.com/YOUR_USERNAME/ULTRON-AI-Assistant.git](https://github.com/YOUR_USERNAME/ULTRON-AI-Assistant.git)
cd ULTRON-AI-Assistant
