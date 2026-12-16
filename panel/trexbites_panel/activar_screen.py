#!/usr/bin/env python3
""""Esta tele no está activada": shown by trexbites-activar.service instead of
the TV until T-Rex Bites activates this box (see licencia.py).

It shows the box's code; T-Rex Bites registers it in T-Rex Estudio and the
panel picks up the license by itself in a few seconds.

Standard library + Tkinter only: it runs with the system's python3.
"""

import json
import sys
import tkinter as tk
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import licencia  # noqa: E402

STATUS_FILE = licencia.STATE_DIR / "activacion.json"  # written by the panel
WHATSAPP = "+56 9 3776 6334"

BG = "#1e3354"
PANEL = "#2a4470"
TEXT = "#fff8e8"
MUTED = "#c4d1e5"
YELLOW = "#f7c74a"
RED = "#ff8fa8"
LOGO = Path(__file__).resolve().parent.parent / "static" / "brand" / "tv-128.png"


def read_status():
    try:
        return json.loads(STATUS_FILE.read_text())
    except (OSError, ValueError):
        return {}


class ActivateScreen:

    def __init__(self, root):
        self.root = root
        w, h = root.winfo_screenwidth(), root.winfo_screenheight()
        scale = max(0.6, min(w / 1280, h / 720))
        f = lambda size, bold=False: ("DejaVu Sans", int(size * scale), "bold" if bold else "normal")  # noqa: E731

        root.title("T-Rex Bites - Activación")
        root.configure(bg=BG, cursor="none")
        root.geometry(f"{w}x{h}+0+0")
        root.attributes("-fullscreen", True)

        box = tk.Frame(root, bg=BG)
        box.place(relx=0.5, rely=0.5, anchor="center")
        try:
            self.logo = tk.PhotoImage(file=str(LOGO))
            tk.Label(box, image=self.logo, bg=BG).pack(pady=(0, int(12 * scale)))
        except (tk.TclError, OSError):
            self.logo = None
        tk.Label(box, text="Esta tele todavía no está activada", font=f(36, True), fg=YELLOW, bg=BG).pack()
        tk.Label(box, text="Para activarla, envía este código a T-Rex Bites:", font=f(20), fg=MUTED,
                 bg=BG).pack(pady=(int(18 * scale), int(10 * scale)))
        card = tk.Frame(box, bg=PANEL, padx=int(40 * scale), pady=int(14 * scale))
        card.pack()
        self.code = tk.Label(card, text="", font=("DejaVu Sans Mono", int(64 * scale), "bold"), fg=TEXT, bg=PANEL)
        self.code.pack()
        tk.Label(box, text=f"WhatsApp {WHATSAPP}", font=f(22, True), fg=TEXT, bg=BG).pack(pady=(int(18 * scale), 0))
        self.status = tk.Label(box, text="", font=f(17), fg=MUTED, bg=BG, wraplength=int(900 * scale))
        self.status.pack(pady=(int(14 * scale), 0))
        self.refresh()
        root.after(300, root.focus_force)

    def refresh(self):
        info = licencia.status()
        self.code.configure(text=info["codigo"] or "— sin tarjeta de red —")
        status = read_status()
        if status.get("conectada") is False:
            self.status.configure(text="La tele no tiene internet. Conéctala al WiFi o con un cable para activarla.",
                                  fg=RED)
        else:
            self.status.configure(text=status.get("mensaje") or "Esperando la activación… empieza sola apenas esté lista.",
                                  fg=MUTED)
        self.root.after(5000, self.refresh)


def main():
    root = tk.Tk()
    ActivateScreen(root)
    root.mainloop()


if __name__ == "__main__":
    main()
