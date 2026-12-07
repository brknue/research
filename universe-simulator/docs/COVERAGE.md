# Coverage register

Status meanings:

* **researched**: sources recorded, not yet in code.
* **implemented**: in code, affects the world, tested.
* **calibrated**: implemented, and compared against a measured reference with a stated tolerance.
* **design**: implemented as an explicit modelling choice with no empirical claim.
* **deferred**: not present.

The basis column gives rule IDs from `research/evidence.toml`. Tests named here are in `tests/`; demonstrations are in `docs/acceptance/`.

| Feature | Basis | Status | Observable consequence | Test / demonstration | Limitation |
|---|---|---|---|---|---|
| Two-body orbit and year length | PHYS-KEPLER-01, ASTRO-ORBIT-01 | **calibrated** (7e-8 vs sidereal year, tolerance 1e-6) | Seasons, star distance, day length | `tools/reference_case.py`, acceptance F | No perturbations |
| Stellar population in origins mode (IMF, lifetimes, remnants, mass budget) | ASTRO-IMF-01, ASTRO-TMS-01, ASTRO-IFMR-01, ASTRO-BUDGET-01 | implemented | Star census, planet climates over Myr | `test_astro.py` | IMF, MLR, IFMR and eps_ff values checked against source texts (MLR corrected); lifetimes above 9 Msun not checked; no element yields |
| Planet energy balance | CLIM-TEQ-01, CLIM-EBM0-01, CLIM-EBM1-01 | implemented (T_eq calibrated to 255 K) | Liquid-water labels | `test_astro.py` | Earth coefficients applied to other planets |
| Origins → inhabited transition (star and orbit) | ORIG-BRIDGE-01 | implemented | With `--from-origins MYR` the settlement's star mass and age, orbit, luminosity, year length, daily insolation and rain season come from a planet chosen in an origins run | `test_bridge.py` (6 tests; a 365-day-calendar mutation was caught) | Only the star and orbit carry across: obliquity, latitude, day length, terrain, people and culture stay seeded. Planets that would be tidally locked under the middle tidal assumptions (ASTRO-TIDE-01) and planets outside the climate calibration range are refused |
| Sun position, daylight, twilight, cloud | SKY-* | implemented | Lux at each place every minute | `test_sky_vision_hearing.py` | Twilight table is order-of-magnitude (gap) |
| Weather, water, crops | ENV-* | design | Mud, well level, market food | `test_body_mind_settlement.py` | Not fitted to station data |
| Food supply over months (fields, granary, market, eating) | ENV-CROP-01 | design | Whether people can eat; market and granary stock | `test_food_supply_feeds_the_settlement_through_winters`; pre-registered 90-day runs (`docs/runs/LONG_REPORT.md`) | Sized from the energy budget, not from a source. Before 2026-12-06 everyone starved within a week (shown by the 90-day runs). Hunger has no physiological effect yet |
| Terrain, places, routes with steps and slopes | ROUTE-COST-01 | implemented | Who can reach where, travel times | acceptance B | Hand-built map |
| Vision: refractive error, accommodation, pupil, light, distance → identification | VIS-* | **calibrated** (blur, pupil, accommodation against open data) | Recognition succeeds or fails | acceptance A, D; `test_sky_vision_hearing.py`; `test_source_values.py` | Low-light acuity rule and twilight table not yet checked; chart luminance assumed for the blur fit |
| Corrective lenses (wear, forget, break) | VIS-DEFOCUS-01 | implemented | Recognition with and without glasses | acceptance A | Lens-making: see the next row |
| Lens making learned and taught (asking, apprenticeship, lessons, practice, apprentice-made lenses) | SKILL-LEARN-01 | implemented | A craft can outlive its one maker; why a maker takes or refuses an apprentice | `test_apprenticeship.py` | Design rates; time compressed (months, not years); one apprentice per maker |
| Hearing and voice recognition in noise | AUD-* | implemented | Greetings heard or missed | acceptance A | Free-field acoustics |
| Mobility: wheelchair, steps, slope limit, wet ground | ROUTE-COST-01 | implemented | Routes exist or not; travel time | acceptance B | Participatory input not yet obtained (gap recorded) |
| Environment-dependent participation (activity depends on the environment, not the person alone) | ROUTE-COST-01 (sources: Shumway-Cook 2002, Meyers 2002, Rosenberg 2012, Hammel 2008) | implemented | Dara's gathering option appears only when a route exists *and* she knows of it | acceptance B | Weights are design |
| Fluctuating condition (knee osteoarthritis pain driven by recent load) | ILL-KNEE-01 | implemented (simplified) | Pain changes walking speed and choices | `test_body_mind_settlement.py` | The weather link is a labelled hypothesis, off by default |
| Infectious illness course (incubation, symptoms, recovery, transmission) | ILL-RESP-01 (Lessler 2009) | implemented | Work vs rest, help, secondary cases | acceptance C | Single pathogen; transmission constants are design |
| Sleep and fatigue | BODY-SLEEP-01 (two-process model) | implemented | When people sleep; performance | `test_body_mind_settlement.py` | — |
| Hunger: weakness, irritability, looking for food | BODY-FAST-01 (Kalm & Semba 2005, direction only) | implemented (design magnitudes) | Fatigue, how a missed greeting is read, trips for food, memory of an empty market | `test_body_mind_settlement.py` (famine vs control) | Energy use does not fall; no weight loss, illness or death; full text not read |
| Dehydration above 2 % of body mass | BODY-HYDR-01 (Sawka 2007) | implemented (simplified) | Fatigue and malaise | `test_body_mind_settlement.py` | Threshold from prior knowledge until the text is read; no heat illness or death |
| Needs and decision with recorded reasons | none yet (gap: no register entry) | design | Every choice logs options and utility terms | acceptance C (`decision_record`) | Utility weights are design |
| Episodic memory, beliefs with versions, belief revision | MIND-MEM-01, MIND-BELIEF-01 | design | Different witnesses remember differently; earlier belief kept | acceptance D | No forgetting curve calibration |
| Forgetting episode beliefs with the episode | MIND-BELIEF-02 | implemented | A belief about one episode and the intention to raise it go when the last memory of it goes | `test_forgetting.py` (3 tests); registered 90-day runs before and after | Beliefs about people and places are not forgotten (bounded by people and paths) |
| Sharing food in a shortage | SOC-SHARE-01 (Gurven 2004, directions only) | implemented (design magnitudes) | Asking another household for food; the giver's recorded choice; food fetched and carried; promise kept or broken | `test_sharing.py` (4 tests) | Weights and amounts not calibrated; no sharing norms or debts beyond trust and gratitude |
| Relationships, trust, promises, gratitude | MIND-REL-01 | design | Help, snubs, trust changes with causes | acceptance A, C | — |
| Speech acts and information spread | none yet (gap: no register entry) | design | Telling changes another person's plans | acceptance B, D | No language model; utterances are structured data |
| Culture, technology, institutions | — | **deferred** (no register entries) | — | — | Gap stated in `research/INDEX.md` |
| Evolution, ecology beyond crops | — | **deferred** | — | — | Thin coverage |
| Playback independent of world | TIME-PLAYBACK-01 | implemented | Same hash at 1×, 600×, headless, after pause | acceptance E; `test_persist_time_security.py` | — |
| Save / restore / replay / review / branch | SAVE-*, REC-* | implemented | Checkpoints, review mode, branches | acceptance E, H | — |
| Living map (observer view of the settlement to scale, people moving, daylight, rain, per-person explanation) | OBS-MAP-01, OBS-READONLY-01 | implemented | Watch lives unfold; select a person to see activity, feelings and last decision | `test_living_map.py`, `tools/ui_check.js` | Paths drawn straight; walking position interpolated |
| Universe in 3D (origins region, home star system, lit globe; previews of motion) | OBS-COSMOS-01, ASTRO-KIN-01, OBS-READONLY-01 | implemented | See where the world's star and planet came from | `test_cosmos.py`, `test_astro.py`, `tools/ui_check.js` | Bound-cluster picture (no gas expulsion); coplanar orbits; only the home planet's phase simulated |
| Illustrative galaxy around the region (disks, bar, bulge, halo, globular clusters; design arms, open clusters, dwarfs, background galaxies) | OBS-GALAXY-01 | implemented | Context for where a star-forming region sits | `test_cosmos.py`, `tools/ui_check.js` | Not model state; arms and minor objects are design; region not placed in it |
| Planet surface on the globe (illustrative terrain, model-driven ice and cloud amount) | OBS-GLOBE-01, CLIM-EBM1-01 | implemented | A planet that looks like a place, without inventing climate | `test_cosmos.py`, `tools/ui_check.js` | Terrain invented; annual-mean climate without seasons; one site's cloud fraction everywhere |
| Tidal locking and surface gravity of the origins planet | ASTRO-TIDE-01, ASTRO-GRAV-01 | implemented | Locked planets are not settled; the 3D planet panel shows gravity and the three locking times | `test_tides.py` (5 tests), browser check | Fixed orbit and obliquity; Q and initial spin unknown, so three published sets are shown; gravity does not yet affect bodies |
| Planet sizes from mass | ASTRO-MR-01 | implemented | Relative planet sizes in the system view | `test_cosmos.py` | Mean relation only; giants about 25 % large against Jupiter and Saturn |
| Launcher (forms for every command, observatory started and stopped with a save, opens Firefox) | TOOL-LAUNCH-01, SEC-HTTP-01 | implemented | Run everything without typing commands | `test_launcher.py` | Tested on Linux; Windows Firefox path tested with a stand-in |
| App install (one command: download, checked unpack, data kept on update, desktop and menu shortcuts) | TOOL-INSTALL-01 | implemented | Install and update without git | `test_install.py` | Linux install, shortcuts and uninstall run for real; the PowerShell script and Windows .lnk were not run |
| Isolation | SEC-* | implemented (host-dependent layers) | Network-less engine as uid 65534 | acceptance H; `docs/THREAT_MODEL.md` | Not unbreakable; see gaps |
| Emergence reporting | G pre-registered seeds | implemented | Patterns vs anecdotes over 5 seeds | acceptance G | 5 seeds × 14 days is a small sample |
