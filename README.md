# ProjectTrack

A small count-up clock for hours worked on a contract, with one clock per project side by
side on the card. Built 12 November 2026; projects added 4 December 2026.

![Two projects, one of them running](preview.png)

![A project's last seven days](preview-days.png)

## Install
**The quick way.** Paste this one line into PowerShell:

    irm https://raw.githubusercontent.com/Imhasly/projecttrack/main/install.ps1 | iex

It installs Git and Python 3.12 if they are missing, puts the clock in `Productivity Tools
Suite\ProjectTrack` in your user folder, installs Pillow, which the clock draws with, and
puts a **ProjectTrack** icon on the desktop. [`install.ps1`](install.ps1) is short; read it
first if you like to know what a pasted command does.

**With an AI agent** (Claude Code or similar). Point it at this repository and ask it to set
ProjectTrack up. [`AGENTS.md`](AGENTS.md) gives it the steps, the checks and what to ask you
first. It needs to be an agent that can run commands on your PC; a chat window alone cannot
install anything.

**By hand.** Install Python 3.12 (python.org) and Git, then fetch the clock and run its
installer from that copy, which installs Pillow and makes the icon:

    git clone https://github.com/Imhasly/projecttrack.git "$HOME\Productivity Tools Suite\ProjectTrack"
    powershell -ExecutionPolicy Bypass -File "$HOME\Productivity Tools Suite\ProjectTrack\install.ps1"

ProjectTrack runs on its own. It is also one of the Productivity Tools suite, whose launcher
shows this clock's state: to install the whole suite, see
https://github.com/Imhasly/productivity-tools.

## Use
- **Open:** click its row in **Productivity tools**, or run `projecttrack.py` with
  `pythonw` (a desktop shortcut to that works too). It opens paused, showing the total so
  far, where you last left it on the screen.
- **Projects:** the + under the × (or right-click, "Add project") puts another clock on the
  right of the card, called Project 2. Click a clock's name, above its time, to change it
  (up to 16 letters). Starting one clock pauses whichever was running, so time goes to one
  project at a time. Each clock has its own total, +5 / −5, RESET and DAYS. To change the
  order, right-click a clock and choose "Move … left" or "Move … right".
- **Remove a project:** the − at the top left of its clock (shown when there is more than
  one). It turns to a red SURE?; click again within three seconds. The project's hours and
  days go with it.
- **Export hours:** right-click, "Export hours". It writes `Hours <date time>.csv` in
  `Documents\Productivity Tools\Hours`,
  one row for each project on each day it was worked (Date, Project, Hours as a decimal,
  Time as hours:minutes), every day on record and not only the last seven, and shows the file
  in Explorer. It opens in a spreadsheet, for an invoice or a timesheet.
- **Start / pause:** the amber button. While running, the ring glows and the label reads
  RUNNING; the taskbar title shows the time too (with the project's name when there are
  several; with none running, the time on all projects together).
- **The ring:** twelve segments, one per five minutes; one lap is an hour. The segment
  being filled pulses while the clock runs.
- **+5 / −5:** add or take off five minutes.
- **Type a figure:** click the time, enter `7:35` (hours and minutes) or `7.5` (hours), press
  Enter. Escape leaves it unchanged. Enter `0` to start a new count.
- **Reset:** RESET, bottom left of the ring. It turns to a red SURE?; click again within
  three seconds to set the clock to zero and pause it. The day history is not touched.
- **Day history:** DAYS, bottom right of the ring, swaps the dial for the last seven days:
  the time worked on each, a bar against the longest day, and the seven-day total. BACK
  returns. Running time goes on the day it happens (a session over midnight is split);
  +5, −5 and a typed figure change today by the difference, never below zero.
- **Move it:** drag the card.
- **Minimise:** the – at the top right, or click its taskbar button. It keeps counting.
  It sits behind other windows like any other; open it again or click the taskbar button to
  bring it back. **Right-click** for "Keep on top" (off by default) and Close.
- Closing (the ×) pauses the clock and keeps the total.

## How it works
- `projecttrack.py`: the clock logic and the window (tkinter, no Windows frame).
  `face.py`: draws the card, ring and buttons with Pillow, larger then shrunk so the curves
  are smooth. Needs Python 3.12 with Pillow (`py -3.12 -m pip install Pillow`).
- **Where your hours are:** `Documents\Productivity Tools\Hours`, not the program's folder:
  `hours.json` (the record) and any exports. Keep a copy of that folder and you have a backup.
- The projects, the card's position and "keep on top" are saved in `hours.json` each time a
  minute changes and on every start, pause, move, rename, add, remove and close. Each entry
  under `"projects"` has a name, its total in seconds and its days. `"shown"` is all projects
  together, which the Productivity Tools launcher shows while the clock is closed.
- A `hours.json` from before there were projects (one total and its days at the top level) is
  read as the first project and rewritten in the new form at the next save.
- `hours.json` is your own record: it is made in Documents when the clock first runs and is
  not part of the repository.
- The card is one clock wide per project. When it grows it stays on the screen it is on,
  moving left if it has to.
- Questions are asked on the card (SURE?), never in a Windows message box: the card does not
  take the keyboard focus, so a box opens behind other windows and the clock waits on it,
  frozen. That is how the first "Remove" failed on 4 December 2026.
- Time with the laptop asleep is not counted: a gap of more than two minutes between ticks
  is skipped.
- Opening it a second time brings the open clock to the front rather than starting another.
- `clock.ico` is the icon for a shortcut, made by `face.icon()`.
- Part of the Productivity Tools suite, whose launcher shows this clock's state; it also runs
  on its own, and then needs only Python 3.12 with Pillow. MIT licence: see `LICENSE`.
- `install.ps1`: the one pasted line. It gets Git, Python and this folder if they are
  missing, installs Pillow and makes the desktop icon. Run from this folder, it fetches
  nothing and sets this copy up. `AGENTS.md`: the same install written as steps for an AI
  agent.
- Tests: `"..\VoiceTo\.venv\Scripts\python.exe" -m pytest tests`

- Every day ever worked is kept in `hours.json` under each project's `"days"` (date ->
  seconds), not only the seven shown.

## Not done
- No limit on the number of projects: more than fit across the screen run off its right edge.
- A removed project cannot be brought back.
- The day view shows the last seven days only; older days are in `hours.json` and in an
  export, not on screen.
- The export is every project and every day: no choosing a month or a single project.
- `install.ps1` has been run on the PC the clock was built on, not yet on a clean one: there,
  Git and Python were already present.
