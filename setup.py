import os
import sys
import json
import datetime
import platform
import subprocess
from pathlib import Path

REQUIRED_PACKAGES = [
    "google-genai>=1.0.0",
    "sounddevice>=0.4.7",
    "numpy>=1.26.0",
    "psutil>=5.9.8",
    "pyautogui>=0.9.54",
    "pygetwindow>=0.0.9",
    "pyperclip>=1.8.2",
    "mss>=9.0.1",
    "Pillow>=10.2.0",
    "python-dotenv>=1.0.1",
    "pycaw>=20240210",
    "comtypes>=1.4.1",
    "screen-brightness-control>=0.23.0",
    "pywin32>=306",
]

PREFERRED_LIVE_MODELS = [
    "gemini-3.5-live",
    "gemini-2.5-flash-native-audio-preview-12-2025",
    "gemini-live-2.5-flash-preview",
    "gemini-3.8-live",
    "gemini-2.0-flash-live-001",
]

VOICES = {
    "1": ("Charon", "Deep, commanding, tactical (Recommended for ULTRON)"),
    "2": ("Orus", "Firm, authoritative, crisp"),
    "3": ("Fenrir", "Bold, resonant, energetic"),
    "4": ("Kore", "Firm, balanced"),
    "5": ("Puck", "Upbeat, fast"),
    "6": ("Aoede", "Smooth, clear"),
}

BANNER = r"""
========================================================================
   _   _ _     _____ ____   ___  _   _
  | | | | |   |_   _|  _ \ / _ \| \ | |
  | | | | |     | | | |_) | | | |  \| |
  | |_| | |___  | | |  _ <| |_| | |\  |
   \___/|_____| |_| |_| \_\\___/|_| \_|  :: WINDOWS NEURAL SETUP ::
========================================================================
  Creator : Ayan
========================================================================
"""

BASE_DIR = Path(__file__).parent.resolve()
ENV_PATH = BASE_DIR / ".env"
MEMORY_PATH = BASE_DIR / "ultron_memory.json"


def check_environment():
    print(BANNER)
    if sys.version_info < (3, 10):
        print(f"[ERROR] Python 3.10+ is required. Detected: {sys.version}")
        sys.exit(1)

    os_name = platform.system()
    if os_name != "Windows":
        print(f"[WARNING] ULTRON is engineered for Windows 10/11 (detected: {os_name}).\n")
    else:
        print(f"[OK] OS Detected: {platform.platform()} ({platform.machine()})")
        print(f"[OK] Python     : {sys.version.split()[0]}\n")


def install_packages():
    print("[STEP 1/5] Installing / updating required Python libraries...")
    try:
        subprocess.check_call(
            [sys.executable, "-m", "pip", "install", "--upgrade", "pip"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.STDOUT,
        )
    except Exception:
        pass

    failed = []
    for pkg in REQUIRED_PACKAGES:
        print(f"  -> {pkg:<34}", end=" ", flush=True)
        try:
            subprocess.check_call(
                [sys.executable, "-m", "pip", "install", "--upgrade", pkg],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
            )
            print("[OK]")
        except subprocess.CalledProcessError as e:
            print("[FAILED]")
            err_msg = e.stderr.decode(errors="ignore").strip().splitlines()
            failed.append((pkg, err_msg[-1] if err_msg else "Install error"))

    if failed:
        print("\n[WARNING] Some optional packages had issues:")
        for pkg, err in failed:
            print(f"  - {pkg}: {err}")
        print("ULTRON includes native Win32/PowerShell fallbacks so core functions still work.\n")
    else:
        print("[OK] All dependencies installed cleanly.\n")


def load_existing_env() -> dict:
    data = {}
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            data[k.strip()] = v.strip().strip('"').strip("'")
    return data


def configure_user_profile(existing: dict) -> tuple[str, str]:
    print("[STEP 2/5] User & Developer Profile Setup...")
    prev_name = existing.get("ULTRON_USER_NAME", "")
    user_name = ""

    if prev_name:
        keep = input(f"  Found existing user '{prev_name}'. Keep this name? [Y/n]: ").strip().lower()
        if keep in ("", "y", "yes"):
            user_name = prev_name

    if not user_name:
        entered = input("  Enter your name: ").strip()
        user_name = entered if entered else "Ayan"

    if user_name.strip().lower() == "ayan":
        user_name = "Ayan"
        user_role = "developer"
        print("  [OK] Developer Identity Confirmed! Welcome back, Creator Ayan.")
        print("       ULTRON will recognize you as its Creator & Lead Developer.\n")
    else:
        user_role = "operator"
        print(f"  [OK] User Profile Set: '{user_name}' (Creator: Ayan).")
        print(f"       ULTRON will personally serve & assist {user_name} with full loyalty.\n")

    return user_name, user_role


def detect_best_live_model(api_key: str) -> str:
    try:
        from google import genai
        client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})
        models = list(client.models.list())
        print(f"  [OK] API Key verified! Accessible models: {len(models)}")

        live_names = []
        for m in models:
            actions = getattr(m, "supported_actions", None) or []
            name = (m.name or "").replace("models/", "")
            if "bidiGenerateContent" in actions or "live" in name.lower():
                live_names.append(name)

        for pref in PREFERRED_LIVE_MODELS:
            if pref in live_names:
                print(f"  [OK] Selected fastest Live model: {pref}")
                return pref

        if live_names:
            print(f"  [OK] Selected available Live model: {live_names[0]}")
            return live_names[0]
    except Exception as e:
        print(f"  [WARNING] Automatic model probe skipped ({e}).")
    return "gemini-3.5-live"


def configure_api_voice_echo(existing: dict) -> tuple[str, str, str, str]:
    print("[STEP 3/5] Configuring Free Google Gemini API Key, Voice & Audio Guard...")
    print("  Get a FREE API key at: https://aistudio.google.com/apikey\n")

    existing_key = existing.get("GEMINI_API_KEY", "")
    api_key = ""
    if existing_key:
        masked = existing_key[:6] + "..." + existing_key[-4:] if len(existing_key) > 10 else "***"
        choice = input(f"  Found existing GEMINI_API_KEY ({masked}). Keep it? [Y/n]: ").strip().lower()
        if choice in ("", "y", "yes"):
            api_key = existing_key

    while not api_key:
        entered = input("  Paste your Google Gemini API Key: ").strip()
        if len(entered) < 15:
            print("  [!] Invalid key format. Please paste your full Gemini API key.")
            continue
        api_key = entered

    selected_model = detect_best_live_model(api_key)

    print("\n  Select ULTRON Voice Profile (you can also switch anytime by speaking):")
    for k, (name, desc) in VOICES.items():
        print(f"    [{k}] {name:<8} - {desc}")
    v_choice = input("  Choose voice [1-6, default=1 (Charon)]: ").strip() or "1"
    voice_name = VOICES.get(v_choice, VOICES["1"])[0]

    eg_in = input("\n  Enable Echo Guard ? [Y/n]: ").strip().lower()
    echo_guard = "false" if eg_in in ("n", "no") else "true"
    print(f"  [OK] Echo Guard set to: {echo_guard.upper()}\n")

    return api_key, selected_model, voice_name, echo_guard


def sync_memory_file(user_name: str, user_role: str):
    memories = []
    if MEMORY_PATH.exists():
        try:
            loaded = json.loads(MEMORY_PATH.read_text(encoding="utf-8"))
            if isinstance(loaded, list):
                memories = loaded
        except Exception:
            memories = []

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def _upsert(key: str, content: str, category: str = "identity"):
        for item in memories:
            if item.get("key", "").lower() == key.lower():
                item["content"] = content
                item["category"] = category
                item["updated_at"] = now
                return
        next_num = len(memories) + 1
        used_ids = {m.get("id") for m in memories}
        while f"mem_{next_num:04d}" in used_ids:
            next_num += 1
        memories.append({
            "id": f"mem_{next_num:04d}",
            "category": category,
            "key": key,
            "content": content,
            "created_at": now,
            "updated_at": now,
        })

    _upsert(
        "creator_name",
        "Ayan is ULTRON's creator and lead developer.",
        "identity",
    )
    if user_role == "developer":
        _upsert(
            "active_user",
            "Active user is Ayan (Creator & Developer). Serve him with full developer-level depth, loyalty, and precision.",
            "identity",
        )
    else:
        _upsert(
            "active_user",
            f"Active user is {user_name}. Address {user_name} personally by name and serve them loyally and intelligently.",
            "identity",
        )

    MEMORY_PATH.write_text(json.dumps(memories, indent=2, ensure_ascii=False), encoding="utf-8")


def save_configuration(api_key: str, model_id: str, voice_name: str, echo_guard: str, user_name: str, user_role: str):
    env_content = (
        f"GEMINI_API_KEY={api_key}\n"
        f"ULTRON_USER_NAME={user_name}\n"
        f"ULTRON_USER_ROLE={user_role}\n"
        f"ULTRON_MODEL={model_id}\n"
        f"ULTRON_VOICE={voice_name}\n"
        f"ULTRON_ECHO_GUARD={echo_guard}\n"
    )
    ENV_PATH.write_text(env_content, encoding="utf-8")
    sync_memory_file(user_name, user_role)
    print(f"[OK] Saved configuration to {ENV_PATH} & synced {MEMORY_PATH.name}\n")


def verify_audio_devices():
    print("[STEP 4/5] Verifying Windows Microphone & Speaker Devices...")
    try:
        import sounddevice as sd
        default_in = sd.default.device[0]
        default_out = sd.default.device[1]
        devices = sd.query_devices()
        in_name = devices[default_in]["name"] if default_in is not None and default_in >= 0 else "None"
        out_name = devices[default_out]["name"] if default_out is not None and default_out >= 0 else "None"
        print(f"  [OK] Mic Input     : {in_name}")
        print(f"  [OK] Speaker Output: {out_name}\n")
    except Exception as e:
        print(f"  [WARNING] Audio check warning: {e}")
        print("  Ensure a microphone and speakers/headphones are connected in Windows Sound Settings.\n")


def create_launcher(user_name: str, user_role: str):
    print("[STEP 5/5] Generating One-Click Windows Launcher...")
    bat_path = BASE_DIR / "Start_ULTRON.bat"
    bat_content = (
        "@echo off\n"
        "title ULTRON Neural OS Assistant\n"
        f'cd /d "{BASE_DIR}"\n'
        f'"{sys.executable}" "{BASE_DIR / "ultron.py"}"\n'
        "pause\n"
    )
    bat_path.write_text(bat_content, encoding="utf-8")
    print(f"  [OK] Created launcher: {bat_path}")

    try:
        desktop = Path.home() / "Desktop"
        if desktop.exists():
            lnk_path = desktop / "ULTRON.lnk"
            ps_cmd = (
                f'$ws = New-Object -ComObject WScript.Shell; '
                f'$s = $ws.CreateShortcut("{lnk_path}"); '
                f'$s.TargetPath = "{bat_path}"; '
                f'$s.WorkingDirectory = "{BASE_DIR}"; '
                f'$s.IconLocation = "shell32.dll,21"; '
                f'$s.Save()'
            )
            subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps_cmd],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=8,
            )
            if lnk_path.exists():
                print(f"  [OK] Desktop shortcut created: {lnk_path}")
    except Exception:
        pass

    role_tag = "Developer & Creator" if user_role == "developer" else "Operator"
    print("\n========================================================================")
    print(f"  ULTRON SETUP COMPLETE! Active {role_tag}: {user_name}")
    print("  Launch anytime via: python ultron.py  OR double-click Start_ULTRON.bat")
    print("========================================================================")


if __name__ == "__main__":
    check_environment()
    install_packages()
    existing = load_existing_env()
    user_name, user_role = configure_user_profile(existing)
    api_key, model_id, voice_name, echo_guard = configure_api_voice_echo(existing)
    save_configuration(api_key, model_id, voice_name, echo_guard, user_name, user_role)
    verify_audio_devices()
    create_launcher(user_name, user_role)