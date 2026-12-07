"""Installer: unpacks only checked archive entries, keeps the user's data on update, refuses folders that are not
an earlier install, and writes shortcuts that start the launcher."""
import io
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
import zipfile

from tools import install as I

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOP = "research-universe-simulator"


def project_files():
    """This project's files as the repository archive holds them (no data/, caches or .git)."""
    for d, dirs, files in os.walk(ROOT):
        dirs[:] = [x for x in dirs if x not in ("data", "__pycache__", ".git", "node_modules")]
        for f in files:
            if f.endswith(".pyc"):
                continue
            p = os.path.join(d, f)
            yield os.path.relpath(p, ROOT).replace(os.sep, "/"), p


def make_archive(extra=(), drop=()):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(f"{TOP}/README.md", "the repository's other content")
        for rel, p in project_files():
            if rel not in drop:
                info = zipfile.ZipInfo(f"{TOP}/{I.SUBDIR}/{rel}")
                info.external_attr = (0o100755 if rel.endswith(".sh") else 0o100644) << 16
                with open(p, "rb") as f:
                    z.writestr(info, f.read())
        for item in extra:
            if isinstance(item, zipfile.ZipInfo):
                z.writestr(item, b"x")
            else:
                z.writestr(item, b"x")
    return buf.getvalue()


def exec_args(value):
    """Split an Exec value as the Desktop Entry spec says: arguments separated by spaces; inside double quotes a
    backslash escapes one of  " ` $ \\ ; '%%' stands for '%'."""
    args, cur, i, quoted, started = [], "", 0, False, False
    while i < len(value):
        c = value[i]
        if quoted and c == "\\" and i + 1 < len(value) and value[i + 1] in '"`$\\':
            cur, i = cur + value[i + 1], i + 2
            continue
        if c == '"':
            quoted, started = not quoted, True
        elif c == " " and not quoted:
            if started or cur:
                args.append(cur)
            cur, started = "", False
        elif c == "%" and value[i + 1:i + 2] == "%":
            cur, i = cur + "%", i + 1
        else:
            cur += c
        i += 1
    if started or cur:
        args.append(cur)
    return args


class TestInstallFiles(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.dest = os.path.join(self.tmp, "Universe Simulator")

    def test_installs_only_the_project_and_an_update_keeps_data(self):
        """Rules: TOOL-INSTALL-01. Only the universe-simulator folder is installed; an update replaces every code
        file (a file removed upstream disappears) and leaves data/ exactly as it was."""
        n = I.install_files(make_archive(), self.dest, "test")
        self.assertGreater(n, 50)
        self.assertTrue(os.path.isfile(os.path.join(self.dest, "tools", "launcher.py")))
        self.assertFalse(os.path.exists(os.path.join(self.dest, "..", "README.md.x")))
        self.assertTrue(os.path.isfile(os.path.join(self.dest, I.MARKER)))
        self.assertTrue(os.stat(os.path.join(self.dest, "start-simulator.sh")).st_mode & stat.S_IXUSR)
        save = os.path.join(self.dest, "data", "runs", "mine", "state.json.gz")
        os.makedirs(os.path.dirname(save))
        with open(save, "wb") as f:
            f.write(b"my world")
        I.install_files(make_archive(drop=("STATUS.md",)), self.dest, "test")
        self.assertFalse(os.path.exists(os.path.join(self.dest, "STATUS.md")))
        with open(save, "rb") as f:
            self.assertEqual(f.read(), b"my world")
        self.assertEqual([x for x in os.listdir(self.tmp) if x.startswith(".us-install-")], [])

    def test_refuses_unsafe_archives_and_foreign_folders_without_changing_anything(self):
        """Rules: TOOL-INSTALL-01. An entry that is absolute, climbs out with '..', or is a link, an archive
        without the launcher, or one past the entry or unpacked-size limit is refused as a whole; a non-empty
        folder that is not an earlier install is refused. In every case nothing is written."""
        link = zipfile.ZipInfo(f"{TOP}/{I.SUBDIR}/tools/evil")
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        bad = [f"{TOP}/{I.SUBDIR}/../../evil.txt", f"/{TOP}/{I.SUBDIR}/evil.txt", "C:/evil.txt", link]
        for entry in bad:
            with self.subTest(entry=getattr(entry, "filename", entry)):
                with self.assertRaises(I.InstallError):
                    I.install_files(make_archive(extra=[entry]), self.dest, "test")
                self.assertFalse(os.path.exists(self.dest))
        with self.assertRaises(I.InstallError):
            I.install_files(make_archive(drop=("tools/launcher.py",)), self.dest, "test")
        for limit, value in (("MAX_ENTRIES", 20), ("MAX_UNPACKED_BYTES", 100_000)):
            old = getattr(I, limit)
            setattr(I, limit, value)
            try:
                with self.assertRaises(I.InstallError, msg=limit):
                    I.install_files(make_archive(), self.dest, "test")
            finally:
                setattr(I, limit, old)
        self.assertFalse(os.path.exists(self.dest))
        os.makedirs(self.dest)
        keep = os.path.join(self.dest, "thesis.docx")
        with open(keep, "w") as f:
            f.write("not ours")
        with self.assertRaises(I.InstallError):
            I.install_files(make_archive(), self.dest, "test")
        self.assertEqual(os.listdir(self.dest), ["thesis.docx"])
        self.assertEqual(os.listdir(self.tmp), ["Universe Simulator"])

    def test_refs_are_commit_ids_and_downloads_https_only(self):
        """Rules: TOOL-INSTALL-01."""
        self.assertTrue(I.archive_url(None).startswith("https://codeload.github.com/brknue/research/"))
        self.assertTrue(I.archive_url("cf3bc9b").endswith("/zip/cf3bc9b"))
        for ref in ("main; rm -rf /", "../x", "HEAD"):
            with self.assertRaises(I.InstallError):
                I.archive_url(ref)
        with self.assertRaises(I.InstallError):
            I.download("http://example.com/x.zip")

    def test_installed_copy_passes_its_own_check(self):
        """Rules: TOOL-INSTALL-01. The full install from an archive runs the installed copy's setup smoke run with
        no network, and a second run updates it in place."""
        archive = os.path.join(self.tmp, "a.zip")
        with open(archive, "wb") as f:
            f.write(make_archive())
        for _ in range(2):
            self.assertEqual(I.main(["--archive", archive, "--dest", self.dest, "--no-shortcuts"]), 0)
        r = subprocess.run([sys.executable, "-c", "import tools.launcher, worldsim.world.world"], cwd=self.dest,
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


class TestShortcuts(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.home, ignore_errors=True)
        self.dest = os.path.join(self.home, 'odd $path "q" `x` 100%')

    def test_linux_entry_runs_the_starter_even_with_odd_characters(self):
        """Rules: TOOL-INSTALL-01. The .desktop Exec line, unescaped as the Desktop Entry spec says, names
        exactly the installed start-simulator.sh; removing takes the shortcut away again."""
        os.makedirs(os.path.join(self.home, "Desktop"))
        made = I.shortcuts(self.dest, home=self.home, platform="linux")
        self.assertEqual(len(made), 2)
        with open(made[0]) as f:
            text = f.read()
        exec_line = next(ln for ln in text.splitlines() if ln.startswith("Exec="))[5:]
        value = re.sub(r"\\(.)", lambda m: {"s": " ", "n": "\n", "t": "\t", "r": "\r"}.get(m.group(1), m.group(1)),
                       exec_line)                              # 1. string-value escapes are undone first
        args = exec_args(value)                               # 2. Exec quoting
        self.assertEqual(args, ["sh", os.path.join(self.dest, "start-simulator.sh")])
        self.assertIn("Terminal=true", text)
        self.assertEqual(sorted(I.shortcuts(self.dest, home=self.home, platform="linux", remove=True)), sorted(made))
        self.assertFalse(any(os.path.exists(p) for p in made))
        with self.assertRaises(I.InstallError):
            I.linux_entry("/tmp/a\nExec=evil")

    def test_mac_command_and_windows_shortcut_keep_paths_out_of_code(self):
        """Rules: TOOL-INSTALL-01. The macOS .command file quotes the path for the shell. The Windows shortcut
        script is fixed text: the install path reaches PowerShell only as an environment variable."""
        made = I.shortcuts(self.dest, home=self.home, platform="darwin")
        with open(made[0]) as f:
            line = f.read().splitlines()[1]
        self.assertEqual(shlex.split(line), ["exec", "sh", os.path.join(self.dest, "start-simulator.sh")])
        cmd, env = I.windows_shortcut_command(self.dest)
        self.assertEqual(cmd[:4], ["powershell", "-NoProfile", "-NonInteractive", "-Command"])
        self.assertEqual(cmd[4], I.WIN_SHORTCUT_PS)
        self.assertNotIn(self.dest, " ".join(cmd))
        self.assertEqual(env["US_TARGET"], os.path.join(self.dest, "Start-Simulator.bat"))
        self.assertEqual(env["US_REMOVE"], "0")
        self.assertEqual(I.windows_shortcut_command(self.dest, remove=True)[1]["US_REMOVE"], "1")


if __name__ == "__main__":
    unittest.main()
