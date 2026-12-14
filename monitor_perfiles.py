"""
Monitor de Perfiles — Solo Brave (Diseño Minimalista + Burbuja Flotante + Personalización)
- Detecta automáticamente perfiles de Brave desde Local State.
- Identifica ventanas abiertas/minimizadas vía Windows AppUserModelID (sin extensiones ni re-logins).
- Detecta alertas nuevas en Facebook, Messenger, WhatsApp, Instagram y Gmail.
- Al minimizar o cerrar a bandeja, muestra una burbuja flotante arrastrable con contador de notificaciones.
- Pestaña de Personalización: tema claro/oscuro, tamaño de tipografía, color de burbuja y color de notificación.
- Incluye: Favoritos, Alias, Notas, Cerrar ventana, Historial, Ayuda (?), Bandeja + Toast, Ctrl+Alt+P, Auto-inicio y Auto-actualizador.
"""

import ctypes
from ctypes import (
    wintypes,
    POINTER,
    byref,
    sizeof,
    Structure,
    c_void_p,
    c_uint32,
    c_uint16,
    c_ubyte,
    c_int,
    c_wchar,
    c_long,
)
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk
from tkinter import ttk, simpledialog
import urllib.request
import winreg
import winsound
from pathlib import Path

APP_VERSION = "1.1.3"
GITHUB_REPO = "Diegohernan1994/monitor-facebook"

# ---------------------------------------------------------------------------
# Win32 API & COM (AppUserModelID, Window Control, Tray Icon, Global Hotkey)
# ---------------------------------------------------------------------------

LRESULT = ctypes.c_ssize_t
WPARAM = ctypes.c_size_t
LPARAM = ctypes.c_ssize_t


class GUID(Structure):
    _fields_ = [
        ("Data1", c_uint32),
        ("Data2", c_uint16),
        ("Data3", c_uint16),
        ("Data4", c_ubyte * 8),
    ]


class PROPERTYKEY(Structure):
    _fields_ = [("fmtid", GUID), ("pid", c_uint32)]


class PROPVARIANT(Structure):
    _fields_ = [
        ("vt", c_uint16),
        ("r1", c_uint16),
        ("r2", c_uint16),
        ("r3", c_uint16),
        ("val", c_void_p),
        ("val2", c_void_p),
    ]


class POINT(Structure):
    _fields_ = [("x", c_long), ("y", c_long)]


class MSG(Structure):
    _fields_ = [
        ("hwnd", wintypes.HWND),
        ("message", wintypes.UINT),
        ("wParam", WPARAM),
        ("lParam", LPARAM),
        ("time", wintypes.DWORD),
        ("pt", POINT),
    ]


WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, WPARAM, LPARAM)


class WNDCLASSW(Structure):
    _fields_ = [
        ("style", wintypes.UINT),
        ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", c_int),
        ("cbWndExtra", c_int),
        ("hInstance", wintypes.HINSTANCE),
        ("hIcon", wintypes.HICON),
        ("hCursor", wintypes.HICON),
        ("hbrBackground", wintypes.HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR),
    ]


class NOTIFYICONDATAW(Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("hWnd", wintypes.HWND),
        ("uID", wintypes.UINT),
        ("uFlags", wintypes.UINT),
        ("uCallbackMessage", wintypes.UINT),
        ("hIcon", wintypes.HICON),
        ("szTip", c_wchar * 128),
        ("dwState", wintypes.DWORD),
        ("dwStateMask", wintypes.DWORD),
        ("szInfo", c_wchar * 256),
        ("uVersion", wintypes.UINT),
        ("szInfoTitle", c_wchar * 64),
        ("dwInfoFlags", wintypes.DWORD),
        ("guidItem", GUID),
        ("hBalloonIcon", wintypes.HICON),
    ]


IID_IPropertyStore = GUID(
    0x886D8EEB, 0x8CF2, 0x4446, (c_ubyte * 8)(0x8D, 0x02, 0xCD, 0xBA, 0x1D, 0xBD, 0xCF, 0x99)
)
PKEY_AppUserModel_ID = PROPERTYKEY(
    GUID(0x9F4C2855, 0x9F79, 0x4B39, (c_ubyte * 8)(0xA8, 0xD0, 0xE1, 0xD4, 0x2D, 0xE1, 0xD5, 0xF3)),
    5,
)

ole32 = ctypes.windll.ole32
shell32 = ctypes.windll.shell32
user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

ole32.CoInitialize(None)
ole32.CoTaskMemFree.argtypes = [c_void_p]
shell32.SHGetPropertyStoreForWindow.argtypes = [wintypes.HWND, POINTER(GUID), POINTER(c_void_p)]
shell32.SHGetPropertyStoreForWindow.restype = c_long
shell32.Shell_NotifyIconW.argtypes = [wintypes.DWORD, POINTER(NOTIFYICONDATAW)]
shell32.Shell_NotifyIconW.restype = wintypes.BOOL

user32.IsIconic.argtypes = [wintypes.HWND]
user32.IsIconic.restype = wintypes.BOOL
user32.ShowWindow.argtypes = [wintypes.HWND, c_int]
user32.ShowWindow.restype = wintypes.BOOL
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.SetForegroundWindow.restype = wintypes.BOOL
user32.BringWindowToTop.argtypes = [wintypes.HWND]
user32.BringWindowToTop.restype = wintypes.BOOL
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
user32.AttachThreadInput.restype = wintypes.BOOL
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, c_int]
user32.GetWindowTextW.restype = c_int
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsWindowVisible.restype = wintypes.BOOL
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, WPARAM, LPARAM]
user32.PostMessageW.restype = wintypes.BOOL
user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, WPARAM, LPARAM]
user32.DefWindowProcW.restype = LRESULT
user32.RegisterClassW.argtypes = [POINTER(WNDCLASSW)]
user32.RegisterClassW.restype = wintypes.ATOM
user32.CreateWindowExW.argtypes = [
    wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
    c_int, c_int, c_int, c_int,
    wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, c_void_p,
]
user32.CreateWindowExW.restype = wintypes.HWND
user32.DestroyWindow.argtypes = [wintypes.HWND]
user32.DestroyWindow.restype = wintypes.BOOL
user32.RegisterHotKey.argtypes = [wintypes.HWND, c_int, wintypes.UINT, wintypes.UINT]
user32.RegisterHotKey.restype = wintypes.BOOL
user32.UnregisterHotKey.argtypes = [wintypes.HWND, c_int]
user32.UnregisterHotKey.restype = wintypes.BOOL
user32.LoadIconW.argtypes = [wintypes.HINSTANCE, c_void_p]
user32.LoadIconW.restype = wintypes.HICON
user32.CreatePopupMenu.restype = wintypes.HMENU
user32.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR]
user32.AppendMenuW.restype = wintypes.BOOL
user32.TrackPopupMenu.argtypes = [
    wintypes.HMENU, wintypes.UINT, c_int, c_int, c_int, wintypes.HWND, c_void_p
]
user32.TrackPopupMenu.restype = c_int
user32.DestroyMenu.argtypes = [wintypes.HMENU]
user32.DestroyMenu.restype = wintypes.BOOL
user32.GetCursorPos.argtypes = [POINTER(POINT)]
user32.GetCursorPos.restype = wintypes.BOOL
user32.GetMessageW.argtypes = [POINTER(MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
user32.GetMessageW.restype = wintypes.BOOL
user32.TranslateMessage.argtypes = [POINTER(MSG)]
user32.DispatchMessageW.argtypes = [POINTER(MSG)]
user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
user32.FindWindowW.restype = wintypes.HWND
user32.SetWindowPos.argtypes = [
    wintypes.HWND, wintypes.HWND, c_int, c_int, c_int, c_int, wintypes.UINT
]
user32.SetWindowPos.restype = wintypes.BOOL
kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
kernel32.GetModuleHandleW.restype = wintypes.HMODULE
kernel32.CreateMutexW.argtypes = [c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
kernel32.CreateMutexW.restype = wintypes.HANDLE
kernel32.GetLastError.restype = wintypes.DWORD

HWND_TOPMOST = ctypes.c_void_p(-1)
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040

ERROR_ALREADY_EXISTS = 183
SINGLE_INSTANCE_MUTEX = "Local\\MonitorPerfilesBrave_SingleInstance_v1"
TRAY_WINDOW_CLASS = "MonitorPerfilesTrayWindow_v1"
WM_SHOW_EXISTING = 0x0400 + 25

SW_RESTORE = 9
SW_MINIMIZE = 6
SW_SHOW = 5
WM_CLOSE = 0x0010
WM_DESTROY = 0x0002
WM_HOTKEY = 0x0312
WM_USER = 0x0400
WM_TRAYICON = WM_USER + 20
WM_LBUTTONUP = 0x0202
WM_LBUTTONDBLCLK = 0x0203
WM_RBUTTONUP = 0x0205

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_NOREPEAT = 0x4000

NIM_ADD = 0x00000000
NIM_MODIFY = 0x00000001
NIM_DELETE = 0x00000002
NIF_MESSAGE = 0x00000001
NIF_ICON = 0x00000002
NIF_TIP = 0x00000004
NIF_INFO = 0x00000010
NIIF_INFO = 0x00000001
NIIF_NOSOUND = 0x00000010

MF_STRING = 0x00000000
MF_SEPARATOR = 0x00000800
TPM_RETURNCMD = 0x0100
TPM_NONOTIFY = 0x0080
TPM_RIGHTBUTTON = 0x0002

IDI_APPLICATION = 32512
CMD_SHOW = 1001
CMD_EXIT = 1002
HOTKEY_ID = 1


def get_window_aumid(hwnd: int) -> str | None:
    store = c_void_p()
    try:
        hr = shell32.SHGetPropertyStoreForWindow(hwnd, byref(IID_IPropertyStore), byref(store))
        if hr != 0 or not store.value:
            return None
        vtbl_ptr = ctypes.cast(store.value, POINTER(c_void_p))[0]
        vtbl = ctypes.cast(vtbl_ptr, POINTER(c_void_p))
        get_value = ctypes.WINFUNCTYPE(c_long, c_void_p, POINTER(PROPERTYKEY), POINTER(PROPVARIANT))(vtbl[5])
        release = ctypes.WINFUNCTYPE(ctypes.c_ulong, c_void_p)(vtbl[2])
        pv = PROPVARIANT()
        hr2 = get_value(store.value, byref(PKEY_AppUserModel_ID), byref(pv))
        res = None
        if hr2 == 0 and pv.vt == 31 and pv.val:
            res = ctypes.wstring_at(pv.val)
            ole32.CoTaskMemFree(pv.val)
        release(store.value)
        return res
    except Exception:
        return None


def focus_window(hwnd: int) -> None:
    try:
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, SW_RESTORE)
        else:
            user32.ShowWindow(hwnd, SW_SHOW)

        fg = user32.GetForegroundWindow()
        cur_tid = kernel32.GetCurrentThreadId()
        fg_tid = user32.GetWindowThreadProcessId(fg, None) if fg else 0
        tgt_tid = user32.GetWindowThreadProcessId(hwnd, None)

        attached_fg = False
        attached_tgt = False
        if fg_tid and fg_tid != cur_tid:
            attached_fg = bool(user32.AttachThreadInput(cur_tid, fg_tid, True))
        if tgt_tid and tgt_tid != cur_tid:
            attached_tgt = bool(user32.AttachThreadInput(cur_tid, tgt_tid, True))

        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)

        if attached_fg:
            user32.AttachThreadInput(cur_tid, fg_tid, False)
        if attached_tgt:
            user32.AttachThreadInput(cur_tid, tgt_tid, False)
    except Exception:
        pass


def minimize_window(hwnd: int) -> None:
    try:
        user32.ShowWindow(hwnd, SW_MINIMIZE)
    except Exception:
        pass


def close_window(hwnd: int) -> None:
    try:
        user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
    except Exception:
        pass


class TrayAndHotkeyService:
    """Native Windows System Tray icon + Balloon Toast + Global Ctrl+Alt+P hotkey."""

    def __init__(self, on_toggle_show, on_exit):
        self.on_toggle_show = on_toggle_show
        self.on_exit = on_exit
        self.hwnd = None
        self._wndproc_ref = None
        self._ready = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        self._ready.wait(timeout=2.0)

    def _run(self):
        hinst = kernel32.GetModuleHandleW(None)
        cls_name = TRAY_WINDOW_CLASS

        def wndproc(hwnd, msg, wparam, lparam):
            if msg == WM_SHOW_EXISTING:
                self.on_toggle_show(force_show=True)
                return 0
            if msg == WM_HOTKEY and wparam == HOTKEY_ID:
                self.on_toggle_show()
                return 0
            if msg == WM_TRAYICON:
                ev = lparam & 0xFFFF
                if ev in (WM_LBUTTONUP, WM_LBUTTONDBLCLK):
                    self.on_toggle_show(force_show=True)
                    return 0
                if ev == WM_RBUTTONUP:
                    self._show_tray_menu(hwnd)
                    return 0
            if msg == WM_DESTROY:
                user32.PostQuitMessage(0)
                return 0
            return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

        self._wndproc_ref = WNDPROC(wndproc)
        wc = WNDCLASSW()
        wc.lpfnWndProc = self._wndproc_ref
        wc.hInstance = hinst
        wc.lpszClassName = cls_name
        user32.RegisterClassW(byref(wc))

        self.hwnd = user32.CreateWindowExW(
            0, cls_name, "MonitorPerfilesTray", 0, 0, 0, 0, 0, None, None, hinst, None
        )
        if not self.hwnd:
            self._ready.set()
            return

        user32.RegisterHotKey(self.hwnd, HOTKEY_ID, MOD_CONTROL | MOD_ALT | MOD_NOREPEAT, ord("P"))

        nid = NOTIFYICONDATAW()
        nid.cbSize = sizeof(NOTIFYICONDATAW)
        nid.hWnd = self.hwnd
        nid.uID = 1
        nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
        nid.uCallbackMessage = WM_TRAYICON
        nid.hIcon = user32.LoadIconW(None, c_void_p(IDI_APPLICATION))
        nid.szTip = "Perfiles Brave — Monitor (Ctrl+Alt+P)"
        shell32.Shell_NotifyIconW(NIM_ADD, byref(nid))

        self._ready.set()

        msg = MSG()
        while user32.GetMessageW(byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(byref(msg))
            user32.DispatchMessageW(byref(msg))

    def _show_tray_menu(self, hwnd):
        hmenu = user32.CreatePopupMenu()
        user32.AppendMenuW(hmenu, MF_STRING, CMD_SHOW, "Abrir Perfiles  (Ctrl+Alt+P)")
        user32.AppendMenuW(hmenu, MF_SEPARATOR, 0, None)
        user32.AppendMenuW(hmenu, MF_STRING, CMD_EXIT, "Salir")
        pt = POINT()
        user32.GetCursorPos(byref(pt))
        user32.SetForegroundWindow(hwnd)
        cmd = user32.TrackPopupMenu(
            hmenu, TPM_RETURNCMD | TPM_NONOTIFY | TPM_RIGHTBUTTON, pt.x, pt.y, 0, hwnd, None
        )
        user32.DestroyMenu(hmenu)
        if cmd == CMD_SHOW:
            self.on_toggle_show(force_show=True)
        elif cmd == CMD_EXIT:
            self.on_exit()

    def notify(self, title: str, message: str, silent: bool = False):
        if not self.hwnd:
            return
        try:
            nid = NOTIFYICONDATAW()
            nid.cbSize = sizeof(NOTIFYICONDATAW)
            nid.hWnd = self.hwnd
            nid.uID = 1
            nid.uFlags = NIF_INFO
            nid.szInfoTitle = title[:63]
            nid.szInfo = message[:255]
            nid.dwInfoFlags = NIIF_INFO | (NIIF_NOSOUND if silent else 0)
            shell32.Shell_NotifyIconW(NIM_MODIFY, byref(nid))
        except Exception:
            pass

    def stop(self):
        if not self.hwnd:
            return
        try:
            user32.UnregisterHotKey(self.hwnd, HOTKEY_ID)
            nid = NOTIFYICONDATAW()
            nid.cbSize = sizeof(NOTIFYICONDATAW)
            nid.hWnd = self.hwnd
            nid.uID = 1
            shell32.Shell_NotifyIconW(NIM_DELETE, byref(nid))
            user32.PostMessageW(self.hwnd, WM_CLOSE, 0, 0)
        except Exception:
            pass


# ---------------------------------------------------------------------------
# Auto-start with Windows & Start Menu Shortcut
# ---------------------------------------------------------------------------

RUN_REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_REG_NAME = "MonitorPerfiles"


def get_autostart_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{Path(sys.executable).resolve()}"'
    pyw = Path(sys.executable).with_name("pythonw.exe")
    exe = pyw if pyw.exists() else Path(sys.executable)
    return f'"{exe}" "{Path(__file__).resolve()}"'


def is_autostart_enabled() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_REG_PATH, 0, winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, RUN_REG_NAME)
            return True
    except OSError:
        return False


def set_autostart(enabled: bool) -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_REG_PATH, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, RUN_REG_NAME, 0, winreg.REG_SZ, get_autostart_command())
            else:
                try:
                    winreg.DeleteValue(key, RUN_REG_NAME)
                except FileNotFoundError:
                    pass
        return True
    except OSError:
        return False


def ensure_start_menu_shortcut(cfg: dict) -> None:
    try:
        start_programs = Path(os.path.expandvars(r"%APPDATA%\Microsoft\Windows\Start Menu\Programs"))
        if not start_programs.exists():
            return
        lnk_path = start_programs / "Monitor Perfiles.lnk"
        if getattr(sys, "frozen", False):
            target = str(Path(sys.executable).resolve())
            args = ""
            workdir = str(Path(sys.executable).resolve().parent)
        else:
            pyw = Path(sys.executable).with_name("pythonw.exe")
            target = str(pyw if pyw.exists() else Path(sys.executable))
            args = f'"{Path(__file__).resolve()}"'
            workdir = str(Path(__file__).resolve().parent)

        expected_sig = f"{target}|{args}"
        if lnk_path.exists() and cfg.get("start_shortcut_sig") == expected_sig:
            return

        vbs_path = Path(tempfile.gettempdir()) / f"mk_lnk_monitor_{os.getpid()}.vbs"
        esc = lambda s: s.replace('"', '""')
        vbs = (
            'Set ws = CreateObject("WScript.Shell")\r\n'
            f'Set sc = ws.CreateShortcut("{esc(str(lnk_path))}")\r\n'
            f'sc.TargetPath = "{esc(target)}"\r\n'
            f'sc.Arguments = "{esc(args)}"\r\n'
            f'sc.WorkingDirectory = "{esc(workdir)}"\r\n'
            'sc.Description = "Monitor de Perfiles Brave"\r\n'
            'sc.Save\r\n'
        )
        vbs_path.write_text(vbs, encoding="utf-8")
        subprocess.run(
            ["wscript.exe", "//B", "//Nologo", str(vbs_path)],
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5,
        )
        try:
            vbs_path.unlink()
        except Exception:
            pass
        if lnk_path.exists():
            cfg["start_shortcut_sig"] = expected_sig
            save_config(cfg)
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Brave discovery (Brave-only)
# ---------------------------------------------------------------------------

BRAVE_USER_DATA = os.path.expandvars(r"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\User Data")
BRAVE_EXE_CANDIDATES = [
    os.path.expandvars(r"%PROGRAMFILES%\BraveSoftware\Brave-Browser\Application\brave.exe"),
    os.path.expandvars(r"%PROGRAMFILES(X86)%\BraveSoftware\Brave-Browser\Application\brave.exe"),
    os.path.expandvars(r"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\Application\brave.exe"),
]

UNREAD_START_RE = re.compile(r"^\(([\d.,]+)\)\s*")
UNREAD_MAIL_LABEL_RE = re.compile(
    r"\b(?:Recibidos|Inbox|Bandeja de entrada|No le[ií]dos|Unread)\s*\(([\d.,]+)\)",
    re.IGNORECASE,
)
UNREAD_MAIL_APP_TRAIL_RE = re.compile(
    r"\b(Gmail|Outlook|Hotmail|Correo|Mail)\s*\(([\d.,]+)\)",
    re.IGNORECASE,
)
UNREAD_CHAT_TRAIL_RE = re.compile(
    r"\b(WhatsApp|Messenger|Facebook|Marketplace|Instagram|Telegram)\s*\(([\d.,]+)\)",
    re.IGNORECASE,
)
UNREAD_CHAT_NAMED_RE = re.compile(
    r"\(([\d.,]+)\)\s+(Facebook|Messenger|Marketplace|WhatsApp|Instagram|Telegram)\b",
    re.IGNORECASE,
)

MAIL_KEYWORDS = ("gmail", "outlook", "hotmail", "recibidos", "inbox", "bandeja de entrada", "yahoo mail", "proton mail")
CHAT_KEYWORDS = (
    ("messenger", "messenger"),
    ("marketplace", "marketplace"),
    ("facebook", "facebook"),
    ("meta business", "facebook"),
    ("business suite", "facebook"),
    ("whatsapp", "whatsapp"),
    ("instagram", "instagram"),
    ("telegram", "telegram"),
)


def parse_int_count(raw: str) -> int:
    digits = re.sub(r"[^\d]", "", raw)
    return int(digits) if digits else 0


def detect_mail_app_key(low_title: str) -> str:
    if "gmail" in low_title:
        return "gmail"
    if "outlook" in low_title or "hotmail" in low_title:
        return "outlook"
    return "mail"


def detect_chat_app_key(low_title: str) -> str | None:
    for kw, app_key in CHAT_KEYWORDS:
        if kw in low_title:
            return app_key
    return None


def extract_unread_info(title: str) -> tuple[int, str, str]:
    """Return (count, kind, app_key). Only matches real mail/chat apps to prevent false alerts."""
    t = title.strip()
    low = t.lower()

    # 1. Mail apps: "Recibidos (6.068)", "Inbox (2,037)", "Gmail (3)", "(3) Gmail"
    m_mail = UNREAD_MAIL_LABEL_RE.search(t)
    if m_mail:
        return parse_int_count(m_mail.group(1)), "mail", detect_mail_app_key(low)

    m_mail_trail = UNREAD_MAIL_APP_TRAIL_RE.search(t)
    if m_mail_trail:
        return parse_int_count(m_mail_trail.group(2)), "mail", detect_mail_app_key(low)

    m_start = UNREAD_START_RE.search(t)
    if m_start:
        cnt = parse_int_count(m_start.group(1))
        if any(kw in low for kw in MAIL_KEYWORDS):
            return cnt, "mail", detect_mail_app_key(low)
        chat_app = detect_chat_app_key(low)
        if chat_app:
            return cnt, "chat", chat_app
        # Unknown app like "(2026) Documento de trabajo" -> ignore to avoid false alerts
        return 0, "none", "other"

    # 2. Chat apps with trailing or inline count: "WhatsApp (2)", "Fer - (2) Facebook"
    m_chat_trail = UNREAD_CHAT_TRAIL_RE.search(t)
    if m_chat_trail:
        return parse_int_count(m_chat_trail.group(2)), "chat", m_chat_trail.group(1).lower()

    m_chat_named = UNREAD_CHAT_NAMED_RE.search(t)
    if m_chat_named:
        return parse_int_count(m_chat_named.group(1)), "chat", m_chat_named.group(2).lower()

    # Known app open with 0 unread (still return accurate app_key for tab isolation)
    if any(kw in low for kw in MAIL_KEYWORDS):
        return 0, "mail", detect_mail_app_key(low)
    chat_app = detect_chat_app_key(low)
    if chat_app:
        return 0, "chat", chat_app
    return 0, "none", "other"


def find_brave_exe() -> str | None:
    for path in BRAVE_EXE_CANDIDATES:
        if os.path.exists(path):
            return path
    return None


def norm_profile_key(s: str) -> str:
    return re.sub(r"\s+", "", s).lower()


def load_brave_profiles() -> dict[str, dict]:
    profiles: dict[str, dict] = {}
    ls_path = os.path.join(BRAVE_USER_DATA, "Local State")
    if not os.path.exists(ls_path):
        return profiles
    try:
        with open(ls_path, "r", encoding="utf-8", errors="ignore") as f:
            data = json.load(f)
        cache = data.get("profile", {}).get("info_cache", {})
        for dir_name, info in cache.items():
            display_name = (
                info.get("name")
                or info.get("shortcut_name")
                or info.get("gaia_name")
                or dir_name
            )
            norm = norm_profile_key(dir_name)
            profiles[norm] = {
                "dir_name": dir_name,
                "norm_dir": norm,
                "display_name": display_name,
                "user_name": info.get("user_name", ""),
            }
    except Exception:
        pass
    return profiles


def parse_brave_aumid(aumid: str | None) -> str:
    norm_dir = "default"
    if aumid:
        m = re.search(r"(Profile\s*\d+|Default)$", aumid, re.IGNORECASE)
        if m:
            norm_dir = norm_profile_key(m.group(1))
        else:
            parts = aumid.split(".")
            if len(parts) >= 3 and parts[-1].lower() not in ("brave", "userdata"):
                norm_dir = norm_profile_key(parts[-1])
    return norm_dir


def clean_brave_title(title: str) -> str:
    suffix = " - Brave"
    if title.endswith(suffix):
        return title[: -len(suffix)]
    return title


def scan_brave_windows() -> list[dict]:
    results: list[dict] = []
    cb_type = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

    def enum_cb(hwnd, _lparam):
        if user32.IsWindowVisible(hwnd):
            buf = ctypes.create_unicode_buffer(512)
            length = user32.GetWindowTextW(hwnd, buf, 512)
            if length > 0:
                title = buf.value
                if title.endswith("- Brave"):
                    aumid = get_window_aumid(hwnd)
                    norm_dir = parse_brave_aumid(aumid)
                    clean_t = clean_brave_title(title)
                    cnt, kind, app_key = extract_unread_info(clean_t)
                    results.append(
                        {
                            "hwnd": int(hwnd),
                            "norm_dir": norm_dir,
                            "raw_title": title,
                            "clean_title": clean_t,
                            "unread": cnt,
                            "unread_kind": kind,
                            "app_key": app_key,
                            "minimized": bool(user32.IsIconic(hwnd)),
                        }
                    )
        return True

    user32.EnumWindows(cb_type(enum_cb), 0)
    return results


# ---------------------------------------------------------------------------
# Local config & GitHub Releases Auto-Updater
# ---------------------------------------------------------------------------

if getattr(sys, "frozen", False):
    APP_DIR = Path(sys.executable).resolve().parent
else:
    APP_DIR = Path(__file__).resolve().parent

CONFIG_DIR = Path(os.path.expandvars(r"%APPDATA%\MonitorPerfiles"))
try:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    CONFIG_FILE = CONFIG_DIR / "monitor_config.json"
except Exception:
    CONFIG_FILE = APP_DIR / "monitor_config.json"

DEFAULT_APPEARANCE = {
    "theme": "dark",          # "dark" | "light"
    "font_size": "normal",    # "small" | "normal" | "large"
    "bubble_color": "#16181c",
    "alert_color": "#ef4444",
}

BUBBLE_SWATCHES = [
    ("Oscuro", "#16181c"),
    ("Azul", "#2563eb"),
    ("Naranja", "#ea580c"),
    ("Verde", "#16a34a"),
    ("Violeta", "#7c3aed"),
    ("Blanco", "#ffffff"),
]

ALERT_SWATCHES = [
    ("Rojo", "#ef4444"),
    ("Naranja", "#f97316"),
    ("Ámbar", "#eab308"),
    ("Verde", "#22c55e"),
    ("Azul", "#3b82f6"),
    ("Fucsia", "#ec4899"),
]

FONT_OFFSETS = {"small": -1, "normal": 0, "large": 2}


def hex_to_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    if len(h) != 6:
        return (24, 25, 28)
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def is_light_color(hex_color: str) -> bool:
    r, g, b = hex_to_rgb(hex_color)
    luminance = 0.299 * r + 0.587 * g + 0.114 * b
    return luminance > 165


def mix_hex(c1: str, c2: str, t: float) -> str:
    r1, g1, b1 = hex_to_rgb(c1)
    r2, g2, b2 = hex_to_rgb(c2)
    r = int(r1 + (r2 - r1) * t)
    g = int(g1 + (g2 - g1) * t)
    b = int(b1 + (b2 - b1) * t)
    return f"#{r:02x}{g:02x}{b:02x}"


def build_palette(cfg: dict) -> dict:
    mode = cfg.get("theme", "dark")
    alert = cfg.get("alert_color", "#ef4444")
    bubble = cfg.get("bubble_color", "#16181c")
    alert_fg = "#111214" if is_light_color(alert) else "#ffffff"

    if mode == "light":
        bg = "#f8fafc"
        surface = "#e2e8f0"
        surface_hover = "#cbd5e1"
        hairline = "#cbd5e1"
        fg = "#0f172a"
        fg_muted = "#334155"
        pill_active_bg = "#0f172a"
        pill_active_fg = "#ffffff"
        surface_alert = mix_hex(bg, alert, 0.14)
        surface_alert_hover = mix_hex(bg, alert, 0.22)
        scroll_bg = "#cbd5e1"
        scroll_act = "#94a3b8"
        banner_bg = alert
        banner_fg = alert_fg
        alert_sub_fg = fg
    else:
        bg = "#111214"
        surface = "#1c1e22"
        surface_hover = "#272a30"
        hairline = "#2e3138"
        fg = "#ffffff"
        fg_muted = "#e4e4e7"
        pill_active_bg = "#ffffff"
        pill_active_fg = "#111214"
        surface_alert = mix_hex(bg, alert, 0.22)
        surface_alert_hover = mix_hex(bg, alert, 0.32)
        scroll_bg = "#3f424b"
        scroll_act = "#63666f"
        banner_bg = mix_hex("#111214", alert, 0.42)
        banner_fg = "#ffffff"
        alert_sub_fg = "#ffffff"

    return {
        "mode": mode,
        "bg": bg,
        "surface": surface,
        "surface_hover": surface_hover,
        "surface_alert": surface_alert,
        "surface_alert_hover": surface_alert_hover,
        "hairline": hairline,
        "fg": fg,
        "fg_muted": fg_muted,
        "pill_active_bg": pill_active_bg,
        "pill_active_fg": pill_active_fg,
        "pill_idle_bg": surface,
        "pill_idle_fg": fg,
        "dot_open": "#22c55e",
        "dot_closed": "#71717a",
        "alert": alert,
        "alert_fg": alert_fg,
        "banner_bg": banner_bg,
        "banner_fg": banner_fg,
        "alert_sub_fg": alert_sub_fg,
        "bubble": bubble,
        "bubble_fg": "#111214" if is_light_color(bubble) else "#ffffff",
        "scroll_bg": scroll_bg,
        "scroll_act": scroll_act,
    }


def load_config() -> dict:
    base = {
        "notes": {},
        "aliases": {},
        "favorites": [],
        "sound": True,
        "topmost": True,
        "hide_generic": True,
        "bubble_x": None,
        "bubble_y": None,
        **DEFAULT_APPEARANCE,
    }
    if CONFIG_FILE.exists():
        try:
            loaded = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            base.update(loaded)
        except Exception:
            pass
    return base


def save_config(cfg: dict) -> None:
    try:
        CONFIG_FILE.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass


def parse_semver(tag: str) -> tuple[int, ...]:
    nums = [int(x) for x in re.findall(r"\d+", tag or "")]
    return tuple(nums) if nums else (0,)


def check_latest_release() -> dict | None:
    url = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"MonitorPerfiles/{APP_VERSION}",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=6) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="ignore"))
        tag = str(data.get("tag_name") or "").strip()
        if not tag or parse_semver(tag) <= parse_semver(APP_VERSION):
            return None
        assets = data.get("assets") or []
        chosen = None
        for a in assets:
            if str(a.get("name") or "").lower() == "monitorperfiles.exe":
                chosen = a
                break
        if not chosen:
            for a in assets:
                if str(a.get("name") or "").lower().endswith(".exe"):
                    chosen = a
                    break
        if not chosen or not chosen.get("browser_download_url"):
            return None
        digest_raw = str(chosen.get("digest") or "").strip()
        expected_sha256 = ""
        if digest_raw.lower().startswith("sha256:"):
            expected_sha256 = digest_raw.split(":", 1)[1].strip().lower()
        return {
            "version": tag,
            "url": chosen["browser_download_url"],
            "name": chosen.get("name", "MonitorPerfiles.exe"),
            "sha256": expected_sha256,
        }
    except Exception:
        return None


def download_update_file(url: str, dest: Path, expected_sha256: str = "") -> tuple[bool, str]:
    if not expected_sha256 or len(expected_sha256) != 64:
        return False, "El Release no incluye firma SHA-256 verificable"
    req = urllib.request.Request(url, headers={"User-Agent": f"MonitorPerfiles/{APP_VERSION}"})
    hasher = hashlib.sha256()
    try:
        with urllib.request.urlopen(req, timeout=60) as resp, open(dest, "wb") as out:
            while True:
                chunk = resp.read(65536)
                if not chunk:
                    break
                hasher.update(chunk)
                out.write(chunk)
        if not dest.exists() or dest.stat().st_size <= 500_000:
            raise ValueError("Archivo descargado incompleto")
        actual_sha256 = hasher.hexdigest().lower()
        if actual_sha256 != expected_sha256.lower():
            raise ValueError("SHA-256 no coincide")
        return True, actual_sha256
    except Exception as exc:
        try:
            if dest.exists():
                dest.unlink()
        except Exception:
            pass
        return False, str(exc)


def launch_updater_script(new_exe: Path) -> None:
    target_exe = Path(sys.executable).resolve() if getattr(sys, "frozen", False) else (APP_DIR / "MonitorPerfiles.exe")
    bat_path = Path(tempfile.gettempdir()) / f"update_monitor_perfiles_{os.getpid()}.bat"
    script = (
        "@echo off\r\n"
        "timeout /t 2 /nobreak >nul\r\n"
        ":retry\r\n"
        f'move /y "{new_exe}" "{target_exe}" >nul 2>&1\r\n'
        "if errorlevel 1 (\r\n"
        "  timeout /t 1 /nobreak >nul\r\n"
        "  goto retry\r\n"
        ")\r\n"
        f'start "" "{target_exe}"\r\n'
        'del "%~f0"\r\n'
    )
    bat_path.write_text(script, encoding="utf-8")
    subprocess.Popen(
        ["cmd.exe", "/c", str(bat_path)],
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


TRANS_KEY = "#010203"


# ---------------------------------------------------------------------------
# Floating Notification Bubble
# ---------------------------------------------------------------------------

class FloatingBubble:
    SIZE = 62

    def __init__(self, root: tk.Tk, cfg: dict, palette: dict, on_open, on_hide_only_tray, on_exit):
        self.root = root
        self.cfg = cfg
        self.pal = palette
        self.on_open = on_open
        self.on_hide_only_tray = on_hide_only_tray
        self.on_exit = on_exit
        self.alert_count = 0
        self.visible = False

        self.win = tk.Toplevel(root)
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.configure(bg=TRANS_KEY)
        try:
            self.win.attributes("-transparentcolor", TRANS_KEY)
        except Exception:
            pass

        self.canvas = tk.Canvas(
            self.win,
            width=self.SIZE,
            height=self.SIZE,
            bg=TRANS_KEY,
            highlightthickness=0,
            cursor="hand2",
        )
        self.canvas.pack()

        self._set_default_or_clamped_position()

        self._drag_start_x = 0
        self._drag_start_y = 0
        self._win_start_x = 0
        self._win_start_y = 0
        self._dragged = False

        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_motion)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.canvas.bind("<Button-3>", self._on_right_click)

        self.draw()
        self.win.withdraw()

    def _default_pos(self) -> tuple[int, int]:
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        return max(16, sw - self.SIZE - 26), max(16, sh - self.SIZE - 86)

    def _clamp_pos(self, x: int, y: int) -> tuple[int, int]:
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        cx = max(8, min(int(x), sw - self.SIZE - 8))
        cy = max(8, min(int(y), sh - self.SIZE - 48))
        return cx, cy

    def _set_default_or_clamped_position(self):
        bx = self.cfg.get("bubble_x")
        by = self.cfg.get("bubble_y")
        if bx is None or by is None:
            bx, by = self._default_pos()
        else:
            bx, by = self._clamp_pos(bx, by)
        self.win.geometry(f"{self.SIZE}x{self.SIZE}+{bx}+{by}")

    def reset_position(self):
        bx, by = self._default_pos()
        self.cfg["bubble_x"] = bx
        self.cfg["bubble_y"] = by
        save_config(self.cfg)
        self.win.geometry(f"{self.SIZE}x{self.SIZE}+{bx}+{by}")
        if self.visible:
            self.show()

    def apply_palette(self, palette: dict):
        self.pal = palette
        self.draw()

    def draw(self):
        c = self.canvas
        c.delete("all")
        has_alert = self.alert_count > 0

        fill_col = self.pal["bubble"]
        ring_col = self.pal["alert"] if has_alert else ("#0f172a" if is_light_color(fill_col) else "#ffffff")
        c.create_oval(6, 10, 52, 56, fill=fill_col, outline=ring_col, width=2)

        c.create_text(
            29,
            33,
            text="B",
            fill=self.pal["bubble_fg"],
            font=("Segoe UI Semibold", 15),
        )

        # Notification badge ONLY when there are real alerts
        if has_alert:
            txt = str(self.alert_count) if self.alert_count < 100 else "99+"
            c.create_oval(34, 4, 58, 28, fill=self.pal["alert"], outline=self.pal["bg"], width=2)
            c.create_text(
                46,
                16,
                text=txt,
                fill=self.pal["alert_fg"],
                font=("Segoe UI", 8, "bold"),
            )

    def update_counts(self, alert_count: int):
        if alert_count != self.alert_count:
            self.alert_count = alert_count
            self.draw()

    def show(self):
        self._set_default_or_clamped_position()
        self.draw()
        self.win.deiconify()
        self.win.state("normal")
        self.win.lift()
        self.win.attributes("-topmost", True)
        self.win.update_idletasks()
        try:
            hwnd = self.win.winfo_id()
            user32.SetWindowPos(
                hwnd,
                HWND_TOPMOST,
                0,
                0,
                0,
                0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW,
            )
        except Exception:
            pass
        self.visible = True

    def hide(self):
        self.win.withdraw()
        self.visible = False

    def _on_press(self, event):
        self._drag_start_x = event.x_root
        self._drag_start_y = event.y_root
        self._win_start_x = self.win.winfo_x()
        self._win_start_y = self.win.winfo_y()
        self._dragged = False

    def _on_motion(self, event):
        dx = event.x_root - self._drag_start_x
        dy = event.y_root - self._drag_start_y
        if abs(dx) > 4 or abs(dy) > 4:
            self._dragged = True
            nx, ny = self._clamp_pos(self._win_start_x + dx, self._win_start_y + dy)
            self.win.geometry(f"{self.SIZE}x{self.SIZE}+{nx}+{ny}")

    def _on_release(self, _event):
        if self._dragged:
            nx, ny = self._clamp_pos(self.win.winfo_x(), self.win.winfo_y())
            self.cfg["bubble_x"] = nx
            self.cfg["bubble_y"] = ny
            save_config(self.cfg)
        else:
            self.on_open()

    def _on_right_click(self, event):
        menu = tk.Menu(
            self.win,
            tearoff=0,
            bg=self.pal["surface"],
            fg=self.pal["fg"],
            activebackground=self.pal["surface_hover"],
            activeforeground=self.pal["fg"],
            bd=0,
        )
        menu.add_command(label="Abrir Perfiles  (Ctrl+Alt+P)", command=self.on_open)
        menu.add_command(label="Mover a esquina inferior derecha", command=self.reset_position)
        menu.add_command(label="Ocultar burbuja (solo bandeja)", command=self.on_hide_only_tray)
        menu.add_separator()
        menu.add_command(label="Salir", command=self.on_exit)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()


# ---------------------------------------------------------------------------
# Main Application
# ---------------------------------------------------------------------------

class ProfileMonitorApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.cfg = load_config()
        self.pal = build_palette(self.cfg)

        self.root.title("Perfiles · Brave")
        self.root.geometry("415x630")
        self.root.minsize(370, 460)
        self.root.configure(bg=self.pal["bg"])

        self.profiles_cache = load_brave_profiles()
        self.last_count_map: dict[tuple[str, str], int] = {}
        self.baseline_map: dict[tuple[str, str], int] = {}
        self.pending_delta: dict[tuple[str, str], int] = {}
        self.alert_history: list[dict] = []
        self.last_render_signature = None
        self.placeholder_active = True
        self.is_hidden = False
        self._suppress_unmap = False
        self.pending_update: dict | None = None
        self.updating_now = False

        self.var_status = tk.StringVar(value="Abiertos")
        self.var_search = tk.StringVar(value="")
        self.var_sound = tk.BooleanVar(value=bool(self.cfg.get("sound", True)))
        self.var_topmost = tk.BooleanVar(value=bool(self.cfg.get("topmost", True)))
        self.var_hide_generic = tk.BooleanVar(value=bool(self.cfg.get("hide_generic", True)))
        self.var_autostart = tk.BooleanVar(value=is_autostart_enabled())

        self.root.attributes("-topmost", self.var_topmost.get())
        self.root.protocol("WM_DELETE_WINDOW", self.quit_app)
        self.root.bind("<Unmap>", self._on_root_unmap)

        self.bubble = FloatingBubble(
            root=self.root,
            cfg=self.cfg,
            palette=self.pal,
            on_open=lambda: self.toggle_visibility(force_show=True),
            on_hide_only_tray=lambda: self.bubble.hide(),
            on_exit=self.quit_app,
        )

        self.tray = TrayAndHotkeyService(
            on_toggle_show=lambda force_show=False: self.root.after(0, lambda: self.toggle_visibility(force_show)),
            on_exit=lambda: self.root.after(0, self.quit_app),
        )

        self._style_scrollbar()
        self._build_ui()
        self.poll_loop()
        threading.Thread(target=lambda: ensure_start_menu_shortcut(self.cfg), daemon=True).start()
        self.root.after(3000, self.check_updates_async)

    def f(self, base_size: int, weight: str = "") -> tuple:
        off = FONT_OFFSETS.get(self.cfg.get("font_size", "normal"), 0)
        sz = max(7, base_size + off)
        if weight == "semibold":
            return ("Segoe UI Semibold", sz)
        if weight == "bold":
            return ("Segoe UI", sz, "bold")
        return ("Segoe UI", sz)

    def _on_root_unmap(self, event):
        if event.widget is self.root and not self._suppress_unmap:
            self.root.after(60, self._check_minimized_to_bubble)

    def _check_minimized_to_bubble(self):
        if self._suppress_unmap or self.is_hidden:
            return
        try:
            st = self.root.state()
            frame_hex = self.root.wm_frame()
            iconic_win = bool(user32.IsIconic(int(frame_hex, 16))) if frame_hex else False
            if st == "iconic" or iconic_win:
                self.minimize_to_bubble(show_bubble=True)
        except Exception:
            pass

    def _style_scrollbar(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure(
            "Minimal.Vertical.TScrollbar",
            gripcount=0,
            background=self.pal["scroll_bg"],
            darkcolor=self.pal["bg"],
            lightcolor=self.pal["bg"],
            troughcolor=self.pal["bg"],
            bordercolor=self.pal["bg"],
            arrowcolor=self.pal["bg"],
            width=6,
        )
        style.map("Minimal.Vertical.TScrollbar", background=[("active", self.pal["scroll_act"])])

    def _build_ui(self):
        p = self.pal

        # Header
        hdr = tk.Frame(self.root, bg=p["bg"], padx=16, pady=14)
        hdr.pack(fill="x")
        self.hdr_frame = hdr

        self.lbl_title = tk.Label(hdr, text="Perfiles Brave", font=self.f(13, "semibold"), fg=p["fg"], bg=p["bg"])
        self.lbl_title.pack(side="left")

        self.lbl_ver = tk.Label(hdr, text=f"v{APP_VERSION}", font=self.f(8), fg=p["fg_muted"], bg=p["bg"])
        self.lbl_ver.pack(side="left", padx=(6, 0), pady=(4, 0))

        self.lbl_summary = tk.Label(hdr, text="", font=self.f(9), fg=p["fg_muted"], bg=p["bg"])
        self.lbl_summary.pack(side="right", pady=(2, 0))

        # Auto-update banner
        self.update_frame = tk.Frame(self.root, bg="#1d4ed8", padx=16, pady=7)
        self.lbl_update = tk.Label(
            self.update_frame, text="", font=self.f(8, "bold"), fg="#ffffff", bg="#1d4ed8", anchor="w"
        )
        self.lbl_update.pack(side="left", fill="x", expand=True)
        self.btn_update = tk.Button(
            self.update_frame,
            text="Actualizar",
            command=self.start_update,
            bg="#ffffff",
            fg="#111214",
            activebackground="#e4e4e7",
            activeforeground="#111214",
            bd=0,
            padx=9,
            pady=2,
            cursor="hand2",
            font=self.f(8, "bold"),
        )
        self.btn_update.pack(side="right")

        # Alert banner
        self.banner_frame = tk.Frame(self.root, bg=p["banner_bg"], padx=16, pady=6)
        self.lbl_banner = tk.Label(
            self.banner_frame, text="", font=self.f(8, "bold"), fg=p["banner_fg"], bg=p["banner_bg"], anchor="w"
        )
        self.lbl_banner.pack(side="left", fill="x", expand=True)
        self.btn_banner_close = tk.Button(
            self.banner_frame,
            text="×",
            command=self.hide_banner,
            bg=p["banner_bg"],
            fg=p["banner_fg"],
            bd=0,
            activebackground=p["banner_bg"],
            activeforeground=p["banner_fg"],
            cursor="hand2",
            font=self.f(10),
        )
        self.btn_banner_close.pack(side="right")

        # Search bar
        self.search_outer = tk.Frame(self.root, bg=p["bg"], padx=16)
        self.search_outer.pack(fill="x", pady=(0, 10))

        self.search_box = tk.Frame(
            self.search_outer, bg=p["surface"], highlightbackground=p["hairline"], highlightthickness=1
        )
        self.search_box.pack(fill="x")

        self.ent_search = tk.Entry(
            self.search_box,
            bg=p["surface"],
            fg=p["fg_muted"],
            insertbackground=p["fg"],
            bd=0,
            font=self.f(9),
        )
        self.ent_search.insert(0, "Buscar perfil...")
        self.ent_search.bind("<FocusIn>", self._on_search_focus_in)
        self.ent_search.bind("<FocusOut>", self._on_search_focus_out)
        self.ent_search.bind("<KeyRelease>", self._on_search_key)
        self.ent_search.pack(fill="x", padx=10, ipady=6)

        # Tabs row (includes Estilo)
        self.filters_frame = tk.Frame(self.root, bg=p["bg"], padx=16)
        self.filters_frame.pack(fill="x", pady=(0, 10))

        self.status_btns = {}
        for label in ("Alertas", "Abiertos", "Todos", "Historial", "Estilo"):
            b = tk.Button(
                self.filters_frame,
                text=label,
                command=lambda v=label: self.set_status_filter(v),
                font=self.f(8, "bold"),
                bd=0,
                padx=9,
                pady=4,
                cursor="hand2",
                activebackground=p["surface_hover"],
                activeforeground=p["fg"],
            )
            b.pack(side="left", padx=(0, 4))
            self.status_btns[label] = b

        self._style_filters()

        self.div_top = tk.Frame(self.root, bg=p["hairline"], height=1)
        self.div_top.pack(fill="x")

        # Scrollable body
        self.container = tk.Frame(self.root, bg=p["bg"])
        self.container.pack(fill="both", expand=True)

        self.canvas = tk.Canvas(self.container, bg=p["bg"], highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(
            self.container,
            orient="vertical",
            command=self.canvas.yview,
            style="Minimal.Vertical.TScrollbar",
        )
        self.list_frame = tk.Frame(self.canvas, bg=p["bg"])

        self.list_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )
        self.canvas_window = self.canvas.create_window((0, 0), window=self.list_frame, anchor="nw")
        self.canvas.bind(
            "<Configure>",
            lambda e: self.canvas.itemconfig(self.canvas_window, width=e.width),
        )
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y", padx=(0, 2), pady=4)
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)

        # Footer
        self.div_bot = tk.Frame(self.root, bg=p["hairline"], height=1)
        self.div_bot.pack(fill="x")
        self.footer = tk.Frame(self.root, bg=p["bg"], padx=12, pady=7)
        self.footer.pack(fill="x")

        self.btn_pin = self._make_footer_toggle(self.footer, "Fijo", self.toggle_topmost)
        self.btn_pin.pack(side="left", padx=(0, 5))

        self.btn_sound = self._make_footer_toggle(self.footer, "Sonido", self.toggle_sound)
        self.btn_sound.pack(side="left", padx=(0, 5))

        self.btn_generic = self._make_footer_toggle(self.footer, "Sin vacíos", self.toggle_generic)
        self.btn_generic.pack(side="left", padx=(0, 5))

        self.btn_auto = self._make_footer_toggle(self.footer, "Auto", self.toggle_autostart)
        self.btn_auto.pack(side="left")

        self.btn_help = tk.Button(
            self.footer,
            text="?",
            command=self.open_help_window,
            font=self.f(8, "bold"),
            bg=p["surface"],
            fg=p["fg"],
            activebackground=p["surface_hover"],
            activeforeground=p["fg"],
            bd=0,
            padx=7,
            pady=2,
            cursor="hand2",
        )
        self.btn_help.pack(side="right", padx=(6, 0))

        self.btn_reload = tk.Button(
            self.footer,
            text="Recargar",
            command=self.reload_profiles_disk,
            font=self.f(8),
            bg=p["bg"],
            fg=p["fg"],
            activebackground=p["surface"],
            activeforeground=p["fg"],
            bd=0,
            padx=6,
            pady=2,
            cursor="hand2",
        )
        self.btn_reload.pack(side="right")

        self._style_footer_toggles()

    def apply_appearance(self):
        """Re-apply theme, typography size, bubble color and alert color live."""
        self.pal = build_palette(self.cfg)
        p = self.pal
        self._style_scrollbar()
        self.bubble.apply_palette(p)

        self.root.configure(bg=p["bg"])
        self.hdr_frame.configure(bg=p["bg"])
        self.lbl_title.configure(bg=p["bg"], fg=p["fg"], font=self.f(13, "semibold"))
        self.lbl_ver.configure(bg=p["bg"], fg=p["fg_muted"], font=self.f(8))
        self.lbl_summary.configure(bg=p["bg"], font=self.f(9))

        self.banner_frame.configure(bg=p["banner_bg"])
        self.lbl_banner.configure(bg=p["banner_bg"], fg=p["banner_fg"], font=self.f(8, "bold"))
        self.btn_banner_close.configure(
            bg=p["banner_bg"], fg=p["banner_fg"], activebackground=p["banner_bg"], activeforeground=p["banner_fg"]
        )
        self.lbl_update.configure(font=self.f(8, "bold"))
        self.btn_update.configure(font=self.f(8, "bold"))

        self.search_outer.configure(bg=p["bg"])
        self.search_box.configure(bg=p["surface"], highlightbackground=p["hairline"])
        self.ent_search.configure(
            bg=p["surface"],
            fg=p["fg_muted"] if self.placeholder_active else p["fg"],
            insertbackground=p["fg"],
            font=self.f(9),
        )

        self.filters_frame.configure(bg=p["bg"])
        for b in self.status_btns.values():
            b.configure(font=self.f(8, "bold"), activebackground=p["surface_hover"], activeforeground=p["fg"])
        self._style_filters()

        self.div_top.configure(bg=p["hairline"])
        self.container.configure(bg=p["bg"])
        self.canvas.configure(bg=p["bg"])
        self.list_frame.configure(bg=p["bg"])

        self.div_bot.configure(bg=p["hairline"])
        self.footer.configure(bg=p["bg"])
        for b in (self.btn_pin, self.btn_sound, self.btn_generic, self.btn_auto):
            b.configure(font=self.f(8), activebackground=p["surface_hover"], activeforeground=p["fg"])
        self.btn_help.configure(
            font=self.f(8, "bold"),
            bg=p["surface"],
            fg=p["fg"],
            activebackground=p["surface_hover"],
            activeforeground=p["fg"],
        )
        self.btn_reload.configure(
            font=self.f(8),
            bg=p["bg"],
            fg=p["fg"],
            activebackground=p["surface"],
            activeforeground=p["fg"],
        )
        self._style_footer_toggles()
        self.force_refresh()

    def _make_footer_toggle(self, parent, text, cmd):
        return tk.Button(
            parent,
            text=text,
            command=cmd,
            font=self.f(8),
            bd=0,
            padx=7,
            pady=2,
            cursor="hand2",
            activebackground=self.pal["surface_hover"],
            activeforeground=self.pal["fg"],
        )

    def _style_footer_toggles(self):
        p = self.pal
        pairs = (
            (self.btn_pin, self.var_topmost.get()),
            (self.btn_sound, self.var_sound.get()),
            (self.btn_generic, self.var_hide_generic.get()),
            (self.btn_auto, self.var_autostart.get()),
        )
        for btn, active in pairs:
            btn.configure(
                bg=p["pill_active_bg"] if active else p["surface"],
                fg=p["pill_active_fg"] if active else p["fg"],
            )

    def minimize_to_bubble(self, show_bubble: bool = True):
        self._suppress_unmap = True
        try:
            self.root.withdraw()
            self.is_hidden = True
            if show_bubble:
                self.bubble.show()
        finally:
            self._suppress_unmap = False

    def toggle_visibility(self, force_show: bool = False):
        if force_show or self.is_hidden or not self.root.winfo_viewable():
            self._suppress_unmap = True
            try:
                self.bubble.hide()
                self.root.deiconify()
                self.root.state("normal")
                self.root.update_idletasks()
                self.root.lift()
                self.root.focus_force()
                try:
                    frame_hex = self.root.wm_frame()
                    if frame_hex:
                        focus_window(int(frame_hex, 16))
                except Exception:
                    pass
                self.is_hidden = False
            finally:
                self._suppress_unmap = False
        else:
            self.minimize_to_bubble(show_bubble=True)

    def quit_app(self):
        self.tray.stop()
        try:
            self.bubble.win.destroy()
        except Exception:
            pass
        try:
            self.root.destroy()
        except Exception:
            pass

    def _on_search_focus_in(self, _e):
        if self.placeholder_active:
            self.ent_search.delete(0, "end")
            self.ent_search.configure(fg=self.pal["fg"])
            self.placeholder_active = False

    def _on_search_focus_out(self, _e):
        if not self.ent_search.get().strip():
            self.ent_search.delete(0, "end")
            self.ent_search.insert(0, "Buscar perfil...")
            self.ent_search.configure(fg=self.pal["fg_muted"])
            self.placeholder_active = True
            self.var_search.set("")
            self.force_refresh()

    def _on_search_key(self, _e):
        if not self.placeholder_active:
            self.var_search.set(self.ent_search.get())
            self.force_refresh()

    def _on_mousewheel(self, event):
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

    def _style_filters(self):
        p = self.pal
        cur = self.var_status.get()
        for k, b in self.status_btns.items():
            if k == cur:
                b.configure(bg=p["pill_active_bg"], fg=p["pill_active_fg"])
            else:
                b.configure(bg=p["pill_idle_bg"], fg=p["pill_idle_fg"])

    def set_status_filter(self, val: str):
        self.var_status.set(val)
        self._style_filters()
        self.force_refresh()

    def toggle_topmost(self):
        self.var_topmost.set(not self.var_topmost.get())
        self.root.attributes("-topmost", self.var_topmost.get())
        self.save_prefs()
        self._style_footer_toggles()

    def toggle_sound(self):
        self.var_sound.set(not self.var_sound.get())
        self.save_prefs()
        self._style_footer_toggles()

    def toggle_generic(self):
        self.var_hide_generic.set(not self.var_hide_generic.get())
        self.save_prefs()
        self._style_footer_toggles()
        self.force_refresh()

    def toggle_autostart(self):
        new_val = not self.var_autostart.get()
        if set_autostart(new_val):
            self.var_autostart.set(new_val)
            self._style_footer_toggles()

    def save_prefs(self):
        self.cfg["sound"] = self.var_sound.get()
        self.cfg["topmost"] = self.var_topmost.get()
        self.cfg["hide_generic"] = self.var_hide_generic.get()
        save_config(self.cfg)

    def set_appearance_option(self, key: str, value: str):
        self.cfg[key] = value
        save_config(self.cfg)
        self.apply_appearance()

    def reset_appearance(self):
        for k, v in DEFAULT_APPEARANCE.items():
            self.cfg[k] = v
        save_config(self.cfg)
        self.apply_appearance()

    def reload_profiles_disk(self):
        self.profiles_cache = load_brave_profiles()
        self.force_refresh()
        self.check_updates_async()

    def open_help_window(self):
        if getattr(self, "_help_win", None) and self._help_win.winfo_exists():
            self._help_win.lift()
            self._help_win.focus_force()
            return

        p = self.pal
        win = tk.Toplevel(self.root)
        self._help_win = win
        win.title(f"Ayuda — Perfiles Brave v{APP_VERSION}")
        win.geometry("430x560")
        win.minsize(360, 420)
        win.configure(bg=p["bg"])
        win.attributes("-topmost", True)
        win.bind("<Escape>", lambda _e: win.destroy())

        hdr = tk.Frame(win, bg=p["bg"], padx=16, pady=12)
        hdr.pack(fill="x")
        tk.Label(hdr, text="Guía de uso y soporte", font=self.f(12, "semibold"), fg=p["fg"], bg=p["bg"]).pack(side="left")
        tk.Label(hdr, text=f"v{APP_VERSION}", font=self.f(8), fg=p["fg_muted"], bg=p["bg"]).pack(side="right", pady=(3, 0))

        tk.Frame(win, bg=p["hairline"], height=1).pack(fill="x")

        body = tk.Frame(win, bg=p["bg"])
        body.pack(fill="both", expand=True, padx=14, pady=10)

        txt = tk.Text(
            body,
            bg=p["bg"],
            fg=p["fg"],
            bd=0,
            wrap="word",
            font=self.f(9),
            padx=4,
            pady=4,
            spacing1=2,
            spacing3=4,
            highlightthickness=0,
            cursor="arrow",
        )
        sb = ttk.Scrollbar(body, orient="vertical", command=txt.yview, style="Minimal.Vertical.TScrollbar")
        txt.configure(yscrollcommand=sb.set)
        txt.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        txt.tag_configure("h", font=self.f(10, "semibold"), foreground=p["fg"], spacing1=10, spacing3=4)
        txt.tag_configure("p", font=self.f(9), foreground=p["fg_muted"])

        sections = [
            ("¿Qué NO toca este programa? (Seguridad)", [
                "• NO inicia sesión ni pide contraseñas de Facebook, Gmail ni Brave.",
                "• NO lee mensajes, contraseñas guardadas, cookies ni historial.",
                "• NO instala extensiones ni modifica páginas de Facebook.",
                "• NO usa bots ni automatizaciones: 0% riesgo de bloqueos o checkpoints.",
                "• NO envía datos personales a internet (solo consulta si hay actualización).",
            ]),
            ("¿Qué SÍ hace?", [
                "• Lee los nombres de tus perfiles de Brave para mostrarlos ordenados.",
                "• Vigila el título de las ventanas abiertas o minimizadas de Brave (ej. '(1) Messenger', '(2) Facebook', 'Recibidos (6.069)') y te avisa apenas entra una consulta nueva.",
                "• Te permite saltar, minimizar, abrir o cerrar cualquier perfil con 1 clic.",
            ]),
            ("Cómo usarlo", [
                "• Pestañas: Alertas, Abiertos, Todos, Historial y Estilo (personalización).",
                "• 1 clic en un perfil abierto: lo trae al frente y limpia el aviso.",
                "• Botón '–': minimiza esa ventana. Botón 'Abrir': lanza un perfil cerrado.",
                "• Clic derecho en cualquier perfil: Traer al frente, Minimizar, Cerrar ventana, Favorito (★), Renombrar alias o Editar nota.",
            ]),
            ("Burbuja flotante y cierre", [
                "• Al minimizar (_) o presionar Ctrl + Alt + P, el Monitor pasa a la burbuja flotante 'B' (siempre visible en pantalla).",
                "• Puedes arrastrar la burbuja a cualquier esquina y hacerle 1 clic para volver a abrir el Monitor.",
                "• Solo muestra el círculo de color con el número cuando hay una notificación real.",
                "• Al tocar la (×) de arriba (o clic derecho en la burbuja → Salir), se cierra todo el programa por completo, incluida la burbuja.",
            ]),
            ("Personalización (pestaña Estilo)", [
                "• Cambia entre tema Oscuro o Claro, tamaño de tipografía, color de la burbuja y color de alertas en vivo.",
            ]),
            ("Botones de abajo y actualizaciones", [
                "• Fijo: siempre visible · Sonido: alerta sonora · Sin vacíos: oculta 'Perfil 1' · Auto: arranca con Windows.",
                "• Si sale una versión nueva, aparecerá arriba 'Actualizar' (1 clic, conserva toda tu configuración).",
            ]),
        ]

        for title, bullets in sections:
            txt.insert("end", title + "\n", "h")
            for line in bullets:
                txt.insert("end", line + "\n", "p")

        txt.configure(state="disabled")

        tk.Frame(win, bg=p["hairline"], height=1).pack(fill="x")
        ftr = tk.Frame(win, bg=p["bg"], padx=16, pady=10)
        ftr.pack(fill="x")
        tk.Button(
            ftr,
            text="Cerrar",
            command=win.destroy,
            font=self.f(9, "bold"),
            bg=p["pill_active_bg"],
            fg=p["pill_active_fg"],
            activebackground=p["surface_hover"],
            activeforeground=p["fg"],
            bd=0,
            padx=14,
            pady=4,
            cursor="hand2",
        ).pack(side="right")

    def check_updates_async(self):
        if self.updating_now:
            return

        def worker():
            info = check_latest_release()
            if info:
                self.root.after(0, lambda: self.show_update_bar(info))

        threading.Thread(target=worker, daemon=True).start()

    def show_update_bar(self, info: dict):
        self.pending_update = info
        self.lbl_update.config(text=f"Nueva versión {info['version']} disponible")
        self.btn_update.config(text="Actualizar", state="normal")
        if not self.update_frame.winfo_ismapped():
            self.update_frame.pack(fill="x", after=self.hdr_frame)

    def start_update(self):
        if self.updating_now or not self.pending_update:
            return
        self.updating_now = True
        info = self.pending_update
        self.lbl_update.config(text=f"Descargando {info['version']}...")
        self.btn_update.config(state="disabled")

        def worker():
            new_exe = APP_DIR / "MonitorPerfiles_new.exe"
            ok, msg = download_update_file(info["url"], new_exe, info.get("sha256", ""))
            if ok:
                self.root.after(0, lambda: self._finish_update(new_exe))
            else:
                self.root.after(0, lambda m=msg: self._update_failed(m))

        threading.Thread(target=worker, daemon=True).start()

    def _finish_update(self, new_exe: Path):
        self.lbl_update.config(text="SHA-256 verificado · Reiniciando...")
        launch_updater_script(new_exe)
        self.quit_app()

    def _update_failed(self, reason: str = ""):
        self.updating_now = False
        short = f"Error: {reason[:34]}" if reason else "Error al descargar actualización"
        self.lbl_update.config(text=short)
        self.btn_update.config(text="Reintentar", state="normal")

    def hide_banner(self):
        self.banner_frame.pack_forget()

    def show_banner(self, text: str):
        self.lbl_banner.config(text=text)
        if not self.banner_frame.winfo_ismapped():
            self.banner_frame.pack(fill="x", after=self.hdr_frame)

    def force_refresh(self):
        self.last_render_signature = None
        self.refresh_once()

    def launch_profile(self, dir_name: str):
        exe = find_brave_exe()
        if not exe:
            return
        try:
            subprocess.Popen(
                [exe, f"--profile-directory={dir_name}"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except Exception:
            pass

    def toggle_favorite(self, key_str: str):
        favs = set(self.cfg.get("favorites", []))
        if key_str in favs:
            favs.remove(key_str)
        else:
            favs.add(key_str)
        self.cfg["favorites"] = sorted(favs)
        save_config(self.cfg)
        self.force_refresh()

    def edit_alias(self, key_str: str, current_name: str):
        cur = self.cfg.get("aliases", {}).get(key_str, "")
        val = simpledialog.askstring(
            "Alias del perfil",
            f"Nombre personalizado para '{current_name}'\n(deja vacío para usar el nombre original):",
            initialvalue=cur,
            parent=self.root,
        )
        if val is not None:
            clean = val.strip()
            aliases = self.cfg.setdefault("aliases", {})
            if clean:
                aliases[key_str] = clean
            else:
                aliases.pop(key_str, None)
            save_config(self.cfg)
            self.force_refresh()

    def edit_note(self, key_str: str, display_name: str):
        cur = self.cfg.get("notes", {}).get(key_str, "")
        val = simpledialog.askstring(
            "Nota",
            f"Nota para {display_name}:",
            initialvalue=cur,
            parent=self.root,
        )
        if val is not None:
            self.cfg.setdefault("notes", {})[key_str] = val.strip()
            save_config(self.cfg)
            self.force_refresh()

    def attend_window(self, norm_dir: str, app_key: str, hwnd: int, current_count: int):
        state_key = (norm_dir, app_key)
        self.baseline_map[state_key] = current_count
        self.pending_delta[state_key] = 0
        focus_window(hwnd)
        self.force_refresh()

    def close_profile_window(self, hwnd: int):
        close_window(hwnd)
        self.root.after(400, self.force_refresh)

    def clear_history(self):
        self.alert_history.clear()
        self.force_refresh()

    def show_context_menu(self, event, item: dict):
        p = self.pal
        menu = tk.Menu(
            self.root,
            tearoff=0,
            bg=p["surface"],
            fg=p["fg"],
            activebackground=p["surface_hover"],
            activeforeground=p["fg"],
            bd=0,
        )
        if item["is_open"]:
            hwnd = item["windows"][0]["hwnd"]
            menu.add_command(
                label="Traer al frente",
                command=lambda k=item["norm_dir"], a=item["app_key"], h=hwnd, c=item["raw_count"]: self.attend_window(k, a, h, c),
            )
            menu.add_command(label="Minimizar", command=lambda h=hwnd: minimize_window(h))
            menu.add_command(label="Cerrar ventana", command=lambda h=hwnd: self.close_profile_window(h))
            menu.add_separator()
        else:
            menu.add_command(label="Abrir perfil", command=lambda d=item["dir_name"]: self.launch_profile(d))
            menu.add_separator()

        fav_label = "Quitar de favoritos" if item["is_fav"] else "Marcar como favorito  ★"
        menu.add_command(label=fav_label, command=lambda ks=item["key_str"]: self.toggle_favorite(ks))
        menu.add_command(
            label="Renombrar alias",
            command=lambda ks=item["key_str"], dn=item["base_name"]: self.edit_alias(ks, dn),
        )
        menu.add_command(
            label="Editar nota",
            command=lambda ks=item["key_str"], dn=item["shown_name"]: self.edit_note(ks, dn),
        )
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def refresh_once(self):
        windows = scan_brave_windows()
        p = self.pal

        open_by_profile: dict[str, list[dict]] = {}
        for w in windows:
            open_by_profile.setdefault(w["norm_dir"], []).append(w)

        all_keys = set(self.profiles_cache.keys()) | set(open_by_profile.keys())

        name_counts: dict[str, int] = {}
        for norm_dir in all_keys:
            pinfo = self.profiles_cache.get(norm_dir)
            base_n = (pinfo["display_name"] if pinfo else norm_dir).strip().lower()
            name_counts[base_n] = name_counts.get(base_n, 0) + 1

        favs = set(self.cfg.get("favorites", []))
        aliases = self.cfg.get("aliases", {})
        notes = self.cfg.get("notes", {})

        items = []
        items_by_key = {}
        total_open = 0
        total_alerts = 0
        newly_alerted = []

        for norm_dir in all_keys:
            key_str = f"Brave:{norm_dir}"
            pinfo = self.profiles_cache.get(
                norm_dir,
                {"dir_name": norm_dir.capitalize(), "norm_dir": norm_dir, "display_name": norm_dir, "user_name": ""},
            )
            base_name = pinfo["display_name"]
            alias = aliases.get(key_str, "").strip()
            if alias:
                shown_name = alias
            elif name_counts.get(base_name.strip().lower(), 0) > 1:
                hint = pinfo.get("user_name", "")
                if hint and "@" in hint:
                    hint = hint.split("@")[0]
                if not hint:
                    hint = pinfo["dir_name"]
                shown_name = f"{base_name} ({hint})"
            else:
                shown_name = base_name

            wins = open_by_profile.get(norm_dir, [])
            is_open = len(wins) > 0
            if is_open:
                total_open += 1

            wins_sorted = sorted(wins, key=lambda x: (-x["unread"], x["minimized"]))
            primary = wins_sorted[0] if wins_sorted else None
            cur_count = primary["unread"] if primary else 0
            cur_kind = primary["unread_kind"] if primary else "none"
            cur_app = primary["app_key"] if primary else "other"

            if not is_open:
                for sk in [k for k in list(self.last_count_map.keys()) if k[0] == norm_dir]:
                    self.last_count_map.pop(sk, None)
                    self.baseline_map.pop(sk, None)
                    self.pending_delta.pop(sk, None)
                alert_count = 0
                badge_text = ""
            elif cur_kind == "none":
                alert_count = 0
                badge_text = ""
            else:
                state_key = (norm_dir, cur_app)
                if state_key not in self.last_count_map:
                    self.last_count_map[state_key] = cur_count
                    self.baseline_map[state_key] = cur_count
                    self.pending_delta[state_key] = 0
                else:
                    prev_count = self.last_count_map[state_key]
                    if cur_count > prev_count:
                        diff = cur_count - prev_count
                        self.pending_delta[state_key] = self.pending_delta.get(state_key, 0) + diff
                        delta_str = f"+{self.pending_delta[state_key]}"
                        newly_alerted.append((shown_name, delta_str))
                        self.alert_history.insert(
                            0,
                            {
                                "time": time.strftime("%H:%M"),
                                "norm_dir": norm_dir,
                                "app_key": cur_app,
                                "key_str": key_str,
                                "dir_name": pinfo["dir_name"],
                                "name": shown_name,
                                "delta": f"+{diff}",
                                "title": primary["clean_title"] if primary else "",
                            },
                        )
                        del self.alert_history[30:]
                    elif cur_count < self.baseline_map.get(state_key, cur_count):
                        self.baseline_map[state_key] = cur_count
                        self.pending_delta[state_key] = 0
                    self.last_count_map[state_key] = cur_count

                delta = self.pending_delta.get(state_key, 0)
                if cur_kind == "mail":
                    alert_count = delta
                    badge_text = f"+{delta}" if delta > 0 else ""
                elif cur_kind == "chat":
                    alert_count = max(cur_count, delta)
                    badge_text = f"+{delta}" if delta > 0 else (str(cur_count) if cur_count > 0 else "")
                else:
                    alert_count = 0
                    badge_text = ""

            if alert_count > 0:
                total_alerts += 1

            item = {
                "norm_dir": norm_dir,
                "app_key": cur_app,
                "key_str": key_str,
                "dir_name": pinfo["dir_name"],
                "base_name": base_name,
                "shown_name": shown_name,
                "is_fav": key_str in favs,
                "is_open": is_open,
                "windows": wins_sorted,
                "unread": alert_count,
                "raw_count": cur_count,
                "badge_text": badge_text,
                "note": notes.get(key_str, ""),
            }
            items.append(item)
            items_by_key[norm_dir] = item

        self.bubble.update_counts(total_alerts)

        if newly_alerted:
            names = ", ".join(f"{n} ({c})" for n, c in newly_alerted[:3])
            self.show_banner(f"Nuevo aviso: {names}")
            self.tray.notify("Nuevo aviso en Brave", names, silent=True)
            if self.is_hidden and not self.bubble.visible:
                self.bubble.show()
            if self.var_sound.get():
                try:
                    winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
                except Exception:
                    pass

        if total_alerts > 0:
            self.lbl_summary.config(text=f"{total_open} abiertos  ·  {total_alerts} avisos", fg=p["alert"])
            self.root.title(f"({total_alerts}) Perfiles · Brave")
        else:
            self.lbl_summary.config(text=f"{total_open} abiertos", fg=p["fg_muted"])
            self.root.title("Perfiles · Brave")

        f_status = self.var_status.get()

        if f_status == "Estilo":
            sig = (
                "STYLE",
                self.cfg.get("theme"),
                self.cfg.get("font_size"),
                self.cfg.get("bubble_color"),
                self.cfg.get("alert_color"),
            )
            if sig == self.last_render_signature:
                return
            self.last_render_signature = sig
            self._render_style_tab()
            return

        if f_status == "Historial":
            f_search = self.var_search.get().strip().lower()
            hist = [
                h
                for h in self.alert_history
                if (not f_search or f_search in f"{h['name']} {h['title']}".lower())
            ]
            sig = (
                "HIST",
                self.cfg.get("theme"),
                self.cfg.get("font_size"),
                self.cfg.get("alert_color"),
                tuple((h["time"], h["key_str"], h["delta"], h["title"]) for h in hist),
            )
            if sig == self.last_render_signature:
                return
            self.last_render_signature = sig
            self._render_history(hist, items_by_key)
            return

        f_search = self.var_search.get().strip().lower()
        hide_gen = self.var_hide_generic.get()

        filtered = []
        for it in items:
            if (
                hide_gen
                and not it["is_open"]
                and not it["is_fav"]
                and it["base_name"].strip().lower() in ("perfil 1", "person 1", "tu brave")
            ):
                continue
            if f_status == "Alertas" and it["unread"] <= 0:
                continue
            if f_status == "Abiertos" and not it["is_open"]:
                continue
            if f_search:
                haystack = " ".join(
                    [
                        it["shown_name"],
                        it["base_name"],
                        it["dir_name"],
                        it["note"],
                        " ".join(w["clean_title"] for w in it["windows"]),
                    ]
                ).lower()
                if f_search not in haystack:
                    continue
            filtered.append(it)

        filtered.sort(
            key=lambda x: (-x["unread"], not x["is_fav"], not x["is_open"], x["shown_name"].lower())
        )

        sig = (
            "LIST",
            self.cfg.get("theme"),
            self.cfg.get("font_size"),
            self.cfg.get("alert_color"),
            tuple(
                (
                    it["key_str"],
                    it["shown_name"],
                    it["is_fav"],
                    it["unread"],
                    it["badge_text"],
                    it["is_open"],
                    it["note"],
                    tuple((w["hwnd"], w["clean_title"], w["minimized"]) for w in it["windows"]),
                )
                for it in filtered
            ),
        )
        if sig == self.last_render_signature:
            return
        self.last_render_signature = sig

        self._render_rows(filtered)

    def _render_style_tab(self):
        for child in self.list_frame.winfo_children():
            child.destroy()

        p = self.pal
        wrap = tk.Frame(self.list_frame, bg=p["bg"], padx=16, pady=14)
        wrap.pack(fill="both", expand=True)

        # 1. Tema
        tk.Label(wrap, text="Tema", font=self.f(10, "semibold"), fg=p["fg"], bg=p["bg"], anchor="w").pack(fill="x")
        row_theme = tk.Frame(wrap, bg=p["bg"])
        row_theme.pack(fill="x", pady=(6, 16))
        cur_theme = self.cfg.get("theme", "dark")
        for label, val in (("Oscuro", "dark"), ("Claro", "light")):
            active = cur_theme == val
            tk.Button(
                row_theme,
                text=label,
                command=lambda v=val: self.set_appearance_option("theme", v),
                font=self.f(9, "bold"),
                bg=p["pill_active_bg"] if active else p["surface"],
                fg=p["pill_active_fg"] if active else p["fg"],
                activebackground=p["surface_hover"],
                activeforeground=p["fg"],
                bd=0,
                padx=14,
                pady=6,
                cursor="hand2",
            ).pack(side="left", padx=(0, 8))

        # 2. Tamaño de tipografía
        tk.Label(wrap, text="Tamaño de tipografía", font=self.f(10, "semibold"), fg=p["fg"], bg=p["bg"], anchor="w").pack(fill="x")
        row_font = tk.Frame(wrap, bg=p["bg"])
        row_font.pack(fill="x", pady=(6, 16))
        cur_font = self.cfg.get("font_size", "normal")
        for label, val in (("Chica", "small"), ("Normal", "normal"), ("Grande", "large")):
            active = cur_font == val
            tk.Button(
                row_font,
                text=label,
                command=lambda v=val: self.set_appearance_option("font_size", v),
                font=self.f(9, "bold"),
                bg=p["pill_active_bg"] if active else p["surface"],
                fg=p["pill_active_fg"] if active else p["fg"],
                activebackground=p["surface_hover"],
                activeforeground=p["fg"],
                bd=0,
                padx=12,
                pady=6,
                cursor="hand2",
            ).pack(side="left", padx=(0, 8))

        # 3. Color de burbuja
        tk.Label(wrap, text="Color de burbuja flotante", font=self.f(10, "semibold"), fg=p["fg"], bg=p["bg"], anchor="w").pack(fill="x")
        row_bub = tk.Frame(wrap, bg=p["bg"])
        row_bub.pack(fill="x", pady=(8, 16))
        cur_bub = self.cfg.get("bubble_color", "#16181c")
        for _name, hex_c in BUBBLE_SWATCHES:
            sel = cur_bub.lower() == hex_c.lower()
            outer = tk.Frame(
                row_bub,
                bg=p["fg"] if sel else p["hairline"],
                padx=2,
                pady=2,
            )
            outer.pack(side="left", padx=(0, 8))
            btn = tk.Button(
                outer,
                text="✓" if sel else "",
                command=lambda c=hex_c: self.set_appearance_option("bubble_color", c),
                bg=hex_c,
                fg="#111214" if is_light_color(hex_c) else "#ffffff",
                activebackground=hex_c,
                activeforeground="#111214" if is_light_color(hex_c) else "#ffffff",
                bd=0,
                width=3,
                height=1,
                font=("Segoe UI", 9, "bold"),
                cursor="hand2",
            )
            btn.pack()

        # 4. Color de notificación
        tk.Label(wrap, text="Color de notificaciones y avisos", font=self.f(10, "semibold"), fg=p["fg"], bg=p["bg"], anchor="w").pack(fill="x")
        row_al = tk.Frame(wrap, bg=p["bg"])
        row_al.pack(fill="x", pady=(8, 18))
        cur_al = self.cfg.get("alert_color", "#ef4444")
        for _name, hex_c in ALERT_SWATCHES:
            sel = cur_al.lower() == hex_c.lower()
            outer = tk.Frame(
                row_al,
                bg=p["fg"] if sel else p["hairline"],
                padx=2,
                pady=2,
            )
            outer.pack(side="left", padx=(0, 8))
            btn = tk.Button(
                outer,
                text="✓" if sel else "",
                command=lambda c=hex_c: self.set_appearance_option("alert_color", c),
                bg=hex_c,
                fg="#111214" if is_light_color(hex_c) else "#ffffff",
                activebackground=hex_c,
                activeforeground="#111214" if is_light_color(hex_c) else "#ffffff",
                bd=0,
                width=3,
                height=1,
                font=("Segoe UI", 9, "bold"),
                cursor="hand2",
            )
            btn.pack()

        # Live preview of the bubble
        tk.Label(wrap, text="Vista previa de burbuja con aviso", font=self.f(9), fg=p["fg_muted"], bg=p["bg"], anchor="w").pack(fill="x", pady=(0, 6))
        prev = tk.Canvas(wrap, width=64, height=64, bg=p["bg"], highlightthickness=0)
        prev.pack(anchor="w", pady=(0, 16))
        fill_c = p["bubble"]
        prev.create_oval(6, 10, 52, 56, fill=fill_c, outline=p["alert"], width=2)
        prev.create_text(29, 33, text="B", fill=p["bubble_fg"], font=("Segoe UI Semibold", 15))
        prev.create_oval(34, 4, 58, 28, fill=p["alert"], outline=p["bg"], width=2)
        prev.create_text(46, 16, text="2", fill=p["alert_fg"], font=("Segoe UI", 8, "bold"))

        # Reset buttons
        tk.Frame(wrap, bg=p["hairline"], height=1).pack(fill="x", pady=(0, 12))
        btn_row = tk.Frame(wrap, bg=p["bg"])
        btn_row.pack(fill="x")
        tk.Button(
            btn_row,
            text="Restablecer colores",
            command=self.reset_appearance,
            font=self.f(8),
            bg=p["surface"],
            fg=p["fg"],
            activebackground=p["surface_hover"],
            activeforeground=p["fg"],
            bd=0,
            padx=10,
            pady=6,
            cursor="hand2",
        ).pack(side="left", padx=(0, 8))
        tk.Button(
            btn_row,
            text="Restablecer posición de burbuja",
            command=self.bubble.reset_position,
            font=self.f(8),
            bg=p["surface"],
            fg=p["fg"],
            activebackground=p["surface_hover"],
            activeforeground=p["fg"],
            bd=0,
            padx=10,
            pady=6,
            cursor="hand2",
        ).pack(side="left")

    def _render_history(self, hist: list[dict], items_by_key: dict):
        for child in self.list_frame.winfo_children():
            child.destroy()

        p = self.pal
        if not hist:
            tk.Label(
                self.list_frame,
                text="Aún no entraron avisos en esta sesión",
                font=self.f(9),
                fg=p["fg_muted"],
                bg=p["bg"],
                pady=48,
            ).pack(fill="x")
            return

        bar = tk.Frame(self.list_frame, bg=p["bg"], padx=16, pady=6)
        bar.pack(fill="x")
        tk.Label(bar, text=f"Últimos {len(hist)} avisos", font=self.f(8), fg=p["fg_muted"], bg=p["bg"]).pack(side="left")
        tk.Button(
            bar,
            text="Limpiar",
            command=self.clear_history,
            font=self.f(8),
            bg=p["surface"],
            fg=p["fg"],
            activebackground=p["surface_hover"],
            activeforeground=p["fg"],
            bd=0,
            padx=8,
            pady=2,
            cursor="hand2",
        ).pack(side="right")

        tk.Frame(self.list_frame, bg=p["hairline"], height=1).pack(fill="x", padx=16)

        for h in hist:
            row = tk.Frame(self.list_frame, bg=p["bg"], padx=16, pady=9)
            row.pack(fill="x")

            top = tk.Frame(row, bg=p["bg"])
            top.pack(fill="x")

            t_lbl = tk.Label(top, text=h["time"], font=self.f(8), fg=p["fg_muted"], bg=p["bg"])
            t_lbl.pack(side="left", padx=(0, 8))

            n_lbl = tk.Label(top, text=h["name"], font=self.f(9, "semibold"), fg=p["fg"], bg=p["bg"], cursor="hand2")
            n_lbl.pack(side="left")

            tk.Label(
                top,
                text=h["delta"],
                font=self.f(8, "bold"),
                fg=p["alert_fg"],
                bg=p["alert"],
                padx=5,
                pady=1,
            ).pack(side="right")

            sub_txt = h["title"]
            if len(sub_txt) > 48:
                sub_txt = sub_txt[:45] + "…"
            s_lbl = tk.Label(row, text=sub_txt, font=self.f(8), fg=p["fg_muted"], bg=p["bg"], anchor="w", cursor="hand2")
            s_lbl.pack(fill="x", padx=(36, 0), pady=(2, 0))

            tk.Frame(self.list_frame, bg=p["hairline"], height=1).pack(fill="x", padx=16)

            def on_click(_e, entry=h):
                cur_it = items_by_key.get(entry["norm_dir"])
                if cur_it and cur_it["is_open"]:
                    self.attend_window(cur_it["norm_dir"], cur_it["app_key"], cur_it["windows"][0]["hwnd"], cur_it["raw_count"])
                else:
                    self.launch_profile(entry["dir_name"])

            for w in (row, top, t_lbl, n_lbl, s_lbl):
                w.bind("<Button-1>", on_click)

    def _render_rows(self, items: list[dict]):
        for child in self.list_frame.winfo_children():
            child.destroy()

        p = self.pal
        if not items:
            msg = "Sin resultados"
            if self.var_status.get() == "Alertas":
                msg = "Sin avisos nuevos"
            elif self.var_status.get() == "Abiertos":
                msg = "Sin ventanas de Brave abiertas\nUsa 'Todos' para abrir un perfil"
            tk.Label(
                self.list_frame,
                text=msg,
                font=self.f(9),
                fg=p["fg_muted"],
                bg=p["bg"],
                pady=48,
            ).pack(fill="x")
            return

        for it in items:
            has_alert = it["unread"] > 0
            row_bg = p["surface_alert"] if has_alert else p["bg"]

            row = tk.Frame(self.list_frame, bg=row_bg, padx=16, pady=10)
            row.pack(fill="x")

            top = tk.Frame(row, bg=row_bg)
            top.pack(fill="x")

            dot_color = p["alert"] if has_alert else (p["dot_open"] if it["is_open"] else p["dot_closed"])
            dot = tk.Label(top, text="●", font=("Segoe UI", 7), fg=dot_color, bg=row_bg)
            dot.pack(side="left", padx=(0, 8))

            fav_lbl = None
            if it["is_fav"]:
                fav_lbl = tk.Label(top, text="★", font=self.f(9), fg=p["fg"], bg=row_bg)
                fav_lbl.pack(side="left", padx=(0, 4))

            name_lbl = tk.Label(
                top,
                text=it["shown_name"],
                font=self.f(10, "semibold"),
                fg=p["fg"],
                bg=row_bg,
                cursor="hand2",
            )
            name_lbl.pack(side="left")

            if has_alert:
                tk.Label(
                    top,
                    text=it["badge_text"] or str(it["unread"]),
                    font=self.f(8, "bold"),
                    fg=p["alert_fg"],
                    bg=p["alert"],
                    padx=6,
                    pady=1,
                ).pack(side="right")

            if it["is_open"]:
                hwnd = it["windows"][0]["hwnd"]
                tk.Button(
                    top,
                    text="–",
                    command=lambda h=hwnd: minimize_window(h),
                    font=self.f(10),
                    bg=row_bg,
                    fg=p["fg"],
                    activebackground=row_bg,
                    activeforeground=p["fg"],
                    bd=0,
                    padx=6,
                    cursor="hand2",
                ).pack(side="right", padx=(0, 4 if has_alert else 0))
            else:
                tk.Button(
                    top,
                    text="Abrir",
                    command=lambda d=it["dir_name"]: self.launch_profile(d),
                    font=self.f(8),
                    bg=p["surface"],
                    fg=p["fg"],
                    activebackground=p["surface_hover"],
                    activeforeground=p["fg"],
                    bd=0,
                    padx=9,
                    pady=2,
                    cursor="hand2",
                ).pack(side="right")

            sub_lbl = None
            if it["is_open"]:
                t = it["windows"][0]["clean_title"]
                if len(t) > 48:
                    t = t[:45] + "…"
                if it["note"]:
                    t = f"{it['note']}  ·  {t}"
                sub_lbl = tk.Label(
                    row,
                    text=t,
                    font=self.f(8),
                    fg=p["alert_sub_fg"] if has_alert else p["fg_muted"],
                    bg=row_bg,
                    anchor="w",
                    cursor="hand2",
                )
                sub_lbl.pack(fill="x", padx=(15, 0), pady=(2, 0))
            elif it["note"]:
                sub_lbl = tk.Label(
                    row,
                    text=it["note"],
                    font=self.f(8),
                    fg=p["fg_muted"],
                    bg=row_bg,
                    anchor="w",
                )
                sub_lbl.pack(fill="x", padx=(15, 0), pady=(2, 0))

            tk.Frame(self.list_frame, bg=p["hairline"], height=1).pack(fill="x", padx=16)

            hover_targets = [row, top, dot, name_lbl]
            if fav_lbl:
                hover_targets.append(fav_lbl)
            if sub_lbl:
                hover_targets.append(sub_lbl)

            def on_enter(_e, widgets=hover_targets, is_al=has_alert):
                bg_h = p["surface_alert_hover"] if is_al else p["surface"]
                for w in widgets:
                    try:
                        w.configure(bg=bg_h)
                    except Exception:
                        pass

            def on_leave(_e, widgets=hover_targets, base=row_bg):
                for w in widgets:
                    try:
                        w.configure(bg=base)
                    except Exception:
                        pass

            for w in hover_targets:
                w.bind("<Enter>", on_enter)
                w.bind("<Leave>", on_leave)
                w.bind("<Button-3>", lambda e, item=it: self.show_context_menu(e, item))
                if it["is_open"]:
                    w.bind(
                        "<Button-1>",
                        lambda _e, k=it["norm_dir"], a=it["app_key"], h=it["windows"][0]["hwnd"], c=it["raw_count"]: self.attend_window(k, a, h, c),
                    )
                else:
                    w.bind(
                        "<Double-Button-1>",
                        lambda _e, d=it["dir_name"]: self.launch_profile(d),
                    )

    def poll_loop(self):
        try:
            self.refresh_once()
        except Exception:
            pass
        self.root.after(1500, self.poll_loop)


def acquire_single_instance_lock():
    """Return mutex handle if this is the only instance; otherwise wake existing instance and return None."""
    handle = kernel32.CreateMutexW(None, False, SINGLE_INSTANCE_MUTEX)
    if kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
        existing_hwnd = user32.FindWindowW(TRAY_WINDOW_CLASS, None)
        if existing_hwnd:
            user32.PostMessageW(existing_hwnd, WM_SHOW_EXISTING, 0, 0)
        return None
    return handle


def main():
    _mutex_handle = acquire_single_instance_lock()
    if _mutex_handle is None:
        return
    root = tk.Tk()
    ProfileMonitorApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
