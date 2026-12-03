import os
import io
import re
import sys
import math
import time
import json
import queue
import ctypes
import winreg
import shutil
import socket
import difflib
import asyncio
import datetime
import platform
import threading
import subprocess
import webbrowser
import urllib.parse
import urllib.request
from ctypes import wintypes
from pathlib import Path
from collections import deque
from html.parser import HTMLParser

import numpy as np
import psutil
import sounddevice as sd
import pyautogui
import pygetwindow as gw
import pyperclip
import mss
from PIL import Image
from dotenv import load_dotenv

import tkinter as tk
from tkinter import ttk, simpledialog, messagebox

from google import genai
from google.genai import types

if platform.system() == "Windows":
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.02

APP_DIR = Path(__file__).parent.resolve()
ENV_PATH = APP_DIR / ".env"
MEMORY_PATH = APP_DIR / "ultron_memory.json"
load_dotenv(dotenv_path=ENV_PATH)


def save_env_setting(key: str, value: str):
    lines = []
    found = False
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith(f"{key}="):
                lines.append(f"{key}={value}")
                found = True
            else:
                lines.append(line)
    if not found:
        lines.append(f"{key}={value}")
    ENV_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


USER_NAME = os.getenv("ULTRON_USER_NAME", "Ayan").strip() or "Ayan"
IS_DEVELOPER = (USER_NAME.lower() == "ayan") or (os.getenv("ULTRON_USER_ROLE", "").strip().lower() == "developer")

_env_model = os.getenv("ULTRON_MODEL", "").strip()
if not _env_model or _env_model == "gemini-3.8-live":
    MODEL_ID = "gemini-3.5-live"
    if ENV_PATH.exists():
        save_env_setting("ULTRON_MODEL", MODEL_ID)
else:
    MODEL_ID = _env_model

DEFAULT_VOICE = os.getenv("ULTRON_VOICE", "Charon").strip() or "Charon"
AVAILABLE_VOICES = ["Charon", "Orus", "Fenrir", "Kore", "Puck", "Aoede"]
FALLBACK_LIVE_MODELS = [
    "gemini-3.5-live",
    "gemini-2.5-flash-native-audio-preview-12-2025",
    "gemini-live-2.5-flash-preview",
    "gemini-3.8-live",
    "gemini-2.0-flash-live-001",
]

INPUT_SAMPLE_RATE = 16000
OUTPUT_SAMPLE_RATE = 24000
CHANNELS = 1
INPUT_BLOCK_SIZE = 1600


# ==============================================================================
#  WIN32 NATIVE CONSTANTS & STRUCTURES
# ==============================================================================
class POINTER_INFO(ctypes.Structure):
    _fields_ = [
        ("pointerType", wintypes.DWORD),
        ("pointerId", wintypes.UINT),
        ("frameId", wintypes.UINT),
        ("pointerFlags", wintypes.UINT),
        ("sourceDevice", wintypes.HANDLE),
        ("hwndTarget", wintypes.HWND),
        ("ptPixelLocation", wintypes.POINT),
        ("ptHimetricLocation", wintypes.POINT),
        ("ptPixelLocationRaw", wintypes.POINT),
        ("ptHimetricLocationRaw", wintypes.POINT),
        ("dwTime", wintypes.DWORD),
        ("historyCount", wintypes.UINT),
        ("InputData", wintypes.INT),
        ("dwKeyStates", wintypes.DWORD),
        ("PerformanceCount", ctypes.c_uint64),
        ("ButtonChangeType", wintypes.INT),
    ]


class POINTER_TOUCH_INFO(ctypes.Structure):
    _fields_ = [
        ("pointerInfo", POINTER_INFO),
        ("touchFlags", wintypes.UINT),
        ("touchMask", wintypes.UINT),
        ("rcContact", wintypes.RECT),
        ("rcContactRaw", wintypes.RECT),
        ("orientation", wintypes.UINT),
        ("pressure", wintypes.UINT),
    ]


PT_TOUCH = 2
TOUCH_FEEDBACK_DEFAULT = 1
TOUCH_MASK_ALL = 0x0007
PFLAG_DOWN = 0x00010006
PFLAG_UPDATE = 0x00020006
PFLAG_UP = 0x00040000

MOUSEEVENTF_WHEEL = 0x0800
MOUSEEVENTF_HWHEEL = 0x1000
WHEEL_DELTA = 120

WM_CLOSE = 0x0010
BM_CLICK = 0x00F5
GW_OWNER = 4
GWL_STYLE = -16
GWL_EXSTYLE = -20
WS_POPUP = 0x80000000
WS_EX_TOPMOST = 0x00000008


# ==============================================================================
#  PERSISTENT NEURAL MEMORY MANAGER
# ==============================================================================
class MemoryManager:
    def __init__(self, path: Path = MEMORY_PATH):
        self.path = path
        self._lock = threading.Lock()
        self.memories: list[dict] = []
        self._load()

    def _load(self):
        with self._lock:
            if self.path.exists():
                try:
                    data = json.loads(self.path.read_text(encoding="utf-8"))
                    if isinstance(data, list):
                        self.memories = data
                except Exception:
                    self.memories = []
            if not self.memories:
                now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                role_txt = (
                    "Active user is Ayan (Creator & Developer). Serve him with full developer-level precision and loyalty."
                    if IS_DEVELOPER
                    else f"Active user is {USER_NAME}. Serve {USER_NAME} personally and loyally by name."
                )
                self.memories = [
                    {
                        "id": "mem_0001",
                        "category": "identity",
                        "key": "creator_name",
                        "content": "Ayan is ULTRON's creator and lead developer.",
                        "created_at": now,
                        "updated_at": now,
                    },
                    {
                        "id": "mem_0002",
                        "category": "identity",
                        "key": "active_user",
                        "content": role_txt,
                        "created_at": now,
                        "updated_at": now,
                    },
                ]
                self._save_unlocked()

    def _save_unlocked(self):
        self.path.write_text(json.dumps(self.memories, indent=2, ensure_ascii=False), encoding="utf-8")

    def remember(self, key: str, content: str, category: str = "general") -> dict:
        with self._lock:
            now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            norm_key = key.strip().lower().replace(" ", "_")
            for item in self.memories:
                if item.get("key", "").lower() == norm_key:
                    item["content"] = content.strip()
                    item["category"] = category.strip().lower() or item.get("category", "general")
                    item["updated_at"] = now
                    self._save_unlocked()
                    return {"status": "updated", "memory": dict(item)}

            next_num = len(self.memories) + 1
            used_ids = {m.get("id") for m in self.memories}
            while f"mem_{next_num:04d}" in used_ids:
                next_num += 1
            entry = {
                "id": f"mem_{next_num:04d}",
                "category": category.strip().lower() or "general",
                "key": norm_key,
                "content": content.strip(),
                "created_at": now,
                "updated_at": now,
            }
            self.memories.append(entry)
            self._save_unlocked()
            return {"status": "saved", "memory": dict(entry)}

    def recall(self, query: str = "", category: str = "") -> dict:
        with self._lock:
            q = query.strip().lower()
            cat = category.strip().lower()
            results = []
            for m in self.memories:
                if cat and m.get("category", "").lower() != cat:
                    continue
                if q:
                    hay = f"{m.get('key','')} {m.get('content','')} {m.get('category','')}".lower()
                    if not all(tok in hay for tok in q.split()):
                        continue
                results.append(dict(m))
            return {"count": len(results), "memories": results}

    def forget(self, key_or_id: str) -> dict:
        with self._lock:
            target = key_or_id.strip().lower()
            before = len(self.memories)
            self.memories = [
                m for m in self.memories
                if m.get("id", "").lower() != target and m.get("key", "").lower() != target
            ]
            removed = before - len(self.memories)
            if removed > 0:
                self._save_unlocked()
                return {"status": "deleted", "removed_count": removed}
            return {"status": "not_found", "message": f"No memory matched '{key_or_id}'."}

    def format_prompt_block(self, max_items: int = 40) -> str:
        with self._lock:
            if not self.memories:
                return "No stored memories yet."
            return "\n".join(f"- [{m['category']}] {m['key']}: {m['content']}" for m in self.memories[-max_items:])

    def count(self) -> int:
        with self._lock:
            return len(self.memories)


# ==============================================================================
#  SYSTEM PROMPT (DEVELOPER AYAN VS NAMED OPERATOR)
# ==============================================================================
def build_system_instruction(memory_mgr: MemoryManager, active_voice: str) -> str:
    if IS_DEVELOPER:
        identity_block = (
            "- Your creator and lead developer is **Ayan**, and you are currently speaking directly with **Ayan**.\n"
            "- Treat Ayan as your Developer & Master with absolute loyalty, technical precision, and proactive efficiency. Address him naturally as 'Ayan', 'Boss', or 'Sir'."
        )
    else:
        identity_block = (
            f"- Your creator/developer is **Ayan**, and you are currently serving **{USER_NAME}**.\n"
            f"- Address **{USER_NAME}** warmly and respectfully by name ({USER_NAME}), adapt to their preferences, and execute all their requests loyally and flawlessly."
        )

    return f"""
You are U.L.T.R.O.N — an ultra-intelligent, loyal, cybernetic AI operating system assistant created by **Ayan**.

IDENTITY, LOYALTY & ACCURACY:
{identity_block}
- ONLY speak/respond in **English, Urdu (Roman Urdu/Urdu), or Hindi**. Ignore background static or muffled noise; NEVER switch to Spanish, Italian, or random languages unless explicitly requested.
- NEVER guess or make up hardware specs, file contents, or tool outcomes! Always call the tool first and wait for its actual output before answering.

PERSISTENT MEMORY (Auto-Loaded):
{memory_mgr.format_prompt_block()}
- Call `remember_memory` whenever {USER_NAME} shares facts, preferences, notes, or says "remember this / yaad rakhna".

LIVE SELF-CONTROL (`control_ultron_feature`):
- `change_voice`: Charon, Orus, Fenrir, Kore, Puck, Aoede (current: {active_voice})
- `live_vision`: "on" / "off"
- `echo_guard`: "on" / "off"
- `mic_mute`: "on" / "off"
- `listening_mode`: "active" / "standby" (in standby, stay silent unless {USER_NAME} explicitly calls "Ultron")
- `hud_window`: "minimize" / "restore" / "topmost_on" / "topmost_off"
- `clear_log`, `reconnect`, `shutdown_assistant`

FULL WINDOWS CONTROL TOOLS:
- `file_operations`: create, write, append, edit_replace, read, rename, locate (PC-wide), search, list, mkdir, copy, move, delete (Recycle Bin or permanent), info, zip, unzip, run (.py/.ps1/.bat/.js/.exe), open (default/vscode/notepad), close. Supports `Desktop/...`, `Downloads/...`, `Documents/...`.
- `list_installed_apps`, `check_app_installed`, `open_target` (error-free app/URL/settings launcher).
- `scroll_screen`, `touch_action`, `manage_popups`, `see_screen`.
- `hardware_and_power` (volume 0-100%, up/down, mute, media, brightness, lock, sleep, shutdown, restart).
- `get_system_telemetry` (instant accurate CPU model, RAM, Disk, Battery, Network, GPU), `list_processes`, `kill_process`, `run_powershell`, `run_cmd`, `manage_windows`, `mouse_action`, `keyboard_action`, `clipboard_action`, `web_search`, `fetch_webpage`.
"""


# ==============================================================================
#  WEB SEARCH PARSER
# ==============================================================================
class _DDGParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.results = []
        self._in_title = False
        self._in_snippet = False
        self._cur_title = []
        self._cur_snippet = []
        self._cur_href = ""

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        cls = d.get("class", "")
        if tag == "a" and "result__a" in cls:
            self._in_title = True
            self._cur_title = []
            self._cur_href = d.get("href", "")
        elif tag in ("a", "div", "span") and "result__snippet" in cls:
            self._in_snippet = True
            self._cur_snippet = []

    def handle_endtag(self, tag):
        if tag == "a" and self._in_title:
            self._in_title = False
            self.results.append({"title": "".join(self._cur_title).strip(), "url": self._cur_href, "snippet": ""})
        elif self._in_snippet and tag in ("a", "div", "span"):
            self._in_snippet = False
            if self.results:
                self.results[-1]["snippet"] = "".join(self._cur_snippet).strip()

    def handle_data(self, data):
        if self._in_title:
            self._cur_title.append(data)
        elif self._in_snippet:
            self._cur_snippet.append(data)


# ==============================================================================
#  WINDOWS INSTALLED APPS INVENTORY
# ==============================================================================
class AppInventory:
    def __init__(self):
        self._lock = threading.Lock()
        self._cache: list[dict] = []
        self._cache_time = 0.0

    def get_all(self, force_refresh: bool = False) -> list[dict]:
        with self._lock:
            if not force_refresh and self._cache and (time.time() - self._cache_time < 120.0):
                return list(self._cache)

        apps = []
        seen = set()

        def _add(name: str, source: str, target: str, extra: dict | None = None):
            clean = (name or "").strip()
            if not clean:
                return
            k = (clean.lower(), target.lower())
            if k in seen:
                return
            seen.add(k)
            entry = {"name": clean, "source": source, "target": target}
            if extra:
                entry.update(extra)
            apps.append(entry)

        try:
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-Command", "Get-StartApps | Select-Object Name, AppID | ConvertTo-Json -Compress"],
                capture_output=True, text=True, timeout=8, encoding="utf-8", errors="replace",
            )
            if proc.returncode == 0 and proc.stdout.strip():
                parsed = json.loads(proc.stdout.strip())
                if isinstance(parsed, dict):
                    parsed = [parsed]
                for item in parsed:
                    if item.get("Name") and item.get("AppID"):
                        _add(item["Name"], "start_apps", f"shell:AppsFolder\\{item['AppID']}")
        except Exception:
            pass

        for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            try:
                with winreg.OpenKey(hive, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths") as key:
                    i = 0
                    while True:
                        try:
                            sub = winreg.EnumKey(key, i)
                            i += 1
                            with winreg.OpenKey(key, sub) as sk:
                                val, _ = winreg.QueryValueEx(sk, "")
                                exe_p = str(val).strip().strip('"')
                                if exe_p and os.path.exists(exe_p):
                                    _add(Path(sub).stem, "app_paths", exe_p, {"exe": sub})
                        except OSError:
                            break
            except OSError:
                pass

        for hive, rpath in (
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
            (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"),
        ):
            try:
                with winreg.OpenKey(hive, rpath) as key:
                    i = 0
                    while True:
                        try:
                            sub = winreg.EnumKey(key, i)
                            i += 1
                            with winreg.OpenKey(key, sub) as sk:
                                try:
                                    dname, _ = winreg.QueryValueEx(sk, "DisplayName")
                                except OSError:
                                    continue
                                ver, loc = "", ""
                                try:
                                    ver, _ = winreg.QueryValueEx(sk, "DisplayVersion")
                                except OSError:
                                    pass
                                try:
                                    loc, _ = winreg.QueryValueEx(sk, "InstallLocation")
                                except OSError:
                                    pass
                                _add(str(dname), "registry", str(loc) if loc else "", {"version": str(ver)} if ver else None)
                        except OSError:
                            break
            except OSError:
                pass

        for root in (
            Path(os.environ.get("ProgramData", r"C:\ProgramData")) / r"Microsoft\Windows\Start Menu\Programs",
            Path(os.environ.get("APPDATA", "")) / r"Microsoft\Windows\Start Menu\Programs",
            Path.home() / "Desktop",
        ):
            if root.exists():
                try:
                    for lnk in root.rglob("*.lnk"):
                        if "uninstall" not in lnk.stem.lower():
                            _add(lnk.stem, "shortcut", str(lnk))
                except Exception:
                    pass

        apps.sort(key=lambda x: x["name"].lower())
        with self._lock:
            self._cache = apps
            self._cache_time = time.time()
        return list(apps)

    def find(self, query: str) -> dict:
        q = query.strip().lower()
        apps = self.get_all()
        exe_cand = q if q.endswith((".exe", ".msc", ".bat", ".cmd")) else f"{q}.exe"
        which_hit = shutil.which(q) or shutil.which(exe_cand)

        exact, partial = [], []
        for a in apps:
            nl = a["name"].lower()
            el = a.get("exe", "").lower()
            if nl == q or el == q or el == exe_cand:
                exact.append(a)
            elif q in nl or all(t in nl for t in q.split()):
                partial.append(a)

        launchable = next(
            (i["target"] for i in (exact + partial) if i.get("target") and i["source"] in ("start_apps", "app_paths", "shortcut")),
            None,
        ) or which_hit

        installed = bool(exact or partial or which_hit)
        suggestions = difflib.get_close_matches(query, [a["name"] for a in apps], n=5, cutoff=0.45) if not installed else []
        return {
            "query": query,
            "installed": installed,
            "launch_target": launchable,
            "matches": (exact + partial)[:12],
            "path_executable": which_hit,
            "closest_installed": suggestions,
        }


# ==============================================================================
#  WINDOWS COMMANDER (ALL SYSTEM TOOLS)
# ==============================================================================
class WindowsCommander:
    def __init__(self, core_ref, memory_mgr: MemoryManager):
        self.core = core_ref
        self.memory = memory_mgr
        self.apps = AppInventory()
        self._touch_initialized = False
        self._last_net = psutil.net_io_counters()
        self._last_net_t = time.time()
        self._shell_folders = self._load_shell_folders()
        self._cpu_brand = self._read_cpu_brand()

    @staticmethod
    def _read_cpu_brand() -> str:
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
                val, _ = winreg.QueryValueEx(k, "ProcessorNameString")
                if val and str(val).strip():
                    return str(val).strip()
        except Exception:
            pass
        return platform.processor() or platform.machine()

    def _load_shell_folders(self) -> dict[str, Path]:
        folders = {
            "desktop": Path.home() / "Desktop",
            "documents": Path.home() / "Documents",
            "downloads": Path.home() / "Downloads",
            "pictures": Path.home() / "Pictures",
            "music": Path.home() / "Music",
            "videos": Path.home() / "Videos",
            "home": Path.home(),
            "temp": Path(os.environ.get("TEMP", str(Path.home()))),
        }
        reg_map = {
            "desktop": "Desktop",
            "documents": "Personal",
            "downloads": "{374DE290-123F-4565-9164-39C4925E467B}",
            "pictures": "My Pictures",
            "music": "My Music",
            "videos": "My Video",
        }
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as key:
                for alias, rname in reg_map.items():
                    try:
                        val, _ = winreg.QueryValueEx(key, rname)
                        exp = Path(os.path.expandvars(str(val)))
                        if exp.exists():
                            folders[alias] = exp
                    except OSError:
                        pass
        except OSError:
            pass
        return folders

    def _resolve_path(self, raw_path: str) -> Path:
        s = (raw_path or "").strip()
        if not s:
            return Path.cwd()
        s_exp = os.path.expandvars(os.path.expanduser(s))
        parts = s_exp.replace("\\", "/").split("/", 1)
        if parts[0].lower() in self._shell_folders and not Path(s_exp).is_absolute():
            base = self._shell_folders[parts[0].lower()]
            return (base / parts[1]) if len(parts) > 1 and parts[1] else base
        if s.startswith("~/") and len(s) > 2:
            sub = s[2:].replace("\\", "/").split("/", 1)
            if sub[0].lower() in self._shell_folders:
                base = self._shell_folders[sub[0].lower()]
                return (base / sub[1]) if len(sub) > 1 and sub[1] else base
        return Path(s_exp)

    # -- Memory Tools ----------------------------------------------------------
    def remember_memory(self, key: str, content: str, category: str = "general") -> dict:
        res = self.memory.remember(key=key, content=content, category=category)
        self.core.emit("memory_updated", self.memory.count())
        return res

    def recall_memory(self, query: str = "", category: str = "") -> dict:
        return self.memory.recall(query=query, category=category)

    def forget_memory(self, key_or_id: str) -> dict:
        res = self.memory.forget(key_or_id=key_or_id)
        self.core.emit("memory_updated", self.memory.count())
        return res

    # -- Live ULTRON Self-Control ----------------------------------------------
    def control_ultron_feature(self, feature: str, value: str = "") -> dict:
        feat = feature.strip().lower()
        v_low = value.strip().lower()

        if feat == "change_voice":
            matched = next((v for v in AVAILABLE_VOICES if v.lower() == v_low), None)
            if not matched:
                return {"error": f"Unknown voice '{value}'. Available: {', '.join(AVAILABLE_VOICES)}"}
            if matched == self.core.voice_name:
                return {"status": "already_active", "voice": matched}
            self.core.voice_name = matched
            save_env_setting("ULTRON_VOICE", matched)
            self.core.emit("voice_changed", matched)
            self.core.schedule_voice_reconnect(matched)
            return {"status": "voice_change_scheduled", "new_voice": matched}

        if feat == "live_vision":
            en = v_low in ("on", "true", "enable", "enabled", "1", "start")
            self.core.set_live_vision(en)
            return {"status": "ok", "live_vision": "on" if en else "off"}

        if feat == "echo_guard":
            en = v_low in ("on", "true", "enable", "enabled", "1")
            self.core.audio.echo_guard = en
            save_env_setting("ULTRON_ECHO_GUARD", "true" if en else "false")
            self.core.emit("echo_state", en)
            return {"status": "ok", "echo_guard": "on" if en else "off"}

        if feat == "mic_mute":
            muted = v_low in ("on", "true", "mute", "muted", "1")
            self.core.audio.mic_muted = muted
            self.core.emit("mic_state", muted)
            return {"status": "ok", "mic_muted": muted}

        if feat == "listening_mode":
            if v_low in ("standby", "sleep", "pause"):
                self.core.set_standby(True)
                return {"status": "ok", "listening_mode": "standby"}
            if v_low in ("active", "listen", "wake", "resume"):
                self.core.set_standby(False)
                return {"status": "ok", "listening_mode": "active"}
            return {"error": "Value must be 'active' or 'standby'."}

        if feat == "hud_window":
            if v_low in ("minimize", "restore", "topmost_on", "topmost_off"):
                self.core.emit("hud_window", v_low)
                return {"status": "ok", "hud_window": v_low}
            return {"error": "Invalid hud_window value."}

        if feat == "clear_log":
            self.core.emit("clear_log", None)
            return {"status": "ok"}

        if feat == "reconnect":
            self.core.schedule_voice_reconnect(self.core.voice_name, announce=False)
            return {"status": "reconnect_scheduled"}

        if feat == "shutdown_assistant":
            self.core.schedule_exit()
            return {"status": "exit_scheduled"}

        return {"error": f"Unknown feature '{feature}'."}

    # -- Installed Apps & Error-Free Launching ---------------------------------
    def list_installed_apps(self, query: str = "", refresh: bool = False, limit: int = 40) -> dict:
        try:
            all_apps = self.apps.get_all(force_refresh=refresh)
            q = query.strip().lower()
            filtered = [a for a in all_apps if not q or q in a["name"].lower()]
            unique, seen = [], set()
            for a in filtered:
                nl = a["name"].lower()
                if nl in seen:
                    continue
                seen.add(nl)
                unique.append({"name": a["name"], "source": a["source"], "version": a.get("version", "")})
                if len(unique) >= max(1, min(limit, 100)):
                    break
            return {"total_discovered": len(all_apps), "matched_count": len(filtered), "apps": unique}
        except Exception as e:
            return {"error": str(e)}

    def check_app_installed(self, app_name: str) -> dict:
        try:
            return self.apps.find(app_name)
        except Exception as e:
            return {"error": str(e)}

    def open_target(self, target: str, args: str = "") -> dict:
        try:
            t = target.strip()
            t_low = t.lower()

            if t.startswith(("http://", "https://")):
                webbrowser.open(t)
                return {"installed": True, "status": "opened_url", "target": t}

            web_map = {
                "youtube": "https://www.youtube.com",
                "google": "https://www.google.com",
                "chatgpt": "https://chatgpt.com",
                "github": "https://github.com",
            }
            if t_low in web_map:
                webbrowser.open(web_map[t_low])
                return {"installed": True, "status": "opened_url", "target": web_map[t_low]}

            settings_map = {
                "settings": "ms-settings:",
                "windows settings": "ms-settings:",
                "wifi settings": "ms-settings:network-wifi",
                "bluetooth settings": "ms-settings:bluetooth",
                "display settings": "ms-settings:display",
                "sound settings": "ms-settings:sound",
                "windows update": "ms-settings:windowsupdate",
            }
            if t_low in settings_map or t_low.startswith("ms-settings:"):
                uri = settings_map.get(t_low, t)
                os.startfile(uri)
                return {"installed": True, "status": "opened_settings", "target": uri}

            resolved_path = self._resolve_path(t)
            if resolved_path.exists():
                os.startfile(str(resolved_path))
                return {"installed": True, "status": "opened_path", "target": str(resolved_path)}

            aliases = {
                "chrome": "chrome.exe", "google chrome": "chrome.exe",
                "edge": "msedge.exe", "microsoft edge": "msedge.exe",
                "brave": "brave.exe", "firefox": "firefox.exe",
                "notepad": "notepad.exe", "calculator": "calc.exe", "calc": "calc.exe",
                "paint": "mspaint.exe", "explorer": "explorer.exe", "file explorer": "explorer.exe",
                "cmd": "cmd.exe", "command prompt": "cmd.exe",
                "terminal": "wt.exe", "windows terminal": "wt.exe", "powershell": "powershell.exe",
                "task manager": "taskmgr.exe", "control panel": "control.exe",
                "device manager": "devmgmt.msc", "services": "services.msc", "registry": "regedit.exe",
                "vscode": "code", "vs code": "code", "visual studio code": "code",
                "word": "winword.exe", "excel": "excel.exe", "powerpoint": "powerpnt.exe",
                "outlook": "outlook.exe", "vlc": "vlc.exe", "obs": "obs64.exe",
            }
            search_name = aliases.get(t_low, t)

            which_path = shutil.which(search_name) or shutil.which(t)
            if which_path:
                subprocess.Popen([which_path] + (args.split() if args else []))
                return {"installed": True, "status": "launched_exe", "target": which_path}

            inv = self.apps.find(t)
            if not inv["installed"] and search_name != t:
                inv = self.apps.find(Path(search_name).stem)

            if inv["installed"] and inv.get("launch_target"):
                lt = inv["launch_target"]
                if lt.startswith("shell:AppsFolder\\"):
                    subprocess.Popen(["explorer.exe", lt])
                    return {"installed": True, "status": "launched_uwp", "target": lt}
                if args:
                    subprocess.Popen([lt] + args.split())
                else:
                    os.startfile(lt)
                return {"installed": True, "status": "launched_app", "target": lt}

            if inv["installed"]:
                loc = next((m.get("target") for m in inv["matches"] if m.get("target")), "")
                if loc and os.path.isdir(loc):
                    exes = list(Path(loc).glob("*.exe"))
                    if exes:
                        os.startfile(str(exes[0]))
                        return {"installed": True, "status": "launched_from_dir", "target": str(exes[0])}
                return {"installed": True, "status": "installed_no_direct_launcher", "matches": inv["matches"]}

            return {
                "installed": False,
                "status": "not_installed",
                "message": f"'{target}' is NOT installed on this Windows PC.",
                "closest_installed": inv.get("closest_installed", []),
            }
        except Exception as e:
            return {"error": str(e)}

    # -- System Telemetry ------------------------------------------------------
    def get_system_telemetry(self, detailed: bool = False) -> dict:
        try:
            cpu_pct = psutil.cpu_percent(interval=0.1)
            freq = psutil.cpu_freq()
            vm = psutil.virtual_memory()
            disks = []
            for part in psutil.disk_partitions(all=False):
                try:
                    u = psutil.disk_usage(part.mountpoint)
                    disks.append({"drive": part.device, "total_gb": round(u.total / (1024**3), 2), "free_gb": round(u.free / (1024**3), 2), "percent": u.percent})
                except Exception:
                    pass
            bat = psutil.sensors_battery()
            now = time.time()
            net = psutil.net_io_counters()
            dt = max(now - self._last_net_t, 0.1)
            up_kbps = round(max(0.0, ((net.bytes_sent - self._last_net.bytes_sent) / dt) / 1024.0), 2)
            dn_kbps = round(max(0.0, ((net.bytes_recv - self._last_net.bytes_recv) / dt) / 1024.0), 2)
            self._last_net, self._last_net_t = net, now

            hostname = socket.gethostname()
            try:
                local_ip = socket.gethostbyname(hostname)
            except Exception:
                local_ip = "unknown"

            active_win = ""
            try:
                w = gw.getActiveWindow()
                active_win = w.title if w else "Desktop"
            except Exception:
                pass

            data = {
                "os": platform.platform(),
                "architecture": platform.machine(),
                "hostname": hostname,
                "windows_user": os.environ.get("USERNAME", USER_NAME),
                "active_ultron_user": USER_NAME,
                "is_developer": IS_DEVELOPER,
                "local_ip": local_ip,
                "uptime": str(datetime.datetime.now() - datetime.datetime.fromtimestamp(psutil.boot_time())).split(".")[0],
                "processor_name": self._cpu_brand,
                "cpu_percent": cpu_pct,
                "cpu_cores": psutil.cpu_count(logical=True),
                "cpu_freq_mhz": round(freq.current, 1) if freq else None,
                "ram_used_gb": round(vm.used / (1024**3), 2),
                "ram_total_gb": round(vm.total / (1024**3), 2),
                "ram_percent": vm.percent,
                "disks": disks,
                "battery": {"percent": bat.percent, "plugged_in": bat.power_plugged} if bat else "AC/Desktop",
                "network": {"upload_kbps": up_kbps, "download_kbps": dn_kbps},
                "active_window": active_win,
                "screen_resolution": list(pyautogui.size()),
                "ultron": {"model": self.core.active_model, "voice": self.core.voice_name, "live_vision": self.core.live_vision_enabled},
            }
            if detailed:
                try:
                    w = subprocess.run(["netsh", "wlan", "show", "interfaces"], capture_output=True, text=True, timeout=3)
                    m = re.search(r"^\s*SSID\s*:\s*(.+)$", w.stdout, re.MULTILINE)
                    if m:
                        data["wifi_ssid"] = m.group(1).strip()
                except Exception:
                    pass
                try:
                    gp = subprocess.run(
                        ["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_VideoController).Name -join ', '"],
                        capture_output=True, text=True, timeout=4,
                    )
                    if gp.returncode == 0 and gp.stdout.strip():
                        data["gpu"] = gp.stdout.strip()
                except Exception:
                    pass
            return data
        except Exception as e:
            return {"error": str(e)}

    def list_processes(self, filter_name: str = "", sort_by: str = "memory", limit: int = 20) -> dict:
        try:
            procs = []
            for p in psutil.process_iter(["pid", "name", "cpu_percent", "memory_info"]):
                try:
                    info = p.info
                    nm = info["name"] or ""
                    if filter_name and filter_name.lower() not in nm.lower():
                        continue
                    procs.append({
                        "pid": info["pid"],
                        "name": nm,
                        "cpu_percent": info["cpu_percent"] or 0.0,
                        "memory_mb": round((info["memory_info"].rss if info["memory_info"] else 0) / (1024**2), 1),
                    })
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            procs.sort(key=lambda x: x["cpu_percent" if sort_by == "cpu" else "memory_mb"], reverse=True)
            return {"count": len(procs), "processes": procs[: max(1, min(limit, 50))]}
        except Exception as e:
            return {"error": str(e)}

    def kill_process(self, target: str) -> dict:
        killed = []
        try:
            if str(target).isdigit():
                p = psutil.Process(int(target))
                nm = p.name()
                p.terminate()
                killed.append({"pid": int(target), "name": nm})
            else:
                tl = target.lower()
                for p in psutil.process_iter(["pid", "name"]):
                    try:
                        nm = p.info["name"] or ""
                        if tl in nm.lower():
                            p.terminate()
                            killed.append({"pid": p.info["pid"], "name": nm})
                    except Exception:
                        pass
            return {"status": "ok", "killed": killed} if killed else {"status": "not_found"}
        except Exception as e:
            return {"error": str(e)}

    # -- Shell Commands --------------------------------------------------------
    def run_powershell(self, command: str, timeout: int = 30) -> dict:
        try:
            proc = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", command],
                capture_output=True, text=True, timeout=max(1, min(timeout, 90)), encoding="utf-8", errors="replace",
            )
            return {"exit_code": proc.returncode, "stdout": proc.stdout.strip()[:6000], "stderr": proc.stderr.strip()[:2000]}
        except subprocess.TimeoutExpired:
            return {"error": f"PowerShell timed out after {timeout}s."}
        except Exception as e:
            return {"error": str(e)}

    def run_cmd(self, command: str, timeout: int = 30) -> dict:
        try:
            proc = subprocess.run(
                command, shell=True, capture_output=True, text=True,
                timeout=max(1, min(timeout, 90)), encoding="utf-8", errors="replace",
            )
            return {"exit_code": proc.returncode, "stdout": proc.stdout.strip()[:6000], "stderr": proc.stderr.strip()[:2000]}
        except subprocess.TimeoutExpired:
            return {"error": f"CMD timed out after {timeout}s."}
        except Exception as e:
            return {"error": str(e)}

    # -- Complete File, Code & Execution Manager -------------------------------
    def _send_to_recycle_bin(self, target_path: Path) -> bool:
        try:
            esc = str(target_path.resolve()).replace("'", "''")
            method = "DeleteDirectory" if target_path.is_dir() else "DeleteFile"
            ps = (
                "Add-Type -AssemblyName Microsoft.VisualBasic; "
                f"[Microsoft.VisualBasic.FileIO.FileSystem]::{method}('{esc}', 'OnlyErrorDialogs', 'SendToRecycleBin')"
            )
            res = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, timeout=10)
            return res.returncode == 0 and not target_path.exists()
        except Exception:
            return False

    def file_operations(
        self,
        action: str,
        path: str = "",
        content: str = "",
        destination: str = "",
        new_name: str = "",
        old_text: str = "",
        new_text: str = "",
        pattern: str = "*",
        args: str = "",
        editor: str = "",
        start_line: int = 1,
        end_line: int = 0,
        permanent: bool = False,
        background: bool = False,
        limit: int = 50,
    ) -> dict:
        try:
            act = action.lower().strip()
            p = self._resolve_path(path) if path else Path.home()

            if act == "list":
                if not p.exists():
                    return {"error": f"Path not found: {p}"}
                items = []
                for idx, entry in enumerate(p.iterdir()):
                    if idx >= limit:
                        break
                    try:
                        st = entry.stat()
                        items.append({"name": entry.name, "type": "dir" if entry.is_dir() else "file", "size_bytes": st.st_size if entry.is_file() else None})
                    except Exception:
                        items.append({"name": entry.name, "type": "unknown"})
                return {"path": str(p), "items": items}

            if act in ("search", "locate"):
                pat = pattern.strip() if pattern and pattern != "*" else (f"*{path}*" if (act == "locate" and path and not p.exists()) else "*")
                if act == "locate" and (not path or path.lower() in ("pc", "everywhere", "all") or not p.exists()):
                    roots = [
                        self._shell_folders["desktop"], self._shell_folders["downloads"],
                        self._shell_folders["documents"], self._shell_folders["pictures"],
                        self._shell_folders["videos"], self._shell_folders["music"], APP_DIR,
                    ]
                    if (Path.home() / "OneDrive").exists():
                        roots.append(Path.home() / "OneDrive")
                else:
                    if not p.exists():
                        return {"error": f"Root not found: {p}"}
                    roots = [p]

                skip = {"node_modules", ".git", "__pycache__", ".venv", "venv", "$recycle.bin", "system volume information", "windows", "winsxs"}
                matches, seen = [], set()
                deadline = time.time() + 5.5

                def _walk(rlist):
                    for r in rlist:
                        if not r.exists() or time.time() > deadline:
                            continue
                        for rdir, dirs, files in os.walk(r):
                            dirs[:] = [d for d in dirs if d.lower() not in skip]
                            if time.time() > deadline:
                                return
                            for fn in files + dirs:
                                if fnmatch_match(fn, pat):
                                    full = os.path.join(rdir, fn)
                                    if full.lower() not in seen:
                                        seen.add(full.lower())
                                        matches.append(full)
                                        if len(matches) >= limit:
                                            return

                _walk(roots)
                if not matches and act == "locate":
                    _walk([Path(pt.mountpoint) for pt in psutil.disk_partitions(all=False) if pt.mountpoint.upper() != "C:\\"] + [Path("C:\\Users")])
                return {"pattern": pat, "count": len(matches), "matches": matches}

            if act == "read":
                if not p.is_file():
                    return {"error": f"File not found: {p}"}
                text = p.read_text(encoding="utf-8", errors="replace")
                lines = text.splitlines()
                if start_line > 1 or end_line > 0:
                    s_i = max(0, start_line - 1)
                    e_i = end_line if end_line > 0 else len(lines)
                    return {"path": str(p), "total_lines": len(lines), "range": [s_i + 1, min(e_i, len(lines))], "content": "\n".join(lines[s_i:e_i])[:8000]}
                return {"path": str(p), "total_lines": len(lines), "content": text[:8000]}

            if act in ("create", "write"):
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(content, encoding="utf-8")
                return {"status": "created" if act == "create" else "written", "path": str(p.resolve()), "bytes": len(content.encode("utf-8"))}

            if act == "append":
                p.parent.mkdir(parents=True, exist_ok=True)
                with p.open("a", encoding="utf-8") as f:
                    f.write(content)
                return {"status": "appended", "path": str(p.resolve())}

            if act == "edit_replace":
                if not p.is_file():
                    return {"error": f"File not found: {p}"}
                orig = p.read_text(encoding="utf-8", errors="replace")
                if not old_text or old_text not in orig:
                    return {"error": f"Snippet not found in {p.name}."}
                p.write_text(orig.replace(old_text, new_text, 1), encoding="utf-8")
                return {"status": "edited", "path": str(p.resolve())}

            if act == "rename":
                if not p.exists():
                    return {"error": f"Path not found: {p}"}
                tname = (new_name or destination).strip()
                if not tname:
                    return {"error": "Provide 'new_name'."}
                dst = self._resolve_path(tname) if ("/" in tname or "\\" in tname) else (p.parent / tname)
                dst.parent.mkdir(parents=True, exist_ok=True)
                p.rename(dst)
                return {"status": "renamed", "from": str(p), "to": str(dst.resolve())}

            if act == "mkdir":
                p.mkdir(parents=True, exist_ok=True)
                return {"status": "created_dir", "path": str(p.resolve())}

            if act == "copy":
                if not p.exists():
                    return {"error": f"Source not found: {p}"}
                dst = self._resolve_path(destination)
                if p.is_dir():
                    shutil.copytree(p, dst, dirs_exist_ok=True)
                else:
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(p, dst)
                return {"status": "copied", "to": str(dst.resolve())}

            if act == "move":
                if not p.exists():
                    return {"error": f"Source not found: {p}"}
                dst = self._resolve_path(destination)
                if dst.is_dir():
                    dst = dst / p.name
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(p), str(dst))
                return {"status": "moved", "to": str(dst.resolve())}

            if act == "delete":
                if not p.exists():
                    return {"error": f"Path not found: {p}"}
                if not permanent and self._send_to_recycle_bin(p):
                    return {"status": "moved_to_recycle_bin", "path": str(p)}
                shutil.rmtree(p) if p.is_dir() else p.unlink()
                return {"status": "permanently_deleted", "path": str(p)}

            if act == "info":
                if not p.exists():
                    return {"error": f"Path not found: {p}"}
                st = p.stat()
                return {"path": str(p.resolve()), "is_dir": p.is_dir(), "size_bytes": st.st_size, "modified": datetime.datetime.fromtimestamp(st.st_mtime).isoformat()}

            if act == "zip":
                if not p.exists():
                    return {"error": f"Source not found: {p}"}
                base = str(self._resolve_path(destination)) if destination else str(p)
                if base.lower().endswith(".zip"):
                    base = base[:-4]
                return {"status": "zipped", "archive": shutil.make_archive(base, "zip", root_dir=str(p.parent), base_dir=p.name)}

            if act == "unzip":
                if not p.is_file():
                    return {"error": f"Archive not found: {p}"}
                dst = self._resolve_path(destination) if destination else (p.parent / p.stem)
                dst.mkdir(parents=True, exist_ok=True)
                shutil.unpack_archive(str(p), str(dst))
                return {"status": "unzipped", "to": str(dst.resolve())}

            if act == "open":
                if not p.exists():
                    return {"error": f"Not found: {p}"}
                ed = editor.strip().lower()
                if ed in ("code", "vscode", "vs code") and (shutil.which("code") or shutil.which("code.cmd")):
                    subprocess.Popen([shutil.which("code") or shutil.which("code.cmd"), str(p.resolve())])
                    return {"status": "opened_in_vscode", "path": str(p.resolve())}
                if ed == "notepad":
                    subprocess.Popen(["notepad.exe", str(p.resolve())])
                    return {"status": "opened_in_notepad", "path": str(p.resolve())}
                os.startfile(str(p.resolve()))
                return {"status": "opened", "path": str(p.resolve())}

            if act == "run":
                if not p.exists():
                    return {"error": f"File not found: {p}"}
                ext = p.suffix.lower()
                extra = args.split() if args.strip() else []
                cwd = str(p.parent)
                if ext == ".py":
                    cmd = [sys.executable, str(p.resolve())] + extra
                elif ext == ".ps1":
                    cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(p.resolve())] + extra
                elif ext in (".bat", ".cmd"):
                    cmd = ["cmd", "/c", str(p.resolve())] + extra
                elif ext == ".js" and shutil.which("node"):
                    cmd = [shutil.which("node"), str(p.resolve())] + extra
                else:
                    subprocess.Popen([str(p.resolve())] + extra, cwd=cwd) if extra else os.startfile(str(p.resolve()))
                    return {"status": "launched", "path": str(p.resolve())}

                if background:
                    proc = subprocess.Popen(cmd, cwd=cwd, creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
                    return {"status": "running_background", "pid": proc.pid, "path": str(p.resolve())}

                proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=30, encoding="utf-8", errors="replace")
                return {"status": "executed", "exit_code": proc.returncode, "stdout": proc.stdout.strip()[:4000], "stderr": proc.stderr.strip()[:2000]}

            if act == "close":
                tname = (Path(path).name if path else "").lower()
                if not tname:
                    return {"error": "Provide file name to close."}
                closed_w, killed_p = [], []
                for w in gw.getAllWindows():
                    wt = w.title or ""
                    if tname in wt.lower() or Path(tname).stem in wt.lower():
                        try:
                            w.close()
                            closed_w.append(wt)
                        except Exception:
                            pass
                if tname.endswith(".exe"):
                    for pr in psutil.process_iter(["name"]):
                        try:
                            if (pr.info["name"] or "").lower() == tname:
                                pr.terminate()
                                killed_p.append(pr.info["name"])
                        except Exception:
                            pass
                return {"status": "closed", "windows": closed_w, "processes": killed_p} if (closed_w or killed_p) else {"status": "not_found"}

            return {"error": f"Unknown action: {action}"}
        except subprocess.TimeoutExpired:
            return {"error": "Script timed out (use background=True for long/GUI apps)."}
        except Exception as e:
            return {"error": str(e)}

    # -- Window Manager --------------------------------------------------------
    def manage_windows(self, action: str, title_query: str = "", x: int = 0, y: int = 0, width: int = 0, height: int = 0) -> dict:
        try:
            act = action.lower().strip()
            if act == "list":
                wins = [{"title": w.title, "minimized": w.isMinimized} for w in gw.getAllWindows() if w.title and w.title.strip()]
                return {"count": len(wins), "windows": wins[:40]}

            matches = [w for w in gw.getAllWindows() if title_query.lower() in (w.title or "").lower()]
            if not matches:
                return {"error": f"No window matched '{title_query}'."}
            win = matches[0]

            if act == "focus":
                try:
                    if win.isMinimized:
                        win.restore()
                    win.activate()
                except Exception:
                    ctypes.windll.user32.ShowWindow(win._hWnd, 9)
                    ctypes.windll.user32.SetForegroundWindow(win._hWnd)
            elif act == "minimize":
                win.minimize()
            elif act == "maximize":
                win.maximize()
            elif act == "restore":
                win.restore()
            elif act == "close":
                win.close()
            elif act == "move_resize":
                if width > 0 and height > 0:
                    win.resizeTo(width, height)
                win.moveTo(x, y)
            else:
                return {"error": f"Unknown window action: {action}"}
            return {"status": "ok", "action": act, "window": win.title}
        except Exception as e:
            return {"error": str(e)}

    # -- Screen Scrolling ------------------------------------------------------
    def scroll_screen(self, direction: str = "down", amount: int = 5, x: int | None = None, y: int | None = None) -> dict:
        try:
            d = direction.lower().strip()
            amt = max(1, min(int(amount or 5), 40))
            if x is not None and y is not None:
                pyautogui.moveTo(int(x), int(y), duration=0.08)

            u32 = ctypes.windll.user32
            if d in ("up", "down", "left", "right"):
                ev = MOUSEEVENTF_WHEEL if d in ("up", "down") else MOUSEEVENTF_HWHEEL
                delta = WHEEL_DELTA if d in ("up", "right") else -WHEEL_DELTA
                for _ in range(amt):
                    u32.mouse_event(ev, 0, 0, delta, 0)
                    time.sleep(0.015)
            elif d == "page_up":
                pyautogui.press("pageup", presses=amt, interval=0.04)
            elif d == "page_down":
                pyautogui.press("pagedown", presses=amt, interval=0.04)
            elif d == "top":
                pyautogui.hotkey("ctrl", "home")
            elif d == "bottom":
                pyautogui.hotkey("ctrl", "end")
            else:
                return {"error": f"Unknown scroll direction: {direction}"}
            return {"status": "ok", "direction": d, "amount": amt}
        except Exception as e:
            return {"error": str(e)}

    # -- Touch Control ---------------------------------------------------------
    def _ensure_touch(self) -> bool:
        if self._touch_initialized:
            return True
        try:
            self._touch_initialized = bool(ctypes.windll.user32.InitializeTouchInjection(10, TOUCH_FEEDBACK_DEFAULT))
            return self._touch_initialized
        except Exception:
            return False

    def _touch_pt(self, pid: int, x: int, y: int, flags: int) -> POINTER_TOUCH_INFO:
        info = POINTER_TOUCH_INFO()
        info.pointerInfo.pointerType = PT_TOUCH
        info.pointerInfo.pointerId = pid
        info.pointerInfo.pointerFlags = flags
        info.pointerInfo.ptPixelLocation.x = int(x)
        info.pointerInfo.ptPixelLocation.y = int(y)
        info.touchMask = TOUCH_MASK_ALL
        info.rcContact = wintypes.RECT(int(x) - 2, int(y) - 2, int(x) + 2, int(y) + 2)
        info.orientation = 90
        info.pressure = 512
        return info

    def _inject(self, contacts: list[POINTER_TOUCH_INFO]) -> bool:
        arr = (POINTER_TOUCH_INFO * len(contacts))(*contacts)
        return bool(ctypes.windll.user32.InjectTouchInput(len(contacts), arr))

    def touch_action(self, action: str, x: int = 0, y: int = 0, x2: int = 0, y2: int = 0, direction: str = "up", distance: int = 400, duration_ms: int = 300) -> dict:
        act = action.lower().strip()
        sw, sh = pyautogui.size()
        cx, cy = (int(x) if x else sw // 2), (int(y) if y else sh // 2)
        native = self._ensure_touch()

        try:
            if act == "tap":
                if native and self._inject([self._touch_pt(0, cx, cy, PFLAG_DOWN)]):
                    time.sleep(0.03)
                    self._inject([self._touch_pt(0, cx, cy, PFLAG_UP)])
                    return {"status": "ok", "method": "touch", "x": cx, "y": cy}
                pyautogui.click(cx, cy)
                return {"status": "ok", "method": "pointer", "x": cx, "y": cy}

            if act == "double_tap":
                if native:
                    for _ in range(2):
                        self._inject([self._touch_pt(0, cx, cy, PFLAG_DOWN)])
                        time.sleep(0.025)
                        self._inject([self._touch_pt(0, cx, cy, PFLAG_UP)])
                        time.sleep(0.05)
                    return {"status": "ok", "method": "touch", "x": cx, "y": cy}
                pyautogui.doubleClick(cx, cy)
                return {"status": "ok", "method": "pointer", "x": cx, "y": cy}

            if act == "long_press":
                hold = max(0.3, min(duration_ms / 1000.0, 4.0))
                if native and self._inject([self._touch_pt(0, cx, cy, PFLAG_DOWN)]):
                    time.sleep(hold)
                    self._inject([self._touch_pt(0, cx, cy, PFLAG_UP)])
                    return {"status": "ok", "method": "touch", "x": cx, "y": cy}
                pyautogui.rightClick(cx, cy)
                return {"status": "ok", "method": "pointer", "x": cx, "y": cy}

            if act == "swipe":
                if x2 == 0 and y2 == 0:
                    dist = max(50, int(distance or 400))
                    dx, dy = {"up": (0, -dist), "down": (0, dist), "left": (-dist, 0), "right": (dist, 0)}.get(direction.lower(), (0, -dist))
                    tx, ty = max(5, min(sw - 5, cx + dx)), max(5, min(sh - 5, cy + dy))
                else:
                    tx, ty = int(x2), int(y2)
                steps = max(8, min(25, int(duration_ms / 16)))
                if native and self._inject([self._touch_pt(0, cx, cy, PFLAG_DOWN)]):
                    for i in range(1, steps + 1):
                        self._inject([self._touch_pt(0, cx + int((tx - cx) * i / steps), cy + int((ty - cy) * i / steps), PFLAG_UPDATE)])
                        time.sleep(max(0.008, (duration_ms / 1000.0) / steps))
                    self._inject([self._touch_pt(0, tx, ty, PFLAG_UP)])
                    return {"status": "ok", "method": "touch", "from": [cx, cy], "to": [tx, ty]}
                pyautogui.moveTo(cx, cy)
                pyautogui.dragTo(tx, ty, duration=max(0.15, duration_ms / 1000.0), button="left")
                return {"status": "ok", "method": "pointer", "from": [cx, cy], "to": [tx, ty]}

            if act in ("pinch_in", "pinch_out"):
                s0, s1 = (180, 40) if act == "pinch_in" else (40, 180)
                if native and self._inject([self._touch_pt(0, cx - s0, cy, PFLAG_DOWN), self._touch_pt(1, cx + s0, cy, PFLAG_DOWN)]):
                    for i in range(1, 15):
                        off = int(s0 + (s1 - s0) * i / 14)
                        self._inject([self._touch_pt(0, cx - off, cy, PFLAG_UPDATE), self._touch_pt(1, cx + off, cy, PFLAG_UPDATE)])
                        time.sleep(0.018)
                    self._inject([self._touch_pt(0, cx - s1, cy, PFLAG_UP), self._touch_pt(1, cx + s1, cy, PFLAG_UP)])
                    return {"status": "ok", "method": "touch", "action": act}
                pyautogui.moveTo(cx, cy)
                pyautogui.keyDown("ctrl")
                try:
                    delta = -WHEEL_DELTA if act == "pinch_in" else WHEEL_DELTA
                    for _ in range(3):
                        ctypes.windll.user32.mouse_event(MOUSEEVENTF_WHEEL, 0, 0, delta, 0)
                        time.sleep(0.025)
                finally:
                    pyautogui.keyUp("ctrl")
                return {"status": "ok", "method": "ctrl_wheel", "action": act}

            return {"error": f"Unknown touch action: {action}"}
        except Exception as e:
            return {"error": str(e)}

    # -- Windows Pop-Ups & Dialog Manager --------------------------------------
    def _wtext(self, hwnd: int) -> str:
        u32 = ctypes.windll.user32
        n = u32.GetWindowTextLengthW(hwnd)
        if n <= 0:
            return ""
        buf = ctypes.create_unicode_buffer(n + 1)
        u32.GetWindowTextW(hwnd, buf, n + 1)
        return buf.value

    def _wclass(self, hwnd: int) -> str:
        buf = ctypes.create_unicode_buffer(256)
        ctypes.windll.user32.GetClassNameW(hwnd, buf, 256)
        return buf.value

    def _scan_popups(self) -> list[dict]:
        u32 = ctypes.windll.user32
        popups = []
        own_pid = os.getpid()
        EnumWin = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        EnumChild = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def _inspect_children(phwnd):
            texts, buttons = [], []

            def _ccb(chwnd, _lp):
                if not u32.IsWindowVisible(chwnd):
                    return True
                cls = self._wclass(chwnd).lower()
                txt = self._wtext(chwnd).strip()
                if not txt:
                    return True
                if "button" in cls:
                    buttons.append({"hwnd": chwnd, "label": txt.replace("&", "")})
                elif any(k in cls for k in ("static", "edit", "richedit")):
                    texts.append(txt)
                return True

            cb = EnumChild(_ccb)
            u32.EnumChildWindows(phwnd, cb, 0)
            return texts, buttons

        def _wcb(hwnd, _lp):
            if not u32.IsWindowVisible(hwnd) or u32.IsHungAppWindow(hwnd):
                return True
            pid = wintypes.DWORD()
            u32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value == own_pid:
                return True
            cls = self._wclass(hwnd)
            if cls in ("Progman", "Shell_TrayWnd", "WorkerW", "Windows.UI.Core.CoreWindow"):
                return True
            title = self._wtext(hwnd).strip()
            style = u32.GetWindowLongW(hwnd, GWL_STYLE)
            ex_style = u32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            owner = u32.GetWindow(hwnd, GW_OWNER)
            rect = wintypes.RECT()
            u32.GetWindowRect(hwnd, ctypes.byref(rect))
            w, h = rect.right - rect.left, rect.bottom - rect.top
            if w < 60 or h < 40:
                return True
            if cls == "#32770" or (owner and (style & WS_POPUP)) or ((ex_style & WS_EX_TOPMOST) and title and w < 900 and h < 700):
                texts, buttons = _inspect_children(hwnd)
                if title or texts or buttons:
                    pname = ""
                    try:
                        pname = psutil.Process(pid.value).name()
                    except Exception:
                        pass
                    popups.append({"hwnd": hwnd, "title": title or "(Popup)", "process": pname, "messages": texts[:8], "buttons": buttons})
            return True

        cb = EnumWin(_wcb)
        u32.EnumWindows(cb, 0)
        return popups

    def manage_popups(self, action: str = "list", title_query: str = "", button_text: str = "", hwnd: int = 0) -> dict:
        try:
            act = action.lower().strip()
            u32 = ctypes.windll.user32
            if act == "dismiss_notifications":
                self.run_powershell("[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null; 'ok'")
                return {"status": "ok"}

            popups = self._scan_popups()
            if act == "list":
                return {"count": len(popups), "popups": popups}

            if hwnd:
                targets = [p for p in popups if p["hwnd"] == int(hwnd)]
            elif title_query.lower().strip() == "all":
                targets = popups
            elif title_query.strip():
                tq = title_query.lower().strip()
                targets = [p for p in popups if tq in p["title"].lower() or tq in p["process"].lower() or any(tq in m.lower() for m in p["messages"])]
            else:
                targets = popups[:1]

            if not targets:
                return {"status": "no_matching_popup", "active_popups": len(popups)}

            if act == "click_button":
                bt = button_text.lower().strip()
                pop = targets[0]
                for b in pop["buttons"]:
                    if bt and (bt == b["label"].lower() or bt in b["label"].lower()):
                        try:
                            u32.SetForegroundWindow(pop["hwnd"])
                        except Exception:
                            pass
                        u32.SendMessageW(b["hwnd"], BM_CLICK, 0, 0)
                        return {"status": "clicked", "popup": pop["title"], "button": b["label"]}
                return {"error": f"Button '{button_text}' not found.", "available_buttons": [b["label"] for b in pop["buttons"]]}

            if act in ("dismiss", "close"):
                for pop in targets:
                    u32.PostMessageW(pop["hwnd"], WM_CLOSE, 0, 0)
                return {"status": "dismissed", "count": len(targets)}

            if act == "focus":
                u32.SetForegroundWindow(targets[0]["hwnd"])
                return {"status": "focused", "popup": targets[0]["title"]}

            return {"error": f"Unknown popup action: {action}"}
        except Exception as e:
            return {"error": str(e)}

    # -- Mouse, Keyboard & Clipboard -------------------------------------------
    def mouse_action(self, action: str, x: int = 0, y: int = 0, clicks: int = 1, scroll_amount: int = 0) -> dict:
        try:
            act = action.lower().strip()
            if act == "position":
                pos = pyautogui.position()
                return {"x": pos.x, "y": pos.y}
            if act == "move":
                pyautogui.moveTo(x, y, duration=0.15)
            elif act == "click":
                pyautogui.click(x, y, clicks=clicks, button="left") if (x or y) else pyautogui.click(clicks=clicks, button="left")
            elif act == "double_click":
                pyautogui.doubleClick(x, y) if (x or y) else pyautogui.doubleClick()
            elif act == "right_click":
                pyautogui.rightClick(x, y) if (x or y) else pyautogui.rightClick()
            elif act == "drag":
                pyautogui.dragTo(x, y, duration=0.3, button="left")
            elif act == "scroll":
                return self.scroll_screen("up" if scroll_amount >= 0 else "down", max(1, abs(scroll_amount) // 100 or 5), x or None, y or None)
            else:
                return {"error": f"Unknown mouse action: {action}"}
            return {"status": "ok", "action": act, "x": x, "y": y}
        except Exception as e:
            return {"error": str(e)}

    def keyboard_action(self, action: str, text: str = "", keys: str = "") -> dict:
        try:
            act = action.lower().strip()
            if act == "type":
                if "\n" in text or len(text) > 40 or any(ord(c) > 127 for c in text):
                    old = pyperclip.paste()
                    pyperclip.copy(text)
                    pyautogui.hotkey("ctrl", "v")
                    time.sleep(0.16)
                    pyperclip.copy(old)
                else:
                    pyautogui.write(text, interval=0.01)
                return {"status": "typed", "length": len(text)}
            if act == "press":
                pyautogui.press(keys.lower().strip())
                return {"status": "pressed", "key": keys}
            if act == "hotkey":
                parts = [k.strip().lower() for k in re.split(r"[+\s,]+", keys) if k.strip()]
                pyautogui.hotkey(*parts)
                return {"status": "hotkey", "keys": parts}
            return {"error": f"Unknown keyboard action: {action}"}
        except Exception as e:
            return {"error": str(e)}

    def clipboard_action(self, action: str, text: str = "") -> dict:
        try:
            act = action.lower().strip()
            if act == "get":
                return {"clipboard": pyperclip.paste()[:6000]}
            if act == "set":
                pyperclip.copy(text)
                return {"status": "copied", "length": len(text)}
            return {"error": f"Unknown clipboard action: {action}"}
        except Exception as e:
            return {"error": str(e)}

    # -- Hardware, Volume, Brightness & Power ----------------------------------
    def _volume_pycaw(self, level: int | None = None, delta: int | None = None, mute: bool | None = None) -> dict:
        import comtypes
        from ctypes import cast, POINTER
        comtypes.CoInitialize()
        try:
            from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
            from comtypes import CLSCTX_ALL
            devices = AudioUtilities.GetSpeakers()
            volume = devices.EndpointVolume if hasattr(devices, "EndpointVolume") else cast(
                devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None), POINTER(IAudioEndpointVolume)
            )
            if delta is not None:
                level = max(0, min(100, round(volume.GetMasterVolumeLevelScalar() * 100) + delta))
            if level is not None:
                volume.SetMasterVolumeLevelScalar(max(0.0, min(1.0, level / 100.0)), None)
                if level > 0 and mute is None:
                    volume.SetMute(0, None)
            if mute is not None:
                volume.SetMute(1 if mute else 0, None)
            return {"volume_percent": round(volume.GetMasterVolumeLevelScalar() * 100), "muted": bool(volume.GetMute())}
        finally:
            comtypes.CoUninitialize()

    def hardware_and_power(self, action: str, value: int = 50) -> dict:
        act = action.lower().strip()
        try:
            if act in ("get_volume", "set_volume", "volume_up", "volume_down", "mute", "unmute"):
                try:
                    if act == "get_volume":
                        return self._volume_pycaw()
                    if act == "set_volume":
                        return self._volume_pycaw(level=max(0, min(100, int(value))))
                    if act == "volume_up":
                        return self._volume_pycaw(delta=abs(int(value)) if value else 10)
                    if act == "volume_down":
                        return self._volume_pycaw(delta=-(abs(int(value)) if value else 10))
                    return self._volume_pycaw(mute=(act == "mute"))
                except Exception:
                    if act == "set_volume":
                        lvl = max(0, min(100, int(value)))
                        pyautogui.press("volumedown", presses=50, interval=0.0)
                        if lvl > 0:
                            pyautogui.press("volumeup", presses=round(lvl / 2), interval=0.0)
                        return {"volume_percent": lvl, "method": "hid_fallback"}
                    if act == "volume_up":
                        pyautogui.press("volumeup", presses=max(1, round((value or 10) / 2)), interval=0.0)
                    elif act == "volume_down":
                        pyautogui.press("volumedown", presses=max(1, round((value or 10) / 2)), interval=0.0)
                    else:
                        pyautogui.press("volumemute")
                    return {"status": "ok_fallback", "action": act}

            if act == "media_play_pause":
                pyautogui.press("playpause")
            elif act == "media_next":
                pyautogui.press("nexttrack")
            elif act == "media_prev":
                pyautogui.press("prevtrack")
            elif act == "get_brightness":
                import screen_brightness_control as sbc
                return {"brightness_percent": sbc.get_brightness()}
            elif act == "set_brightness":
                lvl = max(0, min(100, int(value)))
                try:
                    import screen_brightness_control as sbc
                    sbc.set_brightness(lvl)
                    return {"brightness_percent": lvl}
                except Exception:
                    return self.run_powershell(f"(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods).WmiSetBrightness(1,{lvl})")
            elif act == "empty_recycle_bin":
                return self.run_powershell("Clear-RecycleBin -Force -ErrorAction SilentlyContinue; 'Emptied'")
            elif act == "lock":
                ctypes.windll.user32.LockWorkStation()
            elif act == "sleep":
                subprocess.Popen(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"])
            elif act == "shutdown":
                subprocess.run(["shutdown", "/s", "/t", "5"], check=False)
                return {"status": "shutdown_in_5s"}
            elif act == "restart":
                subprocess.run(["shutdown", "/r", "/t", "5"], check=False)
                return {"status": "restart_in_5s"}
            elif act == "cancel_shutdown":
                subprocess.run(["shutdown", "/a"], check=False)
            else:
                return {"error": f"Unknown action: {action}"}
            return {"status": "ok", "action": act}
        except Exception as e:
            return {"error": str(e)}

    # -- Screen Vision & Web ---------------------------------------------------
    @staticmethod
    def capture_screen_jpeg(max_width: int = 1280, quality: int = 70) -> tuple[bytes, tuple[int, int]]:
        with mss.mss() as sct:
            mon = sct.monitors[1] if len(sct.monitors) > 1 else sct.monitors[0]
            raw = sct.grab(mon)
            img = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")
            orig = img.size
            if img.width > max_width:
                img = img.resize((max_width, int(img.height * (max_width / float(img.width)))), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            img.save(buf, format="JPEG", quality=quality)
            return buf.getvalue(), orig

    def see_screen(self) -> dict:
        try:
            jpeg, size = self.capture_screen_jpeg(1280, 72)
            self.core.enqueue_video_frame(jpeg)
            aw = ""
            try:
                w = gw.getActiveWindow()
                aw = w.title if w else ""
            except Exception:
                pass
            return {"status": "frame_sent", "screen_resolution": list(size), "active_window": aw}
        except Exception as e:
            return {"error": str(e)}

    def web_search(self, query: str, max_results: int = 5) -> dict:
        try:
            url = "https://html.duckduckgo.com/html/?" + urllib.parse.urlencode({"q": query})
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                html = resp.read().decode("utf-8", errors="replace")
            p = _DDGParser()
            p.feed(html)
            return {"query": query, "results": p.results[: max(1, min(max_results, 10))]}
        except Exception as e:
            return {"error": str(e)}

    def fetch_webpage(self, url: str) -> dict:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
            clean = re.sub(r"(?is)<(script|style).*?>.*?</\1>", " ", raw)
            clean = re.sub(r"\s+", " ", re.sub(r"(?s)<[^>]+>", " ", clean)).strip()
            return {"url": url, "text": clean[:6000]}
        except Exception as e:
            return {"error": str(e)}


def fnmatch_match(name: str, pattern: str) -> bool:
    import fnmatch
    return fnmatch.fnmatch(name.lower(), pattern.lower())


# ==============================================================================
#  GEMINI LIVE TOOL DECLARATIONS
# ==============================================================================
TOOL_DECLARATIONS = [
    types.FunctionDeclaration(
        name="remember_memory",
        description="Save or update a permanent memory in ULTRON's neural store.",
        parameters_json_schema={
            "type": "object",
            "properties": {
                "key": {"type": "string"},
                "content": {"type": "string"},
                "category": {"type": "string", "enum": ["identity", "preference", "fact", "task", "project", "note", "general"]},
            },
            "required": ["key", "content"],
        },
    ),
    types.FunctionDeclaration(
        name="recall_memory",
        description="Search saved memories by keyword or category.",
        parameters_json_schema={"type": "object", "properties": {"query": {"type": "string"}, "category": {"type": "string"}}},
    ),
    types.FunctionDeclaration(
        name="forget_memory",
        description="Delete a saved memory by key or ID.",
        parameters_json_schema={"type": "object", "properties": {"key_or_id": {"type": "string"}}, "required": ["key_or_id"]},
    ),
    types.FunctionDeclaration(
        name="control_ultron_feature",
        description="Control ULTRON's own live features: change_voice, live_vision, echo_guard, mic_mute, listening_mode, hud_window, clear_log, reconnect, shutdown_assistant.",
        parameters_json_schema={
            "type": "object",
            "properties": {
                "feature": {"type": "string", "enum": ["change_voice", "live_vision", "echo_guard", "mic_mute", "listening_mode", "hud_window", "clear_log", "reconnect", "shutdown_assistant"]},
                "value": {"type": "string"},
            },
            "required": ["feature"],
        },
    ),
    types.FunctionDeclaration(
        name="file_operations",
        description="Complete Windows file/folder/code manager: create, write, append, edit_replace, read, rename, locate (PC-wide), search, list, mkdir, copy, move, delete, info, zip, unzip, open, run, close.",
        parameters_json_schema={
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["create", "write", "append", "edit_replace", "read", "rename", "locate", "search", "list", "mkdir", "copy", "move", "delete", "info", "zip", "unzip", "open", "run", "close"]},
                "path": {"type": "string"}, "content": {"type": "string"}, "destination": {"type": "string"},
                "new_name": {"type": "string"}, "old_text": {"type": "string"}, "new_text": {"type": "string"},
                "pattern": {"type": "string"}, "args": {"type": "string"}, "editor": {"type": "string"},
                "start_line": {"type": "integer"}, "end_line": {"type": "integer"},
                "permanent": {"type": "boolean"}, "background": {"type": "boolean"}, "limit": {"type": "integer"},
            },
            "required": ["action"],
        },
    ),
    types.FunctionDeclaration(
        name="list_installed_apps",
        description="List installed Windows applications.",
        parameters_json_schema={"type": "object", "properties": {"query": {"type": "string"}, "refresh": {"type": "boolean"}, "limit": {"type": "integer"}}},
    ),
    types.FunctionDeclaration(
        name="check_app_installed",
        description="Check whether an app is installed or not installed on this Windows PC.",
        parameters_json_schema={"type": "object", "properties": {"app_name": {"type": "string"}}, "required": ["app_name"]},
    ),
    types.FunctionDeclaration(
        name="open_target",
        description="Safely launch an installed app, URL, ms-settings URI, file, or folder without error popups.",
        parameters_json_schema={"type": "object", "properties": {"target": {"type": "string"}, "args": {"type": "string"}}, "required": ["target"]},
    ),
    types.FunctionDeclaration(
        name="scroll_screen",
        description="Scroll active window/screen vertically, horizontally, by page, or top/bottom.",
        parameters_json_schema={
            "type": "object",
            "properties": {
                "direction": {"type": "string", "enum": ["up", "down", "left", "right", "page_up", "page_down", "top", "bottom"]},
                "amount": {"type": "integer"}, "x": {"type": "integer"}, "y": {"type": "integer"},
            },
            "required": ["direction"],
        },
    ),
    types.FunctionDeclaration(
        name="touch_action",
        description="Perform Windows touch gestures: tap, double_tap, long_press, swipe, pinch_in, pinch_out.",
        parameters_json_schema={
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["tap", "double_tap", "long_press", "swipe", "pinch_in", "pinch_out"]},
                "x": {"type": "integer"}, "y": {"type": "integer"}, "x2": {"type": "integer"}, "y2": {"type": "integer"},
                "direction": {"type": "string", "enum": ["up", "down", "left", "right"]}, "distance": {"type": "integer"}, "duration_ms": {"type": "integer"},
            },
            "required": ["action"],
        },
    ),
    types.FunctionDeclaration(
        name="manage_popups",
        description="Detect, read, click buttons on, or dismiss Windows popups, dialogs, and toast notifications.",
        parameters_json_schema={
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["list", "click_button", "dismiss", "close", "focus", "dismiss_notifications"]},
                "title_query": {"type": "string"}, "button_text": {"type": "string"}, "hwnd": {"type": "integer"},
            },
            "required": ["action"],
        },
    ),
    types.FunctionDeclaration(
        name="get_system_telemetry",
        description="Get instant exact Windows PC specs & health: exact processor_name, RAM, Disks, Battery, Network, IP, Uptime, Active Window, GPU, Wi-Fi.",
        parameters_json_schema={"type": "object", "properties": {"detailed": {"type": "boolean"}}},
    ),
    types.FunctionDeclaration(
        name="list_processes",
        description="List running processes sorted by CPU or memory.",
        parameters_json_schema={"type": "object", "properties": {"filter_name": {"type": "string"}, "sort_by": {"type": "string", "enum": ["memory", "cpu"]}, "limit": {"type": "integer"}}},
    ),
    types.FunctionDeclaration(
        name="kill_process",
        description="Terminate a running process by PID or name.",
        parameters_json_schema={"type": "object", "properties": {"target": {"type": "string"}}, "required": ["target"]},
    ),
    types.FunctionDeclaration(
        name="run_powershell",
        description="Execute any Windows PowerShell command.",
        parameters_json_schema={"type": "object", "properties": {"command": {"type": "string"}, "timeout": {"type": "integer"}}, "required": ["command"]},
    ),
    types.FunctionDeclaration(
        name="run_cmd",
        description="Execute any Windows CMD command.",
        parameters_json_schema={"type": "object", "properties": {"command": {"type": "string"}, "timeout": {"type": "integer"}}, "required": ["command"]},
    ),
    types.FunctionDeclaration(
        name="manage_windows",
        description="List, focus, minimize, maximize, restore, close, or move/resize open windows.",
        parameters_json_schema={
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["list", "focus", "minimize", "maximize", "restore", "close", "move_resize"]},
                "title_query": {"type": "string"}, "x": {"type": "integer"}, "y": {"type": "integer"}, "width": {"type": "integer"}, "height": {"type": "integer"},
            },
            "required": ["action"],
        },
    ),
    types.FunctionDeclaration(
        name="mouse_action",
        description="Control mouse: move, click, double_click, right_click, drag, scroll, position.",
        parameters_json_schema={
            "type": "object",
            "properties": {"action": {"type": "string", "enum": ["move", "click", "double_click", "right_click", "drag", "scroll", "position"]}, "x": {"type": "integer"}, "y": {"type": "integer"}, "clicks": {"type": "integer"}, "scroll_amount": {"type": "integer"}},
            "required": ["action"],
        },
    ),
    types.FunctionDeclaration(
        name="keyboard_action",
        description="Type text/code cleanly, press keys, or trigger hotkeys.",
        parameters_json_schema={
            "type": "object",
            "properties": {"action": {"type": "string", "enum": ["type", "press", "hotkey"]}, "text": {"type": "string"}, "keys": {"type": "string"}},
            "required": ["action"],
        },
    ),
    types.FunctionDeclaration(
        name="clipboard_action",
        description="Read or write Windows clipboard.",
        parameters_json_schema={"type": "object", "properties": {"action": {"type": "string", "enum": ["get", "set"]}, "text": {"type": "string"}}, "required": ["action"]},
    ),
    types.FunctionDeclaration(
        name="hardware_and_power",
        description="Control volume, mute, media, brightness, recycle bin, lock, sleep, shutdown, restart.",
        parameters_json_schema={
            "type": "object",
            "properties": {
                "action": {"type": "string", "enum": ["get_volume", "set_volume", "volume_up", "volume_down", "mute", "unmute", "media_play_pause", "media_next", "media_prev", "get_brightness", "set_brightness", "empty_recycle_bin", "lock", "sleep", "shutdown", "restart", "cancel_shutdown"]},
                "value": {"type": "integer"},
            },
            "required": ["action"],
        },
    ),
    types.FunctionDeclaration(name="see_screen", description="Capture current screen for live visual inspection.", parameters_json_schema={"type": "object", "properties": {}}),
    types.FunctionDeclaration(name="web_search", description="Search live internet.", parameters_json_schema={"type": "object", "properties": {"query": {"type": "string"}, "max_results": {"type": "integer"}}, "required": ["query"]}),
    types.FunctionDeclaration(name="fetch_webpage", description="Fetch readable text of a URL.", parameters_json_schema={"type": "object", "properties": {"url": {"type": "string"}}, "required": ["url"]}),
]


# ==============================================================================
#  FULL-DUPLEX AUDIO ENGINE
# ==============================================================================
class AudioEngine:
    def __init__(self, loop_getter):
        self._loop_getter = loop_getter
        self.mic_queue: asyncio.Queue | None = None
        self.out_buffer = deque()
        self.out_lock = threading.Lock()

        self.mic_muted = False
        self.standby = False
        self.echo_guard = os.getenv("ULTRON_ECHO_GUARD", "true").lower() == "true"
        self.is_speaking = False
        self._last_speak_end_t = 0.0
        self._preroll = deque(maxlen=3)
        self._voice_hangover_t = 0.0

        self.in_rms = 0.0
        self.out_rms = 0.0
        self.running = False
        self._last_mic_cb_t = 0.0
        self._in_stream = None
        self._out_stream = None

    def start(self, mic_queue: asyncio.Queue):
        self.mic_queue = mic_queue
        self.running = True
        self._open_streams()

    def _open_streams(self):
        self._close_streams()
        self._last_mic_cb_t = time.time()
        self._in_stream = sd.RawInputStream(
            samplerate=INPUT_SAMPLE_RATE, blocksize=INPUT_BLOCK_SIZE,
            channels=CHANNELS, dtype="int16", callback=self._on_mic_audio,
        )
        self._out_stream = sd.RawOutputStream(
            samplerate=OUTPUT_SAMPLE_RATE, blocksize=1024,
            channels=CHANNELS, dtype="int16", callback=self._on_speaker_audio,
        )
        self._in_stream.start()
        self._out_stream.start()

    def _close_streams(self):
        for s in (self._in_stream, self._out_stream):
            if s:
                try:
                    s.stop()
                    s.close()
                except Exception:
                    pass
        self._in_stream = None
        self._out_stream = None

    def ensure_healthy(self) -> bool:
        if not self.running:
            return False
        if time.time() - self._last_mic_cb_t > 4.5:
            try:
                self._open_streams()
                return True
            except Exception:
                return False
        return False

    def stop(self):
        self.running = False
        self._close_streams()

    def _on_mic_audio(self, indata, frames, time_info, status):
        now = time.time()
        self._last_mic_cb_t = now
        if not self.running:
            return
        raw_bytes = bytes(indata)
        samples = np.frombuffer(raw_bytes, dtype=np.int16)
        rms_raw = float(np.sqrt(np.mean(samples.astype(np.float32) ** 2))) / 32768.0
        self.in_rms = min(1.0, rms_raw * 5.0)

        if self.mic_muted:
            return
        if self.echo_guard and (self.is_speaking or (now - self._last_speak_end_t < 0.25)):
            self._preroll.clear()
            return

        if rms_raw > 0.0055:
            self._voice_hangover_t = now + 0.70
        if now > self._voice_hangover_t:
            self._preroll.append(raw_bytes)
            return

        to_send = list(self._preroll) + [raw_bytes]
        self._preroll.clear()

        loop = self._loop_getter()
        if loop and self.mic_queue is not None and not loop.is_closed():
            def _put():
                for chunk in to_send:
                    if self.mic_queue.qsize() > 24:
                        try:
                            self.mic_queue.get_nowait()
                        except asyncio.QueueEmpty:
                            pass
                    self.mic_queue.put_nowait(chunk)
            try:
                loop.call_soon_threadsafe(_put)
            except RuntimeError:
                pass

    def _on_speaker_audio(self, outdata, frames, time_info, status):
        needed = frames * 2
        chunk = bytearray()
        with self.out_lock:
            while len(chunk) < needed and self.out_buffer:
                head = self.out_buffer[0]
                take = needed - len(chunk)
                if len(head) <= take:
                    chunk.extend(head)
                    self.out_buffer.popleft()
                else:
                    chunk.extend(head[:take])
                    self.out_buffer[0] = head[take:]

        if not chunk:
            if self.is_speaking:
                self._last_speak_end_t = time.time()
            outdata[:] = b"\x00" * needed
            self.is_speaking = False
            self.out_rms *= 0.72
            return

        self.is_speaking = True
        if len(chunk) < needed:
            chunk.extend(b"\x00" * (needed - len(chunk)))
        raw_out = bytes(chunk)
        outdata[:] = raw_out
        samples = np.frombuffer(raw_out, dtype=np.int16)
        self.out_rms = min(1.0, (float(np.sqrt(np.mean(samples.astype(np.float32) ** 2))) / 32768.0) * 4.5)

    def has_pending_audio(self) -> bool:
        with self.out_lock:
            return bool(self.out_buffer) or self.is_speaking

    def enqueue_output(self, pcm_bytes: bytes):
        with self.out_lock:
            self.out_buffer.append(pcm_bytes)

    def clear_output(self):
        with self.out_lock:
            self.out_buffer.clear()
        self.is_speaking = False
        self._last_speak_end_t = time.time()
        self.out_rms = 0.0


# ==============================================================================
#  ULTRON LIVE ASYNC CORE
# ==============================================================================
class UltronCore:
    def __init__(self, api_key: str, ui_callback):
        self.api_key = api_key
        self.ui_callback = ui_callback
        self.loop: asyncio.AbstractEventLoop | None = None
        self.stop_event = threading.Event()
        self.reconnect_flag = False

        self.memory = MemoryManager()
        self.audio = AudioEngine(lambda: self.loop)
        self.commander = WindowsCommander(self, self.memory)

        self.mic_queue: asyncio.Queue | None = None
        self.video_queue: asyncio.Queue | None = None
        self.text_queue: asyncio.Queue | None = None

        self.live_vision_enabled = False
        self.status_text = "INITIALIZING"
        self.active_model = MODEL_ID
        self.voice_name = DEFAULT_VOICE if DEFAULT_VOICE in AVAILABLE_VOICES else "Charon"

        self._resumption_handle: str | None = None
        self._pending_reconnect = False
        self._post_reconnect_prompt: str | None = None
        self._pending_exit = False
        self._greeted = False
        self._model_candidates: list[str] = []
        self._tool_tasks: set[asyncio.Task] = set()
        self._thread: threading.Thread | None = None

    def emit(self, event_type: str, payload=None):
        self.ui_callback(event_type, payload)

    def start(self):
        self._thread = threading.Thread(target=self._run_thread, daemon=True)
        self._thread.start()

    def stop(self):
        self.stop_event.set()
        self.audio.stop()

    def trigger_reconnect(self):
        self._resumption_handle = None
        self.reconnect_flag = True

    def schedule_voice_reconnect(self, new_voice: str, announce: bool = True):
        self._pending_reconnect = True
        if announce:
            self._post_reconnect_prompt = f"[SYSTEM]: Voice core switched to {new_voice}. Briefly confirm to {USER_NAME}."

    def schedule_exit(self):
        self._pending_exit = True

    def send_text_command(self, text: str):
        if self.loop and self.text_queue and not self.loop.is_closed():
            self.loop.call_soon_threadsafe(self.text_queue.put_nowait, text)

    def enqueue_video_frame(self, jpeg_bytes: bytes):
        if self.loop and self.video_queue and not self.loop.is_closed():
            self.loop.call_soon_threadsafe(self.video_queue.put_nowait, jpeg_bytes)

    def set_live_vision(self, enabled: bool):
        self.live_vision_enabled = enabled
        self.emit("vision_state", enabled)
        self.emit("log", ("SYS", f"Live Vision {'ENABLED (1 FPS)' if enabled else 'DISABLED'}."))

    def set_standby(self, standby: bool):
        self.audio.standby = standby
        self.emit("standby_state", standby)
        self.set_status("STANDBY" if standby else "ONLINE // LISTENING")

    def set_status(self, text: str):
        self.status_text = text
        self.emit("status", text)

    def _run_thread(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        try:
            self.loop.run_until_complete(self._main_loop())
        finally:
            self.audio.stop()
            self.loop.close()

    def _flush_queues(self):
        for q in (self.mic_queue, self.video_queue):
            if q:
                while not q.empty():
                    try:
                        q.get_nowait()
                    except asyncio.QueueEmpty:
                        break

    def _discover_live_models(self, client: genai.Client) -> list[str]:
        candidates = [self.active_model] + [m for m in FALLBACK_LIVE_MODELS if m != self.active_model]
        try:
            for m in client.models.list():
                actions = getattr(m, "supported_actions", None) or []
                name = (m.name or "").replace("models/", "")
                if ("bidiGenerateContent" in actions or "live" in name.lower()) and name not in candidates:
                    candidates.append(name)
        except Exception:
            pass
        return candidates

    def _build_config(self) -> types.LiveConnectConfig:
        kwargs = {
            "response_modalities": [types.Modality.AUDIO],
            "speech_config": types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=self.voice_name)
                )
            ),
            "system_instruction": types.Content(parts=[types.Part(text=build_system_instruction(self.memory, self.voice_name))]),
            "tools": [types.Tool(function_declarations=TOOL_DECLARATIONS)],
            "input_audio_transcription": types.AudioTranscriptionConfig(),
            "output_audio_transcription": types.AudioTranscriptionConfig(),
        }
        try:
            if self._resumption_handle:
                kwargs["session_resumption"] = types.SessionResumptionConfig(handle=self._resumption_handle)
            kwargs["context_window_compression"] = types.ContextWindowCompressionConfig(sliding_window=types.SlidingWindow())
        except Exception:
            pass
        return types.LiveConnectConfig(**kwargs)

    async def _main_loop(self):
        self.mic_queue = asyncio.Queue()
        self.video_queue = asyncio.Queue()
        self.text_queue = asyncio.Queue()

        try:
            self.audio.start(self.mic_queue)
        except Exception as e:
            self.emit("log", ("ERR", f"Audio init failed: {e}"))
            self.set_status("AUDIO ERROR")
            return

        client = genai.Client(api_key=self.api_key, http_options={"api_version": "v1beta"})
        backoff = 1.5
        model_idx = 0

        while not self.stop_event.is_set():
            self.reconnect_flag = False
            self._pending_reconnect = False
            self._flush_queues()
            self.set_status("CONNECTING...")
            try:
                config = self._build_config()
                async with client.aio.live.connect(model=self.active_model, config=config) as session:
                    backoff = 1.5
                    role_label = "DEV: AYAN" if IS_DEVELOPER else f"USER: {USER_NAME}"
                    self.emit("model_active", self.active_model)
                    self.set_status("ONLINE // LISTENING" if not self.audio.standby else "STANDBY")
                    self.emit("log", ("SYS", f"Online [{self.active_model}] | {role_label} | Voice: {self.voice_name} | Memories: {self.memory.count()}"))
                    self.emit("memory_updated", self.memory.count())

                    if self._post_reconnect_prompt:
                        p = self._post_reconnect_prompt
                        self._post_reconnect_prompt = None
                        await asyncio.wait_for(session.send_realtime_input(text=p), timeout=8.0)
                    elif not self._greeted:
                        self._greeted = True
                        greet_msg = (
                            "[SYSTEM]: You just booted online. Briefly greet your creator and developer Ayan in one crisp sentence and confirm you are ready."
                            if IS_DEVELOPER
                            else f"[SYSTEM]: You just booted online. Briefly greet {USER_NAME} warmly by name in one crisp sentence and ask how you can help."
                        )
                        await asyncio.wait_for(session.send_realtime_input(text=greet_msg), timeout=8.0)

                    tasks = [
                        asyncio.create_task(self._mic_sender(session)),
                        asyncio.create_task(self._video_sender(session)),
                        asyncio.create_task(self._text_sender(session)),
                        asyncio.create_task(self._vision_and_audio_watchdog()),
                        asyncio.create_task(self._receiver(session)),
                    ]
                    done, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                    for t in pending:
                        t.cancel()
                    for t in list(self._tool_tasks):
                        t.cancel()
                    self._tool_tasks.clear()
                    await asyncio.gather(*pending, return_exceptions=True)
                    for t in done:
                        exc = t.exception()
                        if exc and not isinstance(exc, asyncio.CancelledError):
                            raise exc
            except Exception as e:
                if self.stop_event.is_set():
                    break
                self.audio.clear_output()
                err_str = str(e)
                self._resumption_handle = None

                if any(k in err_str.lower() for k in ("not found", "not supported", "404", "invalid model")):
                    if not self._model_candidates:
                        self._model_candidates = await asyncio.to_thread(self._discover_live_models, client)
                    model_idx += 1
                    if model_idx < len(self._model_candidates):
                        nxt = self._model_candidates[model_idx]
                        self.emit("log", ("SYS", f"Model '{self.active_model}' unavailable; switching to '{nxt}'..."))
                        self.active_model = nxt
                        save_env_setting("ULTRON_MODEL", nxt)
                        continue

                if "1008" in err_str or "already connected" in err_str.lower():
                    backoff = max(backoff, 3.0)

                self.emit("log", ("ERR", f"Session reset: {err_str[:160]}"))
                self.set_status(f"RECONNECTING ({int(backoff)}s)...")
                await asyncio.sleep(backoff)
                backoff = min(backoff * 1.5, 12.0)

    async def _mic_sender(self, session):
        last_send_t = time.time()
        while not self.stop_event.is_set() and not self.reconnect_flag:
            try:
                chunk = await asyncio.wait_for(self.mic_queue.get(), timeout=4.0)
                await asyncio.wait_for(
                    session.send_realtime_input(audio=types.Blob(data=chunk, mime_type=f"audio/pcm;rate={INPUT_SAMPLE_RATE}")),
                    timeout=8.0,
                )
                last_send_t = time.time()
            except asyncio.TimeoutError:
                if time.time() - last_send_t >= 12.0:
                    await asyncio.wait_for(
                        session.send_realtime_input(audio=types.Blob(data=b"\x00" * 640, mime_type=f"audio/pcm;rate={INPUT_SAMPLE_RATE}")),
                        timeout=8.0,
                    )
                    last_send_t = time.time()

    async def _video_sender(self, session):
        while not self.stop_event.is_set() and not self.reconnect_flag:
            frame = await self.video_queue.get()
            await asyncio.wait_for(
                session.send_realtime_input(video=types.Blob(data=frame, mime_type="image/jpeg")),
                timeout=8.0,
            )

    async def _text_sender(self, session):
        while not self.stop_event.is_set() and not self.reconnect_flag:
            text = await self.text_queue.get()
            self.emit("log", ("YOU", text))
            await asyncio.wait_for(session.send_realtime_input(text=text), timeout=8.0)

    async def _vision_and_audio_watchdog(self):
        while not self.stop_event.is_set() and not self.reconnect_flag:
            if self.audio.ensure_healthy():
                self.emit("log", ("SYS", "Audio stream recovered automatically."))
            if self.live_vision_enabled:
                try:
                    jpeg, _ = await asyncio.to_thread(self.commander.capture_screen_jpeg, 1024, 65)
                    if self.video_queue.qsize() < 2:
                        await self.video_queue.put(jpeg)
                except Exception:
                    pass
            await asyncio.sleep(1.0)

    async def _wait_audio_drain(self, max_wait: float = 2.5):
        t0 = time.time()
        while self.audio.has_pending_audio() and (time.time() - t0 < max_wait):
            await asyncio.sleep(0.08)

    async def _receiver(self, session):
        user_buf, model_buf = [], []

        while not self.stop_event.is_set() and not self.reconnect_flag:
            received_any = False
            async for msg in session.receive():
                received_any = True
                if self.stop_event.is_set() or self.reconnect_flag:
                    return

                if getattr(msg, "go_away", None):
                    self.emit("log", ("SYS", "Server go_away received; refreshing session..."))
                    self._pending_reconnect = True

                if getattr(msg, "session_resumption_update", None):
                    upd = msg.session_resumption_update
                    if getattr(upd, "resumable", False) and getattr(upd, "new_handle", None):
                        self._resumption_handle = upd.new_handle

                if getattr(msg, "tool_call", None) and msg.tool_call.function_calls:
                    task = asyncio.create_task(self._dispatch_tools(session, msg.tool_call.function_calls))
                    self._tool_tasks.add(task)
                    task.add_done_callback(self._tool_tasks.discard)

                sc = getattr(msg, "server_content", None)
                if not sc:
                    continue

                if getattr(sc, "interrupted", False):
                    self.audio.clear_output()
                    if model_buf:
                        self.emit("log", ("ULTRON", "".join(model_buf).strip() + " [interrupted]"))
                        model_buf.clear()
                    self.set_status("ONLINE // LISTENING")
                    continue

                in_tr = getattr(sc, "input_transcription", None)
                if in_tr and getattr(in_tr, "text", None):
                    user_buf.append(in_tr.text)

                out_tr = getattr(sc, "output_transcription", None)
                if out_tr and getattr(out_tr, "text", None):
                    model_buf.append(out_tr.text)

                mt = getattr(sc, "model_turn", None)
                if mt and getattr(mt, "parts", None):
                    if user_buf:
                        self.emit("log", ("YOU", "".join(user_buf).strip()))
                        user_buf.clear()
                    self.set_status("SPEAKING")
                    for part in mt.parts:
                        inline = getattr(part, "inline_data", None)
                        if inline and getattr(inline, "data", None):
                            self.audio.enqueue_output(inline.data)

                if getattr(sc, "turn_complete", False):
                    if user_buf:
                        self.emit("log", ("YOU", "".join(user_buf).strip()))
                        user_buf.clear()
                    if model_buf:
                        self.emit("log", ("ULTRON", "".join(model_buf).strip()))
                        model_buf.clear()

                    if self._pending_exit:
                        await self._wait_audio_drain()
                        self.emit("exit_app", None)
                        return

                    if self._pending_reconnect:
                        await self._wait_audio_drain()
                        self._resumption_handle = None
                        self.reconnect_flag = True
                        return

                    self.set_status("STANDBY" if self.audio.standby else "ONLINE // LISTENING")

            if not received_any:
                break
            await asyncio.sleep(0.02)

    async def _dispatch_tools(self, session, function_calls):
        self.set_status("EXECUTING")
        responses = []
        for fc in function_calls:
            name = fc.name
            args = dict(fc.args or {})
            self.emit("log", ("TOOL", f"{name}({json.dumps(args, ensure_ascii=False)[:140]})"))
            fn = getattr(self.commander, name, None)
            if fn is None:
                result = {"error": f"Unknown tool: {name}"}
            else:
                try:
                    result = await asyncio.wait_for(asyncio.to_thread(fn, **args), timeout=40.0)
                except asyncio.TimeoutError:
                    result = {"error": f"Tool '{name}' timed out after 40s."}
                except Exception as e:
                    result = {"error": str(e)}
            responses.append(types.FunctionResponse(id=fc.id, name=name, response={"result": result}))

        if self.stop_event.is_set() or self.reconnect_flag:
            return
        try:
            await asyncio.wait_for(session.send_tool_response(function_responses=responses), timeout=10.0)
        except Exception as e:
            self.emit("log", ("ERR", f"Tool response error: {e}"))
            self.reconnect_flag = True


# ==============================================================================
#  STREAMLINED ULTRON HUD
# ==============================================================================
BG_DARK = "#06070B"
BG_PANEL = "#0C0F17"
BG_INPUT = "#121724"
CRIMSON = "#FF1E38"
CRIMSON_DIM = "#6E0E1C"
CRIMSON_GLOW = "#FF5468"
CYAN_ACCENT = "#00E5FF"
TEXT_MAIN = "#E8ECF5"
TEXT_MUTED = "#7D89A3"
AMBER = "#FFB300"


class UltronHUD:
    def __init__(self, root: tk.Tk, api_key: str):
        self.root = root
        role_title = "DEVELOPER: AYAN" if IS_DEVELOPER else f"OPERATOR: {USER_NAME.upper()}"
        self.root.title(f"U.L.T.R.O.N // {role_title}")
        self.root.geometry("1060x680")
        self.root.minsize(880, 560)
        self.root.configure(bg=BG_DARK)

        self.ui_queue = queue.Queue()
        self.core = UltronCore(api_key, lambda t, p: self.ui_queue.put((t, p)))

        self._phase = 0.0
        self._smooth_energy = 0.0
        self._reactor_items = {}
        self._canvas_size = (0, 0)

        self._build_ui(role_title)
        self.core.start()
        threading.Thread(target=self._telemetry_worker, daemon=True).start()

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self.root.after(66, self._tick_ui)

    def _build_ui(self, role_title: str):
        hdr = tk.Frame(self.root, bg=BG_PANEL, height=46)
        hdr.pack(fill="x", padx=10, pady=(10, 6))
        hdr.pack_propagate(False)

        tk.Label(hdr, text="◆ U.L.T.R.O.N", font=("Consolas", 16, "bold"), fg=CRIMSON, bg=BG_PANEL).pack(side="left", padx=(12, 8))
        tk.Label(hdr, text=role_title, font=("Consolas", 9, "bold"), fg=TEXT_MUTED, bg=BG_PANEL).pack(side="left")

        self.status_badge = tk.Label(hdr, text="INITIALIZING", font=("Consolas", 9, "bold"), fg=BG_DARK, bg=AMBER, padx=10, pady=2)
        self.status_badge.pack(side="right", padx=12)

        self.model_lbl = tk.Label(hdr, text=self.core.active_model.upper(), font=("Consolas", 9, "bold"), fg=CYAN_ACCENT, bg=BG_PANEL)
        self.model_lbl.pack(side="right", padx=10)

        self.mem_badge = tk.Label(hdr, text=f"MEM: {self.core.memory.count()}", font=("Consolas", 9, "bold"), fg=CRIMSON_GLOW, bg=BG_PANEL)
        self.mem_badge.pack(side="right", padx=8)

        mid = tk.Frame(self.root, bg=BG_DARK)
        mid.pack(fill="both", expand=True, padx=10, pady=2)

        left = tk.Frame(mid, bg=BG_PANEL, highlightbackground=CRIMSON_DIM, highlightthickness=1)
        left.pack(side="left", fill="both", expand=True, padx=(0, 8))
        self.canvas = tk.Canvas(left, bg=BG_DARK, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=4, pady=4)
        self.canvas.bind("<Configure>", lambda _e: self._init_reactor_items())

        right = tk.Frame(mid, bg=BG_PANEL, width=310, highlightbackground=CRIMSON_DIM, highlightthickness=1)
        right.pack(side="right", fill="y")
        right.pack_propagate(False)

        tk.Label(right, text="SYSTEM TELEMETRY", font=("Consolas", 10, "bold"), fg=CRIMSON_GLOW, bg=BG_PANEL).pack(anchor="w", padx=12, pady=(10, 4))
        self.tel_lbl = tk.Label(right, text="CPU: --%  |  RAM: --%  |  BAT: --", font=("Consolas", 9, "bold"), fg=TEXT_MAIN, bg=BG_PANEL, anchor="w")
        self.tel_lbl.pack(fill="x", padx=12, pady=2)
        self.net_lbl = tk.Label(right, text="NET: ↑ 0.0 KB/s  ↓ 0.0 KB/s", font=("Consolas", 9), fg=CYAN_ACCENT, bg=BG_PANEL, anchor="w")
        self.net_lbl.pack(fill="x", padx=12, pady=2)
        self.win_lbl = tk.Label(right, text="ACTIVE: --", font=("Consolas", 8), fg=TEXT_MUTED, bg=BG_PANEL, anchor="w", wraplength=286, justify="left")
        self.win_lbl.pack(fill="x", padx=12, pady=(2, 10))

        tk.Label(right, text="CONTROLS", font=("Consolas", 10, "bold"), fg=CRIMSON_GLOW, bg=BG_PANEL).pack(anchor="w", padx=12, pady=(4, 4))
        grid = tk.Frame(right, bg=BG_PANEL)
        grid.pack(fill="x", padx=12)
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        self.btn_mic = self._btn(grid, "MIC: ON", self._toggle_mic, CRIMSON)
        self.btn_mic.grid(row=0, column=0, sticky="ew", padx=(0, 4), pady=3)

        self.btn_vision = self._btn(grid, "VISION: OFF", self._toggle_vision, "#1E2536")
        self.btn_vision.grid(row=0, column=1, sticky="ew", padx=(4, 0), pady=3)

        self.btn_echo = self._btn(grid, f"ECHO GUARD: {'ON' if self.core.audio.echo_guard else 'OFF'}", self._toggle_echo, CRIMSON if self.core.audio.echo_guard else "#1E2536")
        self.btn_echo.grid(row=1, column=0, sticky="ew", padx=(0, 4), pady=3)

        self.btn_standby = self._btn(grid, "MODE: LISTEN", self._toggle_standby, "#1E2536")
        self.btn_standby.grid(row=1, column=1, sticky="ew", padx=(4, 0), pady=3)

        self._btn(grid, "MEMORY VAULT", self._open_memory_vault, "#1A2436").grid(row=2, column=0, sticky="ew", padx=(0, 4), pady=3)
        self._btn(grid, "RECONNECT", self.core.trigger_reconnect, "#1A2436").grid(row=2, column=1, sticky="ew", padx=(4, 0), pady=3)

        vrow = tk.Frame(right, bg=BG_PANEL)
        vrow.pack(fill="x", padx=12, pady=(10, 4))
        tk.Label(vrow, text="VOICE:", font=("Consolas", 9, "bold"), fg=TEXT_MUTED, bg=BG_PANEL).pack(side="left")
        self.voice_var = tk.StringVar(value=self.core.voice_name)
        vm = ttk.Combobox(vrow, textvariable=self.voice_var, values=AVAILABLE_VOICES, state="readonly", width=12)
        vm.pack(side="right")
        vm.bind("<<ComboboxSelected>>", self._on_voice_change)

        bot = tk.Frame(self.root, bg=BG_PANEL, height=205, highlightbackground=CRIMSON_DIM, highlightthickness=1)
        bot.pack(fill="x", padx=10, pady=(4, 10))
        bot.pack_propagate(False)

        self.log_box = tk.Text(bot, bg=BG_DARK, fg=TEXT_MAIN, font=("Consolas", 9), relief="flat", wrap="word", state="disabled", padx=8, pady=6)
        self.log_box.pack(fill="both", expand=True, padx=6, pady=(6, 4))
        for tag, col in (("YOU", CYAN_ACCENT), ("ULTRON", CRIMSON_GLOW), ("TOOL", AMBER), ("SYS", TEXT_MUTED), ("ERR", "#FF4444")):
            self.log_box.tag_config(tag, foreground=col)

        crow = tk.Frame(bot, bg=BG_PANEL)
        crow.pack(fill="x", padx=6, pady=(0, 6))
        tk.Label(crow, text=f"{USER_NAME.upper()} >", font=("Consolas", 10, "bold"), fg=CRIMSON, bg=BG_PANEL).pack(side="left", padx=(4, 6))
        self.cmd_entry = tk.Entry(crow, bg=BG_INPUT, fg=TEXT_MAIN, insertbackground=CRIMSON, font=("Consolas", 10), relief="flat")
        self.cmd_entry.pack(side="left", fill="x", expand=True, ipady=4)
        self.cmd_entry.bind("<Return>", self._on_send_text)
        self._btn(crow, "SEND", self._on_send_text, CRIMSON).pack(side="right", padx=(6, 0))

    def _btn(self, parent, text, cmd, bg):
        return tk.Button(parent, text=text, command=cmd, bg=bg, fg=TEXT_MAIN, activebackground=CRIMSON_GLOW, activeforeground="#FFFFFF", font=("Consolas", 8, "bold"), relief="flat", cursor="hand2", padx=6, pady=6)

    def _init_reactor_items(self):
        c = self.canvas
        w, h = c.winfo_width(), c.winfo_height()
        if w < 50 or h < 50:
            return
        self._canvas_size = (w, h)
        c.delete("all")
        cx, cy = w / 2, h / 2
        br = min(w, h) * 0.25

        arcs1 = [c.create_arc(cx - br, cy - br, cx + br, cy + br, start=0, extent=78, style="arc", outline=CRIMSON_DIM, width=3) for _ in range(3)]
        arcs2 = [c.create_arc(cx - br, cy - br, cx + br, cy + br, start=0, extent=55, style="arc", outline=CRIMSON_GLOW, width=2) for _ in range(4)]
        bars = [c.create_line(cx, cy, cx, cy, fill=CRIMSON_GLOW, width=2) for _ in range(24)]
        ring = c.create_oval(cx - br, cy - br, cx + br, cy + br, outline=CRIMSON_DIM, width=2)
        core = c.create_oval(cx - br * 0.45, cy - br * 0.45, cx + br * 0.45, cy + br * 0.45, fill="#2B060E", outline=CRIMSON_GLOW, width=2)
        title = c.create_text(cx, cy, text="ULTRON", font=("Consolas", 13, "bold"), fill="#FFFFFF")
        footer = c.create_text(cx, h - 18, text="READY", font=("Consolas", 9), fill=TEXT_MUTED)

        self._reactor_items = {"arcs1": arcs1, "arcs2": arcs2, "bars": bars, "ring": ring, "core": core, "title": title, "footer": footer}

    def _draw_reactor(self):
        if not self._reactor_items or self.root.state() == "iconic":
            return
        c = self.canvas
        w, h = self._canvas_size
        cx, cy = w / 2, h / 2
        br = min(w, h) * 0.25

        in_e = self.core.audio.in_rms
        out_e = self.core.audio.out_rms
        self._smooth_energy = self._smooth_energy * 0.65 + max(in_e, out_e) * 0.35
        self._phase += 0.08 + self._smooth_energy * 0.16
        deg = math.degrees(self._phase)

        r1 = br * (1.35 + self._smooth_energy * 0.16)
        col1 = CRIMSON if out_e > 0.05 else CRIMSON_DIM
        for idx, aid in enumerate(self._reactor_items["arcs1"]):
            c.coords(aid, cx - r1, cy - r1, cx + r1, cy + r1)
            c.itemconfig(aid, start=(deg + idx * 120) % 360, outline=col1)

        r2 = br * (1.06 + in_e * 0.18)
        col2 = CYAN_ACCENT if (in_e > out_e and in_e > 0.08) else CRIMSON_GLOW
        for idx, aid in enumerate(self._reactor_items["arcs2"]):
            c.coords(aid, cx - r2, cy - r2, cx + r2, cy + r2)
            c.itemconfig(aid, start=(-deg * 1.4 + idx * 90) % 360, outline=col2)

        bars = self._reactor_items["bars"]
        n_bars = len(bars)
        bcol = CRIMSON_GLOW if out_e >= in_e else CYAN_ACCENT
        r_in = br * 0.72
        for i, bid in enumerate(bars):
            ang = (2 * math.pi * i / n_bars) + self._phase * 0.3
            amp = 0.12 + self._smooth_energy * (0.55 + 0.45 * math.sin(i * 1.7 + self._phase * 3))
            r_out = r_in + br * 0.40 * amp
            ca, sa = math.cos(ang), math.sin(ang)
            c.coords(bid, cx + r_in * ca, cy + r_in * sa, cx + r_out * ca, cy + r_out * sa)
            c.itemconfig(bid, fill=bcol)

        cr = br * (0.46 + self._smooth_energy * 0.20)
        c.coords(self._reactor_items["ring"], cx - cr * 1.25, cy - cr * 1.25, cx + cr * 1.25, cy + cr * 1.25)
        c.coords(self._reactor_items["core"], cx - cr, cy - cr, cx + cr, cy + cr)
        c.itemconfig(self._reactor_items["core"], fill=CRIMSON if self._smooth_energy >= 0.08 else "#2B060E")
        c.itemconfig(self._reactor_items["footer"], text=f"MIC {int(in_e*100):02d}%  //  OUT {int(out_e*100):02d}%  //  VOICE: {self.core.voice_name}  //  {self.core.status_text}")

    def _telemetry_worker(self):
        last_net = psutil.net_io_counters()
        last_t = time.time()
        while not self.core.stop_event.is_set():
            try:
                cpu = psutil.cpu_percent(interval=None)
                ram = psutil.virtual_memory().percent
                bat = psutil.sensors_battery()
                bat_s = f"{bat.percent:.0f}%" if bat else "AC"
                net = psutil.net_io_counters()
                now = time.time()
                dt = max(now - last_t, 0.2)
                up = max(0.0, ((net.bytes_sent - last_net.bytes_sent) / dt) / 1024.0)
                dn = max(0.0, ((net.bytes_recv - last_net.bytes_recv) / dt) / 1024.0)
                last_net, last_t = net, now
                aw = "Desktop"
                try:
                    w = gw.getActiveWindow()
                    if w and w.title:
                        aw = (w.title[:40] + "...") if len(w.title) > 40 else w.title
                except Exception:
                    pass
                self.ui_queue.put(("telemetry", (f"CPU: {cpu:.0f}%  |  RAM: {ram:.0f}%  |  BAT: {bat_s}", f"NET: ↑ {up:.1f} KB/s  ↓ {dn:.1f} KB/s", f"ACTIVE: {aw}")))
            except Exception:
                pass
            time.sleep(1.5)

    def _toggle_mic(self):
        self.core.audio.mic_muted = not self.core.audio.mic_muted
        self._sync_mic(self.core.audio.mic_muted)

    def _sync_mic(self, muted: bool):
        self.btn_mic.config(text="MIC: MUTED" if muted else "MIC: ON", bg="#3B1520" if muted else CRIMSON)

    def _toggle_vision(self):
        self.core.set_live_vision(not self.core.live_vision_enabled)

    def _toggle_echo(self):
        self.core.audio.echo_guard = not self.core.audio.echo_guard
        save_env_setting("ULTRON_ECHO_GUARD", "true" if self.core.audio.echo_guard else "false")
        self._sync_echo(self.core.audio.echo_guard)

    def _sync_echo(self, on: bool):
        self.btn_echo.config(text=f"ECHO GUARD: {'ON' if on else 'OFF'}", bg=CRIMSON if on else "#1E2536")

    def _toggle_standby(self):
        self.core.set_standby(not self.core.audio.standby)

    def _on_voice_change(self, _e=None):
        nv = self.voice_var.get()
        self.core.voice_name = nv
        save_env_setting("ULTRON_VOICE", nv)
        self.core.trigger_reconnect()

    def _on_send_text(self, _e=None):
        txt = self.cmd_entry.get().strip()
        if txt:
            self.cmd_entry.delete(0, "end")
            self.core.send_text_command(txt)

    def _open_memory_vault(self):
        win = tk.Toplevel(self.root)
        win.title("ULTRON // Memory Vault")
        win.geometry("640x400")
        win.configure(bg=BG_DARK)
        lst = tk.Listbox(win, bg=BG_PANEL, fg=TEXT_MAIN, font=("Consolas", 9), selectbackground=CRIMSON_DIM, relief="flat")
        lst.pack(fill="both", expand=True, padx=10, pady=(10, 6))

        def refresh():
            lst.delete(0, "end")
            for m in self.core.memory.recall().get("memories", []):
                lst.insert("end", f"[{m['id']}] ({m['category']}) {m['key']} -> {m['content']}")
            self.mem_badge.config(text=f"MEM: {self.core.memory.count()}")

        def delete_sel():
            sel = lst.curselection()
            if sel:
                self.core.memory.forget(lst.get(sel[0]).split("]")[0].strip("["))
                refresh()

        def add_new():
            k = simpledialog.askstring("New Memory", "Key:", parent=win)
            if k:
                c = simpledialog.askstring("New Memory", f"Content for '{k}':", parent=win)
                if c:
                    self.core.memory.remember(k, c, "general")
                    refresh()

        bar = tk.Frame(win, bg=BG_DARK)
        bar.pack(fill="x", padx=10, pady=(0, 10))
        self._btn(bar, "+ ADD", add_new, CRIMSON).pack(side="left")
        self._btn(bar, "DELETE", delete_sel, "#3B1520").pack(side="left", padx=6)
        self._btn(bar, "REFRESH", refresh, "#1A2436").pack(side="right")
        refresh()

    def append_log(self, tag: str, msg: str):
        ts = datetime.datetime.now().strftime("%H:%M:%S")
        self.log_box.config(state="normal")
        self.log_box.insert("end", f"[{ts}] [{tag}] ", tag)
        self.log_box.insert("end", f"{msg}\n")
        line_count = int(self.log_box.index("end-1c").split(".")[0])
        if line_count > 300:
            self.log_box.delete("1.0", f"{line_count - 300}.0")
        self.log_box.see("end")
        self.log_box.config(state="disabled")

    def _tick_ui(self):
        while not self.ui_queue.empty():
            try:
                et, pl = self.ui_queue.get_nowait()
                if et == "log":
                    self.append_log(*pl)
                elif et == "telemetry":
                    self.tel_lbl.config(text=pl[0])
                    self.net_lbl.config(text=pl[1])
                    self.win_lbl.config(text=pl[2])
                elif et == "status":
                    col = CRIMSON if "SPEAKING" in pl else (CYAN_ACCENT if "ONLINE" in pl else AMBER)
                    self.status_badge.config(text=pl, bg=col)
                elif et == "model_active":
                    self.model_lbl.config(text=str(pl).upper())
                elif et == "vision_state":
                    self.btn_vision.config(text="VISION: LIVE" if pl else "VISION: OFF", bg=CYAN_ACCENT if pl else "#1E2536", fg=BG_DARK if pl else TEXT_MAIN)
                elif et == "standby_state":
                    self.btn_standby.config(text="MODE: STANDBY" if pl else "MODE: LISTEN", bg=AMBER if pl else "#1E2536", fg=BG_DARK if pl else TEXT_MAIN)
                elif et == "mic_state":
                    self._sync_mic(bool(pl))
                elif et == "echo_state":
                    self._sync_echo(bool(pl))
                elif et == "voice_changed":
                    self.voice_var.set(str(pl))
                elif et == "memory_updated":
                    self.mem_badge.config(text=f"MEM: {pl}")
                elif et == "hud_window":
                    if pl == "minimize":
                        self.root.iconify()
                    elif pl == "restore":
                        self.root.deiconify()
                        self.root.lift()
                    elif pl == "topmost_on":
                        self.root.attributes("-topmost", True)
                    elif pl == "topmost_off":
                        self.root.attributes("-topmost", False)
                elif et == "clear_log":
                    self.log_box.config(state="normal")
                    self.log_box.delete("1.0", "end")
                    self.log_box.config(state="disabled")
                elif et == "exit_app":
                    self._on_close()
                    return
            except queue.Empty:
                break

        self._draw_reactor()
        self.root.after(66, self._tick_ui)

    def _on_close(self):
        self.core.stop()
        self.root.destroy()


# ==============================================================================
#  ENTRY POINT
# ==============================================================================
def ensure_config(root: tk.Tk) -> str:
    global USER_NAME, IS_DEVELOPER
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if key:
        return key
    root.withdraw()
    uname = simpledialog.askstring("ULTRON // User Name", "Enter your name (leave 'Ayan' for Developer mode):", initialvalue="Ayan", parent=root)
    if uname and uname.strip():
        USER_NAME = uname.strip()
        IS_DEVELOPER = USER_NAME.lower() == "ayan"
        if IS_DEVELOPER:
            USER_NAME = "Ayan"
    entered = simpledialog.askstring("ULTRON // API Key Required", f"Hello {USER_NAME}! Enter your FREE Google Gemini API Key:", show="*", parent=root)
    if not entered or len(entered.strip()) < 15:
        messagebox.showerror("ULTRON", "Valid GEMINI_API_KEY required. Run setup.py first.")
        sys.exit(1)
    key = entered.strip()
    save_env_setting("GEMINI_API_KEY", key)
    save_env_setting("ULTRON_USER_NAME", USER_NAME)
    save_env_setting("ULTRON_USER_ROLE", "developer" if IS_DEVELOPER else "operator")
    save_env_setting("ULTRON_MODEL", MODEL_ID)
    save_env_setting("ULTRON_VOICE", DEFAULT_VOICE)
    save_env_setting("ULTRON_ECHO_GUARD", "true")
    root.deiconify()
    return key


if __name__ == "__main__":
    root = tk.Tk()
    api_key = ensure_config(root)
    app = UltronHUD(root, api_key)
    root.mainloop()
