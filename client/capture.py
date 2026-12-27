import ctypes
import tkinter as tk
import threading
import time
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
HOTKEY = "<shift>+<alt>+s"
VANISH_KEY = "<shift>+<alt>+i"
PATH = r"C:\Users\Smile\Desktop\screenshot_samples\\"


def format_translation(payload: dict, elapsed_ms: float) -> str:
    units = payload.get("translation", {}).get("units", [])
    if not units:
        return f"[{elapsed_ms / 1000:.2f}s] (No translation units returned)"

    blocks = [
        f"=== Translation ({elapsed_ms / 1000:.2f}s) | {len(units)} unit(s) ==="]

    for i, u in enumerate(units, start=1):
        lines = [f"\n[{i}] JP : {u['reconstructed_jp']}"]
        if hiragana := u.get("hiragana"):
            lines.append(f"    Kana: {hiragana}")
        if romaji := u.get("romaji"):
            lines.append(f"    Romaji: {romaji}")
        lines.extend([
            f"    LIT: {u['literal_en']}",
            f"    NAT: {u['natural_en']}",
        ])
        if notes := u.get("intuition_notes"):
            lines.append("    Notes:")
            lines.extend(f"      - {n}" for n in notes)
        if warn := u.get("ocr_warning"):
            lines.append(f"    OCR Warning: {warn}")
        blocks.append("\n".join(lines))

    return "\n".join(blocks)


class TranslationPopup:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.win: tk.Toplevel | None = None
        self.text: tk.Text | None = None

    def _ensure_window(self):
        if self.win is not None and self.win.winfo_exists():
            return

        win = tk.Toplevel(self.root)
        win.title("Translation")
        win.attributes("-topmost", True)
        win.configure(bg="#1e1e1e")
        win.geometry("560x280+40+40")  # default size + top-left offset

        # Close button just hides it instead of destroying state
        win.protocol("WM_DELETE_WINDOW", win.withdraw)

        # Escape hides the popup quickly
        win.bind("<Escape>", lambda e: win.withdraw())

        text = tk.Text(
            win,
            wrap="word",
            bg="#1e1e1e",
            fg="#f0f0f0",
            insertbackground="#f0f0f0",
            font=("Consolas", 10),
            padx=10,
            pady=10,
            relief="flat",
            borderwidth=0,
        )
        scrollbar = tk.Scrollbar(win, command=text.yview)
        text.configure(yscrollcommand=scrollbar.set)

        scrollbar.pack(side="right", fill="y")
        text.pack(side="left", fill="both", expand=True)

        self.win = win
        self.text = text

    def show_async(self, formatted_text: str):
        """Safe to call from any background worker thread."""
        self.root.after(0, self._update, formatted_text)

    def _update(self, formatted_text: str):
        """Runs strictly on the tkinter main thread."""
        self._ensure_window()
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.insert("1.0", formatted_text)
        # read-only, still selectable/copyable
        self.text.configure(state="disabled")

        self.win.deiconify()
        self.win.lift()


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
        self.popup = TranslationPopup(self.root)
        self.visible = True

        # Transparent inner cutout (leaves a BORDER-pixel colored edge around it)
        self.inner = tk.Frame(self.root, bg=CHROMA_KEY)
        self.inner.pack(fill="both", expand=True, padx=BORDER, pady=BORDER)

        # Resizable bottom-right corner grip
        self.grip_br = tk.Frame(
            self.root,
            bg=BORDER_COLOR,
            width=14,
            height=14,
            cursor="size_nw_se",
        )
        self.grip_br.place(relx=1.0, rely=1.0, anchor="se")

        # Resizable top-left corner grip
        self.grip_tl = tk.Frame(
            self.root,
            bg=BORDER_COLOR,
            width=14,
            height=14,
            cursor="size_nw_se",
        )
        self.grip_tl.place(relx=0.0, rely=0.0, anchor="nw")

        self._resize_start_x = 0
        self._resize_start_y = 0
        self._start_w = 0
        self._start_h = 0

        self.grip_br.bind("<ButtonPress-1>", self._start_resize)
        self.grip_br.bind("<B1-Motion>", self._on_resize)

        self.grip_tl.bind("<ButtonPress-1>", self._start_resize_tl)
        self.grip_tl.bind("<B1-Motion>", self._on_resize_tl)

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
            t0 = time.perf_counter()
            resp = send_image(image)
            print(f"Sent to backend | bbox={bbox} |")
            elapsed_ms = (time.perf_counter() - t0) * 1000
            formatted = format_translation(resp, elapsed_ms)
            print(formatted)                 # keep terminal log
            # thread-safe UI update via root.after
            self.popup.show_async(formatted)

        except Exception as e:
            print(f"Send failed; {e}")

    def _trigger_vanish(self):
        self.root.after(0, self.border_vanish)

    def border_vanish(self):
        if self.visible:
            self.root.configure(bg=CHROMA_KEY)
            self.grip_tl.configure(bg=CHROMA_KEY)
            self.grip_br.configure(bg=CHROMA_KEY)
            print("Border is hidden.")
            self.visible = False
        else:
            self.root.configure(bg=BORDER_COLOR)
            self.grip_tl.configure(bg=BORDER_COLOR)
            self.grip_br.configure(bg=BORDER_COLOR)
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

    def _start_resize_tl(self, event):
        self._resize_start_x = event.x_root
        self._resize_start_y = event.y_root
        self._start_w = self.root.winfo_width()
        self._start_h = self.root.winfo_height()
        self._start_win_x = self.root.winfo_x()
        self._start_win_y = self.root.winfo_y()

    def _on_resize_tl(self, event):
        dx = event.x_root - self._resize_start_x
        dy = event.y_root - self._resize_start_y

        min_w, min_h = 80, 40  # prevent inverting/collapsing the box
        new_w = max(min_w, self._start_w - dx)
        new_h = max(min_h, self._start_h - dy)

        # Shift origin only by the amount the size actually changed
        new_x = self._start_win_x + (self._start_w - new_w)
        new_y = self._start_win_y + (self._start_h - new_h)

        self.root.geometry(f"{new_w}x{new_h}+{new_x}+{new_y}")


if __name__ == "__main__":
    CaptureBox()
