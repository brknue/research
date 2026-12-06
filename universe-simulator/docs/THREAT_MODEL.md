# Threat model and isolation

**Scope:** the simulation runtime: the engine process and the local observatory server.

**Claims are graded.** *Configured* means the code requests it. *Observed* means a check on the test host saw it hold (2026-12-04, Linux 6.18, running as root in a container). *Host-dependent* means it may not hold elsewhere. No environment is unbreakable, and this one makes no such claim.

## Assets and what must stay out of inhabitant reach

The following must stay out of reach: host credentials and tokens (GitHub, API keys, proxy settings), host clocks, shells and process launch, arbitrary files, the network, administrative and control interfaces (speed, pause, saves, branches), and the observer's presence.

## Who could act

1. **Inhabitants.** They are not code. They are data plus rules executed by the engine. They act only through typed actions validated by `world/actions.py` (SEC-ACTIONS-01). Their utterances are inert data (SEC-UTTER-01). No inhabitant input is ever evaluated, imported or executed. World modules import no host-facing module (static test).
2. **A malicious or damaged save file.** It could try to crash the engine or exploit the loader.
3. **Another web page in the user's browser.** It could try to drive the local server.
4. **Bugs in the engine itself.** The OS layer limits the damage they can do.

## Controls

| Control | Status | Evidence |
|---|---|---|
| Engine in a new network namespace (`unshare --net`): no outbound or inbound network | configured + **observed** | Engine's own probe before the guard: `OSError: [Errno 101] Network is unreachable` (acceptance H; `os_layer_before_guard`). Host-dependent: needs `unshare` and root or user namespaces. |
| Unprivileged uid/gid 65534, no capabilities, `no_new_privs` (`setpriv`) | configured + **observed** | Self-test reports uid 65534; an earlier session read `/proc/self/status` CapEff 0 and NoNewPrivs 1. Host-dependent. |
| Resource limits (`prlimit`): 3 GiB address space, 128 open files, 4 GiB file size, no core dumps | configured + **observed** | Self-test reports the limits in force. |
| Empty environment (`PATH`, `LANG`, `HOME` only) and Python isolated mode (`-I`) | configured + **observed** | Self-test lists no secret-like variables. |
| In-process PEP 578 audit guard: refuses sockets, DNS, subprocess/exec, writes outside the run's data directory, reads outside an allow-list | configured + **observed** | Self-test and `test_sandbox_guard_blocks_in_a_child_process`. This is a tripwire, not a boundary: native code could bypass it, but the engine loads no inhabitant code. |
| Engine protocol: fixed read and control command sets; validated integers and names; 64 KiB request limit | configured + tested | `test_engine_protocol_rejects_unknown_and_bad_arguments`; acceptance H ("open_shell" refused). |
| Engine start arguments: seed, run name and the optional origins Myr and seed, parsed as int/float by the child before anything else; the origins computation runs inside the sandboxed child | configured | `test_engine_resumes_a_bridged_run_and_refuses_a_different_star` (in-process engine); sandboxed start from origins observed manually on 2026-12-06 with all four OS layers. |
| Server binds 127.0.0.1 only; control needs a per-session token embedded in the page and a same-origin request; static allow-list; strict CSP; `nosniff` | configured + tested | `test_http_control_requires_token_and_same_origin`. Reads are not token-protected: any local user or process can view world state. |
| Saves: size-bounded gunzip, JSON only (no pickle or eval), checksum, structural validation, migrations, refusal of newer versions, atomic writes with `.bak` | configured + tested | `test_hostile_saves_refused` (garbage, truncation, edits, wrong types, past events, unknown event kinds, path-like places, deep nesting, bombs); acceptance H (refused restores leave the live world unchanged). |
| Filesystem writes limited to the run's data directory | configured (guard) + **observed** (write outside refused) | The OS layer does not add a mount namespace. A bug in the guard's path check could allow writes wherever uid 65534 may write. |
| Offline operation | **observed** | Acceptance H runs simulation, save, restore, replay and review inside the network-less engine. Only `tools/verify_refs.py` uses the network, and it is not part of the runtime. |

## Known gaps

* There is no mount namespace or seccomp filter. The engine can read world-readable host files (except where the audit guard refuses), and the guard is in-process.
* Reads over HTTP are unauthenticated on localhost.
* The control token is in the page source, so anyone who can read that page from localhost can control the world.
* Without root or user namespaces, only the in-process guard is active. The server prints which layers are active.
* Validation checks structure. A carefully crafted save whose checksum is also recomputed could still hold semantically odd but well-typed values, such as extreme body states. These cannot run code, but they can produce strange worlds.
