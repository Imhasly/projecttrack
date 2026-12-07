"""ProjectTrack: small count-up clocks for hours worked on contracts, one per project, side
by side on one card.  Start and stop one, nudge it by five minutes, or type the figure in; only
one project runs at a time.  The totals are kept in hours.json, in Productivity Tools\\Hours
in Documents, so they survive closing the window and restarting the laptop.

The window is a dark card with no Windows frame: drag it anywhere.  face.py draws the shapes.
Started from the Productivity tools launcher, or with pythonw (no console).
"""

from __future__ import annotations

import csv
import ctypes
import json
import re
import subprocess
import time
import tkinter as tk
from datetime import date, datetime, timedelta
from pathlib import Path
from tkinter import font as tkfont

HERE = Path(__file__).resolve().parent


def saved_files() -> Path:
    """Where the clock keeps your hours: Productivity Tools\\Hours in Documents (wherever
    Windows has put Documents), so they are easy to find and outlive the program's folder."""
    documents = ctypes.create_unicode_buffer(260)
    ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, documents)  # 5: the Documents folder
    return Path(documents.value, "Productivity Tools", "Hours")


STATE = saved_files() / "hours.json"
EXPORTS = saved_files()  # "Export hours" writes its CSV files here, beside hours.json

STEP_S = 5 * 60  # the plus and minus buttons, and one segment of the ring
SLEEP_GAP_S = 120  # a tick this late means the laptop was asleep; that time is not counted
FRAME_MS = 150  # how often the window updates
HISTORY_DAYS = 7  # rows in the day-by-day view
RESET_CONFIRM_S = 3.0  # RESET, and a project's remove button, must be clicked twice within this long
CORNER_Y = 216  # height of the RESET and DAYS labels, in the corners below the ring
TOP_Y = 40  # height of the add and remove buttons, in the corners above the ring
NAME_Y = 95  # height of the project's name, inside the dial above the time
NAME_LENGTH = 16  # letters of a project's name that fit inside the dial
SHOW_EVENT_NAME = "ContractClockShow"  # a second start brings the running clock to the front


def show(seconds: float) -> str:
    minutes = int(seconds // 60)
    return f"{minutes // 60} h {minutes % 60:02d} min"


def parse(text: str) -> float | None:
    """A typed figure as seconds: "7:35" is hours and minutes, "7.5" or "7" is hours.
    None when it is not understood."""
    text = text.strip().replace(",", ".")
    if match := re.fullmatch(r"(\d+):([0-5]?\d)", text):
        return int(match[1]) * 3600 + int(match[2]) * 60
    if re.fullmatch(r"\d+(\.\d*)?|\.\d+", text):
        return float(text) * 3600
    return None


def lit_segments(seconds: float) -> int:
    """Finished five-minute segments in the current hour (0-11)."""
    return int(seconds // STEP_S) % 12


def today() -> str:
    return date.today().isoformat()


class Clock:
    """One project's running total, and how much of it was worked on each day.  `advance` is
    called several times a second with the current time.  `day` is the date the time belongs
    to, as "2026-01-15"."""

    def __init__(self, seconds: float = 0.0, days: dict[str, float] | None = None, name: str = "") -> None:
        self.seconds = seconds
        self.days = days if days is not None else {}  # day -> seconds worked that day
        self.name = name
        self.running = False
        self.last = 0.0

    def start(self, now: float) -> None:
        self.running, self.last = True, now

    def stop(self, now: float, day: str) -> None:
        self.advance(now, day)
        self.running = False

    def advance(self, now: float, day: str) -> None:
        if self.running and now - self.last < SLEEP_GAP_S:
            self.adjust(now - self.last, day)
        self.last = now

    def adjust(self, by: float, day: str) -> None:
        """Add time (or take it off) the total and that day; neither goes below zero."""
        by = max(by, -self.seconds)
        self.seconds += by
        self.days[day] = max(0.0, self.days.get(day, 0.0) + by)

    def set(self, seconds: float, day: str) -> None:
        """A typed figure: the difference from the old total is put on (or taken off) that day."""
        self.adjust(seconds - self.seconds, day)

    def reset(self) -> None:
        """Back to zero and paused.  The days already worked stay in the history."""
        self.seconds, self.running = 0.0, False


def start_only(clocks: list[Clock], chosen: Clock, now: float, day: str) -> None:
    """Start one project's clock and pause any other that is running: an hour goes to one
    project, never to two."""
    for clock in clocks:
        if clock.running and clock is not chosen:
            clock.stop(now, day)
    chosen.start(now)


def headline(clocks: list[Clock]) -> str:
    """The window's title, which the taskbar and the Productivity Tools launcher show: the
    running project and its time, or with nothing running the time on all projects together.
    With one project it reads as it did before projects ("2 h 19 min · running · ProjectTrack")."""
    for clock in clocks:
        if clock.running:
            name = f"{clock.name} " if len(clocks) > 1 else ""
            return f"{name}{show(clock.seconds)} · running · ProjectTrack"
    return f"{show(sum(clock.seconds for clock in clocks))} · paused · ProjectTrack"


def last_days(days: dict[str, float], until: date, count: int = HISTORY_DAYS) -> list[tuple[date, float]]:
    """The last `count` days, newest first, with the seconds worked on each (0 if none)."""
    recent = [until - timedelta(days=back) for back in range(count)]
    return [(day, days.get(day.isoformat(), 0.0)) for day in recent]


def load() -> dict:
    try:
        state = json.loads(STATE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return state if isinstance(state, dict) else {}


def clocks_from(state: dict) -> list[Clock]:
    """The saved projects as clocks, always at least one.  A file from before there were
    projects has one total and its days at the top level: that becomes the first project."""
    saved = state.get("projects")
    saved = saved if isinstance(saved, list) and saved else [state]
    clocks = []
    for number, project in enumerate(saved, start=1):
        project = project if isinstance(project, dict) else {}
        seconds, days, name = project.get("seconds", 0), project.get("days"), project.get("name")
        days = days if isinstance(days, dict) else {}
        clocks.append(Clock(
            float(seconds) if isinstance(seconds, (int, float)) else 0.0,
            {day: float(worked) for day, worked in days.items() if isinstance(worked, (int, float))},
            name if isinstance(name, str) and name.strip() else f"Project {number}",
        ))  # fmt: skip
    return clocks


def saved_projects(clocks: list[Clock]) -> list[dict]:
    """The projects as they are written to hours.json."""
    return [{"name": clock.name, "seconds": round(clock.seconds),
             "days": {day: round(worked) for day, worked in sorted(clock.days.items()) if worked >= 1}}
            for clock in clocks]  # fmt: skip


def export_rows(clocks: list[Clock]) -> list[tuple[str, str, float, str]]:
    """The hours for an invoice or a timesheet: one row for each project on each day it was
    worked for a minute or more, as the day, the project, the hours as a decimal and as
    hours:minutes.  By day, then in the order of the clocks."""
    rows = []
    for day in sorted({day for clock in clocks for day in clock.days}):
        for clock in clocks:
            minutes = int(clock.days.get(day, 0) // 60)
            if minutes:
                rows.append((day, clock.name, round(minutes / 60, 2), f"{minutes // 60}:{minutes % 60:02d}"))
    return rows


def write_export(clocks: list[Clock], path: Path) -> None:
    """Write those rows as a CSV file, in the form a spreadsheet opens."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8-sig") as file:
        csv.writer(file).writerows([("Date", "Project", "Hours", "Time"), *export_rows(clocks)])


def moved(order: list, item, by: int) -> list:
    """`order` with `item` swapped with its neighbour on the left (-1) or the right (+1);
    unchanged when it is already at that end."""
    at, order = order.index(item), list(order)
    if 0 <= at + by < len(order):
        order[at], order[at + by] = order[at + by], order[at]
    return order


def spaced(text: str) -> str:
    return " ".join(text)  # wide letter spacing for the small labels


def screen_at(x: int, y: int) -> tuple[int, int, int, int]:
    """The left, top, right and bottom of the screen that point is on (the nearest, if none)."""
    from ctypes import wintypes

    class MonitorInfo(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("screen", wintypes.RECT), ("work", wintypes.RECT),
                    ("flags", wintypes.DWORD)]  # fmt: skip

    user32 = ctypes.windll.user32
    user32.MonitorFromPoint.restype = ctypes.c_void_p
    user32.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
    user32.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.POINTER(MonitorInfo)]
    info = MonitorInfo(size=ctypes.sizeof(MonitorInfo))
    user32.GetMonitorInfoW(user32.MonitorFromPoint(wintypes.POINT(x, y), 2), ctypes.byref(info))  # 2: nearest
    return info.screen.left, info.screen.top, info.screen.right, info.screen.bottom


class Pane:
    """One project's clock on the card: where it is, and what it last showed.  Its canvas items
    (picture, name_item, time_items and so on) are made by Window.build."""

    def __init__(self, clock: Clock) -> None:
        self.clock = clock
        self.left = 0  # the pane's left edge on the card, in 100% sizes
        self.history = False  # showing the day-by-day view instead of the dial
        self.reset_armed_until = self.remove_armed_until = 0.0
        self.shown_key = self.shown_time = None


class Window:
    def __init__(self, show_requested) -> None:
        from PIL import ImageTk

        import face

        self.face, self.image_tk = face, ImageTk
        self.show_requested = show_requested  # () -> bool: has a second start asked for the window?
        state = load()
        self.panes = [Pane(clock) for clock in clocks_from(state)]
        self.saved_minutes: list[int] | None = None
        self.frame = 0
        self.photos: dict[tuple, object] = {}
        self.shown_title: str | None = None
        self.drag: tuple[int, int] | None = None
        self.entry: tk.Entry | None = None  # the box being typed in, if there is one
        self.entry_pane: Pane | None = None
        self.entry_kind = ""  # "time" or "name"

        self.root = root = tk.Tk()
        self.k = k = root.winfo_fpixels("1i") / 96  # display scale
        root.overrideredirect(True)  # no Windows frame
        root.protocol("WM_DELETE_WINDOW", self.close)  # "Close window" on the taskbar button
        root.configure(bg=face.CARD)
        self.icon = ImageTk.PhotoImage(face.icon(64))
        root.iconphoto(True, self.icon)
        self.on_top = tk.BooleanVar(value=bool(state.get("on_top", False)))
        root.attributes("-topmost", self.on_top.get())
        self.position = (state.get("x"), state.get("y"))

        self.canvas = canvas = tk.Canvas(root, highlightthickness=0, bg=face.CARD)
        canvas.pack()
        self.big = tkfont.Font(family="Bahnschrift SemiBold", size=-round(40 * k))
        self.big_narrow = tkfont.Font(family="Bahnschrift SemiBold SemiConden", size=-round(34 * k))
        self.small = tkfont.Font(family="Bahnschrift Light", size=-round(17 * k))
        self.ring = ImageTk.PhotoImage(face.button_ring(k))  # round the add and remove buttons
        self.build()

        canvas.bind("<Button-1>", self.press)
        canvas.bind("<B1-Motion>", self.move)
        canvas.bind("<ButtonRelease-1>", self.release)
        canvas.bind("<Motion>", self.hover)
        canvas.bind("<Button-3>", self.menu)
        self.frameless_extras()
        self.tick()

    def build(self) -> None:
        """Lay the card out for the projects there are now: one clock each, side by side.
        Called at the start, and again when a project is added or removed."""
        face, canvas, k = self.face, self.canvas, self.k
        across = face.W * len(self.panes)
        width, height = round(across * k), round(face.H * k)
        self.root.geometry(f"{width}x{height}")
        self.place(*self.position, width, height)
        canvas.config(width=width, height=height)
        canvas.delete("all")

        def text(x: float, y: float, family: str, px: float, colour: str, **options) -> int:
            return canvas.create_text(x * k, y * k, font=(family, -round(px * k)), fill=colour, **options)

        for index, pane in enumerate(self.panes):  # the pictures first: everything else sits on them
            pane.left = index * face.W
            pane.shown_key = pane.shown_time = None
            pane.picture = canvas.create_image(pane.left * k, 0, anchor="nw")
        text(18, 21, "Bahnschrift Light", 10, face.DIM, text=spaced("PROJECTTRACK"), anchor="w")
        text(across - 21, 21, "Segoe MDL2 Assets", 9, face.DIM, text="")  # close
        text(across - 47, 21, "Segoe MDL2 Assets", 9, face.DIM, text="")  # minimise
        add = [canvas.create_image((across - 21) * k, TOP_Y * k, image=self.ring),
               text(across - 21, TOP_Y, "Segoe MDL2 Assets", 8, face.TEXT, text="")]  # add a project

        for index, pane in enumerate(self.panes):
            left = pane.left
            pane.remove_ring = canvas.create_image((left + 24) * k, TOP_Y * k, image=self.ring)
            pane.remove_label = text(left + 24, TOP_Y, "Segoe MDL2 Assets", 8, face.TEXT)
            pane.name_item = text(left + face.DIAL_X, NAME_Y, "Bahnschrift", 13, face.DIM)
            pane.time_items = [canvas.create_text(0, 0, anchor="sw", fill=colour)
                               for colour in (face.TEXT, face.DIM, face.TEXT, face.DIM)]  # 7 h 35 m
            pane.status = text(left + face.DIAL_X, face.DIAL_Y + 36, "Bahnschrift", 9, face.DIM)
            for name, label in (("minus", "−5"), ("plus", "+5")):
                x, y, _r = face.BUTTONS[name]
                text(left + x, y, "Bahnschrift", 13, face.TEXT, text=label)
            x, y, _r = face.BUTTONS["toggle"]
            pane.glyph = text(left + x, y, "Segoe MDL2 Assets", 16, face.CARD)
            pane.reset_label = text(left + 18, CORNER_Y, "Bahnschrift", 9, face.DIM, text=spaced("RESET"), anchor="w")
            text(left + face.W - 18, CORNER_Y, "Bahnschrift", 9, face.DIM, text=spaced("DAYS"), anchor="e")

            # The day-by-day view: drawn over this clock below the title, hidden until DAYS is clicked.
            pane.tag = f"history{index}"

            def over(item: int, pane: Pane = pane) -> int:
                canvas.itemconfig(item, tags=pane.tag, state="normal" if pane.history else "hidden")
                return item

            over(canvas.create_rectangle(left * k, 29 * k, (left + face.W) * k, height, fill=face.CARD, outline=""))
            pane.history_name = over(text(left + 18, 41, "Bahnschrift", 11, face.DIM, anchor="w"))
            pane.rows = []
            for row in range(HISTORY_DAYS):
                y = 58 + row * 27
                over(canvas.create_rectangle((left + 18) * k, (y + 11) * k, (left + face.W - 18) * k, (y + 13) * k,
                                             fill=face.UNLIT, outline=""))  # fmt: skip
                pane.rows.append((
                    over(text(left + 18, y, "Bahnschrift", 12, face.DIM, anchor="w")),  # the day
                    over(text(left + face.W - 18, y, "Bahnschrift SemiBold", 12, face.TEXT, anchor="e")),  # time worked
                    over(canvas.create_rectangle(0, 0, 0, 0, fill=face.ACCENT, outline="")),  # bar
                    y,
                ))  # fmt: skip
            over(text(left + 18, 254, "Bahnschrift", 9, face.DIM, text=spaced(f"LAST {HISTORY_DAYS} DAYS"), anchor="w"))
            pane.week = over(text(left + face.W - 18, 254, "Bahnschrift SemiBold", 13, face.TEXT, anchor="e"))
            over(text(left + 18, 281, "Bahnschrift", 9, face.DIM, text=spaced("BACK"), anchor="w"))
        for item in add:  # the card's own button: it stays in view over the last clock's day view
            canvas.tag_raise(item)

    # -- the window itself -------------------------------------------------------------------

    def place(self, x, y, width: int, height: int) -> None:
        """Put the card where it was last left, or bottom right; always wholly on one screen,
        the one its top left corner is on.  A card that has grown past the edge moves back in."""
        if not isinstance(x, int) or not isinstance(y, int):
            x = self.root.winfo_screenwidth() - width - round(40 * self.k)
            y = self.root.winfo_screenheight() - height - round(90 * self.k)
        left, top, right, bottom = screen_at(x, y)
        x = max(min(x, right - width), left)  # a card wider than the screen keeps its left end in view
        y = max(min(y, bottom - height), top)
        self.position = (x, y)
        self.root.geometry(f"+{x}+{y}")

    def frameless_extras(self) -> None:
        """A frameless window has no taskbar button, cannot be minimised and has square
        corners; give all three back."""
        self.root.update_idletasks()
        user32, dwm = ctypes.windll.user32, ctypes.windll.dwmapi
        user32.GetParent.restype = ctypes.c_void_p
        user32.GetParent.argtypes = [ctypes.c_void_p]
        user32.GetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int]
        user32.SetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_long]
        dwm.DwmSetWindowAttribute.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32]
        user32.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
        self.handle = handle = user32.GetParent(self.root.winfo_id())
        style = user32.GetWindowLongW(handle, -20)  # extended style
        user32.SetWindowLongW(handle, -20, (style & ~0x80) | 0x40000)  # not a tool window; an app window
        style = user32.GetWindowLongW(handle, -16)
        user32.SetWindowLongW(handle, -16, style | 0x20000)  # may be minimised (also by its taskbar button)
        dwm.DwmSetWindowAttribute(handle, 33, ctypes.byref(ctypes.c_int(2)), 4)  # rounded corners (Windows 11)
        self.root.withdraw()  # the taskbar only notices the new style when the window is shown again
        self.root.after(10, self.root.deiconify)

    def minimise(self) -> None:
        ctypes.windll.user32.ShowWindow(self.handle, 6)  # tkinter cannot minimise a frameless window itself

    def bring_forward(self) -> None:
        ctypes.windll.user32.ShowWindow(self.handle, 9)  # restore if minimised
        self.root.deiconify()
        self.root.attributes("-topmost", True)
        self.root.attributes("-topmost", self.on_top.get())
        self.root.focus_force()

    def menu(self, event) -> None:
        _what, pane = self.hit(event)
        at = self.panes.index(pane) if pane else None
        menu = tk.Menu(self.root, tearoff=False)
        menu.add_command(label="Add project", command=self.add_project)
        if pane and at > 0:
            menu.add_command(label=f"Move {pane.clock.name} left", command=lambda: self.move_project(pane, -1))
        if pane and at < len(self.panes) - 1:
            menu.add_command(label=f"Move {pane.clock.name} right", command=lambda: self.move_project(pane, +1))
        menu.add_command(label="Export hours", command=self.export)
        menu.add_checkbutton(label="Keep on top", variable=self.on_top, command=self.on_top_changed)
        menu.add_command(label="Close", command=self.close)
        menu.tk_popup(event.x_root, event.y_root)

    def on_top_changed(self) -> None:
        self.root.attributes("-topmost", self.on_top.get())
        self.save()

    # -- drawing -----------------------------------------------------------------------------

    def refresh(self) -> None:
        for pane in self.panes:
            self.refresh_pane(pane)
        title = headline([pane.clock for pane in self.panes])
        if title != self.shown_title:
            self.shown_title = title
            self.root.title(title)
        minutes = [int(pane.clock.seconds // 60) for pane in self.panes]
        if minutes != self.saved_minutes:
            self.saved_minutes = minutes
            self.save()

    def refresh_pane(self, pane: Pane) -> None:
        face, clock, canvas = self.face, pane.clock, self.canvas
        pulse = PULSE[self.frame % len(PULSE)] if clock.running else 0
        key = (lit_segments(clock.seconds), clock.running, pulse)
        if key != pane.shown_key:
            if key not in self.photos:
                if len(self.photos) > 16:  # keep only the pictures the clocks are showing
                    showing = {other.shown_key for other in self.panes}
                    self.photos = {old: photo for old, photo in self.photos.items() if old in showing}
                self.photos[key] = self.image_tk.PhotoImage(face.render(self.k, *key))
            canvas.itemconfig(pane.picture, image=self.photos[key])
            pane.shown_key = key

        armed = time.monotonic() < pane.reset_armed_until
        canvas.itemconfig(pane.reset_label, text=spaced("SURE?" if armed else "RESET"),
                          fill=face.RED if armed else face.DIM)  # fmt: skip
        armed = time.monotonic() < pane.remove_armed_until  # the remove button: a minus in a ring, then "SURE?"
        several = "normal" if len(self.panes) > 1 else "hidden"
        canvas.itemconfig(pane.remove_ring, state="hidden" if armed else several)
        canvas.itemconfig(pane.remove_label, text=spaced("SURE?") if armed else "", state=several,
                          font=("Bahnschrift", -round(9 * self.k)) if armed else ("Segoe MDL2 Assets", -round(8 * self.k)),
                          fill=face.RED if armed else face.TEXT, anchor="w" if armed else "center")  # fmt: skip
        canvas.coords(pane.remove_label, (pane.left + (18 if armed else 24)) * self.k, TOP_Y * self.k)

        minutes = int(clock.seconds // 60)
        typing = self.entry_kind if self.entry_pane is pane else ""
        shown = (minutes, clock.running, typing, pane.history, clock.name)
        if shown == pane.shown_time:
            return
        pane.shown_time = shown
        self.lay_out_time(pane, minutes, hidden=typing == "time")
        canvas.itemconfig(pane.name_item, text=clock.name, state="hidden" if typing == "name" else "normal")
        if pane.history:
            self.lay_out_history(pane)
        label = "ENTER TO SET" if typing else "RUNNING" if clock.running else "PAUSED"
        canvas.itemconfig(pane.status, text=spaced(label), fill=face.ACCENT if clock.running else face.DIM)
        canvas.itemconfig(pane.glyph, text="" if clock.running else "")  # pause, play

    def lay_out_time(self, pane: Pane, minutes: int, hidden: bool) -> None:
        """"7 h 35 m": big figures, small units, centred on the dial with one shared baseline."""
        k, big = self.k, self.big if minutes < 100 * 60 else self.big_narrow
        parts = [(str(minutes // 60), big, 2), ("h", self.small, 7), (f"{minutes % 60:02d}", big, 2), ("m", self.small, 0)]
        x = (pane.left + self.face.DIAL_X) * k - sum(font.measure(text) + gap * k for text, font, gap in parts) / 2
        baseline = (self.face.DIAL_Y + 13) * k
        for item, (text, font, gap) in zip(pane.time_items, parts, strict=True):
            self.canvas.itemconfig(item, text=text, font=font, state="hidden" if hidden else "normal")
            self.canvas.coords(item, x, baseline + font.metrics("descent"))
            x += font.measure(text) + gap * k

    def lay_out_history(self, pane: Pane) -> None:
        """One row per day, today first: the day, a bar (longest day = full width), the time."""
        k, canvas, left, right = self.k, self.canvas, pane.left + 18, pane.left + self.face.W - 18
        canvas.itemconfig(pane.history_name, text=pane.clock.name)
        recent = last_days(pane.clock.days, date.today())
        longest = max(worked for _day, worked in recent)
        for (label, figure, bar, y), (day, worked) in zip(pane.rows, recent, strict=True):
            name = "Today" if day == date.today() else f"{day:%a} {day.day} {day:%b}"
            canvas.itemconfig(label, text=name, fill=self.face.TEXT if day == date.today() else self.face.DIM)
            canvas.itemconfig(figure, text=show(worked) if worked >= 60 else "–")
            length = (right - left) * worked / longest if longest else 0
            start = left if length else -9  # an empty bar is parked off the card: it would still draw a sliver
            canvas.coords(bar, start * k, (y + 11) * k, (start + length) * k, (y + 13) * k)
        canvas.itemconfig(pane.week, text=show(sum(worked for _day, worked in recent)))

    def tick(self) -> None:
        self.frame += 1
        now, day = time.monotonic(), today()
        for pane in self.panes:
            pane.clock.advance(now, day)
        if self.show_requested():
            self.bring_forward()
        self.refresh()
        self.root.after(FRAME_MS, self.tick)

    # -- mouse -------------------------------------------------------------------------------

    def hit(self, event) -> tuple[str | None, Pane | None]:
        """What is under the mouse, and on which project's clock: "close", "minimise" or "add"
        (the card's own, with no clock), "remove", "minus", "toggle", "plus", "time", "name",
        "reset", "days" (which also means "back" in the day-by-day view), or None (the card)."""
        face, x, y = self.face, event.x / self.k, event.y / self.k
        across = face.W * len(self.panes)
        if x > across - 60 and y < 31:
            return ("close" if x > across - 34 else "minimise"), None
        if x > across - 34 and y < 52:
            return "add", None
        pane = self.panes[min(max(int(x // face.W), 0), len(self.panes) - 1)]
        x -= pane.left
        if pane.history:
            return ("days" if x < 70 and y > 268 else None), pane
        armed = time.monotonic() < pane.remove_armed_until  # "SURE?" is wider than the minus
        if len(self.panes) > 1 and 28 < y < 52 and x < (66 if armed else 36):
            return "remove", pane
        if abs(y - CORNER_Y) < 12 and (x < 66 or x > face.W - 58):
            return ("reset" if x < 66 else "days"), pane
        for name, (bx, by, r) in face.BUTTONS.items():
            if (x - bx) ** 2 + (y - by) ** 2 <= (r + 4) ** 2:
                return name, pane
        if abs(y - NAME_Y) < 10 and abs(x - face.DIAL_X) < 62:
            return "name", pane
        if (x - face.DIAL_X) ** 2 + (y - face.DIAL_Y) ** 2 <= 58**2:
            return "time", pane
        return None, pane

    def hover(self, event) -> None:
        what, _pane = self.hit(event)
        self.canvas.config(cursor="xterm" if what in ("time", "name") else "hand2" if what else "")

    def press(self, event) -> None:
        what, pane = self.hit(event)
        if self.entry:
            self.end_typing()
        if what == "close":
            self.close()
        elif what == "minimise":
            self.minimise()
        elif what == "add":
            self.add_project()
        elif what == "remove":
            self.remove(pane)
        elif what == "toggle":
            self.toggle(pane)
        elif what in ("minus", "plus"):
            self.adjust(pane, STEP_S if what == "plus" else -STEP_S)
        elif what in ("time", "name"):
            self.type_in(pane, what)
        elif what == "reset":
            self.reset(pane)
        elif what == "days":
            pane.history = not pane.history
            self.canvas.itemconfig(pane.tag, state="normal" if pane.history else "hidden")
            self.refresh()
        else:
            self.drag = (event.x, event.y)

    def move(self, event) -> None:
        if self.drag:
            self.root.geometry(f"+{event.x_root - self.drag[0]}+{event.y_root - self.drag[1]}")

    def release(self, _event) -> None:
        if self.drag:
            self.drag = None
            self.position = (self.root.winfo_x(), self.root.winfo_y())
            self.save()

    # -- actions -----------------------------------------------------------------------------

    def add_project(self) -> None:
        """Another clock, for another project, on the right of the card."""
        if self.entry:
            self.end_typing()
        self.panes.append(Pane(Clock(name=f"Project {len(self.panes) + 1}")))
        self.build()
        self.refresh()
        self.save()

    def move_project(self, pane: Pane, by: int) -> None:
        """Swap a project's clock with the one on its left (-1) or its right (+1)."""
        if self.entry:
            self.end_typing()
        self.panes = moved(self.panes, pane, by)
        self.build()
        self.refresh()
        self.save()

    def export(self) -> None:
        """Write every project's hours, day by day, to a CSV file beside hours.json and show it in
        Explorer.  Each export is a new file named for the minute, so one left open in a
        spreadsheet is never in the way."""
        path = EXPORTS / f"Hours {datetime.now():%Y-%m-%d %H%M}.csv"
        write_export([pane.clock for pane in self.panes], path)
        subprocess.Popen(["explorer.exe", f"/select,{path}"])

    def remove(self, pane: Pane) -> None:
        """Take a project's clock off the card; its hours and its days go with it.  As with
        RESET, the first click asks "SURE?" and a second within a few seconds does it.  (Asked
        on the card, not in a Windows box: that opened behind other windows and froze the clock.)"""
        now = time.monotonic()
        if now < pane.remove_armed_until:
            self.panes.remove(pane)
            self.build()
            self.save()
        else:
            pane.remove_armed_until = now + RESET_CONFIRM_S
        self.refresh()

    def toggle(self, pane: Pane) -> None:
        now = time.monotonic()
        if pane.clock.running:
            pane.clock.stop(now, today())
        else:
            start_only([other.clock for other in self.panes], pane.clock, now, today())
        self.refresh()
        self.save()

    def adjust(self, pane: Pane, by: float) -> None:
        pane.clock.adjust(by, today())
        self.refresh()

    def reset(self, pane: Pane) -> None:
        """The first click asks "SURE?"; a second within a few seconds sets the clock to zero."""
        now = time.monotonic()
        if now < pane.reset_armed_until:
            pane.reset_armed_until = 0.0
            pane.clock.stop(now, today())
            pane.clock.reset()
            self.save()
        else:
            pane.reset_armed_until = now + RESET_CONFIRM_S
        self.refresh()

    def type_in(self, pane: Pane, kind: str) -> None:
        """Swap the figures for a box to type them in ("7:35" or "7.5"), or the project's name
        for a box to change it.  Enter sets, Escape leaves."""
        face, k, name = self.face, self.k, kind == "name"
        minutes = int(pane.clock.seconds // 60)
        self.entry_pane, self.entry_kind = pane, kind
        self.entry = entry = tk.Entry(
            self.canvas, width=NAME_LENGTH if name else 6, justify="center", relief="flat",
            font=("Bahnschrift", -round(13 * k)) if name else ("Bahnschrift SemiBold", -round(32 * k)),
            bg=face.DISC, fg=face.TEXT, insertbackground=face.ACCENT, selectbackground=face.EDGE,
            selectforeground=face.TEXT, highlightthickness=0,
        )  # fmt: skip
        entry.insert(0, pane.clock.name if name else f"{minutes // 60}:{minutes % 60:02d}")
        entry.select_range(0, "end")
        y = NAME_Y if name else face.DIAL_Y - 2
        self.entry_item = self.canvas.create_window((pane.left + face.DIAL_X) * k, y * k, window=entry)
        entry.bind("<Return>", lambda _event: self.end_typing(keep=True))
        entry.bind("<Escape>", lambda _event: self.end_typing())
        entry.focus_force()
        self.refresh()

    def end_typing(self, keep: bool = False) -> None:
        clock = self.entry_pane.clock
        if keep and self.entry_kind == "name":
            clock.name = self.entry.get().strip()[:NAME_LENGTH].strip() or clock.name  # an empty box changes nothing
        elif keep:
            seconds = parse(self.entry.get())
            if seconds is None:
                self.entry.config(fg="#FF5D5D")  # not understood: stay in the box
                return
            clock.set(seconds, today())
        self.canvas.delete(self.entry_item)
        self.entry.destroy()
        self.entry = self.entry_pane = None
        self.entry_kind = ""
        self.refresh()
        if keep:
            self.save()

    def save(self) -> None:
        clocks = [pane.clock for pane in self.panes]
        state = {"projects": saved_projects(clocks), "shown": show(sum(clock.seconds for clock in clocks)),
                 "x": self.position[0], "y": self.position[1], "on_top": self.on_top.get()}  # fmt: skip
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps(state), encoding="utf-8")

    def close(self) -> None:
        now = time.monotonic()
        for pane in self.panes:
            pane.clock.stop(now, today())
        self.save()
        self.root.destroy()


PULSE = [0, 1, 2, 3, 4, 5, 6, 5, 4, 3, 2, 1]  # the segment being filled breathes while running


def main() -> None:
    ctypes.windll.shcore.SetProcessDpiAwareness(1)  # sharp, not stretched, on a scaled display
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateEventW.restype = ctypes.c_void_p
    kernel32.CreateEventW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_wchar_p]
    kernel32.SetEvent.argtypes = [ctypes.c_void_p]
    kernel32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    event = kernel32.CreateEventW(None, False, False, SHOW_EVENT_NAME)
    if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS: the clock is open, so show it instead
        kernel32.SetEvent(event)
        return
    Window(lambda: kernel32.WaitForSingleObject(event, 0) == 0).root.mainloop()


if __name__ == "__main__":
    main()
