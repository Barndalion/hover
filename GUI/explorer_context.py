"""
Windows-specific integration layer.

This is the ONLY file in the project that talks to Windows shell / UI
Automation APIs. HoverController depends solely on the two public
methods below - it never imports win32gui/comtypes directly. That
keeps the controller testable and keeps the inherently fragile,
version-dependent Windows integration contained to one place.

Requires: pywin32, comtypes
    pip install pywin32 comtypes

NOTE: get_file_under_cursor() is the riskiest part of this project.
Explorer's file list is UI-Automation-based rather than a raw
SysListView32, so ElementFromPoint() can occasionally resolve to the
wrong element (a tooltip, a scrollbar, the popup itself). This is a
working starting point, not a finished/tuned component - expect to
iterate on it once you can actually run it against Explorer.
"""

import os

try:
    import win32con  # type: ignore[import-not-found]
    import win32gui  # type: ignore[import-not-found]
    import win32com.client  # type: ignore[import-not-found]
    import comtypes.client  # type: ignore[import-not-found]
except ImportError as e:
    print(e)
    win32con = None
    win32gui = None
    win32com = None
    comtypes = None


class ExplorerContext:
    def __init__(self):
        self._shell = None
        self._uia = None
        self._UIA = None

        if win32com is None:
            return

        try:
            self._shell = win32com.client.Dispatch("Shell.Application")
        except Exception:
            self._shell = None

        if self._shell is None or comtypes is None:
            return

        try:
            self._UIA = comtypes.client.GetModule("UIAutomationCore.dll")
        except Exception as e:
            print(e)
            self._UIA = None

        if self._UIA is None:
            return

        try:
            self._uia = comtypes.client.CreateObject(
                "{ff48dba4-60ef-4201-aa87-54103eef594e}",
                interface=self._UIA.IUIAutomation,
            )
        except Exception:
            self._uia = None

    def get_window_under_cursor(self, x: int, y: int):
        """Return the HWND under the given screen coordinates, or None."""
        if win32gui is None:
            return None
        return win32gui.WindowFromPoint((x, y))

    def get_active_folder(self, hwnd: int = None):
        """
        Return the folder path shown in the Explorer window identified by
        `hwnd`, or the foreground Explorer window if no hwnd is supplied.
        """
        if win32gui is None or self._shell is None:
            return None

        target_hwnd = hwnd if hwnd is not None else win32gui.GetForegroundWindow()
        if target_hwnd is not None and win32con is not None:
            try:
                target_hwnd = win32gui.GetAncestor(target_hwnd, win32con.GA_ROOT)
            except Exception:
                pass

        for window in self._shell.Windows():
            try:
                window_hwnd = int(window.HWND)
                if window_hwnd == target_hwnd:
                    return window.Document.Folder.Self.Path

                if win32con is not None:
                    try:
                        if win32gui.GetAncestor(window_hwnd, win32con.GA_ROOT) == target_hwnd:
                            return window.Document.Folder.Self.Path
                    except Exception:
                        pass
            except Exception:
                continue

        return None

    def get_file_under_cursor(self, x: int, y: int):
        """
        Return the full path of the file under the cursor at screen
        coordinates (x, y), or None if the cursor isn't over a file
        (e.g. it's over empty space, a scrollbar, another app).
        """
        if win32gui is None or self._uia is None or self._UIA is None:
            return None

        hwnd = self.get_window_under_cursor(x, y)
        folder = self.get_active_folder(hwnd)
        if not folder:
            folder = self.get_active_folder()
        if not folder:
            return None

        try:
            element = self._uia.ElementFromPoint(self._UIA.tagPOINT(x, y))
            if element is None:
                return None

            name = element.CurrentName
            if not name:
                return None

            candidate = os.path.join(folder, name)
            return candidate if os.path.isfile(candidate) else None
        except Exception:
            return None