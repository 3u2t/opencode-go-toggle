import json
import os
import sqlite3
import tkinter as tk
from tkinter import messagebox

DB = os.path.expandvars(r"%USERPROFILE%\.local\share\opencode\opencode.db")
BACKUP = os.path.expandvars(r"%USERPROFILE%\.config\opencode\go-toggle-backup.json")

COLS = ["id", "integration_id", "label", "value", "connector_id", "method_id",
        "active", "time_created", "time_updated"]

BG = "#f4f6fb"
CARD = "#ffffff"
TEXT = "#1f2937"
MUTED = "#6b7280"
GREEN = "#22c55e"
GREEN_DARK = "#16a34a"
RED = "#ef4444"
GRAY = "#9ca3af"
TRACK_OFF = "#d1d5db"


def connect():
    return sqlite3.connect(DB)


def is_logged_in():
    con = connect()
    try:
        n = con.execute(
            "SELECT COUNT(*) FROM credential WHERE integration_id='opencode'"
        ).fetchone()[0]
        return n > 0
    finally:
        con.close()


def fetch_opencode_rows():
    con = connect()
    try:
        rows = con.execute(
            "SELECT id,integration_id,label,value,connector_id,method_id,active,"
            "time_created,time_updated FROM credential WHERE integration_id='opencode'"
        ).fetchall()
        return [dict(zip(COLS, r)) for r in rows]
    finally:
        con.close()


def do_logout():
    rows = fetch_opencode_rows()
    if not rows:
        return
    with open(BACKUP, "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2)
    con = connect()
    try:
        con.execute("DELETE FROM credential WHERE integration_id='opencode'")
        con.commit()
    finally:
        con.close()


def do_login():
    if is_logged_in():
        return
    if not os.path.exists(BACKUP):
        raise RuntimeError("Kein Backup gefunden - kann nicht wieder anmelden")
    with open(BACKUP, encoding="utf-8") as f:
        rows = json.load(f)
    if not rows:
        raise RuntimeError("Backup ist leer")
    con = connect()
    try:
        con.execute("DELETE FROM credential WHERE integration_id='opencode'")
        for d in rows:
            con.execute(
                "INSERT INTO credential (id,integration_id,label,value,connector_id,"
                "method_id,active,time_created,time_updated) VALUES (?,?,?,?,?,?,?,?,?)",
                (d["id"], d["integration_id"], d["label"], d["value"], d["connector_id"],
                 d["method_id"], d["active"], d["time_created"], d["time_updated"]),
            )
        con.commit()
    finally:
        con.close()


class ToggleSwitch(tk.Canvas):
    def __init__(self, parent, on_toggle, width=96, height=48):
        super().__init__(parent, width=width, height=height,
                         bg=CARD, highlightthickness=0, cursor="hand2")
        self.on_toggle = on_toggle
        self.w = width
        self.h = height
        self.state = False  # False = off (logged out)
        self.animating = False
        self.knob_x = 6  # current knob left
        self.target_x = 6
        self.bind("<Button-1>", self._click)
        self._draw()

    def set_state(self, state, animate=True):
        self.state = bool(state)
        self.target_x = (self.w - self.h + 6) if self.state else 6
        if animate:
            self._animate()
        else:
            self.knob_x = self.target_x
            self._draw()

    def _click(self, _event=None):
        if self.animating:
            return
        self.on_toggle()

    def _animate(self):
        self.animating = True
        step = 6 if self.knob_x < self.target_x else -6
        self.knob_x += step
        if (step > 0 and self.knob_x >= self.target_x) or (step < 0 and self.knob_x <= self.target_x):
            self.knob_x = self.target_x
            self.animating = False
        self._draw()
        if self.animating:
            self.after(12, self._animate)

    def _draw(self):
        self.delete("all")
        r = self.h // 2
        # track
        color = GREEN if self.state else TRACK_OFF
        self.create_oval(0, 0, self.h, self.h, fill=color, outline=color)
        self.create_oval(self.w - self.h, 0, self.w, self.h, fill=color, outline=color)
        self.create_rectangle(r, 0, self.w - r, self.h, fill=color, outline=color)
        # knob
        k = self.h - 12
        self.create_oval(self.knob_x, 6, self.knob_x + k, 6 + k,
                         fill="#ffffff", outline="#e5e7eb", width=1)
        # inner dot
        cx = self.knob_x + k // 2
        cy = 6 + k // 2
        dot_color = GREEN_DARK if self.state else GRAY
        self.create_oval(cx - 4, cy - 4, cx + 4, cy + 4, fill=dot_color, outline="")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("OpenCode Go Toggle")
        self.geometry("440x300")
        self.resizable(False, False)
        self.configure(bg=BG)

        # center window
        self.update_idletasks()
        x = (self.winfo_screenwidth() - 440) // 2
        y = (self.winfo_screenheight() - 300) // 2
        self.geometry(f"440x300+{x}+{y}")

        # header
        header = tk.Frame(self, bg=BG)
        header.pack(fill="x", padx=28, pady=(22, 4))
        tk.Label(header, text="OpenCode Go", font=("Segoe UI", 20, "bold"),
                 fg=TEXT, bg=BG).pack(anchor="w")
        tk.Label(header, text="Konto-Umschalter", font=("Segoe UI", 11),
                 fg=MUTED, bg=BG).pack(anchor="w")

        # card
        card = tk.Frame(self, bg=CARD, bd=0, highlightthickness=1,
                        highlightbackground="#e5e7eb")
        card.pack(fill="x", padx=28, pady=14)

        row = tk.Frame(card, bg=CARD)
        row.pack(fill="x", padx=20, pady=18)

        left = tk.Frame(row, bg=CARD)
        left.pack(side="left", fill="y")
        self.status_title = tk.Label(left, text="Status", font=("Segoe UI", 10, "bold"),
                                    fg=MUTED, bg=CARD)
        self.status_title.pack(anchor="w")
        self.status_text = tk.Label(left, text="", font=("Segoe UI", 13, "bold"),
                                   fg=TEXT, bg=CARD)
        self.status_text.pack(anchor="w", pady=(2, 0))
        self.sub_text = tk.Label(left, text="", font=("Segoe UI", 9),
                                 fg=MUTED, bg=CARD, wraplength=230, justify="left")
        self.sub_text.pack(anchor="w", pady=(4, 0))

        self.switch = ToggleSwitch(row, self.toggle)
        self.switch.pack(side="right", padx=(12, 0))

        # footer info
        self.info = tk.Label(self, text="", font=("Segoe UI", 9), fg=MUTED, bg=BG,
                             wraplength=384, justify="center")
        self.info.pack(pady=(6, 2))

        self.hint = tk.Label(self, text="", font=("Segoe UI", 8), fg="#9ca3af", bg=BG,
                             wraplength=384, justify="center")
        self.hint.pack(pady=(0, 14))

        self.refresh()

    def refresh(self):
        logged = is_logged_in()
        self.switch.set_state(logged, animate=False)
        if logged:
            self.status_text.config(text="Angemeldet", fg=GREEN_DARK)
            self.sub_text.config(text="OpenCode weiß, dass du\nein Go-Abo hast.")
            self.info.config(text="Go-Abo ist aktiv und sichtbar für OpenCode.")
            self.hint.config(text="Zum dauerhaften Ausblenden OpenCode vorher schließen.")
        else:
            self.status_text.config(text="Abgemeldet", fg=RED)
            self.sub_text.config(text="OpenCode weiß nicht,\ndass du ein Go-Abo hast.")
            self.info.config(text="Go-Abo ist für OpenCode unsichtbar.")
            self.hint.config(text="Backup vorhanden – jederzeit wiederherstellbar.")

    def toggle(self):
        self.switch.animating = True  # lock
        self.info.config(text="Bitte warten …")
        self.update_idletasks()
        try:
            if is_logged_in():
                do_logout()
                messagebox.showinfo("Fertig",
                                    "Abgemeldet. OpenCode weiß jetzt nicht mehr,\n"
                                    "dass du ein Go-Abo hast.")
            else:
                do_login()
                messagebox.showinfo("Fertig",
                                    "Wieder angemeldet. Dein Go-Abo ist wieder aktiv.")
        except Exception as e:
            messagebox.showerror("Fehler", str(e))
        finally:
            self.switch.animating = False
            self.refresh()


if __name__ == "__main__":
    App().mainloop()
