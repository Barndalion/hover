import os

try:
    import win32con
    import win32gui
    import win32com.client
    import comtypes.client
except ImportError:
    win32con = None
    win32gui = None
    win32com = None
    comtypes = None


class ExplorerContext:
    def __init__(self):
        self._shell = None
        self._uia = None
        self._UIA = None

        if win32com is None or comtypes is None:
            return

        try:
            self._shell = win32com.client.Dispatch("Shell.Application")
            self._UIA = comtypes.client.GetModule("UIAutomationCore.dll")
            self._uia = comtypes.client.CreateObject(
                "{ff48dba4-60ef-4201-aa87-54103eef594e}",
                interface=self._UIA.IUIAutomation,
            )
        except Exception:
            self._shell = None
            self._uia = None
            self._UIA = None

    def get_window_under_cursor(self, x: int, y: int):
        if win32gui is None:
            return None

        try:
            return win32gui.WindowFromPoint((x, y))
        except Exception:
            return None

    def get_active_folder(self, hwnd: int = None):
        if win32gui is None or self._shell is None:
            return None

        target_hwnd = hwnd if hwnd is not None else win32gui.GetForegroundWindow()
        try:
            target_hwnd = win32gui.GetAncestor(
                target_hwnd,
                win32con.GA_ROOT,
            )
        except Exception:
            pass

        for window in self._shell.Windows():
            try:
                window_hwnd = int(window.HWND)
                if window_hwnd == target_hwnd:
                    return window.Document.Folder.Self.Path

                if (
                    win32gui.GetAncestor(window_hwnd, win32con.GA_ROOT)
                    == target_hwnd
                ):
                    return window.Document.Folder.Self.Path
            except Exception:
                continue

        return None

    def get_file_under_cursor(self, x: int, y: int):
        if win32gui is None or self._uia is None or self._UIA is None:
            return None

        try:
            hwnd = self.get_window_under_cursor(x, y)
            folder = self.get_active_folder(hwnd)

            if not folder:
                return None

            element = self._uia.ElementFromPoint(
                self._UIA.tagPOINT(x, y)
            )

            if element is None:
                return None

            name = element.CurrentName
       
            candidate = os.path.join(folder, name)

            return candidate if os.path.isfile(candidate) else None

        except Exception as e:
            print(f"UI Automation error: {e}")
            return None