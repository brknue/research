# Universe simulator: a world whose inhabitants live their own history

A first release of a persistent, research-linked simulator. It has two modes:

* **Origins mode**: a bounded star-forming region (10,000 solar masses of gas). Stars form, live and die, planets receive their star's light, and the mass budget is checked every step. Life is a selectable hypothesis and is off by default.
* **Inhabited mode**: the small river settlement of Riverbend on a temperate planet, by default around a Sun-like star, or around a star and on an orbit taken from an origins run (`--from-origins`). Ten people live there, each with their own body, senses, memories, beliefs, relationships and needs. Light comes from the star's position, the atmosphere and the clouds. People see and hear through modelled optics and acoustics, decide with what they know, and remember what they experienced. Nobody is given a job: what each person works at, whom they befriend and what they give away is their own recorded choice. With `--scenario newcomers` the same people start as strangers and learn each other's names.

The core test case is a short-sighted person who fails to recognise a friend across the square at dusk. The light, the distance, her eyes and glasses, his greeting, and what he later thinks happened all come from the same mechanisms. No scripted event decides any of it.

**Where the code lives.** No separate simulator repository was designated, so the code lives in this directory, `universe-simulator/`, on the `universe-simulator` branch of the `research` repository. Nothing outside this directory was changed.

## Install it as an app

One command downloads the simulator, checks it, and puts a **Universe Simulator** shortcut on your desktop (and in the Start menu or app menu). Run the same command again to update; your runs in `data/` are kept. It needs Python 3.11 or newer; on Windows it offers to install Python with winget if there is none.

**Windows** (paste into PowerShell):

```powershell
irm https://raw.githubusercontent.com/brknue/research/universe-simulator/universe-simulator/tools/install_windows.ps1 | iex
```

**Linux or macOS:**

```bash
curl -fsSL https://raw.githubusercontent.com/brknue/research/universe-simulator/universe-simulator/tools/install.py | python3 -
```

* It installs into `%LOCALAPPDATA%\Programs\UniverseSimulator` on Windows and `~/.local/share/universe-simulator` elsewhere; `--dest` chooses another folder, and `--ref <commit>` installs a fixed commit.
* The shortcut runs the launcher below. Python is still used; no separate .exe is built.
* To remove the shortcuts: `python3 install.py --uninstall` (or the PowerShell script with `-Uninstall`). The folder and your data stay until you delete them.
* The commands fetch a script from this branch and run it, so read `tools/install.py` and `tools/install_windows.ps1` first if you want to see what they do. Once installed, the simulator runs offline.

## Easiest way: the launcher

* **Windows:** double-click `Start-Simulator.bat` in the `universe-simulator` folder.
* **Linux or macOS:** run `./start-simulator.sh` (or `python3 tools/launcher.py`).

A page opens in Firefox (or your default browser if Firefox is not found). Keep the black console window open while you use it.

* **Watch a world:** type a run name and seed, tick "Simulate their origins first" if you want the region of stars in 3D, and press **Start and open in Firefox**. The observatory opens when it is ready. **Stop and save** saves the run; the same run name continues it next time.
* **Commands:** each box runs one command with the days, seeds and other values you type in: simulate days without the observatory, check everything, the acceptance demonstrations, the comparison with another computer, the long runs, and the origins report. The output appears on the right.
* **Quit launcher** stops a running observatory (saving it) and closes the launcher. Pressing Ctrl+C in the console window does the same. Closing the console window instead ends the observatory without a save; the run then resumes from its newest keyframe.
* The launcher only runs this project's own commands, with values it checks first. It listens on this computer only, and other web pages cannot use it.

The commands below do the same things by hand.

## Quick start (from a clean checkout)

Requirements: Python 3.11 or newer (tested on 3.13.18). No third-party packages. Linux is needed for the operating-system sandbox layers (`unshare`, `setpriv`, `prlimit`). Without them the engine still runs, with only the in-process guard, and the observatory says which layers are active.

```bash
cd universe-simulator
```

```bash
python3 -m worldsim setup
```

```bash
python3 -m worldsim run --seed 1 --port 8765
```

Then open http://127.0.0.1:8765/ in a browser on the same machine. The page opens on the **living map**. Press **Resume** and pick a speed (for example 600x or 3600x) to watch people go about their day. Stop the server with Ctrl+C; the run is saved and continues where it left off next time.

* **A run that stopped without saving** (killed, crashed, or stopped with Ctrl+C before this was fixed on 2026-12-06) resumes from its newest keyframe. The server prints a note when it does. The world is deterministic, so the minutes after the keyframe replay exactly as before.
* **A run that cannot be resumed** (no usable keyframe, or "checksum mismatch" from a save made by a pre-release version) is refused, never overwritten. Start a new run with `--run <new name>`; the old files stay in `data/` untouched.

The engine runs in a separate process with no network namespace access, as an unprivileged user. If you are not root, it uses a user namespace where available. `--no-sandbox` disables both the OS layers and the in-process audit guard, for debugging only.

## Verification commands

```bash
python3 -m worldsim verify
```

Optional browser check of the observatory, with the server from above running (needs Node and Playwright):

```bash
node tools/ui_check.js
```

This runs 72 unit, statistical and integration tests, the astrophysical reference case, and the research link check.

```bash
python3 -m worldsim acceptance
```

This runs acceptance demonstrations A–H and writes `data/reports/acceptance/REPORT.md` plus one JSON record per demonstration. Reports stay out of the tracked files, so a local run never blocks `git pull`. `--publish` writes the committed record in `docs/acceptance/` instead. The full run takes about 6 minutes (333 s measured), because E includes 3 real minutes at 1× and G runs 5 seeds for 14 simulated days each. Add `--quick` for a short version; it simulates the 1× wall clock in E and runs G for 3 days.

```bash
python3 tools/verify_refs.py
```

This re-checks every DOI against Crossref and is the only command that needs the network. It writes `research/verification.json`.

```bash
python3 -m worldsim headless --seed 1 --days 7
```

This runs the world with rendering disabled and prints the speed and state hash.

```bash
python3 tools/long_runs.py --jobs 4
```

This runs the pre-registered 90-day ordinary runs (8 seeds; `docs/runs/LONG_preregistration.json`) and writes `data/reports/runs/LONG_REPORT.md` (`--out docs/runs` writes the committed record). It takes about 3.5 minutes on 4 cores. Each worker peaks at about 230 MB, because only the last 14 simulated days of events are kept in memory; the engine records all of them to disk. A simulated year of one world takes about 5 minutes and stays near 210 MB.

```bash
python3 tools/determinism_probe.py --compare docs/runs/determinism_probe_linux.txt
```

This compares this machine with the reference machine. It prints a fingerprint of the maths library and of the world every 6 simulated hours, says at how many checkpoints the events are identical, and lists the lines that differ. It takes about 6 seconds. Windows and Linux give identical events but different last bits in floating-point values, so the exact `state_hash` differs between them; `portable_hash` (floats rounded to 10 significant digits) is the one to compare across machines (see STATUS.md).

```bash
python3 -m worldsim origins --seed 1 --myr 1000
```

This runs origins mode.

```bash
python3 -m worldsim run --scenario newcomers
```

This starts a different beginning: the same ten people arrive as five families who have never met (`newcomers`; the default is the `riverbend` village). Nobody knows anyone outside their family. They notice strangers, choose whether to go up to them, introduce themselves, ask names, sometimes mishear them, and are corrected. Nobody is given a job in either scenario: each working session a person chooses a craft from their skill, how much they have come to like it and what they believe is needed, and people give spare things they made to others if they choose to. `headless` accepts `--scenario` too, and `python3 tools/newcomers_report.py --days 60` prints who has learned whose name, who has become fond of whom, and who has done what work.

```bash
python3 -m worldsim headless --seed 1 --days 7 --from-origins 300
```

This places the settlement on a planet taken from an origins run of 300 Myr (origins seed defaults to `--seed`; set it with `--origins-seed`). Only the star and orbit carry across: the year, sunlight and rain season follow that planet, while terrain, people and day length stay seeded. `run` accepts the same options.

## Tested environment and measured performance

Measured on 2026-12-04:

* Hardware: Intel Xeon @ 2.30 GHz, 4 cores, 15 GB RAM.
* **Windows:** a user reported `verify` on Windows with Python 3.14 (2026-12-06). The tests and the reference case passed; the link check failed on file encoding, which is now fixed. Every text file is opened as UTF-8, and the engine reads its input on a thread instead of `select()` on a pipe, which is POSIX-only. The OS isolation layers (network namespace, unprivileged user, resource limits) are Linux-only. On Windows only the in-process audit guard applies, so acceptance H's check "engine started under OS isolation layers" is expected to fail there, correctly.
* Software: Linux 6.18, Python 3.13.18. The UI checks used Playwright 1.63 with Chromium on Node 22.
* Inhabited mode, headless, 10 people at full fidelity, seed 1:
  * The first simulated week takes 5.5–5.9 s (about 100,000× real time, 13,894 events, peak RSS 94 MB). The state hash was identical in all runs.
  * A simulated year takes about 5 minutes (297 s), with 21,000–28,000 events per week. Memory levels off at about 206 MB because only 14 days of events stay in memory.
  * One steady-state week of history is 10.5 MB as JSON lines, or 0.74 MB gzipped.
  * The observatory reports achieved speed separately from requested speed. A slower host lowers the achieved speed; it never drops events.
* Origins mode, default region, seed 1: 2.1 s for 300 simulated million years and 11.6 s for 1,000 million years (cost grows with the number of stars). Mass-budget relative error stayed at or below 4.3e-15.

## Using the observatory

* **Living map** (opening view). The settlement drawn to scale in metres:
  * Buildings are filled squares and open places are pale areas. Paths are drawn at their true width, and dashed paths have steps.
  * People are circles coloured by household, with their initial. They walk along the path they are on, fade when asleep, get a red ring when they feel unwell, and are joined by a line while talking.
  * The ground darkens at night and lit buildings glow. Rain shows as streaks.
  * To move around: drag to pan, use the mouse wheel or the + and − buttons to zoom, and **Fit** to see everything. With the map focused, arrow keys pan and + and − zoom.
  * The list beside the map works from the keyboard. Selecting a person shows what they are doing and where they are going, what they feel (unwell, pain, tired, hungry, thirsty), and their last decision with the options they weighed. From there, links lead to their full record and to what they can perceive.
  * The map is an observer view of model state. Positions on a path are drawn on a straight line between the two places.
* **Universe in 3D.** The run's universe drawn on a canvas by the observatory's own code (no outside code, models or images; the page may load nothing from elsewhere). Drag or use the arrow keys to turn, the wheel or + and − to zoom, and the buttons to change scale:
  * **Galaxy (illustrative):** a barred spiral built from published Milky Way structure (disk sizes, bulge, bar, stellar halo, 157 globular clusters; Bland-Hawthorn & Gerhard 2016, Harris 1996/2010), with design-choice spiral arms, open clusters, dwarf satellite galaxies and background galaxies. The ring marks the Sun's distance from the centre; the run's region has no modelled place in the galaxy. Click the ring to go to the region.
  * **Region of stars:** the origins region the planet came from, with each individual star placed in 3D (coloured by class, sized by brightness), remnants, a faint sample of the unresolved low-mass stars, and the home star ringed. This needs a run started from origins, for example `python3 -m worldsim run --run cosmic --from-origins 300` (rebuilding the region takes a few seconds; about 11 s at 1,000 Myr). Click the home star to go to its system.
  * **Star system:** the home star, the home planet at its simulated position, the other planets of that star as lit spheres (enlarged; sizes ranked by the Chen & Kipping 2017 mass–radius relation, colours illustrative), and rings for where the climate model is calibrated and for the habitable-zone limits it uses.
  * **Planet:** a globe lit by its star with the spin axis, the axial tilt and the settlement marked; the lit side matches the star's elevation in the sky model. Continents, mountains, oceans and the cloud pattern are illustrative, generated from the world seed. Ice lies where the climate model's annual-mean temperature (lower on high ground) is below its −10 °C threshold, and the cloud amount is today's weather at the settlement. At Earth's sunlight the model keeps the poles above −10 °C, so a planet like Earth shows no polar ice caps here.
  * The other scales have an illustrative starry background with a Milky Way band.
  * *Motion* can follow the world clock or run a preview (stars moving in the cluster's gravity, planets along their orbits, the globe turning). Previews never change the world. Orbits are drawn in one plane, and star positions are equilibrium draws, not tracked paths (see the limits under the view).
  * The view redraws only when something changes, so a still view uses almost no processor time.
* **Clock bar.** Shows simulated date and time, requested and achieved speed, pause, ±1 minute or hour steps, and the speed choice. Speed is what *you* see. Inside the world every process uses simulated minutes; nobody in the world can read the speed, the pause, or which page you have open.
* **Settlement.** Map, paths with steps (dashed), light and noise per place, and who is where. Values marked *model state* are the simulation's own numbers; inhabitants do not know them.
* **People → person.** Body record (model state), what they feel, what others have observed, their aids, recent decisions with every option and its utility terms, memories and versioned beliefs.
* **"What can they perceive right now?"** The probabilities for detection, appearance, face identity and voice at the current distance and light, from the vision and hearing models. Any blurred picture is labelled as an approximation.
* **Relationship and "why" views.** For two people: each side's view of the relationship, its history of changes with causes, and the event chain behind a missed greeting.
* **Event history.** Every event with its causes, labelled *recorded* (direct) or *inferred* (heuristic).
* **Time, saves and branches.** Save, restore, review the recorded past (this rebuilds a separate world; the live one is untouched), and create a branch from a checkpoint with an intervention such as levelling a doorway.
* **Research and models.** The research register with sources, claim types and gaps.

## Layout

```
worldsim/           engine (stdlib only)
  rng.py events.py clock.py units.py persist.py engine.py engine_main.py server.py sandbox.py views.py cosmos.py
  astro/            orbits, stars, climate, sky light, origins region, cluster kinematics
  world/            vision, hearing, body, mind, settlement, scenarios, actions, world
observatory/        index.html, app.js, map.js (living map), cosmos.js (3D universe), app.css (no external resources; strict CSP)
research/           evidence.toml (register), verification.json, INDEX.md (generated)
tests/              unittest suites; every test names the rules it checks
Start-Simulator.bat, start-simulator.sh   double-click starters for the launcher
tools/              launcher (+ launcher_ui/), install.py + install_windows.ps1 (app install), reference_case, acceptance, check_links, verify_refs, research_index, origins_report, long_runs, determinism_probe,
                    ui_check.js (optional browser check; needs Node and Playwright)
docs/               ARCHITECTURE, COVERAGE, PHYSICS_COVERAGE, THREAT_MODEL, acceptance/
STATUS.md           what works, what is partial, unknowns, next milestones, resume notes
```

`data/` holds run data: recordings, checkpoints and branches. It is created on first run and is not committed.

## Honesty notes

* Twelve sources have been read and their values compared with the code (Prša 2016 twice: L☉ and, for the origins bridge, (GM)☉) (`research/value_checks.json`, pinned by `tests/test_source_values.py`). These comparisons found four real errors, all now corrected: the mass-luminosity relation (off by up to 0.40 dex), and in vision the blur scaling, the pupil sizes in dim light and the accommodation range. Most other parameters have **not** yet been compared with their sources; `value_check` in the register says which. DOIs and titles were checked against Crossref.
* Many rules are labelled **design**. They are tractable choices, not claims about the world.
* The sandbox reduces risk; it is not unbreakable. See `docs/THREAT_MODEL.md` for what was observed rather than only configured.
