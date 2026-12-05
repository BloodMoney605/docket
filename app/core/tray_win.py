"""Bandeja del sistema para Windows (sin dependencias externas)."""

from __future__ import annotations

import ctypes
import logging
import sys
import threading
import webbrowser
from ctypes import wintypes

LOG = logging.getLogger("tray")

WM_DESTROY = 0x0002
WM_CLOSE = 0x0010
WM_COMMAND = 0x0111
WM_TRAY = 0x8001
WM_LBUTTONUP = 0x0202
WM_RBUTTONUP = 0x0205
NIM_ADD = 0
NIM_DELETE = 2
NIF_MESSAGE = 0x0001
NIF_ICON = 0x0002
NIF_TIP = 0x0004
MF_STRING = 0x0000
MF_SEPARATOR = 0x0800
TPM_RETURNCMD = 0x0100
IDI_APPLICATION = 32512


class _WNDCLASSW(ctypes.Structure):
    _fields_ = [
        ("style", wintypes.UINT),
        ("lpfnWndProc", ctypes.c_void_p),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", wintypes.HINSTANCE),
        ("hIcon", wintypes.HANDLE),
        ("hCursor", wintypes.HANDLE),
        ("hbrBackground", wintypes.HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR),
    ]


class _NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("hWnd", wintypes.HWND),
        ("uID", wintypes.UINT),
        ("uFlags", wintypes.UINT),
        ("uCallbackMessage", wintypes.UINT),
        ("hIcon", wintypes.HANDLE),
        ("szTip", wintypes.WCHAR * 128),
        ("dwState", wintypes.DWORD),
        ("dwStateMask", wintypes.DWORD),
        ("szInfo", wintypes.WCHAR * 256),
        ("uTimeoutOrVersion", wintypes.UINT),
        ("szInfoTitle", wintypes.WCHAR * 64),
        ("dwInfoFlags", wintypes.DWORD),
        ("guidItem", ctypes.c_byte * 16),
        ("hBalloonIcon", wintypes.HANDLE),
    ]


def start_tray(url: str, stop: callable) -> threading.Thread | None:
    """Crea un icono en la bandeja de Windows. Devuelve el hilo o None."""
    if sys.platform != "win32":
        return None

    def run() -> None:
        try:
            user32 = ctypes.windll.user32
            shell32 = ctypes.windll.shell32
            kernel32 = ctypes.windll.kernel32
            user32.DefWindowProcW.restype = ctypes.c_ssize_t
            user32.DefWindowProcW.argtypes = [
                wintypes.HWND,
                wintypes.UINT,
                wintypes.WPARAM,
                wintypes.LPARAM,
            ]
            kernel32.GetModuleHandleW.restype = wintypes.HANDLE
            user32.LoadIconW.restype = wintypes.HANDLE
            user32.LoadIconW.argtypes = [wintypes.HINSTANCE, ctypes.c_void_p]
            user32.RegisterClassW.argtypes = [ctypes.POINTER(_WNDCLASSW)]
            user32.RegisterClassW.restype = wintypes.ATOM
            user32.CreateWindowExW.argtypes = [
                wintypes.DWORD,
                wintypes.LPCWSTR,
                wintypes.LPCWSTR,
                wintypes.DWORD,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.c_int,
                wintypes.HWND,
                wintypes.HANDLE,
                wintypes.HINSTANCE,
                wintypes.LPVOID,
            ]
            user32.CreateWindowExW.restype = wintypes.HWND
            user32.CreatePopupMenu.restype = wintypes.HANDLE
            user32.AppendMenuW.argtypes = [
                wintypes.HANDLE,
                wintypes.UINT,
                wintypes.WPARAM,
                wintypes.LPCWSTR,
            ]
            user32.TrackPopupMenu.argtypes = [
                wintypes.HANDLE,
                wintypes.UINT,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.c_int,
                wintypes.HWND,
                wintypes.LPVOID,
            ]
            user32.TrackPopupMenu.restype = ctypes.c_int
            user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
            user32.SetForegroundWindow.argtypes = [wintypes.HWND]
            user32.PostMessageW.argtypes = [
                wintypes.HWND,
                wintypes.UINT,
                wintypes.WPARAM,
                wintypes.LPARAM,
            ]
            user32.GetMessageW.argtypes = [
                ctypes.POINTER(wintypes.MSG),
                wintypes.HWND,
                wintypes.UINT,
                wintypes.UINT,
            ]
            user32.GetMessageW.restype = wintypes.BOOL
            shell32.Shell_NotifyIconW.argtypes = [
                wintypes.DWORD,
                ctypes.POINTER(_NOTIFYICONDATAW),
            ]
            shell32.Shell_NotifyIconW.restype = wintypes.BOOL

            wndproc_type = ctypes.WINFUNCTYPE(
                ctypes.c_ssize_t,
                wintypes.HWND,
                wintypes.UINT,
                wintypes.WPARAM,
                wintypes.LPARAM,
            )

            class_name = "DocketTrayWindow"
            hinstance = kernel32.GetModuleHandleW(None)
            icon = user32.LoadIconW(None, IDI_APPLICATION)
            nid = _NOTIFYICONDATAW()
            nid.cbSize = ctypes.sizeof(_NOTIFYICONDATAW)
            nid.uID = 1
            nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
            nid.uCallbackMessage = WM_TRAY
            nid.hIcon = icon
            nid.szTip = "Docket · OSINT local"

            def remove_icon() -> None:
                try:
                    shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(nid))
                except Exception:  # noqa: BLE001
                    pass

            def wndproc(hwnd, msg, wparam, lparam):
                if msg == WM_TRAY:
                    event = int(lparam) & 0xFFFF
                    if event == WM_LBUTTONUP:
                        webbrowser.open(url)
                    elif event == WM_RBUTTONUP:
                        menu = user32.CreatePopupMenu()
                        user32.AppendMenuW(menu, MF_STRING, 1, "Abrir Docket")
                        user32.AppendMenuW(menu, MF_SEPARATOR, 0, None)
                        user32.AppendMenuW(menu, MF_STRING, 2, "Detener Docket")
                        point = wintypes.POINT()
                        user32.GetCursorPos(ctypes.byref(point))
                        user32.SetForegroundWindow(hwnd)
                        command = user32.TrackPopupMenu(
                            menu, TPM_RETURNCMD, point.x, point.y, 0, hwnd, None
                        )
                        user32.DestroyMenu(menu)
                        if command == 1:
                            webbrowser.open(url)
                        elif command == 2:
                            try:
                                stop()
                            finally:
                                user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
                    return 0
                if msg == WM_COMMAND and (int(wparam) & 0xFFFF) == 2:
                    try:
                        stop()
                    finally:
                        user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
                    return 0
                if msg in (WM_CLOSE, WM_DESTROY):
                    remove_icon()
                    user32.PostQuitMessage(0)
                    return 0
                return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

            wndproc_cb = wndproc_type(wndproc)
            wc = _WNDCLASSW()
            wc.lpfnWndProc = ctypes.cast(wndproc_cb, ctypes.c_void_p)
            wc.hInstance = hinstance
            wc.lpszClassName = class_name
            if not user32.RegisterClassW(ctypes.byref(wc)):
                return
            hwnd = user32.CreateWindowExW(
                0, class_name, "Docket", 0, 0, 0, 0, 0, None, None, hinstance, None
            )
            if not hwnd:
                return
            nid.hWnd = hwnd
            if not shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid)):
                return
            msg = wintypes.MSG()
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
            remove_icon()
        except Exception:  # noqa: BLE001
            LOG.exception("No se pudo iniciar la bandeja del sistema")
            return

    thread = threading.Thread(target=run, name="Docket-tray", daemon=True)
    thread.start()
    return thread
