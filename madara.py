from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import ctypes
import math
import time
import tkinter as tk
from tkinter import messagebox

from PIL import ImageTk

from ascii_engine import AsciiEngine, DURATION, ITACHI_START
from timing import SUSANOO_FULL


BG = "#0b0c0f"


def enable_dpi_awareness():

    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except (AttributeError, OSError):
            pass


class MadaraPlayer:
    def __init__(self, root, initial_time=0.0, paused=False):
        self.root = root
        self.current_time = initial_time % DURATION
        self.playing = not paused
        self.columns = 160
        self.pointer = (0.0, 0.0)
        self.pointer_target = (0.0, 0.0)
        self.dirty = True
        self.fullscreen = False
        self.closed = False
        self.last_clock = time.perf_counter()
        self.last_size = (0, 0)
        self.photo = None
        self.after_id = None

        root.configure(bg=BG)
        root.minsize(800, 600)
        width = min(1280, root.winfo_screenwidth() - 80)
        height = min(840, root.winfo_screenheight() - 90)
        x = max(0, (root.winfo_screenwidth() - width) // 2)
        y = max(0, (root.winfo_screenheight() - height) // 2 - 20)
        root.geometry(f"{width}x{height}+{x}+{y}")
        root.protocol("WM_DELETE_WINDOW", self.close)
        self._build_ui()
        self._bind_keys()
        root.update_idletasks()
        self.engine = AsciiEngine()
        self.last_clock = time.perf_counter()
        self._tick()

    def _build_ui(self):
        self.viewport = tk.Canvas(self.root, bg="#07080a", bd=0,
                                  highlightthickness=0)
        self.viewport.pack(fill="both", expand=True)
        self.image_id = self.viewport.create_image(0, 0, anchor="center")
        self.viewport.bind("<Configure>", self._resize)
        self.viewport.bind("<Motion>", self._pointer_move)
        self.viewport.bind("<Leave>", self._pointer_leave)

    def _bind_keys(self):
        self.root.bind("<space>", lambda _event: self._key_action(self.toggle))
        self.root.bind("r", lambda _event: self._key_action(self.restart))
        self.root.bind("R", lambda _event: self._key_action(self.restart))
        for key, target in (("1", 0.0), ("2", 5.0), ("3", 11.0),
                            ("4", ITACHI_START), ("5", ITACHI_START + 3.9),
                            ("6", ITACHI_START + 9.5), ("7", ITACHI_START + SUSANOO_FULL)):
            self.root.bind(key, lambda _event, t=target: self._key_action(lambda: self.seek(t)))
        self.root.bind("<Left>", lambda _event: self._key_action(lambda: self.seek(self.current_time - 1)))
        self.root.bind("<Right>", lambda _event: self._key_action(lambda: self.seek(self.current_time + 1)))
        self.root.bind("f", lambda _event: self._key_action(self.toggle_fullscreen))
        self.root.bind("F", lambda _event: self._key_action(self.toggle_fullscreen))
        self.root.bind("<F11>", lambda _event: self._key_action(self.toggle_fullscreen))
        self.root.bind("<Escape>", lambda _event: self.set_fullscreen(False))

    @staticmethod
    def _key_action(action):
        action()
        return "break"

    def _resize(self, event):
        self.viewport.coords(self.image_id, event.width / 2, event.height / 2)
        self.dirty = True

    def _pointer_move(self, event):
        width, height = self.last_size
        if width < 1 or height < 1:
            return
        x = (event.x - self.viewport.winfo_width() / 2) / (width / 2)
        y = (event.y - self.viewport.winfo_height() / 2) / (height / 2)
        self.pointer_target = (max(-1, min(1, x)), max(-1, min(1, y)))
        self.dirty = True

    def _pointer_leave(self, _event):
        self.pointer_target = (0.0, 0.0)
        self.dirty = True

    def seek(self, value):
        self.current_time = max(0.0, min(DURATION - 0.001, float(value)))
        self.last_clock = time.perf_counter()
        self.dirty = True

    def toggle(self):
        self.playing = not self.playing
        self.last_clock = time.perf_counter()
        self.dirty = True

    def restart(self):
        self.seek(0)
        self.playing = True
        self.viewport.focus_set()

    def toggle_fullscreen(self):
        self.set_fullscreen(not self.fullscreen)

    def set_fullscreen(self, enabled):
        self.fullscreen = bool(enabled)
        self.root.attributes("-fullscreen", self.fullscreen)
        self.dirty = True
        return "break"

    def _render(self):

        width = max(16, self.viewport.winfo_width())
        height = max(9, self.viewport.winfo_height())
        self.last_size = (width, height)
        image = self.engine.render(self.current_time, width, height,
                                   columns=self.columns, pointer=self.pointer)
        self.photo = ImageTk.PhotoImage(image, master=self.root)
        self.viewport.itemconfigure(self.image_id, image=self.photo)

    def _tick(self):
        if self.closed:
            return
        started = time.perf_counter()
        elapsed = started - self.last_clock
        self.last_clock = started
        if self.playing:
            self.current_time = (self.current_time + elapsed) % DURATION
            self.dirty = True
        distance = math.hypot(self.pointer_target[0] - self.pointer[0],
                              self.pointer_target[1] - self.pointer[1])
        if distance > 0.001:
            factor = 1 - math.exp(-8 * min(elapsed, 0.2))
            self.pointer = tuple(a + (b - a) * factor
                                 for a, b in zip(self.pointer, self.pointer_target))
            self.dirty = True
        if self.dirty:
            self.dirty = False
            try:
                self._render()
            except Exception as error:
                messagebox.showerror("No se pudo dibujar la animación", str(error), parent=self.root)
                self.close()
                return
        spent_ms = (time.perf_counter() - started) * 1000
        delay = max(1, int(1000 / 30 - spent_ms)) if self.playing or distance > 0.001 else 60
        self.after_id = self.root.after(delay, self._tick)

    def close(self):
        self.closed = True
        if self.after_id is not None:
            self.root.after_cancel(self.after_id)
            self.after_id = None
        self.root.destroy()


def main():
    parser = argparse.ArgumentParser(description="Madara: animación nativa en caracteres de color.")
    parser.add_argument("--time", type=float, default=0.0, help="Segundo inicial de la secuencia.")
    parser.add_argument("--paused", action="store_true", help="Abrir la animación en pausa.")
    args = parser.parse_args()
    enable_dpi_awareness()
    root = tk.Tk()
    try:
        MadaraPlayer(root, initial_time=args.time, paused=args.paused)
        root.mainloop()
    except Exception as error:
        try:
            messagebox.showerror("No se pudo abrir Madara", str(error), parent=root)
            root.destroy()
        except tk.TclError:
            pass
        raise


if __name__ == "__main__":
    main()
