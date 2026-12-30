import ctypes
import tkinter as tk
import threading
import time
from mss import MSS, tools
from pynput import keyboard
from sender import send_image
from collections import deque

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
CHANGE_COLOR = "#ff0000"
HOTKEY = "<shift>+<alt>+s"
VANISH_KEY = "<shift>+<alt>+i"
CONTEXT_CLEAR_KEY = "<shift>+<alt>+r"

recent_context: deque[str] = deque(maxlen=2)
context_lock = threading.Lock()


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
        win.configure(bg="#1e1e2e")
        win.geometry("680x360+40+40")  # slightly roomier for larger JP text

        win.protocol("WM_DELETE_WINDOW", win.withdraw)
        win.bind("<Escape>", lambda e: win.withdraw())

        text = tk.Text(
            win,
            wrap="word",
            bg="#1e1e2e",
            fg="#cdd6f4",
            insertbackground="#cdd6f4",
            padx=16,
            pady=14,
            relief="flat",
            borderwidth=0,
            spacing1=2,
            spacing3=4,
        )

        # Typography & color hierarchy
        text.tag_configure(
            "header",
            font=("Segoe UI", 9, "bold"),
            foreground="#6c7086",
            spacing3=6,
        )
        text.tag_configure(
            "jp",
            font=("Yu Gothic UI", 15, "bold"),
            foreground="#f5e0dc",
            spacing1=6,
            spacing3=4,
        )
        text.tag_configure(
            "kana",
            font=("Yu Gothic UI", 11),
            foreground="#a6adc8",
        )
        text.tag_configure(
            "romaji",
            font=("Segoe UI", 10, "italic"),
            foreground="#7f849c",
            spacing3=8,
        )
        text.tag_configure(
            "label_lit",
            font=("Segoe UI", 10, "bold"),
            foreground="#f9e2af",
        )
        text.tag_configure(
            "label_nat",
            font=("Segoe UI", 10, "bold"),
            foreground="#a6e3a1",
        )
        text.tag_configure(
            "body",
            font=("Segoe UI", 11),
            foreground="#cdd6f4",
            spacing3=4,
        )
        text.tag_configure(
            "notes_hdr",
            font=("Segoe UI", 9, "bold"),
            foreground="#89b4fa",
            spacing1=6,
        )
        text.tag_configure(
            "notes",
            font=("Segoe UI", 10),
            foreground="#9399b2",
            lmargin1=14,
            lmargin2=14,
            spacing1=2,
        )
        text.tag_configure(
            "warn",
            font=("Segoe UI", 10, "bold"),
            foreground="#f38ba8",
            spacing1=6,
        )
        text.tag_configure(
            "divider",
            foreground="#45475a",
            spacing1=6,
            spacing3=6,
        )

        scrollbar = tk.Scrollbar(win, command=text.yview)
        text.configure(yscrollcommand=scrollbar.set)

        scrollbar.pack(side="right", fill="y")
        text.pack(side="left", fill="both", expand=True)

        self.win = win
        self.text = text

    def show_async(self, payload: dict, elapsed_ms: float):
        """Safe to call from any background worker thread."""
        self.root.after(0, self._update, payload, elapsed_ms)

    def _update(self, payload: dict, elapsed_ms: float):
        """Runs strictly on the tkinter main thread."""
        self._ensure_window()
        t = self.text
        t.configure(state="normal")
        t.delete("1.0", "end")

        units = payload.get("translation", {}).get("units", [])
        if not units:
            t.insert(
                "end",
                f"[{elapsed_ms / 1000:.2f}s] (No translation units returned)",
                "header",
            )
            t.configure(state="disabled")
            self.win.deiconify()
            self.win.lift()
            return

        t.insert(
            "end",
            f"Translation ({elapsed_ms / 1000:.2f}s)  •  {len(units)} unit(s)\n",
            "header",
        )

        for i, u in enumerate(units, start=1):
            if i > 1:
                t.insert(
                    "end", "────────────────────────────────────────\n", "divider")

            t.insert("end", f"[{i}] ", "header")
            t.insert("end", f"{u['reconstructed_jp']}\n", "jp")

            if hiragana := u.get("hiragana"):
                t.insert("end", f"{hiragana}\n", "kana")
            if romaji := u.get("romaji"):
                t.insert("end", f"{romaji}\n", "romaji")

            t.insert("end", "LIT   ", "label_lit")
            t.insert("end", f"{u['literal_en']}\n", "body")

            t.insert("end", "NAT   ", "label_nat")
            t.insert("end", f"{u['natural_en']}\n", "body")

            if notes := u.get("intuition_notes"):
                t.insert("end", "Notes\n", "notes_hdr")
                for n in notes:
                    t.insert("end", f"• {n}\n", "notes")

            if warn := u.get("ocr_warning"):
                t.insert("end", f"⚠ OCR Warning: {warn}\n", "warn")

        t.configure(state="disabled")  # read-only, still selectable/copyable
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
                                                VANISH_KEY: self._trigger_vanish,
                                                CONTEXT_CLEAR_KEY: self.reset_context}
                                               )
        self.listener.start()

        print(
            f"Drag the green border to move. Press {HOTKEY} to capture and translate.")
        print(f"Press {HOTKEY} to capture image and translate, {VANISH_KEY} to hide the border, {CONTEXT_CLEAR_KEY} to clear context.")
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
            with context_lock:
                ctx_snapshot = list(recent_context)
            t0 = time.perf_counter()
            print("Sending image")
            resp = send_image(image, previous_context=ctx_snapshot)

            # Append successful translation:
            full_text = resp.get("parsed_text", {}).get(
                "full_text", "").strip()
            if full_text:
                with context_lock:
                    if not recent_context or recent_context[-1] != full_text:
                        recent_context.append(full_text)

            print(f"Sent to backend | bbox={bbox} |")
            elapsed_ms = (time.perf_counter() - t0) * 1000
            formatted = format_translation(resp, elapsed_ms)
            print(formatted)                 # keep terminal log
            # thread-safe UI update via root.after
            self.popup.show_async(resp, elapsed_ms)

        except Exception as e:
            print(f"Send failed; {e}")

    def _trigger_vanish(self):
        self.root.after(0, self.border_vanish)

    def border_vanish(self):
        if self.visible:
            self._set_border_color(CHROMA_KEY)
            print("Border is hidden.")
            self.visible = False
        else:
            self._set_border_color(BORDER_COLOR)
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
                self.flash_border()  # blinks red twice immediately on capture
                threading.Thread(
                    target=self._send_in_background,
                    args=(image, bbox),
                    daemon=True,
                ).start()
            else:
                print("No image captured")

    def reset_context(self):
        with context_lock:
            recent_context.clear()
        print("[context] cleared")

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

    def flash_border(self, color: str = "#ff3333", flashes: int = 2, interval_ms: int = 120):
        """Blink the border non-blockingly using root.after."""
        if not self.visible:
            return  # Don't flash if the user hid the border with VANISH_KEY

        def _step(remaining: int, is_on: bool):
            if remaining <= 0:
                self._set_border_color(
                    BORDER_COLOR if self.visible else CHROMA_KEY)
                return
            self._set_border_color(color if is_on else BORDER_COLOR)
            self.root.after(interval_ms, _step, remaining - 1, not is_on)

        # flashes * 2 steps = on, off, on, off -> back to green
        _step(flashes * 2, True)

    def _set_border_color(self, color):
        self.root.configure(bg=color)
        self.grip_tl.configure(bg=color)
        self.grip_br.configure(bg=color)
        pass


if __name__ == "__main__":
    CaptureBox()
