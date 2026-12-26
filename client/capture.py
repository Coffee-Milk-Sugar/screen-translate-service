import ctypes
import tkinter as tk
import threading
from mss import MSS, tools
from pynput import keyboard
from sender import send_image


# 1. Fix Windows DPI scaling BEFORE creating any tkinter windows
#    2 = PROCESS_PER_MONITOR_DPI_AWARE
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass

BORDER = 4
# Bright magenta -> Windows treats this as invisible & click-through
CHROMA_KEY = "#ff00ff"
BORDER_COLOR = "#00ff00"
HOTKEY = "<ctrl>+<shift>+s"
VANISH_KEY = "<ctrl>+<shift>+i"
PATH = r"C:\Users\Smile\Desktop\screenshot_samples\\"


class CaptureBox:
    def __init__(self):
        self.root = tk.Tk()
        # No title bar / window frame
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)          # Always on top
        self.root.attributes("-transparentcolor", CHROMA_KEY)
        # Outer frame acts as visible border
        self.root.configure(bg=BORDER_COLOR)
        # width x height + x + y
        self.root.geometry("400x120+300+300")
        self.visible = True

        # Transparent inner cutout (leaves a BORDER-pixel colored edge around it)
        self.inner = tk.Frame(self.root, bg=CHROMA_KEY)
        self.inner.pack(fill="both", expand=True, padx=BORDER, pady=BORDER)

        # Resizable bottom-right corner grip
        self.grip = tk.Frame(
            self.root,
            bg=BORDER_COLOR,
            width=14,
            height=14,
            cursor="size_nw_se",
        )
        self.grip.place(relx=1.0, rely=1.0, anchor="se")

        self._resize_start_x = 0
        self._resize_start_y = 0
        self._start_w = 0
        self._start_h = 0

        self.grip.bind("<ButtonPress-1>", self._start_resize)
        self.grip.bind("<B1-Motion>", self._on_resize)

        # Drag handling bound to the colored border
        self._drag_x = 0
        self._drag_y = 0
        self.root.bind("<ButtonPress-1>", self._start_drag)
        self.root.bind("<B1-Motion>", self._on_drag)

        # Press Esc while border is focused to quit cleanly
        self.root.bind("<Escape>", lambda e: self.root.destroy())

        # Start global hotkey listener on a background thread
        self.listener = keyboard.GlobalHotKeys({HOTKEY: self._trigger_capture,
                                                VANISH_KEY: self._trigger_vanish}
                                               )
        self.listener.start()

        print(
            f"Drag the green border to move. Press {HOTKEY} to capture test_capture.png.")
        print(f"Press {VANISH_KEY} to hide the border.")
        self.root.mainloop()

    def _start_drag(self, event):
        self._drag_x = event.x
        self._drag_y = event.y

    def _on_drag(self, event):
        x = self.root.winfo_x() + (event.x - self._drag_x)
        y = self.root.winfo_y() + (event.y - self._drag_y)
        self.root.geometry(f"+{x}+{y}")

    def _trigger_capture(self):
        # Thread-safe handoff from pynput background thread -> tkinter main thread
        self.root.after(0, self.capture)

    def _send_in_background(self, image: bytes, bbox: dict):
        try:
            resp = send_image(image)
            print(f"Sent to backend | bbox={bbox} | response={resp}")
        except Exception as e:
            print(f"Send failed; {e}")

    def _trigger_vanish(self):
        self.root.after(0, self.border_vanish)

    def border_vanish(self):
        if self.visible:
            self.root.configure(bg=CHROMA_KEY)
            self.grip.configure(bg=CHROMA_KEY)
            print("Border is hidden.")
            self.visible = False
        else:
            self.root.configure(bg=BORDER_COLOR)
            self.grip.configure(bg=BORDER_COLOR)
            print("Border is shown.")
            self.visible = True

    def capture(self):

        # Offset inward by BORDER so the green frame is never captured
        bbox = {
            "left": self.root.winfo_rootx() + BORDER,
            "top": self.root.winfo_rooty() + BORDER,
            "width": self.root.winfo_width() - (BORDER * 2),
            "height": self.root.winfo_height() - (BORDER * 2),
        }
        with MSS() as sct:
            shot = sct.grab(bbox)
            image = tools.to_png(shot.rgb, shot.size)
            if image:
                threading.Thread(
                    target=self._send_in_background,
                    args=(image, bbox),
                    daemon=True,
                ).start()
                with open(PATH + "capture_sample.png", "wb") as f:
                    f.write(image)
            else:
                print("No image captured")

    def _start_resize(self, event):
        self._resize_start_x = event.x_root
        self._resize_start_y = event.y_root
        self._start_w = self.root.winfo_width()
        self._start_h = self.root.winfo_height()
        return "break"  # Stop event from also triggering window drag on self.root

    def _on_resize(self, event):
        dx = event.x_root - self._resize_start_x
        dy = event.y_root - self._resize_start_y

        new_w = max(80, self._start_w + dx)  # Prevent collapsing too small
        new_h = max(40, self._start_h + dy)

        self.root.geometry(f"{new_w}x{new_h}")
        return "break"


if __name__ == "__main__":
    CaptureBox()
