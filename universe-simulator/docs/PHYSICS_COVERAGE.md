# Physics coverage

Status values: **implemented** (affects the world, tested), **approximated** (in reduced or design form), **deferred** (planned, not present), **outside** (not in the current model's scope). Rule IDs link to `research/evidence.toml`.

| Phenomenon | Status | Rule | Valid range / error | What it changes in the world |
|---|---|---|---|---|
| Gravity, two-body orbits | implemented, calibrated | PHYS-KEPLER-01, ASTRO-ORBIT-01 | Bound orbits, dt much shorter than the period; period error 7e-8 relative to the measured sidereal year (acceptance F) | Year length, star distance, seasons |
| Kepler's equation for position | implemented | ASTRO-KEPLER-02 | Exact to 1e-12; no perturbations or precession | Daily star distance and declination |
| Star and orbit of the inhabited planet from origins | implemented (optional) | ORIG-BRIDGE-01 | Star mass and age, a and e from origins; GM = IAU nominal (GM)☉ × M (Prša 2016); obliquity, day length and latitude are design values; planets tidally locked under Barnes' middle assumptions are refused (ASTRO-TIDE-01) | Year length, sunlight, seasons and rain cycle of the settlement |
| Many-body dynamics, tides | deferred | — | — | — |
| Cosmology (expansion, structure formation) | outside | — | The region is a static box | — |
| Positions and motions of stars in the region | implemented (illustrative) | ASTRO-KIN-01 | Equilibrium draws in a static Plummer sphere; total mass and half-mass radius are design choices; no gas expulsion, relaxation, binaries or galactic tide | 3D view only; nothing in the world depends on it |
| Tidal spin-down and locking | simplified | ASTRO-TIDE-01 | Barnes 2017 CPL model, orbit and obliquity fixed, three published assumption sets; reproduces the paper's Earth example (4.86 vs 4.5 Gyr); Proxima b within a factor of 2 | Which origins planets can be settled |
| Surface gravity | implemented (recorded, not used by bodies) | ASTRO-GRAV-01 | G M / R² with the Chen & Kipping radius (9.66 m/s² for one Earth mass) | Shown in the 3D planet panel; GAP: no body rule uses it |
| Planet radius from mass | implemented (view only) | ASTRO-MR-01 | Chen & Kipping 2017 mean relation; scatter not drawn; Jupiter and Saturn come out ~25 % large | 3D view only |
| Galaxy structure (Milky Way) | illustrative | OBS-GALAXY-01 | Published structural values; arms and minor objects are design; no galactic dynamics | 3D view only |
| Surface terrain, coastlines | illustrative | OBS-GLOBE-01 | Seeded noise, 32 % land (design); not a geology model | 3D view only |
| Gas cooling and collapse physics | approximated | ASTRO-SF-01 | eps_ff = 0.01 per free-fall time (checked against Krumholz & Tan 2007); no cooling or turbulence model | Star formation rate in origins mode |
| Initial mass function | implemented, values checked against Kroupa 2001 eq. 2 | ASTRO-IMF-01 | 0.08 Msun to the upper limit; brown dwarfs excluded | Which stars exist |
| Mass-luminosity relation | implemented, values checked against Eker 2015 Table 4 | ASTRO-MLR-01 | Quadratic fit within 0.38–32 Msun (scatter 0.13 dex ignored); power-law extrapolation outside | Star luminosity and lifetimes |
| Stellar lifetimes | approximated | ASTRO-TMS-01 | Fuel estimate to 5 Msun, bridge to 9 Msun; table values above 9 Msun not yet checked against the source (unreachable) | When stars die |
| Main-sequence brightening | approximated | ASTRO-LUM-01 | Solar law applied to all masses | Planet climate over Gyr |
| Stellar remnants | approximated | ASTRO-IFMR-01 | White-dwarf relation checked against Kalirai 2008 sect. 8; NS/BH masses assumed | Remnant census, SN energy |
| Nucleosynthesis, element yields | deferred | — | — | — |
| Mass budget across the boundary | implemented | ASTRO-BUDGET-01 | Relative error about 3e-15 (300 Myr run) | Checked every step |
| Radiative equilibrium | implemented, calibrated | CLIM-TEQ-01 | 255 K for Earth within 1 K | Planet temperature labels |
| Energy-balance climate (0-D, 1-D) | approximated | CLIM-EBM0-01, CLIM-EBM1-01 | Present-day Earth coefficients; validity label outside 0.35–1.04 S_earth | Liquid-water state of planets |
| Atmosphere composition, greenhouse, carbon cycle | deferred | — | — | — |
| Solar elevation, day length | implemented | SKY-ELEV-01 | No equation of time; no refraction | Daylight hours, glare direction |
| Daylight illuminance | approximated | SKY-ILLUM-01 | Clear-sky factor ~1.5; no aerosols | Light on every outdoor place → vision |
| Twilight illuminance | checked at −6° and −12°, approximated elsewhere | SKY-TWILIGHT-01 | Within 12% of measured horizontal illuminance at −6° (3.4 lux) and −12° (8.1 mlux), Hänel et al. 2018 Table 2 (a review); above the zenith-sky lower bound from Patat et al. 2006 at 5–15°; −9°, −3° and 0° rows unchecked | Dusk recognition |
| Cloud attenuation | approximated | SKY-CLOUD-01 | One station's statistics | Light under cloud |
| Moonlight, starlight | approximated (moonlight); starlight a fixed floor | ASTRO-MOON-01 (Krisciunas & Schaefer 1991, not read in full) | Earth-like moon assumed; orbital tilt and distance changes ignored; full-moon ground light not compared with a measurement | Night illuminance, so who can be seen and recognised at night |
| Weather (rain occurrence, temperature) | approximated (design parameters) | ENV-WEATHER-01, ENV-TEMP-01 | Not fitted to a station | Mud, water, crops, pain hypothesis |
| Hydrology (well bucket, river) | approximated (design) | ENV-WATER-01 | Bucket model | Water fetching, well-low belief |
| Soil and crop growth | approximated (design) | ENV-CROP-01 | Bucket soil, 5 C base | Food in the market |
| Geology, terrain formation, rivers | outside (seeded map) | — | Hand-built settlement graph | Routes, steps and slopes |
| Optics of the eye (defocus, pupil, accommodation) | implemented, calibrated to open data | VIS-DEFOCUS-01, VIS-PUPIL-01, VIS-ACCOM-01 | Spherical error only. Blur slope fitted to Kleinstein 2021 (chart luminance assumed); pupil fitted to Guillon 2016 within 2.5–250 cd/m²; accommodation follows the Anderson 2008 objective sigmoid. Low-light acuity is not yet checked | Who recognises whom |
| Sound propagation | approximated | AUD-SPREAD-01 | Free field; no reverberation | Who hears and recognises whom |
| Thermodynamics of bodies (heat stress) | deferred | — | — | — |
