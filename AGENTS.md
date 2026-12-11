# Setting up ProjectTrack: instructions for an AI agent

You are helping someone install ProjectTrack on their own Windows 11 PC. ProjectTrack is a
small count-up clock for hours worked, one clock per project. Work through the sections in
order, in PowerShell. Each step says what you should see. If a step fails twice, stop and
tell the person what happened; do not improvise around it.

ProjectTrack runs on its own. It is also one of the Productivity Tools suite. If the person
wants the whole suite, go by https://github.com/Imhasly/productivity-tools (its `AGENTS.md`)
instead of this file.

## 1. Ask the person first

Get a clear yes to each of these before you run anything:

1. **Where it goes.** The default is `Productivity Tools Suite\ProjectTrack` in their user
   folder; the rest of the suite goes beside it there if they ever add it. Below, `<suite>`
   is the folder that holds the `ProjectTrack` folder. It must be a folder they can write to
   without administrator rights (not `Program Files`). Keep the folder name `ProjectTrack`.
2. **What will be installed.** Say it plainly:
   - Git and Python 3.12, if missing (installed with winget; Windows may show a prompt that
     only they can approve).
   - Pillow, a Python package the clock draws with.
   - A **ProjectTrack** icon on their desktop.

   All of it is small: ProjectTrack is under 1 MB and uses no AI models.

## 2a. Install with one command

    irm https://raw.githubusercontent.com/Imhasly/projecttrack/main/install.ps1 | iex

To use a different folder, set it first: `$env:PRODUCTIVITY_TOOLS = "D:\Tools"`. The clock
then goes in `D:\Tools\ProjectTrack`.

You should see `fetching ProjectTrack`, then `icon     ProjectTrack, in` the desktop's folder,
and finally (followed by the clock's folder):

    ProjectTrack is installed.  Open it with the ProjectTrack icon on the desktop.

If it stops before that, or ends with `Still to do:`, go to section 4.

## 2b. Or install step by step

1. Check what is there:

       git --version
       py -3.12 --version

   Install whichever is missing:

       winget install --id Git.Git -e --source winget --accept-source-agreements --accept-package-agreements
       winget install --id Python.Python.3.12 -e --source winget --accept-source-agreements --accept-package-agreements

   A program installed now is not found by a shell that was already open. A person would
   open a new PowerShell window; you load the new PATH into your shell instead (in front of
   each of the next commands, joined with `;`, if your shell does not keep it from one
   command to the next). `install.ps1` does this for itself.

       $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")

2. Fetch the clock (replace `<suite>`):

       New-Item -ItemType Directory -Force "<suite>"
       git clone https://github.com/Imhasly/projecttrack.git "<suite>\ProjectTrack"

3. Run its installer from that copy. Run from a copy of ProjectTrack, it fetches nothing and
   sets that copy up where it is: Pillow and the icon.

       powershell -ExecutionPolicy Bypass -File "<suite>\ProjectTrack\install.ps1"

   It should end with `ProjectTrack is installed.`, as in section 2a.

## 3. Check that it worked

1. There is a **ProjectTrack** icon on the desktop.
2. Ask the person to double-click it. A small dark card with a clock on it opens, paused;
   its taskbar title reads `0 h 00 min · paused · ProjectTrack`. To start it yourself
   instead: `pyw -3.12 "<suite>\ProjectTrack\projecttrack.py"`.

## 4. If it stopped, or something is still to do

- **It stops with `Git is still not found` or `Python 3.12 is still not found`.** Windows
  asked the person to approve the install and it was turned down, or the install has not
  finished. Run the installer again; it reads the PATH afresh each time. Python is looked for
  with the `py` launcher and in the folder a per-user install goes to.
- **It stops with `is missing and winget is not available to install it`.** winget is
  Windows' own installer (App Installer, from the Microsoft Store). Without it, ask the
  person to install the program it names themselves, Git from git-scm.com or Python 3.12
  from python.org, then run the installer again.
- **It stops with `ProjectTrack could not be fetched`.** Check the network and that `git`
  works, then run it again.
- **It stops with `is there already, but it is not a copy of ProjectTrack`.** A folder of
  that name is in the way. Ask the person before you move anything.
- **It ends with `Still to do:` and names Pillow.** Run the command it gives, then the
  installer again.

## 5. Things to tell the person, and things not to do

- **Where their hours are:** `Documents\Productivity Tools\Hours`, not the clock's own
  folder: `hours.json` is the record, and "Export hours" writes its CSV files there too.
  A copy of that folder is a backup.
- **That data is theirs and stays on the PC.** Never commit, upload or paste it anywhere.
- **Nothing here needs administrator rights**, apart from what winget itself asks for. Do not
  run the scripts as administrator.
- **To update later:** ask the person to close the clock, then `git pull` in
  `<suite>\ProjectTrack`.
- **To add the rest of the suite later:** go by the suite's `AGENTS.md`. Its installer uses
  the same suite folder and skips the tools that are already there.
- **To remove it:** delete `<suite>\ProjectTrack` and the **ProjectTrack** icon. Leave
  `Documents\Productivity Tools\Hours` alone unless the person asks: it holds their hours.

ProjectTrack's `README.md` says how to use it and how it works.
