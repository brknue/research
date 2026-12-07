"""Install or update the simulator as an app on this computer (rule TOOL-INSTALL-01).

Downloads the `universe-simulator` branch of github.com/brknue/research as one zip archive, checks every
entry before writing it, copies only the `universe-simulator/` folder into the install folder, keeps the
install folder's `data/` (your runs and saves) untouched, and makes a "Universe Simulator" shortcut that opens
the launcher:

* Windows: on the desktop and in the Start menu (a .lnk made with PowerShell's WScript.Shell).
* Linux: in the applications menu (~/.local/share/applications) and on ~/Desktop if it exists.
* macOS: a "Universe Simulator.command" file on ~/Desktop.

Standard library only. The network is used for the download alone; the installed simulator runs offline.
Run it again to update. `--uninstall` removes the shortcuts and keeps the folder and its data.

    python3 install.py                     # install or update
    python3 install.py --dest PATH          # another install folder
    python3 install.py --ref <commit>       # a fixed commit instead of the branch head
    python3 install.py --uninstall
"""
from __future__ import annotations

import argparse
import datetime as _dt
import io
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

REPO = "brknue/research"
BRANCH = "universe-simulator"
SUBDIR = "universe-simulator"
APP_NAME = "Universe Simulator"
MAX_ARCHIVE_BYTES = 100 * 1024 * 1024        # the download itself
MAX_UNPACKED_BYTES = 200 * 1024 * 1024       # everything the archive would write
MAX_ENTRIES = 5000
KEEP = ("data",)                             # never replaced or deleted by an update
MARKER = ".installed.json"
MIN_PYTHON = (3, 11)


class InstallError(Exception):
    pass


def default_dest() -> str:
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        return os.path.join(base, "Programs", "UniverseSimulator")
    return os.path.join(os.path.expanduser("~"), ".local", "share", "universe-simulator")


def archive_url(ref: str | None) -> str:
    if ref is None:
        return f"https://codeload.github.com/{REPO}/zip/refs/heads/{BRANCH}"
    if not re.fullmatch(r"[0-9a-f]{7,40}", ref):
        raise InstallError(f"--ref must be a commit id (7-40 hex characters), not {ref!r}")
    return f"https://codeload.github.com/{REPO}/zip/{ref}"


def download(url: str, limit: int = MAX_ARCHIVE_BYTES) -> bytes:
    if not url.startswith("https://"):
        raise InstallError("only https downloads are allowed")
    with urllib.request.urlopen(url, timeout=60) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise InstallError(f"the download is larger than {limit} bytes; refusing it")
    return data


def safe_members(zf: zipfile.ZipFile) -> list[tuple[zipfile.ZipInfo, str]]:
    """The archive's files under <top>/universe-simulator/, as (entry, relative path). Refuses the whole archive
    if any entry is absolute, climbs out with '..', is a link, or if the counts or sizes exceed the limits."""
    infos = zf.infolist()
    if len(infos) > MAX_ENTRIES:
        raise InstallError(f"archive has {len(infos)} entries (limit {MAX_ENTRIES})")
    total, out = 0, []
    for info in infos:
        name = info.filename
        if "\\" in name or name.startswith("/") or re.match(r"[A-Za-z]:", name) or "\x00" in name:
            raise InstallError(f"unsafe path in archive: {name!r}")
        parts = name.split("/")
        if any(p in ("..", ".") for p in parts):
            raise InstallError(f"unsafe path in archive: {name!r}")
        mode = (info.external_attr >> 16) & 0o170000
        if mode == stat.S_IFLNK:
            raise InstallError(f"links are not installed: {name!r}")
        total += info.file_size
        if total > MAX_UNPACKED_BYTES:
            raise InstallError(f"archive would unpack to more than {MAX_UNPACKED_BYTES} bytes")
        if len(parts) < 3 or parts[1] != SUBDIR or info.is_dir():
            continue
        rel = "/".join(parts[2:])
        if not rel or rel.split("/")[0] in KEEP:
            continue
        out.append((info, rel))
    if not any(rel == "tools/launcher.py" for _, rel in out):
        raise InstallError(f"the archive does not contain {SUBDIR}/tools/launcher.py; is it the right branch?")
    return out


def install_files(archive: bytes, dest: str, source: str) -> int:
    """Unpack into a staging folder beside dest, then swap each top-level item in; dest/data is kept."""
    zf = zipfile.ZipFile(io.BytesIO(archive))
    members = safe_members(zf)
    dest = os.path.abspath(dest)
    if os.path.isdir(dest) and os.listdir(dest) and not os.path.isfile(os.path.join(dest, MARKER)):
        raise InstallError(f"{dest} already has files and is not an earlier install; choose an empty or new "
                           "folder with --dest (nothing was changed)")
    parent = os.path.dirname(dest)
    os.makedirs(parent, exist_ok=True)
    stage = tempfile.mkdtemp(prefix=".us-install-", dir=parent)
    try:
        for info, rel in members:
            target = os.path.join(stage, *rel.split("/"))
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with zf.open(info) as src, open(target, "wb") as f:
                shutil.copyfileobj(src, f)
            if rel.endswith(".sh"):
                os.chmod(target, 0o755)
        os.makedirs(dest, exist_ok=True)
        for item in os.listdir(dest):
            if item in KEEP or item == MARKER:
                continue
            p = os.path.join(dest, item)
            if os.path.isdir(p) and not os.path.islink(p):
                shutil.rmtree(p)
            else:
                os.remove(p)
        for item in os.listdir(stage):
            os.replace(os.path.join(stage, item), os.path.join(dest, item))
        os.makedirs(os.path.join(dest, "data"), exist_ok=True)
        with open(os.path.join(dest, MARKER), "w", encoding="utf-8") as f:
            json.dump({"source": source, "files": len(members),
                       "installed_utc": _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}, f)
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    return len(members)


# ---- shortcuts -----------------------------------------------------------------------------------------------

def _desktop_exec_quote(path: str) -> str:
    """Quote a path for the Exec key of a .desktop file (freedesktop Desktop Entry spec)."""
    if any(c in path for c in "\n\r\t"):
        raise InstallError("the install path contains a line break or tab")
    inner = re.sub(r'(["`$\\])', r"\\\1", path)            # Exec-level quoting
    quoted = '"' + inner.replace("%", "%%") + '"'
    return quoted.replace("\\", "\\\\")                     # string-value escaping, which is undone first


def linux_entry(dest: str) -> str:
    script = os.path.join(dest, "start-simulator.sh")
    return ("[Desktop Entry]\nType=Application\nName=" + APP_NAME + "\n"
            "Comment=Open the simulator launcher\n"
            f"Exec=sh {_desktop_exec_quote(script)}\n"
            f"Path={dest}\nTerminal=true\nCategories=Education;Science;\n")


def mac_command(dest: str) -> str:
    return "#!/bin/sh\nexec sh " + shlex.quote(os.path.join(dest, "start-simulator.sh")) + "\n"


# The PowerShell text is fixed; the paths reach it only through environment variables, never as code.
WIN_SHORTCUT_PS = (
    "$ErrorActionPreference='Stop';$w=New-Object -ComObject WScript.Shell;"
    "foreach($d in @([Environment]::GetFolderPath('Desktop'),[Environment]::GetFolderPath('Programs'))){"
    "if(-not $d){continue};$p=Join-Path $d ($env:US_NAME+'.lnk');"
    "if($env:US_REMOVE -eq '1'){if(Test-Path -LiteralPath $p){Remove-Item -LiteralPath $p};continue};"
    "$s=$w.CreateShortcut($p);$s.TargetPath=$env:US_TARGET;$s.WorkingDirectory=$env:US_DIR;"
    "$s.IconLocation=$env:SystemRoot+'\\System32\\imageres.dll,1';"
    "$s.Description='Open the Universe Simulator launcher';$s.Save();Write-Output $p}")


def windows_shortcut_command(dest: str, remove: bool = False) -> tuple[list[str], dict]:
    env = dict(os.environ, US_NAME=APP_NAME, US_DIR=dest, US_TARGET=os.path.join(dest, "Start-Simulator.bat"),
               US_REMOVE="1" if remove else "0")
    return ["powershell", "-NoProfile", "-NonInteractive", "-Command", WIN_SHORTCUT_PS], env


def shortcuts(dest: str, home: str | None = None, platform: str | None = None, remove: bool = False) -> list[str]:
    """Create (or remove) the shortcuts; returns the paths touched."""
    platform = platform or sys.platform
    home = home or os.path.expanduser("~")
    if platform.startswith("win"):
        cmd, env = windows_shortcut_command(dest, remove)
        r = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=60)
        if r.returncode != 0:
            raise InstallError("could not make the shortcuts: " + (r.stderr.strip().splitlines() or ["?"])[-1])
        return [ln for ln in r.stdout.splitlines() if ln.strip()]
    if platform == "darwin":
        targets = [(os.path.join(home, "Desktop", APP_NAME + ".command"), mac_command(dest))]
    else:
        targets = [(os.path.join(home, ".local", "share", "applications", "universe-simulator.desktop"),
                    linux_entry(dest))]
        if os.path.isdir(os.path.join(home, "Desktop")):
            targets.append((os.path.join(home, "Desktop", "universe-simulator.desktop"), linux_entry(dest)))
    done = []
    for path, text in targets:
        if remove:
            if os.path.exists(path):
                os.remove(path)
                done.append(path)
            continue
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        os.chmod(path, 0o755)
        done.append(path)
    return done


# ---- main ----------------------------------------------------------------------------------------------------

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Install or update Universe Simulator as an app.")
    ap.add_argument("--dest", default=default_dest(), help="install folder (default: %(default)s)")
    ap.add_argument("--ref", default=None, help="install this commit instead of the branch head")
    ap.add_argument("--archive", default=None, help="install from a local zip file instead of downloading")
    ap.add_argument("--no-shortcuts", action="store_true")
    ap.add_argument("--no-check", action="store_true", help="skip the short smoke run after installing")
    ap.add_argument("--uninstall", action="store_true", help="remove the shortcuts (the folder and data stay)")
    a = ap.parse_args(argv)
    dest = os.path.abspath(os.path.expanduser(a.dest))
    try:
        if sys.version_info < MIN_PYTHON:
            raise InstallError(f"Python {'.'.join(map(str, MIN_PYTHON))} or newer is needed "
                               f"(this is {sys.version.split()[0]})")
        if a.uninstall:
            for p in shortcuts(dest, remove=True):
                print("removed", p)
            print(f"Shortcuts removed. The folder {dest} (with your runs in data/) was left in place; "
                  "delete it yourself if you no longer want it.")
            return 0
        if a.archive:
            with open(a.archive, "rb") as f:
                blob, source = f.read(MAX_ARCHIVE_BYTES + 1), os.path.abspath(a.archive)
            if len(blob) > MAX_ARCHIVE_BYTES:
                raise InstallError("the archive is too large")
        else:
            source = archive_url(a.ref)
            print("Downloading", source)
            blob = download(source)
        n = install_files(blob, dest, source)
        print(f"Installed {n} files into {dest} (your data/ folder was kept).")
        if not a.no_check:
            r = subprocess.run([sys.executable, "-m", "worldsim", "setup"], cwd=dest, timeout=600)
            if r.returncode != 0:
                raise InstallError("the post-install check failed; see the lines above")
        if not a.no_shortcuts:
            for p in shortcuts(dest):
                print("shortcut:", p)
        print(f'Done. Open "{APP_NAME}" from your desktop or app menu.')
        return 0
    except (InstallError, OSError, zipfile.BadZipFile, subprocess.SubprocessError) as e:
        print("Install failed:", e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
