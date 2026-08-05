import tkinter as tk
from PIL import Image, ImageTk


class HoverPopup:
    """
    A small borderless, always-on-top window that appears beside the
    cursor and shows a preview image. It has no idea how previews are
    generated, no idea what "indexing" means - it only ever receives
    a path to draw, a "show loading" instruction, or a "hide" instruction.
    """

    OFFSET_X = 20
    OFFSET_Y = 20

    def __init__(self, root: tk.Tk, max_size: int = 320):
        self.max_size = max_size

        self.window = tk.Toplevel(root)
        self.window.overrideredirect(True)  # no title bar / OS chrome
        self.window.attributes("-topmost", True)
        self.window.withdraw()  # start hidden

        self.label = tk.Label(self.window, bg="white", bd=1, relief="solid")
        self.label.pack()

        self._current_image = None  # keep a reference so Tk doesn't GC it
        self._visible = False

    # -----------------------------
    # Public API
    # -----------------------------

    def show_loading(self, x: int, y: int):
        self.label.configure(image="", text="Loading preview...", width=20, height=6)
        self._current_image = None
        self._move_to(x, y)
        self._show()

    def show_preview(self, image_path: str, x: int, y: int):
        try:
            img = Image.open(image_path)
            img.thumbnail((self.max_size, self.max_size))
            self._current_image = ImageTk.PhotoImage(img)
        except (OSError, ValueError):
            self.show_unavailable(x, y)
            return

        self.label.configure(image=self._current_image, text="", width=0, height=0)
        self._move_to(x, y)
        self._show()

    def show_unavailable(self, x: int, y: int):
        self.label.configure(image="", text="Preview unavailable", width=20, height=6)
        self._current_image = None
        self._move_to(x, y)
        self._show()

    def move(self, x: int, y: int):
        """Reposition without changing content - called while still hovering the same file."""
        if self._visible:
            self._move_to(x, y)

    def hide(self):
        if self._visible:
            self.window.withdraw()
            self._visible = False

    # -----------------------------
    # Internal
    # -----------------------------

    def _move_to(self, x: int, y: int):
        self.window.geometry(f"+{x + self.OFFSET_X}+{y + self.OFFSET_Y}")

    def _show(self):
        self.window.deiconify()
        self._visible = True