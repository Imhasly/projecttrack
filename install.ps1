<#
Installs ProjectTrack on a Windows 11 PC from nothing.  Paste this one line into PowerShell:

    irm https://raw.githubusercontent.com/Imhasly/projecttrack/main/install.ps1 | iex

It installs Git and Python 3.12 if they are missing (with winget; Windows may ask you to
approve each), fetches ProjectTrack, installs Pillow and puts a "ProjectTrack" icon on the
desktop.

ProjectTrack goes in "Productivity Tools Suite\ProjectTrack" in your user folder, where the
rest of the Productivity Tools suite goes too if you ever add it.  To choose another place,
set it first:
    $env:PRODUCTIVITY_TOOLS = "D:\Tools"        (ProjectTrack then goes in D:\Tools\ProjectTrack)
Run from a copy of ProjectTrack that is already on the PC, it sets that copy up where it is:
    powershell -ExecutionPolicy Bypass -File ".\install.ps1"
Run it again at any time: it skips what is already there.
#>
& {  # everything inside the braces, so the pasted line leaves the PowerShell window's settings as they were
[CmdletBinding()]  # a misspelt parameter stops it, instead of installing into the default folder
param(
    [string]$Folder = $(if ($env:PRODUCTIVITY_TOOLS) { $env:PRODUCTIVITY_TOOLS } else { Join-Path $env:USERPROFILE "Productivity Tools Suite" }),
    [string]$Owner = "Imhasly",  # the GitHub account ProjectTrack is fetched from
    [string]$ShortcutFolder = ""  # where the icon goes; the desktop when empty
)
$ErrorActionPreference = "Stop"

function Update-Path {  # adds what a new PowerShell window would have, so a fresh install is found at once
    $have = $env:Path -split ";"
    $fresh = ([Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User")) -split ";" |
        Where-Object { $_ -and $have -notcontains $_ }
    if ($fresh) { $env:Path = (@($have) + @($fresh)) -join ";" }
}

function Install-WithWinget([string]$id, [string]$what) {
    if (-not (Get-Command winget.exe -ErrorAction SilentlyContinue)) {
        throw "$what is missing and winget is not available to install it.  Install $what yourself, then run this again."
    }
    "installing $what"
    $ErrorActionPreference = "Continue"  # a line winget prints on stderr must not stop the script
    winget install --id $id -e --source winget --accept-source-agreements --accept-package-agreements
    Update-Path
}

function Find-Python {
    # Python 3.12 as "py -3.12" finds it, then in the folder a per-user install goes to.  py is
    # asked for the path as hex: printed as text, a user folder with an accent in its name is
    # garbled on the way, and nothing is found at the garbled path.
    $ErrorActionPreference = "Continue"  # with "Stop", any line py prints on stderr would stop the script
    if (Get-Command py.exe -ErrorAction SilentlyContinue) {
        $hex = & py.exe -3.12 -c "import sys; print(sys.executable.encode().hex())" 2>$null | Select-Object -Last 1
        if ($LASTEXITCODE -eq 0 -and $hex) {
            $found = [Text.Encoding]::UTF8.GetString([byte[]]($hex.Trim() -split "(..)" -ne "" | ForEach-Object { [Convert]::ToByte($_, 16) }))
            if (Test-Path -LiteralPath $found) { return $found }
        }
    }
    $perUser = Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"
    if (Test-Path -LiteralPath $perUser) { return $perUser }
}

# The copy of ProjectTrack this script is in, when it is run from one; empty when the line was pasted.
$here = if ($PSScriptRoot -and (Test-Path -LiteralPath (Join-Path $PSScriptRoot "projecttrack.py"))) { $PSScriptRoot } else { "" }
if ($here -and ($PSBoundParameters.ContainsKey("Folder") -or $PSBoundParameters.ContainsKey("Owner"))) {
    throw "-Folder and -Owner say where ProjectTrack is fetched to and from.  This script is in a copy of ProjectTrack, which it sets up where it is: run it without them."
}
$notFound = "is still not found.  If Windows asked you to approve its install and it was turned down, run this again and approve it.  Otherwise close this window, open a new PowerShell and run this again."

if (-not $here) {  # ProjectTrack is still to fetch, and that takes Git
    if (-not (Get-Command git.exe -ErrorAction SilentlyContinue)) { Install-WithWinget "Git.Git" "Git" }
    if (-not (Get-Command git.exe -ErrorAction SilentlyContinue)) { throw "Git $notFound" }
}

$python = Find-Python
if (-not $python) {
    Install-WithWinget "Python.Python.3.12" "Python 3.12"
    $python = Find-Python
    if (-not $python) { throw "Python 3.12 $notFound" }
}

# Below, a program's exit code says whether it worked.  It is set to -1 first, which it stays
# at when the program could not even be started.
if ($here) { $clock = $here }
else {
    $clock = Join-Path $Folder "ProjectTrack"
    if (-not (Test-Path -LiteralPath $clock)) {
        New-Item -ItemType Directory -Force -Path $Folder | Out-Null
        "fetching ProjectTrack"
        & { $ErrorActionPreference = "Continue"; $global:LASTEXITCODE = -1; git clone --quiet "https://github.com/$Owner/projecttrack.git" $clock }
        if ($LASTEXITCODE -ne 0) { throw "ProjectTrack could not be fetched from https://github.com/$Owner/projecttrack." }
    }
    elseif (-not (Test-Path -LiteralPath (Join-Path $clock "projecttrack.py"))) {
        throw "$clock is there already, but it is not a copy of ProjectTrack.  Move it out of the way, then run this again."
    }
    else { "have     ProjectTrack" }
}

$todo = @()  # what could not be done, each with the command that does it

& { $ErrorActionPreference = "Continue"; $global:LASTEXITCODE = -1; & $python -c "import PIL" 2>$null }  # so a traceback does not stop the script
if ($LASTEXITCODE -ne 0) {
    "installing Pillow"
    & { $ErrorActionPreference = "Continue"; $global:LASTEXITCODE = -1; & $python -m pip install Pillow }
    if ($LASTEXITCODE -ne 0) { $todo += "Pillow is not installed (the clock draws with it), and the clock does not open without it:  & `"$python`" -m pip install Pillow" }
}

if (-not $ShortcutFolder) { $ShortcutFolder = [Environment]::GetFolderPath("Desktop") }
$link = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $ShortcutFolder "ProjectTrack.lnk"))
$link.TargetPath = Join-Path (Split-Path $python -Parent) "pythonw.exe"  # no console window
$link.Arguments = '"' + (Join-Path $clock "projecttrack.py") + '"'
$link.WorkingDirectory = $clock
$link.IconLocation = (Join-Path $clock "clock.ico") + ",0"
$link.Save()
"icon     ProjectTrack, in $ShortcutFolder"

""
if ($todo) {
    "Still to do:"
    $todo | ForEach-Object { "  - $_" }
}
else { "ProjectTrack is installed.  Open it with the ProjectTrack icon on the desktop." }
"It is in $clock"
} @args
