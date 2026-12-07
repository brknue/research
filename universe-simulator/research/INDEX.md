# Research index

Generated from `research/evidence.toml` (register 2026-12-04) by `tools/research_index.py`. DOIs checked against Crossref on 2026-12-06 (`research/verification.json`).

Read this first: **claim_type** separates an established observation, a simplified use of one, an uncertain hypothesis (selectable, off by default where it matters) and a design choice. **value_check** says whether the numbers in the code have been compared with the source text. Most have not yet; that is the main research gap.

## Coverage of the requested research domains

| Requested domain | Entries | Not yet covered |
|---|---|---|
| Cosmology, gravity, stellar and planetary formation, stellar evolution, orbits, radiation, thermodynamics, geochemistry, climate | 19 | cosmology (no expanding-universe model), geochemistry, atmospheric composition, gas cooling physics |
| Water, atmosphere, soils, nutrient cycles, ecosystems, seasons, succession, environmental change | 4 | nutrient cycles, ecosystems, succession, atmosphere chemistry: not researched yet |
| Origins of life, inheritance, mutation, selection, drift, migration, reproduction, development, extinction, human evolution | 1 | everything except the abiogenesis-rate hypothesis: not researched yet |
| Anatomy, physiology, senses, pain, fatigue, sleep, nutrition, immunity, ageing, illness, injury, disability, assistive technology, accessibility | 18 | nutrition physiology, immunity beyond one infection course, injury, rehabilitation, touch, smell |
| Neuroscience and cognition: perception, attention, memory, motor learning, language, uncertainty, planning, limits of explanation | 2 | attention capture, motor learning, language, planning: design placeholders without sources |
| Development, caregiving, play, attachment, friendship, attraction, love, emotions, cooperation, communication, individual variation | 1 | no sourced entry yet; relationship dimensions are design choices |
| Cultural transmission, writing, tools, craft, technology, economics, institutions, power, inequality, conflict, peace | 0 | not researched yet (lens making exists as a seeded craft only) |

Engineering and security rules (clock, saves, sandbox) are listed under their own domains below.

## Entries by domain

### accessibility

| ID | Type | Status | Claim | Sources | Value check | Tests |
|---|---|---|---|---|---|---|
| `ROUTE-COST-01` | simplified | implemented | Route feasibility and cost depend on the person's capabilities and aids (speed, steps, maximum slope, mud) and on the path as they believe it to be; 8.33 percent is the unaided wheelchair ramp limit. | SRC-ADA-2010, SRC-SHUMWAY-COOK-2002, SRC-MEYERS-2002, SRC-ROSENBERG-2012, SRC-HAMMEL-2008 | 8.33 percent checked against ADA 2010 405.2 (1:12) on 2026-12-04. The standard is for ramps; using it as one person's capability limit is a design proxy | `test_level_entrance_makes_hall_reachable_for_wheelchair`<br>`test_mud_slows_dirt_paths_only`<br>`test_wheelchair_slope_matches_ada` |

### astro

| ID | Type | Status | Claim | Sources | Value check | Tests |
|---|---|---|---|---|---|---|
| `ASTRO-KIN-01` | simplified | implemented | Stars of an origins region are placed in 3D as test particles of a static Plummer sphere, with positions and velocities drawn from its equilibrium distribution. | SRC-PLUMMER-1911, SRC-AARSETH-1974, SRC-LADA-2003 | formulas compared with the standard Plummer relations by test; source texts not read | `test_plummer_sample_matches_analytic_profile`<br>`test_acceleration_is_minus_gradient_and_orbits_conserve_energy` |

### astrophysics

| ID | Type | Status | Claim | Sources | Value check | Tests |
|---|---|---|---|---|---|---|
| `ORIG-BRIDGE-01` | design | implemented | The inhabited settlement can take its star (mass, age) and planet orbit (semi-major axis, eccentricity) from an origins run; luminosity, year length, daily insolation and the rain season then follow that system instead of the Sun and Earth. | SRC-PRSA-2016 | GM checked against Prša 2016 (research/value_checks.json) | `test_candidates_are_rocky_liquid_water_planets_of_living_stars`<br>`test_star_system_carries_the_origins_star_and_orbit`<br>`test_refuses_a_planet_without_liquid_water`<br>`test_engine_resumes_a_bridged_run_and_refuses_a_different_star`<br>`test_world_uses_the_bridged_system_and_its_own_year`<br>`test_insolation_scales_with_luminosity_and_distance`<br>`test_bridge_gravity_matches_iau_nominal`<br>`test_explains_a_refused_setup_before_starting`<br>`test_engine_refusal_is_one_line_not_a_traceback` |

### body

| ID | Type | Status | Claim | Sources | Value check | Tests |
|---|---|---|---|---|---|---|
| `BODY-SEP-01` | design | implemented | Four records stay separate: the body's state, what the person feels (noisy interoception), what others observe through their senses, and any diagnosis (none exists in this society). | - | not applicable | `test_body_record_separate_from_felt_and_observed` |
| `BODY-SLEEP-01` | simplified | implemented | Sleep pressure (process S) rises exponentially while awake and decays while asleep; process C is a 24 h sinusoid. | SRC-DAAN-1984, SRC-BORBELY-2016 | not yet | `test_sleep_pressure_rises_awake_and_falls_asleep` |
| `BODY-FAST-01` | design | implemented | Unmet energy need beyond about a day's intake makes a person feel weak (lower endurance, more felt fatigue) and short-tempered, and pushes them to look for food. Only the direction of each effect has support; the thresholds and slopes are design values. | SRC-KALM-SEMBA-2005 | not applicable (design values) | `test_hunger_weakens_and_sends_people_to_look_for_food`<br>`test_hunger_makes_a_missed_greeting_look_more_like_a_snub` |
| `BODY-HYDR-01` | simplified | implemented | A water deficit above 2 % of body mass lowers endurance and adds fatigue and a felt headache-like malaise; below 2 % only thirst is felt. | SRC-SAWKA-2007 | not yet (full text not read) | `test_dehydration_above_two_percent_adds_fatigue` |

### chronic condition

| ID | Type | Status | Claim | Sources | Value check | Tests |
|---|---|---|---|---|---|---|
| `ILL-KNEE-01` | hypothesis | implemented | Knee osteoarthritis pain fluctuates with recent load (steps); a link to damp, cold weather is a selectable hypothesis, off by default, because evidence is mixed. | SRC-JENA-2017 | not applicable | `test_knee_pain_weather_hypothesis_off_by_default` |

### climate

| ID | Type | Status | Claim | Sources | Value check | Tests |
|---|---|---|---|---|---|---|
| `CLIM-TEQ-01` | established | calibrated | Radiative equilibrium temperature T = [S (1 - A) / (4 sigma)]^(1/4). | SRC-KOPP-LEAN-2011 | checked by computation | `test_equilibrium_temperature` |
| `CLIM-EBM0-01` | simplified | implemented | Zero-dimensional Budyko balance with linear outgoing radiation and a smoothed ice-albedo step. | SRC-BUDYKO-1969 | not yet | `test_energy_balance_models` |
| `CLIM-EBM1-01` | simplified | implemented | One-dimensional latitude energy balance with diffusive-like transport toward the mean; shows an ice line and a cold branch. | SRC-BUDYKO-1969, SRC-SELLERS-1969, SRC-MCGEHEE-2014 | not yet | `test_energy_balance_models` |

### cognition

| ID | Type | Status | Claim | Sources | Value check | Tests |
|---|---|---|---|---|---|---|
| `MIND-MEM-01` | simplified | implemented | Memory strength decays as a power function of time, more slowly for salient memories; capacity is finite and the weakest memory is lost first. | SRC-WIXTED-1991 | not yet | `test_power_law_forgetting_and_capacity` |
| `MIND-BELIEF-01` | design | implemented | Beliefs have a value, confidence, source (observed, heard, inferred, told, record, felt) and evidence; revisions append versions so earlier beliefs stay part of the person's history (the most recent 50 versions per belief are kept; older ones are dropped and counted). | - | not applicable | `test_belief_revision_keeps_history`<br>`test_histories_stay_bounded_and_keep_net_change` |

### engineering

| ID | Type | Status | Claim | Sources | Value check | Tests |
|---|---|---|---|---|---|---|
| `SIM-UNITS-01` | design | implemented | Quantities crossing module boundaries carry SI dimensions; adding incompatible dimensions raises. | - | not applicable | `test_dimension_errors_and_constants` |
| `SIM-RNG-01` | design | implemented | Every stochastic draw comes from a named, saved counter-based stream (SplitMix64), keyed by a stable hash; no host randomness and no Python string hash. | - | not applicable | `test_streams_reproducible_independent_and_uniform`<br>`test_key_hash_is_stable_across_processes`<br>`test_hash_seed_independence`<br>`test_portable_hash_ignores_last_bit_noise_but_not_real_changes` |
| `SIM-LOG-01` | design | implemented | History is an append-only event log with causal links labelled 'recorded' or 'inferred', protected by a SHA-256 hash chain; logged data is JSON-native. | - | not applicable | `test_chain_detects_tampering_and_links_resolve`<br>`test_logged_data_is_json_native`<br>`test_compaction_keeps_chain_verifiable_and_ids_global`<br>`test_event_window_bounds_memory_and_saves_continue_identically`<br>`test_world_does_not_depend_on_event_window`<br>`test_recording_stays_complete_with_a_small_event_window` |
| `SIM-CLOCK-01` | design | implemented | The world has one clock in integer simulated minutes, advanced only by the scheduler; world code cannot read host time. | - | not applicable | `test_order_priority_and_integer_time`<br>`test_speed_independence_and_views`<br>`test_world_modules_cannot_reach_host` |
| `SIM-SCHED-01` | design | implemented | Events execute in (time, priority, insertion) order; environment before body before perception before social before agent. | - | not applicable | `test_order_priority_and_integer_time` |
| `TIME-PLAYBACK-01` | design | implemented | The observer's playback clock (requested and achieved speed, pause) is separate from the world; pause and wall-clock gaps add no simulated time; a slow host lowers achieved speed instead of skipping events. | - | not applicable | `test_speed_independence_and_views`<br>`test_pause_freezes_world` |
| `TIME-LOOP-01` | design | implemented | The engine process owns the live world and serves views between bounded advancement slices. | - | not applicable | `test_speed_independence_and_views` |
| `REC-REVIEW-01` | design | implemented | Review rebuilds a separate read-only world from the nearest daily keyframe plus deterministic re-simulation; the live world is untouched. | - | not applicable | `test_review_and_branches_leave_live_world`<br>`test_recording_stays_complete_with_a_small_event_window`<br>`test_unsaved_run_resumes_from_keyframe_and_replays_identically` |
| `REC-BRANCH-01` | design | implemented | Changing an earlier condition creates a named branch from a checkpoint with the intervention recorded; parent files are not modified. | - | not applicable | `test_review_and_branches_leave_live_world`<br>`test_recording_stays_complete_with_a_small_event_window` |
| `SAVE-FORMAT-01` | design | implemented | Saves are gzip canonical JSON with a checksum, written atomically; a reloaded world is identical to the live one and evolves identically. | - | not applicable | `test_roundtrip_identical_and_continues_identically`<br>`test_interrupted_save_keeps_previous_file`<br>`test_logged_data_is_json_native`<br>`test_event_window_bounds_memory_and_saves_continue_identically`<br>`test_unsaved_run_resumes_from_keyframe_and_replays_identically`<br>`test_observatory_starts_and_stop_saves_the_run` |
| `SAVE-MIGRATE-01` | design | implemented | Older save schemas are migrated by registered functions; newer schemas are refused. | - | not applicable | `test_newer_version_refused_and_v0_migrated` |

### environment

| ID | Type | Status | Claim | Sources | Value check | Tests |
|---|---|---|---|---|---|---|
| `ENV-WEATHER-01` | simplified | implemented | Daily rain occurrence follows a seasonal two-state Markov chain; amounts are exponential. | SRC-RICHARDSON-1981 | not applicable | `test_weather_season_water_and_crops`<br>`test_world_uses_the_bridged_system_and_its_own_year` |
| `ENV-TEMP-01` | design | implemented | Daily mean temperature relaxes (30 days) toward a linear function of the day's top-of-atmosphere insolation, producing a lagged seasonal cycle. | - | not applicable | `test_weather_season_water_and_crops` |
| `ENV-WATER-01` | design | implemented | The well is a storage bucket: rain recharge minus withdrawals and drainage, bounded by capacity; people learn its level only by looking or being told. | - | not applicable | `test_weather_season_water_and_crops` |
| `ENV-CROP-01` | design | implemented | Field produce grows with temperature above 5 C and soil moisture and is stored in a granary that feeds the settlement through winter. | - | not applicable | `test_weather_season_water_and_crops`<br>`test_food_supply_feeds_the_settlement_through_winters` |

### hearing

| ID | Type | Status | Claim | Sources | Value check | Tests |
|---|---|---|---|---|---|---|
| `AUD-SPEECH-01` | established | implemented | Speech level at 1 m depends on vocal effort (normal 62.35, raised 68.34, loud 74.85, shout 82.3 dB SPL). | SRC-ANSI-S3.5-1997, SRC-OLSEN-1998 | not yet (GAP: standard not accessed) | `test_inverse_square_spreading`<br>`test_louder_speech_does_not_change_acuity` |
| `AUD-SPREAD-01` | established | implemented | Free-field spherical spreading loses 20 log10(d) dB. | - | checked by computation | `test_inverse_square_spreading` |
| `AUD-SNR-01` | simplified | implemented | Intelligibility is a logistic function of SNR around a reception threshold of -5 dB; hearing loss adds an audibility floor and an SNR loss that amplification does not remove. | SRC-PLOMP-MIMPEN-1979, SRC-PLOMP-1978 | not yet | `test_snr_threshold_and_hearing_loss` |

### hearing / perception

| ID | Type | Status | Claim | Sources | Value check | Tests |
|---|---|---|---|---|---|---|
| `AUD-VOICEID-01` | design | implemented | A familiar voice can be recognised at an SNR 3 dB below full intelligibility, scaled by familiarity. | - | not applicable | `test_voice_identification_needs_familiarity`<br>`test_louder_speech_does_not_change_acuity` |

### illness

| ID | Type | Status | Claim | Sources | Value check | Tests |
|---|---|---|---|---|---|---|
| `ILL-RESP-01` | simplified | implemented | A respiratory viral infection has a lognormal incubation (median 1.4 d, dispersion 1.51), a symptomatic phase with rising then falling severity, a convalescent phase and recovery; close contact with a symptomatic person transmits at a design rate. | SRC-LESSLER-2009 | incubation median and dispersion checked against source text 2026-12-04 (influenza A row); symptomatic duration and transmission remain design | `test_respiratory_incubation_distribution`<br>`test_body_record_separate_from_felt_and_observed`<br>`test_incubation_matches_lessler` |

### observatory

| ID | Type | Status | Claim | Sources | Value check | Tests |
|---|---|---|---|---|---|---|
| `OBS-READONLY-01` | design | implemented | Views read the world without random draws or state changes; engine-only facts are labelled 'observer only'. | - | not applicable | `test_speed_independence_and_views`<br>`test_recording_stays_complete_with_a_small_event_window`<br>`test_map_reads_without_changing_the_world`<br>`test_engine_rebuilds_the_runs_own_region_without_touching_the_world` |
| `OBS-MAP-01` | design | implemented | The living map draws the settlement to scale from model state: places at their true size, paths at their true width, each person at their position in a place or along the path they are walking, with daylight, lamps and rain. It is an observer view; inhabitants cannot see it. | - | not applicable | `test_people_stand_inside_their_place_and_walkers_lie_on_their_path`<br>`test_map_reads_without_changing_the_world` |
| `OBS-COSMOS-01` | design | implemented | The observatory shows the run's universe in 3D at three scales, all from model state: the origins region's stars in space, the home star system with its orbits and the band where the climate model is calibrated, and the planet as a globe lit by its star with the settlement marked. It is an observer view; inhabitants cannot see it. | - | not applicable | `test_engine_rebuilds_the_runs_own_region_without_touching_the_world`<br>`test_drawn_geometry_matches_the_sky_model`<br>`test_default_run_says_no_region_was_simulated` |

### orbital mechanics

| ID | Type | Status | Claim | Sources | Value check | Tests |
|---|---|---|---|---|---|---|
| `PHYS-KEPLER-01` | established | calibrated | Bound two-body orbits obey Kepler's third law; a symplectic leapfrog integrator reproduces the period and conserves energy. | SRC-IERS-2010 | checked by computation (analytic comparison) | `test_integrator_matches_kepler_and_conserves_energy` |
| `ASTRO-ORBIT-01` | established | calibrated | The integrated Earth-Moon barycentre orbit reproduces the measured sidereal year within 1e-6. | SRC-IERS-2010, SRC-ALMANAC-YEAR | computed in acceptance F; reference value itself from prior knowledge (gap) | `test_integrator_matches_kepler_and_conserves_energy` |
| `ASTRO-KEPLER-02` | established | implemented | The planet's position at any time follows from Kepler's equation; the star's declination follows from obliquity and longitude. | - | checked by computation | `test_kepler_equation_solver`<br>`test_noon_elevation_follows_declination` |

### origins of life

| ID | Type | Status | Claim | Sources | Value check | Tests |
|---|---|---|---|---|---|---|
| `ORIG-LIFE-HYP-01` | hypothesis | implemented | Abiogenesis is a selectable hypothesis: a constant rate per Gyr on planets with liquid water, default 0. Early life on Earth does not constrain the rate well. | SRC-SPIEGEL-TURNER-2012 | not applicable | `test_mass_budget_planets_and_life_off` |

### physics

| ID | Type | Status | Claim | Sources | Value check | Tests |
|---|---|---|---|---|---|---|
| `PHYS-CONST-01` | established | implemented | Physical constants and astronomical units use CODATA 2018, IAU 2012/2015 and IERS 2010 values. | SRC-CODATA-2018, SRC-PRSA-2016, SRC-IERS-2010, SRC-KOPP-LEAN-2011 | G (NIST CODATA page) and L_sun (Prsa et al. 2016) checked 2026-12-04; S_earth 1360.8 lies within the IAU 1361 +/- 0.5, Kopp and Lean full text not reachable (HTTP 403) | `test_dimension_errors_and_constants`<br>`test_constants_match_codata_and_iau` |

### planets

| ID | Type | Status | Claim | Sources | Value check | Tests |
|---|---|---|---|---|---|---|
| `ORIG-PLANET-01` | design | implemented | Planets are assigned to sun-like hosts at random orbital distances; their surface state follows the 1-D energy-balance model as the star brightens. | SRC-KOPPARAPU-2013 | not applicable | `test_mass_budget_planets_and_life_off` |

### relationships

| ID | Type | Status | Claim | Sources | Value check | Tests |
|---|---|---|---|---|---|---|
| `MIND-REL-01` | design | implemented | Relationships are directed and multi-dimensional (familiarity, affection, trust in promises as a kept/broken count pair, resentment, gratitude, dependence, commitment); every change is logged with its cause. | - | not applicable | `test_relationship_changes_logged_and_promise_counts`<br>`test_resentment_fades_and_increments_diminish`<br>`test_affection_fades_without_contact`<br>`test_histories_stay_bounded_and_keep_net_change` |

### scenario

| ID | Type | Status | Claim | Sources | Value check | Tests |
|---|---|---|---|---|---|---|
| `SCEN-SEED-01` | design | implemented | The inhabited world starts from an explicit manifest of seeded people, relationships, knowledge and materials; no encounters, couples, illnesses or conflicts are planned. | - | not applicable | `test_seeded_manifest_and_seed_dependence` |

### security

| ID | Type | Status | Claim | Sources | Value check | Tests |
|---|---|---|---|---|---|---|
| `SAVE-VALIDATE-01` | design | implemented | Imported saves are size-bounded, checksummed, parsed safely and structurally validated before any world object is built; failure changes nothing. | - | not applicable | `test_hostile_saves_refused` |
| `SEC-ACTIONS-01` | design | implemented | Inhabitants act only through typed, validated in-world actions; world modules import nothing that reaches the host. | - | not applicable | `test_actions_whitelist`<br>`test_world_modules_cannot_reach_host` |
| `SEC-UTTER-01` | design | implemented | Utterance content is inert, length-limited data with a fixed topic list. | - | not applicable | `test_utterance_text_is_inert_data` |
| `SEC-PROTO-01` | design | implemented | The engine process accepts only listed commands with validated arguments over a JSON-lines pipe. | - | not applicable | `test_engine_protocol_rejects_unknown_and_bad_arguments` |
| `SEC-HTTP-01` | design | implemented | The observatory binds to 127.0.0.1; controls need a per-session token and same origin; requests naming another host are refused (DNS rebinding); static files come from an allow-list; strict CSP. | - | not applicable | `test_http_control_requires_token_and_same_origin` |
| `SEC-SANDBOX-01` | design | implemented | The engine runs with no network namespace access, as an unprivileged user without capabilities, under resource limits and an empty environment, plus an in-process audit guard. Observed, not just configured, on the test host. | - | not applicable | `test_sandbox_guard_blocks_in_a_child_process` |

### sky

| ID | Type | Status | Claim | Sources | Value check | Tests |
|---|---|---|---|---|---|---|
| `SKY-ELEV-01` | established | implemented | Solar elevation from latitude, declination and hour angle. | - | checked by computation | `test_noon_elevation_follows_declination`<br>`test_drawn_geometry_matches_the_sky_model` |
| `SKY-ILLUM-01` | simplified | implemented | Clear-sky illuminance from the star's flux, air mass (Kasten-Young), an empirical direct transmittance (Meinel), a diffuse fraction and a luminous efficacy. | SRC-KASTEN-YOUNG-1989, SRC-MEINEL-1976, SRC-LITTLEFAIR-1985 | partly (air mass computed against the formula) | `test_air_mass_and_daylight` |
| `SKY-TWILIGHT-01` | design | implemented | Twilight illuminance by solar depression angle from an order-of-magnitude table, with a night floor. | SRC-PATAT-2006 | partly checked 2026-12-04 against Patat et al. 2006: at 5-15 deg depression the table lies 1.0-5.6 times above the zenith-sky lower bound, and its decline over 5-10 deg (0.37 dex/deg) is within 20 percent of the measured V-band rate (0.46). An upper bound needs horizontal illuminance data; the peak ratio near 9 deg hints the table may be up to about 2x high there | `test_twilight_is_monotone_and_floored`<br>`test_twilight_consistent_with_patat_2006` |
| `SKY-CLOUD-01` | simplified | implemented | Cloud cover reduces global irradiance by 1 - 0.75 N^3.4. | SRC-KASTEN-CZEPLAK-1980 | not yet | `test_cloud_factor` |

### star formation

| ID | Type | Status | Claim | Sources | Value check | Tests |
|---|---|---|---|---|---|---|
| `ASTRO-SF-01` | simplified | implemented | Gas forms stars at about 1 percent of its mass per free-fall time. | SRC-KRUMHOLZ-TAN-2007 | checked against source text 2026-12-04 (about 1 percent per free-fall time, order of magnitude) | `test_mass_budget_planets_and_life_off`<br>`test_star_formation_efficiency_matches_krumholz_tan` |
| `ASTRO-BUDGET-01` | design | implemented | Mass is conserved across gas, stars, remnants and outflow, with transfers across the boundary recorded. | - | checked by computation | `test_mass_budget_planets_and_life_off` |

### stellar astrophysics

| ID | Type | Status | Claim | Sources | Value check | Tests |
|---|---|---|---|---|---|---|
| `ASTRO-IMF-01` | established | implemented | Stellar masses are drawn from a broken power-law initial mass function (Kroupa 2001) between 0.08 and the upper limit. | SRC-KROUPA-2001 | checked against source text 2026-12-04; see research/value_checks.json | `test_imf_sampling_matches_analytic_mean`<br>`test_imf_exponents_match_kroupa` |
| `ASTRO-MLR-01` | simplified | implemented | Main-sequence luminosity follows the Eker et al. (2015) quadratic mass-luminosity relation of 268 detached eclipsing-binary stars within 0.38-32 Msun (scatter 0.13 dex not modelled). | SRC-EKER-2015 | checked against source text 2026-12-04. The previous textbook relation differed by up to 0.40 dex and was replaced; see research/value_checks.json | `test_sun_luminosity_lifetime_and_ordering`<br>`test_mlr_coefficients_match_eker`<br>`test_mass_luminosity_matches_eker_2015` |
| `ASTRO-TMS-01` | simplified | implemented | Main-sequence lifetime scales as fuel over luminosity below 7 Msun (10 Gyr for the Sun) and follows a stellar-model table above 9 Msun, joined smoothly. | SRC-SCHALLER-1992 | not yet (GAP: table not compared with Schaller et al.) | `test_sun_luminosity_lifetime_and_ordering` |
| `ASTRO-LUM-01` | simplified | implemented | Stars brighten during the main sequence following Gough (1981), applied by fractional lifetime to all masses. | SRC-GOUGH-1981 | not yet | `test_gough_brightening` |
| `ASTRO-IFMR-01` | simplified | implemented | White-dwarf masses follow a linear initial-final relation; neutron stars (8-25 Msun) and black holes (> 25 Msun) use assumed masses. | SRC-KALIRAI-2008 | checked against source text 2026-12-04 (matches); applied up to 8 Msun, beyond the paper's clusters (extrapolation) | `test_remnants`<br>`test_ifmr_matches_kalirai` |

### tools

| ID | Type | Status | Claim | Sources | Value check | Tests |
|---|---|---|---|---|---|---|
| `TOOL-LAUNCH-01` | design | implemented | A launcher page runs the simulator's commands with values typed into a form and opens the observatory in Firefox (or the default browser when Firefox is not found). It is a host tool outside every world: inhabitants cannot reach it. | - | not applicable | `test_commands_are_fixed_and_values_validated`<br>`test_finds_firefox_where_windows_installs_it_and_opens_the_url`<br>`test_api_needs_token_same_origin_and_own_host`<br>`test_runs_a_command_and_streams_its_output`<br>`test_observatory_starts_and_stop_saves_the_run`<br>`test_explains_a_refused_setup_before_starting`<br>`test_engine_refusal_is_one_line_not_a_traceback` |

### vision

| ID | Type | Status | Claim | Sources | Value check | Tests |
|---|---|---|---|---|---|---|
| `VIS-DEFOCUS-01` | simplified | implemented | Uncorrected refractive error beyond what accommodation covers blurs the retinal image; blur angle = pupil diameter x defocus; resolution combines neural and blur limits. | SRC-SMITH-1991, SRC-KLEINSTEIN-2021 | validated 2026-12-04 against open data (PMC7789395): model slope 1.46 arcmin/D within the measured 1.25-1.67; the previous design value 0.2 gave 1.90 and was replaced | `test_sign_readability_distance_light_correction`<br>`test_moving_closer_helps_myope_not_contrast_limited_cataract`<br>`test_myopic_blur_slope_matches_cleere`<br>`test_vision_constants_match_open_data` |
| `VIS-ACCOM-01` | established | implemented | The objective (optical) amplitude of accommodation is stable to about 20 years, falls fastest between 20 and 50, and approaches zero after about 55, following the Anderson et al. (2008) sigmoid. | SRC-HOFSTETTER-1947, SRC-ANDERSON-2008, SRC-ANDERSON-2014 | checked 2026-12-04 against open source text (PMC2730890). Replaced Hofstetter 18.5 - 0.30 x age, which Anderson et al. 2014 show overstates objective amplitude (about 56 percent at age 8) | `test_presbyopia_near_task`<br>`test_vision_constants_match_open_data` |
| `VIS-PUPIL-01` | simplified | implemented | Pupil diameter shrinks with luminance (Moon and Spencer formula); older eyes have smaller pupils (design scale). | SRC-MOON-SPENCER-1945, SRC-WATSON-YELLOTT-2012, SRC-GUILLON-2016 | validated 2026-12-04 against open data (PMC5006796): within 0.01 mm at 250, 50 and 2.5 cd/m^2; the Moon and Spencer constants gave 4.43 mm at 2.5 cd/m^2 against 5.76 measured and were replaced | `test_pupil_formula`<br>`test_vision_constants_match_open_data` |
| `VIS-LOWLUM-01` | simplified | implemented | Neural acuity worsens at low luminance (+0.3 logMAR per decade below 10 cd/m^2). | SRC-SHLAER-1937 | not yet | `test_sign_readability_distance_light_correction` |
| `VIS-CONTRAST-01` | simplified | implemented | Contrast threshold rises at low luminance; lens opacity lowers contrast sensitivity and adds veiling glare. | SRC-BLACKWELL-1946 | not yet | `test_moving_closer_helps_myope_not_contrast_limited_cataract` |
| `VIS-BINOC-01` | design | implemented | Binocular performance equals the better eye. | - | not applicable | `test_binocular_uses_better_eye` |

### vision / perception

| ID | Type | Status | Claim | Sources | Value check | Tests |
|---|---|---|---|---|---|---|
| `VIS-TASK-01` | simplified | implemented | Tasks need different detail: detecting a body (~0.45 m), appearance (~0.2 m), face identity (~8 cycles per face width), letters (height/5). | SRC-NASANEN-1999, SRC-COSTEN-1996 | not yet | `test_sign_readability_distance_light_correction`<br>`test_louder_speech_does_not_change_acuity` |

## Sources

| ID | Citation | DOI | Crossref | What it is cited for | Support check |
|---|---|---|---|---|---|
| `SRC-PLUMMER-1911` | Plummer, H. C. (1911). On the Problem of Distribution in Globular Star Clusters. Monthly Notices of the Royal Astronomical Society 71, 460-470. | [10.1093/mnras/71.5.460](https://doi.org/10.1093/mnras/71.5.460) | ok | The Plummer sphere: density proportional to (1 + r^2/a^2)^(-5/2), potential -GM/sqrt(r^2 + a^2). | Crossref metadata matches (2026-12-06). The formulas are the standard textbook form, from prior knowledge; the paper text was not read. The code's sampled distribution is tested against these formulas. |
| `SRC-AARSETH-1974` | Aarseth, S. J., Henon, M., Wielen, R. (1974). A comparison of numerical methods for the study of star cluster dynamics. Astronomy and Astrophysics 37, 183-187. | none | no_doi | Sampling positions and velocities of an equilibrium Plummer sphere: radius from the inverted mass profile, speed by rejection from q^2 (1 - q^2)^(7/2). | GAP: no DOI found in Crossref (searched 2026-12-06); bibliographic details from prior knowledge, paper not read. The method's output is tested against the analytic Plummer profile and mean square speed. |
| `SRC-LADA-2003` | Lada, C. J., Lada, E. A. (2003). Embedded Clusters in Molecular Clouds. Annual Review of Astronomy and Astrophysics 41, 57-115. | [10.1146/annurev.astro.41.011802.094844](https://doi.org/10.1146/annurev.astro.41.011802.094844) | ok | Most stars form in embedded clusters, and most such clusters do not survive gas removal as bound clusters. | Crossref metadata matches (2026-12-06). The statement is from prior knowledge of the review; not re-read. Used only to record what the model leaves out. |
| `SRC-SAWKA-2007` | American College of Sports Medicine; Sawka, M. N., Burke, L. M., Eichner, E. R., Maughan, R. J., Montain, S. J., Stachenfeld, N. S. (2007). Exercise and Fluid Replacement. Medicine & Science in Sports & Exercise 39(2), 377-390. | [10.1249/mss.0b013e31802ca597](https://doi.org/10.1249/mss.0b013e31802ca597) | ok | Water deficits beyond about 2 % of body mass degrade aerobic performance and can impair cognitive function, more so in heat. | Crossref metadata matches (title, journal, year, pages; Crossref lists no authors, the author list is from prior knowledge). Full text could not be fetched on 2026-12-06 (publisher unreachable from this environment); the 2 % statement is from prior knowledge of the abstract and is recorded as a gap until read. |
| `SRC-KALM-SEMBA-2005` | Kalm, L. M., Semba, R. D. (2005). They Starved So That Others Be Better Fed: Remembering Ancel Keys and the Minnesota Experiment. The Journal of Nutrition 135(6), 1347-1352. | [10.1093/jn/135.6.1347](https://doi.org/10.1093/jn/135.6.1347) | ok | In the Minnesota semistarvation experiment, prolonged energy restriction brought weakness, reduced stamina, irritability and preoccupation with food. | Crossref metadata matches. Full text could not be fetched on 2026-12-06 (publisher unreachable from this environment); the listed effects are from prior knowledge and are recorded as a gap until read. The experiment covered weeks of restriction in young male volunteers, not days. |
| `SRC-KROUPA-2001` | Kroupa, P. (2001). On the variation of the initial mass function. Monthly Notices of the Royal Astronomical Society. | [10.1046/j.1365-8711.2001.04022.x](https://doi.org/10.1046/j.1365-8711.2001.04022.x) | ok | Broken power-law stellar initial mass function (slopes about 1.3 below 0.5 Msun and 2.3 above). | read 2026-12-04 (arXiv astro-ph/0009005): eq. 2 exponents match |
| `SRC-GOUGH-1981` | Gough, D. O. (1981). Solar interior structure and luminosity variations. Solar Physics. | [10.1007/bf00151270](https://doi.org/10.1007/bf00151270) | ok | Approximate main-sequence brightening of the Sun, L(t) = [1 + 2/5 (1 - t/t_sun)]^-1 L_sun. | formula from prior knowledge; full text not re-read in this session |
| `SRC-KALIRAI-2008` | Kalirai, J. S. et al. (2008). The Initial-Final Mass Relation: Direct Constraints at the Low-Mass End. The Astrophysical Journal. | [10.1086/527028](https://doi.org/10.1086/527028) | ok | Linear initial-final mass relation for white dwarfs, M_f = 0.109 M_i + 0.394 Msun. | read 2026-12-04 (arXiv 0706.3894): section 8 linear fit matches |
| `SRC-SCHALLER-1992` | Schaller, G., Schaerer, D., Meynet, G., Maeder, A. (1992). New grids of stellar models from 0.8 to 120 solar masses at Z = 0.020 and Z = 0.001. Astronomy and Astrophysics Supplement Series. | none | no_doi | Main-sequence lifetimes of massive stars. | GAP: no DOI found in Crossref (searched 2026-12-04); bibliographic details unverified; the lifetime table in stars.py has not been compared with the paper. |
| `SRC-KRUMHOLZ-TAN-2007` | Krumholz, M. R., Tan, J. C. (2007). Slow Star Formation in Dense Gas: Evidence and Implications. The Astrophysical Journal. | [10.1086/509101](https://doi.org/10.1086/509101) | ok | Star formation efficiency per free-fall time of order 1 percent across a wide density range. | read 2026-12-04 (arXiv astro-ph/0606277): abstract states about 1 percent per free-fall time |
| `SRC-EKER-2015` | Eker, Z. et al. (2015). Main-sequence effective temperatures from a revised mass-luminosity relation based on accurate properties. The Astronomical Journal. | [10.1088/0004-6256/149/4/131](https://doi.org/10.1088/0004-6256/149/4/131) | ok | Empirical piecewise mass-luminosity relation from detached eclipsing binaries; scatter at fixed mass. | read 2026-12-04 (arXiv 1501.06585): Table 4 quadratic now used in code; earlier textbook values differed by up to 0.40 dex |
| `SRC-PRSA-2016` | Prša, A. et al. (2016). Nominal values for selected solar and planetary quantities: IAU 2015 Resolution B3. The Astronomical Journal. | [10.3847/0004-6256/152/2/41](https://doi.org/10.3847/0004-6256/152/2/41) | ok | Nominal solar luminosity 3.828e26 W. | read 2026-12-04 (arXiv 1605.09788): nominal L_sun and TSI match |
| `SRC-CODATA-2018` | Tiesinga, E. et al. (2021). CODATA recommended values of the fundamental physical constants: 2018. Reviews of Modern Physics. | [10.1103/revmodphys.93.025010](https://doi.org/10.1103/revmodphys.93.025010) | ok | G = 6.67430e-11 m^3 kg^-1 s^-2; Stefan-Boltzmann constant (exact in the 2019 SI). | read 2026-12-04 (NIST value page): G matches |
| `SRC-KOPP-LEAN-2011` | Kopp, G., Lean, J. L. (2011). A new, lower value of total solar irradiance: Evidence and climate significance. Geophysical Research Letters. | [10.1029/2010gl045777](https://doi.org/10.1029/2010gl045777) | ok | Total solar irradiance about 1360.8 W m^-2 at solar minimum. | full text not reachable (HTTP 403); value is consistent with the IAU 2015 nominal TSI, which Prsa et al. 2016 say agrees with Kopp and Lean |
| `SRC-ALMANAC-YEAR` | Sidereal year 365.256363004 days at J2000.0, as tabulated in the Astronomical Almanac (U.S. Naval Observatory / HM Nautical Almanac Office). | none | no_doi | Measured sidereal year used as the expected value in acceptance case F. | GAP: value from prior knowledge; edition and page not verified in this session |
| `SRC-IERS-2010` | IERS Conventions (2010), IERS Technical Note No. 36 (Petit, G., Luzum, B., eds.). | none | no_doi | GM of Sun, Earth and Moon used in the orbit reference case. | GAP: values from prior knowledge; no DOI checked |
| `SRC-BUDYKO-1969` | Budyko, M. I. (1969). The effect of solar radiation variations on the climate of the Earth. Tellus. | [10.3402/tellusa.v21i5.10109](https://doi.org/10.3402/tellusa.v21i5.10109) | ok | Energy-balance climate model with linear outgoing radiation A + B T and ice-albedo feedback. | structure from prior knowledge; A, B, C coefficients in climate.py not compared with the paper |
| `SRC-SELLERS-1969` | Sellers, W. D. (1969). A Global Climatic Model Based on the Energy Balance of the Earth-Atmosphere System. Journal of Applied Meteorology. | [10.1175/1520-0450(1969)008<0392:agcmbo>2.0.co;2](https://doi.org/10.1175/1520-0450(1969)008<0392:agcmbo>2.0.co;2) | ok | Latitudinal energy-balance model; multiple equilibria (ice-covered branch). | from prior knowledge |
| `SRC-MCGEHEE-2014` | McGehee, R., Widiasih, E. (2014). A Quadratic Approximation to Budyko's Ice-Albedo Feedback Model with Ice Line Dynamics. SIAM Journal on Applied Dynamical Systems. | [10.1137/120871286](https://doi.org/10.1137/120871286) | ok | Insolation distribution s(y) = 1 + s2 P2(y) and analysis of the Budyko ice-line model. | from prior knowledge |
| `SRC-KOPPARAPU-2013` | Kopparapu, R. K. et al. (2013). Habitable zones around main-sequence stars: new estimates. The Astrophysical Journal. | [10.1088/0004-637x/765/2/131](https://doi.org/10.1088/0004-637x/765/2/131) | ok | Habitable-zone flux limits used only as a validity label (about 1.04 to 0.35 S_earth, rounded). | values from prior knowledge, rounded; an erratum exists (10.1088/0004-637x/770/1/82) and has not been read |
| `SRC-KASTEN-YOUNG-1989` | Kasten, F., Young, A. T. (1989). Revised optical air mass tables and approximation formula. Applied Optics. | [10.1364/ao.28.004735](https://doi.org/10.1364/ao.28.004735) | ok | Air-mass formula 1/[cos z + 0.50572 (96.07995 - z)^-1.6364]. | coefficients from prior knowledge; test checks AM(30 deg elevation) about 1.995 |
| `SRC-KASTEN-CZEPLAK-1980` | Kasten, F., Czeplak, G. (1980). Solar and terrestrial radiation dependent on the amount and type of cloud. Solar Energy. | [10.1016/0038-092x(80)90391-6](https://doi.org/10.1016/0038-092x(80)90391-6) | ok | Global radiation ratio 1 - 0.75 N^3.4 for cloud fraction N. | from prior knowledge; derived for one north German station; applied everywhere as a simplification |
| `SRC-MEINEL-1976` | Meinel, A. B., Meinel, M. P. (1976). Applied Solar Energy: An Introduction. Addison-Wesley. | none | no_doi | Empirical direct-beam transmittance 0.7^(AM^0.678). | GAP: book, no DOI; formula from prior knowledge |
| `SRC-LITTLEFAIR-1985` | Littlefair, P. J. (1985). The luminous efficacy of daylight: a review. Lighting Research and Technology. | [10.1177/14771535850170040401](https://doi.org/10.1177/14771535850170040401) | ok | Luminous efficacy of daylight roughly 90-120 lm/W depending on sky; the code's 93 lm/W is a single design value. | range from prior knowledge; not compared with the review's tables |
| `SRC-WATSON-YELLOTT-2012` | Watson, A. B., Yellott, J. I. (2012). A unified formula for light-adapted pupil size. Journal of Vision. | [10.1167/12.10.12](https://doi.org/10.1167/12.10.12) | ok | Review of pupil-size formulas including Moon and Spencer; age and field-size effects. | full text not reachable (HTTP 403; not found on PMC); pupil formula not yet compared |
| `SRC-MOON-SPENCER-1945` | Moon, P., Spencer, D. E. (1945). The Visual Effect of Non-Uniform Surrounds. Journal of the Optical Society of America. | [10.1364/josa.35.000233](https://doi.org/10.1364/josa.35.000233) | ok | Pupil diameter d = 4.9 - 3 tanh(0.4 log10 L) mm (L in cd/m^2 after unit conversion). | formula as reproduced by Watson and Yellott (not re-read: HTTP 403). OPEN QUESTION: the recorded DOI is a 1945 paper titled The Visual Effect of Non-Uniform Surrounds; whether the pupil formula is in this paper or in another Moon and Spencer paper of the same period is unverified |
| `SRC-HOFSTETTER-1947` | Hofstetter, H. W. (1947). A useful age-amplitude formula. Optometry and Vision Science (American Journal of Optometry). | [10.1097/00006324-194704000-00030](https://doi.org/10.1097/00006324-194704000-00030) | ok | Average amplitude of accommodation 18.5 - 0.30 x age (D). | formula from prior knowledge; Crossref dates the paper 1947 (code comments said 1950, corrected) |
| `SRC-SMITH-1991` | Smith, G. (1991). Relation between spherical refractive error and visual acuity. Optometry and Vision Science. | [10.1097/00006324-199108000-00004](https://doi.org/10.1097/00006324-199108000-00004) | ok | Empirical relation between uncorrected spherical error and acuity; used to judge K_BLUR. | GAP: not compared; the acceptance run suggests the model may be optimistic for -2.5 D (see VIS-DEFOCUS-01) |
| `SRC-SHLAER-1937` | Shlaer, S. (1937). The relation between visual acuity and illumination. Journal of General Physiology. | [10.1085/jgp.21.2.165](https://doi.org/10.1085/jgp.21.2.165) | ok | Acuity worsens progressively as luminance falls. | qualitative from prior knowledge; the 0.3 logMAR per decade slope in code is a simplification not fitted to these data |
| `SRC-BLACKWELL-1946` | Blackwell, H. R. (1946). Contrast Thresholds of the Human Eye. Journal of the Optical Society of America. | [10.1364/josa.36.000624](https://doi.org/10.1364/josa.36.000624) | ok | Contrast threshold rises steeply at low luminance. | qualitative; the threshold function in code is not fitted to these data |
| `SRC-NASANEN-1999` | Näsänen, R. (1999). Spatial frequency bandwidth used in the recognition of facial images. Vision Research. | [10.1016/s0042-6989(99)00096-6](https://doi.org/10.1016/s0042-6989(99)00096-6) | ok | Face recognition relies most on about 8-13 cycles per face width. | from prior knowledge |
| `SRC-COSTEN-1996` | Costen, N. P., Parker, D. M., Craw, I. (1996). Effects of high-pass and low-pass spatial filtering on face identification. Perception and Psychophysics. | [10.3758/bf03213093](https://doi.org/10.3758/bf03213093) | ok | Identification depends on a mid band of spatial frequencies (about 8-13 cycles per face). | from prior knowledge |
| `SRC-OLSEN-1998` | Olsen, W. O. (1998). Average Speech Levels and Spectra in Various Speaking/Listening Conditions. American Journal of Audiology. | [10.1044/1059-0889(1998/012)](https://doi.org/10.1044/1059-0889(1998/012)) | ok | Speech levels for casual, normal, raised and loud speech. | the effort levels in hearing.py are quoted as ANSI S3.5-1997 values from prior knowledge and have not been compared with this paper or the standard |
| `SRC-ANSI-S3.5-1997` | ANSI S3.5-1997 (R2017), Methods for Calculation of the Speech Intelligibility Index. American National Standards Institute. | none | no_doi | Standard speech spectrum levels by vocal effort. | GAP: standard text not accessed; values from prior knowledge |
| `SRC-PLOMP-1978` | Plomp, R. (1978). Auditory handicap of hearing impairment and the limited benefit of hearing aids. Journal of the Acoustical Society of America. | [10.1121/1.381753](https://doi.org/10.1121/1.381753) | ok | Hearing loss has an attenuation component (helped by amplification) and a distortion component (an SNR loss amplification does not fix). | concept from prior knowledge; the 0.15 dB per dB HL slope is a design value, not taken from the paper |
| `SRC-PLOMP-MIMPEN-1979` | Plomp, R., Mimpen, A. M. (1979). Improving the Reliability of Testing the Speech Reception Threshold for Sentences. Audiology (International Journal of Audiology). | [10.3109/00206097909072618](https://doi.org/10.3109/00206097909072618) | ok | Sentence speech reception threshold in steady noise around -5 dB SNR for normal hearing. | value from prior knowledge |
| `SRC-LESSLER-2009` | Lessler, J. et al. (2009). Incubation periods of acute respiratory viral infections: a systematic review. The Lancet Infectious Diseases. | [10.1016/s1473-3099(09)70069-6](https://doi.org/10.1016/s1473-3099(09)70069-6) | ok | Influenza A incubation: lognormal, median about 1.4 days, dispersion about 1.5. | read 2026-12-04 (PMC4327893): influenza A median 1.4 d (1.3-1.5), dispersion 1.51 (1.43-1.60) |
| `SRC-JENA-2017` | Jena, A. B. et al. (2017). Association between rainfall and diagnoses of joint or back pain: retrospective claims analysis. BMJ. | [10.1136/bmj.j5326](https://doi.org/10.1136/bmj.j5326) | ok | No association between rainfall and outpatient visits for joint or back pain in older US adults. | conclusion from prior knowledge |
| `SRC-BORBELY-2016` | Borbély, A. A., Daan, S., Wirz-Justice, A., Deboer, T. (2016). The two-process model of sleep regulation: a reappraisal. Journal of Sleep Research. | [10.1111/jsr.12371](https://doi.org/10.1111/jsr.12371) | ok | Homeostatic process S rising during wake and falling during sleep, interacting with circadian process C. | full text not reachable (HTTP 403; not found on PMC); time constants not yet compared |
| `SRC-DAAN-1984` | Daan, S., Beersma, D. G., Borbély, A. A. (1984). Timing of human sleep: recovery process gated by a circadian pacemaker. American Journal of Physiology. | [10.1152/ajpregu.1984.246.2.r161](https://doi.org/10.1152/ajpregu.1984.246.2.r161) | ok | Exponential rise and decay of process S with fitted time constants. | time constants from prior knowledge |
| `SRC-WIXTED-1991` | Wixted, J. T., Ebbesen, E. B. (1991). On the Form of Forgetting. Psychological Science. | [10.1111/j.1467-9280.1991.tb00175.x](https://doi.org/10.1111/j.1467-9280.1991.tb00175.x) | ok | Forgetting is well described by a power function of time. | from prior knowledge; exponent 0.35 and salience modulation are design values |
| `SRC-RICHARDSON-1981` | Richardson, C. W. (1981). Stochastic simulation of daily precipitation, temperature, and solar radiation. Water Resources Research. | [10.1029/wr017i001p00182](https://doi.org/10.1029/wr017i001p00182) | ok | First-order two-state Markov chain for daily precipitation occurrence. | method from prior knowledge; DOI found by Crossref bibliographic search and confirmed by tools/verify_refs.py |
| `SRC-ADA-2010` | 2010 ADA Standards for Accessible Design, section 405.2 (ramp running slope not steeper than 1:12). U.S. Department of Justice. | none | no_doi | 8.33 percent maximum running slope for ramps. | read 2026-12-04 (access-board.gov): 405.2 running slope not steeper than 1:12 |
| `SRC-SHUMWAY-COOK-2002` | Shumway-Cook, A. et al. (2002). Environmental Demands Associated With Community Mobility in Older Adults With and Without Mobility Disabilities. Physical Therapy. | [10.1093/ptj/82.7.670](https://doi.org/10.1093/ptj/82.7.670) | ok | People with mobility disabilities encounter and avoid environmental demands (distance, terrain, stairs, crowds) differently; the environment shapes what trips are made. | from prior knowledge; used qualitatively for ROUTE-COST-01 avoidance behaviour |
| `SRC-MEYERS-2002` | Meyers, A. R., Anderson, J. J., Miller, D. R., Shipp, K., Hoenig, H. (2002). Barriers, facilitators, and access for wheelchair users: substantive and methodologic lessons from a pilot study of environmental effects. Social Science and Medicine. | [10.1016/s0277-9536(01)00269-6](https://doi.org/10.1016/s0277-9536(01)00269-6) | ok | Wheelchair users' participation depends on specific environmental barriers and facilitators met on actual trips; standard functional scores miss them. | from prior knowledge; small pilot study |
| `SRC-ROSENBERG-2012` | Rosenberg, D. E., Huang, D. L., Simonovich, S. D., Belza, B. (2012). Outdoor Built Environment Barriers and Facilitators to Activity among Midlife and Older Adults with Mobility Disabilities. The Gerontologist. | [10.1093/geront/gns119](https://doi.org/10.1093/geront/gns119) | ok | Curb ramps, surfaces, weather, steps and maintenance are named by participants themselves as decisive barriers. | from prior knowledge; first-person evidence for which path features to model |
| `SRC-HAMMEL-2008` | Hammel, J. et al. (2008). What does participation mean? An insider perspective from people with disabilities. Disability and Rehabilitation. | [10.1080/09638280701625534](https://doi.org/10.1080/09638280701625534) | ok | Disabled people define participation through choice, control, access and social connection, not only task performance. | from prior knowledge; informs what the observatory reports (choices and access), not a numeric parameter |
| `SRC-SPIEGEL-TURNER-2012` | Spiegel, D. S., Turner, E. L. (2012). Bayesian analysis of the astrobiological implications of life's early emergence on Earth. Proceedings of the National Academy of Sciences. | [10.1073/pnas.1111694108](https://doi.org/10.1073/pnas.1111694108) | ok | Life's early emergence on Earth only weakly constrains the abiogenesis rate; priors dominate. | from prior knowledge; Crossref issue date 2011, print 2012 |
| `SRC-KLEINSTEIN-2021` | Kleinstein, R. N. et al. (2021). Uncorrected Refractive Error and Distance Visual Acuity in Children Aged 6 to 14 Years. Optometry and Vision Science 98(1). Open access: PMC7789395. | [10.1097/OPX.0000000000001630](https://doi.org/10.1097/OPX.0000000000001630) | ok | Uncorrected acuity worsens by about 0.5 arcmin of MAR per 0.30-0.40 D of myopic spherical error (high-contrast chart at 10-19 ft). | read 2026-12-04 (PMC7789395): abstract and results state the slope; chart luminance not stated |
| `SRC-GUILLON-2016` | Guillon, M. et al. (2016). The Effects of Age, Refractive Status, and Luminance on Pupil Size. Optometry and Vision Science 93(9). Open access: PMC5006796. | [10.1097/OPX.0000000000000893](https://doi.org/10.1097/OPX.0000000000000893) | ok | Mean pupil diameter 2.73 mm at 250 cd/m^2, 3.51 mm at 50 cd/m^2, 5.76 mm at 2.5 cd/m^2; smaller with age, most at low luminance. | read 2026-12-04 (PMC5006796): values from the results text (Table 2 is an image and was not read) |
| `SRC-ANDERSON-2008` | Anderson, H. A. et al. (2008). Minus-Lens-Stimulated Accommodative Amplitude Decreases Sigmoidally with Age: A Study of Objectively Measured Accommodative Amplitudes from Age 3. Investigative Ophthalmology and Visual Science 49(7). Open access: PMC2730890. | [10.1167/iovs.07-1492](https://doi.org/10.1167/iovs.07-1492) | ok | Objective amplitude y = 7.083/(1 + e^(0.2031(age - 36.2) - 0.6109)); subjective push-up norms overestimate the response. | read 2026-12-04 (PMC2730890): sigmoid quoted from the abstract |
| `SRC-ANDERSON-2014` | Anderson, H. A., Stuebing, K. K. (2014). Subjective versus Objective Accommodative Amplitude: Preschool to Presbyopia. Optometry and Vision Science 91(11). Open access: PMC4300538. | [10.1097/OPX.0000000000000402](https://doi.org/10.1097/OPX.0000000000000402) | ok | Objective amplitudes are lower than subjective push-up amplitudes at all ages and below 9 D in every age bin, about 56 percent of Hofstetter's prediction at age 8. | read 2026-12-04 (PMC4300538): abstract and discussion |
| `SRC-PATAT-2006` | Patat, F. et al. (2006). UBVRI twilight sky brightness at ESO-Paranal. Astronomy and Astrophysics. arXiv:astro-ph/0604128. | [10.1051/0004-6361:20064992](https://doi.org/10.1051/0004-6361:20064992) | ok | Zenith twilight sky surface brightness by band versus Sun zenith distance; V band mu = 11.84 + 1.518 (z - 95) - 0.057 (z - 95)^2 mag/arcsec^2 for 95-105 deg. | read 2026-12-04 (arXiv PDF): Table 1 coefficients. Measures zenith sky brightness at a dry, high site, not horizontal illuminance |

## Recorded gaps

- `ORIG-LIFE-HYP-01`: The transition from origins mode to an inhabited world is not modelled (recorded as a transition_not_modeled event).
- `SKY-TWILIGHT-01`: GAP: no measured twilight illuminance source has been located and checked; this matters for every dusk scene.
- `VIS-DEFOCUS-01`: GAP: compare K_BLUR with Smith (1991). The acceptance run gives logMAR ~0.56 at -2.5 D in daylight; clinical experience suggests worse acuity, so the model may be optimistic.
- `AUD-VOICEID-01`: Research on familiar-voice recognition in noise not yet located.
- `ILL-KNEE-01`: GAP: source for load-dependent OA pain fluctuation not yet located.
- `ROUTE-COST-01`: No participatory input from disabled people has shaped these parameters; the cited first-person studies inform which features exist, not their numbers.
- `SRC-AARSETH-1974`: GAP: no DOI found in Crossref (searched 2026-12-06); bibliographic details from prior knowledge, paper not read. The method's output is tested against the analytic Plummer profile and mean square speed.
- `SRC-SCHALLER-1992`: GAP: no DOI found in Crossref (searched 2026-12-04); bibliographic details unverified; the lifetime table in stars.py has not been compared with the paper.
- `SRC-ALMANAC-YEAR`: GAP: value from prior knowledge; edition and page not verified in this session
- `SRC-IERS-2010`: GAP: values from prior knowledge; no DOI checked
- `SRC-MEINEL-1976`: GAP: book, no DOI; formula from prior knowledge
- `SRC-SMITH-1991`: GAP: not compared; the acceptance run suggests the model may be optimistic for -2.5 D (see VIS-DEFOCUS-01)
- `SRC-ANSI-S3.5-1997`: GAP: standard text not accessed; values from prior knowledge
- All entries with value_check 'not yet': compare the numbers in code with the cited text.
- Participatory research: no disabled person has reviewed the disability models; the cited first-person studies (Hammel 2008, Rosenberg 2012, Meyers 2002) inform which features exist, not their parameters.
