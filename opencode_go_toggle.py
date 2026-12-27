import ctypes
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tkinter as tk

import customtkinter as ctk

DB = os.path.expandvars(r"%USERPROFILE%\.local\share\opencode\opencode.db")
BACKUP = os.path.expandvars(r"%USERPROFILE%\.config\opencode\go-toggle-backup.json")

COLS = ["id", "integration_id", "label", "value", "connector_id", "method_id",
        "active", "time_created", "time_updated"]

BG = "#0b0f14"
CARD = "#141a22"
CARD_HOVER = "#18202a"
BORDER = "#232b36"
TEXT = "#f1f5f9"
MUTED = "#8b98a9"
GREEN = "#22c55e"
GREEN_DIM = "#14532d"
RED = "#ef4444"
RED_DIM = "#450a0a"
TRACK_OFF = "#2b3440"


def resource_path(name):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


def icon_dir():
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    return os.path.join(base, "OpenCode Go Toggle", "icons")


def sync_icons():
    dst_dir = icon_dir()
    try:
        os.makedirs(dst_dir, exist_ok=True)
        for name in ("app_on.ico", "app_off.ico"):
            src = resource_path(name)
            dst = os.path.join(dst_dir, name)
            if not os.path.exists(dst) or os.path.getsize(src) != os.path.getsize(dst):
                shutil.copyfile(src, dst)
    except Exception:
        pass


def update_shortcut_icons(logged):
    icon = os.path.join(icon_dir(), "app_on.ico" if logged else "app_off.ico")
    if not os.path.exists(icon):
        return
    appdata = os.environ.get("APPDATA", "")
    userprofile = os.environ.get("USERPROFILE", "")
    shortcuts = [
        os.path.join(appdata, "Microsoft", "Windows", "Start Menu", "Programs",
                     "OpenCode Go Toggle.lnk"),
        os.path.join(userprofile, "Desktop", "OpenCode Go Toggle.lnk"),
    ]
    existing = [p for p in shortcuts if os.path.exists(p)]
    if not existing:
        return
    ps_paths = ",".join("'" + p.replace("'", "''") + "'" for p in existing)
    ps_icon = "'" + icon.replace("'", "''") + "'"
    script = (
        "$ws = New-Object -ComObject WScript.Shell; "
        f"foreach ($p in @({ps_paths})) {{ "
        "$s = $ws.CreateShortcut($p); "
        f"$s.IconLocation = {ps_icon} + ',0'; "
        "$s.Save() }"
    )
    try:
        subprocess.Popen(
            ["powershell", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden",
             "-Command", script],
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except Exception:
        pass
    try:
        for p in existing:
            ctypes.windll.shell32.SHChangeNotify(
                0x00002000, 0x0005, ctypes.c_wchar_p(p), None
            )
    except Exception:
        pass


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
        raise RuntimeError("Kein Backup gefunden")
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


class App(ctk.CTk):
    def __init__(self):
        ctk.set_appearance_mode("dark")
        super().__init__(fg_color=BG)
        self.title("OpenCode Go")
        self.geometry("480x360")
        self.minsize(480, 360)
        self.maxsize(480, 360)
        self.resizable(False, False)

        self.update_idletasks()
        x = (self.winfo_screenwidth() - 480) // 2
        y = (self.winfo_screenheight() - 360) // 2
        self.geometry(f"480x360+{x}+{y}")

        # ---------- Header ----------
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=30, pady=(26, 0))

        badge = ctk.CTkFrame(header, fg_color=CARD, corner_radius=999,
                             border_width=1, border_color=BORDER)
        badge.pack(anchor="w")
        ctk.CTkLabel(badge, text="  OPENCODE  ", font=("Segoe UI", 10, "bold"),
                     text_color=MUTED).pack(padx=6, pady=3)

        ctk.CTkLabel(header, text="Go-Zugang", font=("Segoe UI", 28, "bold"),
                     text_color=TEXT).pack(anchor="w", pady=(10, 0))
        ctk.CTkLabel(header, text="Schalte dein Abo für OpenCode sichtbar oder unsichtbar.",
                     font=("Segoe UI", 12), text_color=MUTED).pack(anchor="w", pady=(2, 0))

        # ---------- Main card ----------
        card = ctk.CTkFrame(self, fg_color=CARD, corner_radius=20,
                            border_width=1, border_color=BORDER)
        card.pack(fill="x", padx=30, pady=(20, 0))

        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=22, pady=22)

        left = ctk.CTkFrame(row, fg_color="transparent")
        left.pack(side="left", fill="both", expand=True)

        self.status_row = ctk.CTkFrame(left, fg_color="transparent")
        self.status_row.pack(anchor="w")

        self.dot = ctk.CTkLabel(self.status_row, text="●", font=("Segoe UI", 14),
                                text_color=GREEN)
        self.dot.pack(side="left")

        self.status = ctk.CTkLabel(self.status_row, text="Angemeldet",
                                   font=("Segoe UI", 17, "bold"), text_color=TEXT)
        self.status.pack(side="left", padx=(6, 0))

        self.subtitle = ctk.CTkLabel(left, text="", font=("Segoe UI", 11),
                                     text_color=MUTED, justify="left", wraplength=250)
        self.subtitle.pack(anchor="w", pady=(4, 0))

        self.var = ctk.IntVar(value=0)
        self.switch = ctk.CTkSwitch(
            row, text="", variable=self.var, command=self.on_switch,
            width=96, height=48, switch_width=84, switch_height=44,
            corner_radius=22, border_width=0,
            fg_color=TRACK_OFF, progress_color=GREEN,
            button_color="#ffffff", button_hover_color="#f1f5f9",
        )
        self.switch.pack(side="right", padx=(10, 0))

        # ---------- Footer info ----------
        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", padx=30, pady=(16, 0))

        self.info = ctk.CTkLabel(footer, text="", font=("Segoe UI", 11),
                                 text_color=MUTED, justify="left", anchor="w")
        self.info.pack(anchor="w", fill="x")

        self.hint = ctk.CTkLabel(self, text="", font=("Segoe UI", 10),
                                 text_color="#5b6776", justify="center")
        self.hint.pack(side="bottom", pady=(0, 18))

        self._icon_on = tk.PhotoImage(file=resource_path("app_on.png"))
        self._icon_off = tk.PhotoImage(file=resource_path("app_off.png"))
        sync_icons()

        self.refresh()

    def _set_icon(self, logged):
        icon_png = self._icon_on if logged else self._icon_off
        try:
            self.iconbitmap(resource_path("app_on.ico" if logged else "app_off.ico"))
        except Exception:
            pass
        try:
            self.iconphoto(True, icon_png)
        except Exception:
            pass
        update_shortcut_icons(logged)

    def refresh(self):
        logged = is_logged_in()
        self._set_icon(logged)
        self.var.set(1 if logged else 0)
        if logged:
            self.dot.configure(text_color=GREEN)
            self.status.configure(text="Angemeldet")
            self.subtitle.configure(text="OpenCode weiß, dass du ein Go-Abo hast.")
            self.info.configure(text="Dein Go-Abo ist aktiv und sichtbar.",
                                text_color=MUTED)
            self.hint.configure(text="Tipp: OpenCode vor dem Umschalten schließen")
        else:
            self.dot.configure(text_color=RED)
            self.status.configure(text="Abgemeldet")
            self.subtitle.configure(text="OpenCode weiß nicht, dass du ein Go-Abo hast.")
            self.info.configure(text="Dein Go-Abo ist für OpenCode unsichtbar.",
                                text_color=MUTED)
            self.hint.configure(text="Backup gesichert – jederzeit wiederherstellbar")

    def on_switch(self):
        desired_on = bool(self.var.get())
        currently_on = is_logged_in()
        if desired_on == currently_on:
            return
        self.switch.configure(state="disabled")
        self.info.configure(text="Einen Moment …", text_color=MUTED)
        self.update_idletasks()
        try:
            if desired_on:
                do_login()
            else:
                do_logout()
        except Exception as e:
            self.refresh()
            self.info.configure(text=str(e), text_color=RED)
        else:
            self.refresh()
            self.info.configure(
                text="Wiederhergestellt – Go-Abo ist aktiv." if desired_on
                else "Abgemeldet – Go-Abo ist versteckt.", text_color=MUTED)
        finally:
            self.switch.configure(state="normal")


if __name__ == "__main__":
    App().mainloop()
