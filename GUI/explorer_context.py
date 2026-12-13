"""
ExplorerContext: find the Explorer file under the mouse cursor.

No pywin32. Uses only:
  * ctypes (stdlib) for the three user32 calls
  * comtypes for COM (Shell.Application + UI Automation)

The UI Automation interfaces are declared by hand below instead of calling
comtypes.client.GetModule("UIAutomationCore.dll"). GetModule generates Python
wrapper code at runtime, which is the usual reason a frozen/installed app
works on the developer's machine (wrappers already cached) and silently fails
everywhere else (nothing to generate into / generator not bundled).
Hand-declared interfaces need no generation, no cache and no hidden imports.
"""

import logging
import os
import sys
import threading
from typing import Optional

from core.file_record import SUPPORTED

log = logging.getLogger(__name__)

_AVAILABLE = False

if sys.platform == "win32":
    try:
        import ctypes
        from ctypes import POINTER, wintypes

        import comtypes
        import comtypes.client
        from comtypes import BSTR, COMMETHOD, GUID, HRESULT, STDMETHOD, IUnknown

        _AVAILABLE = True
    except ImportError:
        log.exception("comtypes/ctypes unavailable; ExplorerContext disabled")

if _AVAILABLE:
    # ---- user32 (declare signatures: handles are 64-bit on x64) ----------
    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _user32.WindowFromPoint.argtypes = [wintypes.POINT]
    _user32.WindowFromPoint.restype = wintypes.HWND
    _user32.GetForegroundWindow.argtypes = []
    _user32.GetForegroundWindow.restype = wintypes.HWND
    _user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
    _user32.GetAncestor.restype = wintypes.HWND
    _GA_ROOT = 2

    # ---- Minimal UI Automation vtables ------------------------------------
    # Only the slots we call are real; earlier slots are placeholders that
    # keep the vtable offsets correct.
    class IUIAutomationElement(IUnknown):
        _iid_ = GUID("{d22108aa-8ac5-49a5-837b-37bbb3d7591e}")
        _idlflags_ = []

    # Slots 3..22 are skipped (20 placeholders); slot 23 is get_CurrentName.
    IUIAutomationElement._methods_ = [
        STDMETHOD(HRESULT, f"_unused{i}") for i in range(20)
    ] + [
        COMMETHOD(
            [], HRESULT, "get_CurrentName",
            (["out", "retval"], POINTER(BSTR), "retVal"),
        ),
    ]

    class IUIAutomation(IUnknown):
        _iid_ = GUID("{30cbe57d-d9d0-452a-ab13-7ac5ac4825ee}")
        _idlflags_ = []

    # Slots: 3 CompareElements, 4 CompareRuntimeIds, 5 GetRootElement,
    #        6 ElementFromHandle, 7 ElementFromPoint
    IUIAutomation._methods_ = [
        STDMETHOD(HRESULT, "CompareElements"),
        STDMETHOD(HRESULT, "CompareRuntimeIds"),
        STDMETHOD(HRESULT, "GetRootElement"),
        STDMETHOD(HRESULT, "ElementFromHandle"),
        COMMETHOD(
            [], HRESULT, "ElementFromPoint",
            (["in"], wintypes.POINT, "pt"),
            (["out", "retval"], POINTER(POINTER(IUIAutomationElement)), "element"),
        ),
    ]

    _CLSID_CUIAutomation = GUID("{ff48dba4-60ef-4201-aa87-54103eef594e}")


def enable_dpi_awareness():
    """
    Call once at app startup, before any window is created.
    Makes (x, y) physical pixels so UIA hit-testing is correct on scaled displays.
    """
    if not _AVAILABLE:
        return
    try:
        # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2 (Win10 1703+)
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)  # Win 8.1+
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()  # Vista+
            except Exception:
                log.warning("Could not set DPI awareness", exc_info=True)


def _root(hwnd: int) -> int:
    try:
        return int(_user32.GetAncestor(hwnd, _GA_ROOT) or hwnd)
    except Exception:
        return hwnd


class ExplorerContext:
    def __init__(self):
        # COM pointers are apartment-bound, so each calling thread gets its own.
        self._local = threading.local()

    # ------------------------------------------------------------------ COM
    def _com(self):
        """Return (shell, uia) for this thread, or (None, None) if unavailable."""
        if not _AVAILABLE:
            return None, None

        state = getattr(self._local, "state", None)
        if state is not None:
            return state

        try:
            comtypes.CoInitialize()
            # dynamic=True -> late-bound IDispatch, no typelib wrapper generation.
            shell = comtypes.client.CreateObject("Shell.Application", dynamic=True)
            uia = comtypes.CoCreateInstance(
                _CLSID_CUIAutomation,
                interface=IUIAutomation,
                clsctx=comtypes.CLSCTX_INPROC_SERVER,
            )
            state = (shell, uia)
        except Exception:
            log.exception("COM initialisation failed")
            state = (None, None)  # cache failure so we don't spam the log

        self._local.state = state
        return state

    # ---------------------------------------------------------------- Win32
    def get_window_under_cursor(self, x: int, y: int):
        if not _AVAILABLE:
            return None
        try:
            hwnd = _user32.WindowFromPoint(wintypes.POINT(int(x), int(y)))
            return int(hwnd) if hwnd else None
        except Exception:
            log.debug("WindowFromPoint failed", exc_info=True)
            return None

    def _foreground_window(self):
        try:
            hwnd = _user32.GetForegroundWindow()
            return int(hwnd) if hwnd else None
        except Exception:
            return None

    # ------------------------------------------------------------- Explorer
    def _find_explorer_window(self, hwnd: int = None):
        """Return the Shell.Application window object for hwnd's top-level window."""
        shell, _ = self._com()
        if shell is None:
            return None

        target = hwnd if hwnd is not None else self._foreground_window()
        if not target:
            return None
        target = _root(target)

        try:
            windows = shell.Windows()
            count = int(windows.Count)
        except Exception:
            log.debug("Shell.Windows() failed", exc_info=True)
            return None

        for i in range(count):
            try:
                window = windows.Item(i)
                if window is None:
                    continue
                window_hwnd = int(window.HWND)
                if window_hwnd != target and _root(window_hwnd) != target:
                    continue
                window.Document.Folder.Self.Path  # raises for non-folder windows
                return window
            except Exception:
                continue
        return None

    def get_active_folder(self, hwnd: int = None):
        window = self._find_explorer_window(hwnd)
        if window is None:
            return None
        try:
            return window.Document.Folder.Self.Path
        except Exception:
            return None

    # ------------------------------------------------------------------ UIA
    def get_file_under_cursor(
        self,
        x: int,
        y: int,
        folder_path: Optional[str] = None,
    ):
        _, uia = self._com()
        if uia is None:
            return None

        try:
            if folder_path is None:
                hwnd = self.get_window_under_cursor(x, y)
                window = self._find_explorer_window(hwnd)
                if window is None:
                    return None
                folder_path = window.Document.Folder.Self.Path

            element = uia.ElementFromPoint(wintypes.POINT(int(x), int(y)))
            if not element:
                return None

            name = element.get_CurrentName()
            if not name:
                return None

            # Fast path: name already includes the extension.
            candidate = os.path.join(folder_path, name)
            if os.path.isfile(candidate):
                return candidate

            # Explorer may hide the extension. Probe only supported formats
            # instead of enumerating every item in the folder.
            for extension in sorted(SUPPORTED):
                candidate = os.path.join(folder_path, name + extension)
                if os.path.isfile(candidate):
                    return candidate

            return None

        except Exception:
            log.exception("get_file_under_cursor failed")
            return None