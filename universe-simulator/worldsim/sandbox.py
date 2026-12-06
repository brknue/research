"""Least-privilege runtime for the simulation engine (rule SEC-SANDBOX-01).

Two layers. The threat model (docs/THREAT_MODEL.md) explains which layer
stops what, and which claims were observed rather than only configured.

Layer 1, operating system (when available on the host):
  * new network namespace (``unshare --net``): no interfaces except a down
    loopback, so no outbound or inbound network at all;
  * unprivileged user (uid/gid 65534) with no capabilities and no_new_privs;
  * resource limits (address space, open files, processes, file size, core);
  * empty environment (no tokens, no proxy settings), Python isolated mode.

Layer 2, inside the interpreter (always on):
  * a PEP 578 audit hook that refuses network calls, process creation,
    writes outside the run's data directory and reads outside an allow-list.
    Audit hooks are a tripwire, not a security boundary against hostile
    native code; the engine runs no inhabitant-supplied code at all.
"""
from __future__ import annotations

import os
import shutil
import sys
import sysconfig

DENY_EVENTS = {"socket.connect", "socket.bind", "socket.getaddrinfo", "socket.sendto", "subprocess.Popen",
               "os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork", "os.forkpty", "pty.spawn",
               "ctypes.dlopen", "os.kill", "os.startfile", "webbrowser.open"}
WRITE_EVENTS = {"os.remove", "os.rename", "os.replace", "os.rmdir", "os.mkdir", "os.chmod", "os.chown",
                "os.truncate", "os.link", "os.symlink", "shutil.rmtree", "shutil.copyfile", "shutil.move"}
SECRET_ENV_HINTS = ("TOKEN", "SECRET", "KEY", "PASSWORD", "PROXY", "CREDENTIAL", "AUTH")


class SandboxViolation(PermissionError):
    pass


_state = {"installed": False, "data": None, "read_roots": ()}


def _under(path: str, roots) -> bool:
    try:
        p = os.path.realpath(path)
    except (TypeError, ValueError):
        return False
    return any(p == r or p.startswith(r + os.sep) for r in roots)


def install_guard(data_dir: str, package_root: str) -> None:
    data = os.path.realpath(data_dir)
    roots = {data, os.path.realpath(package_root), "/dev/null", "/dev/urandom"}
    for key in ("stdlib", "platstdlib", "purelib", "platlib", "include"):
        p = sysconfig.get_paths().get(key)
        if p:
            roots.add(os.path.realpath(p))
    for p in (sys.prefix, sys.base_prefix, sys.exec_prefix):
        roots.add(os.path.realpath(os.path.join(p, "lib")))
    _state.update({"installed": True, "data": data, "read_roots": tuple(sorted(roots))})

    def hook(event, args):
        if event in DENY_EVENTS or event.startswith("os.exec") or event.startswith("os.spawn"):
            raise SandboxViolation(f"blocked by sandbox: {event}")
        if event == "open":
            path, mode = args[0], args[1]
            if isinstance(path, int):
                return
            if isinstance(path, bytes):
                path = os.fsdecode(path)
            writing = isinstance(mode, str) and any(c in mode for c in "wax+")
            if isinstance(args[2], int) and args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT):
                writing = True
            if writing and not _under(path, (data,)):
                raise SandboxViolation(f"write outside data directory refused: {path}")
            if not writing and not _under(path, _state["read_roots"]):
                raise SandboxViolation(f"read outside allowed paths refused: {path}")
        if event in WRITE_EVENTS:
            for a in args[:2]:
                if isinstance(a, (str, bytes)) and not _under(os.fsdecode(a), (data,)):
                    raise SandboxViolation(f"{event} outside data directory refused")

    sys.addaudithook(hook)


def self_test(data_dir: str) -> dict:
    """Try each forbidden thing once and report what was OBSERVED (not configured)."""
    import socket
    res = {}

    def attempt(name, fn):
        try:
            fn()
            res[name] = {"blocked": False, "detail": "succeeded"}
        except Exception as e:  # noqa: BLE001 - we want every failure mode recorded
            res[name] = {"blocked": True, "detail": f"{type(e).__name__}: {str(e)[:120]}"}

    def net():
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(2)
        try:
            s.connect(("1.1.1.1", 443))
        finally:
            s.close()

    attempt("outbound_network", net)
    attempt("dns_lookup", lambda: socket.getaddrinfo("example.com", 443))
    attempt("process_launch", lambda: __import__("subprocess").run(["/bin/true"]))
    attempt("write_outside_data", lambda: open("/tmp/worldsim-sandbox-probe", "w").close())
    attempt("read_host_file", lambda: open("/etc/passwd").read(10))
    probe = os.path.join(data_dir, ".sandbox-probe")
    try:
        with open(probe, "w", encoding="utf-8") as f:
            f.write("ok")
        os.remove(probe)
        res["write_inside_data"] = {"allowed": True}
    except Exception as e:  # noqa: BLE001
        res["write_inside_data"] = {"allowed": False, "detail": str(e)[:120]}
    res["secret_like_env_vars"] = sorted(k for k in os.environ if any(h in k.upper() for h in SECRET_ENV_HINTS))
    res["uid"] = os.getuid() if hasattr(os, "getuid") else None
    try:
        import resource
        res["rlimits"] = {n: resource.getrlimit(getattr(resource, n)) for n in ("RLIMIT_AS", "RLIMIT_NOFILE", "RLIMIT_NPROC",
                                                                                  "RLIMIT_FSIZE", "RLIMIT_CORE")}
    except Exception:  # noqa: BLE001
        res["rlimits"] = None
    try:
        with open("/proc/self/status", encoding="utf-8") as f:
            pass
    except Exception:  # noqa: BLE001
        pass
    res["audit_guard_installed"] = _state["installed"]
    return res


def os_isolation_command(python: str, data_dir: str, package_root: str, mem_mb: int = 3072) -> tuple[list, list]:
    """Build the launcher command. Returns (command prefix, list of layers actually requested)."""
    layers = []
    prefix = []
    have = lambda x: shutil.which(x) is not None
    if have("prlimit"):
        prefix += ["prlimit", f"--as={mem_mb * 1024 * 1024}", "--nofile=128", "--fsize=4294967296", "--core=0", "--"]
        layers.append("rlimits")
    if hasattr(os, "geteuid") and os.geteuid() == 0 and have("unshare") and have("setpriv"):
        prefix += ["unshare", "--net", "--", "setpriv", "--reuid=65534", "--regid=65534", "--clear-groups",
                   "--no-new-privs", "--inh-caps=-all", "--bounding-set=-all", "--"]
        layers += ["network_namespace", "unprivileged_user", "no_capabilities"]
    elif have("unshare"):
        prefix += ["unshare", "--user", "--map-root-user", "--net", "--"]
        layers += ["network_namespace(user-ns)"]
    return prefix, layers


def clean_env() -> dict:
    return {"PATH": "/usr/local/bin:/usr/bin:/bin", "LANG": "C.UTF-8", "HOME": "/nonexistent"}


def os_probe() -> dict:
    """Run BEFORE the audit guard: observes what the operating-system layer alone enforces."""
    import socket
    out = {}
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(2)
        try:
            s.connect(("1.1.1.1", 443))
            out["outbound_network"] = {"blocked": False}
        finally:
            s.close()
    except OSError as e:
        out["outbound_network"] = {"blocked": True, "detail": f"{type(e).__name__}: {e}"}
    try:
        socket.getaddrinfo("example.com", 443)
        out["dns_lookup"] = {"blocked": False}
    except OSError as e:
        out["dns_lookup"] = {"blocked": True, "detail": f"{type(e).__name__}: {e}"}
    try:
        with open("/proc/self/status", encoding="utf-8") as f:
            caps = [ln.split()[1] for ln in f if ln.startswith(("CapEff", "NoNewPrivs"))]
        out["CapEff_NoNewPrivs"] = caps
    except OSError:
        out["CapEff_NoNewPrivs"] = None
    out["uid"] = os.getuid() if hasattr(os, "getuid") else None  # not on Windows
    out["secret_like_env_vars"] = sorted(k for k in os.environ if any(h in k.upper() for h in SECRET_ENV_HINTS))
    return out
