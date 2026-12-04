# Physics coverage

Status values: **implemented** (affects the world, tested), **approximated** (in reduced or design form), **deferred** (planned, not present), **outside** (not in the current model's scope). Rule IDs link to `research/evidence.toml`.

| Phenomenon | Status | Rule | Valid range / error | What it changes in the world |
|---|---|---|---|---|
| Gravity, two-body orbits | implemented, calibrated | PHYS-KEPLER-01, ASTRO-ORBIT-01 | Bound orbits, dt much shorter than the period; period error 7e-8 relative to the measured sidereal year (acceptance F) | Year length, star distance, seasons |
| Kepler's equation for position | implemented | ASTRO-KEPLER-02 | Exact to 1e-12; no perturbations or precession | Daily star distance and declination |
| Many-body dynamics, tides | deferred | — | — | — |
| Cosmology (expansion, structure formation) | outside | — | The region is a static box | — |
| Gas cooling and collapse physics | approximated | ASTRO-SF-01 | eps_ff = 0.01 per free-fall time; no cooling or turbulence model | Star formation rate in origins mode |
| Initial mass function | implemented | ASTRO-IMF-01 | 0.08 Msun to the upper limit; brown dwarfs excluded | Which stars exist |
| Mass-luminosity relation | approximated | ASTRO-MLR-01 | Piecewise; scatter ignored | Star luminosity |
| Stellar lifetimes | approximated | ASTRO-TMS-01 | Table values above 9 Msun not yet checked against the source | When stars die |
| Main-sequence brightening | approximated | ASTRO-LUM-01 | Solar law applied to all masses | Planet climate over Gyr |
| Stellar remnants | approximated | ASTRO-IFMR-01 | White dwarfs from a relation; NS/BH assumed | Remnant census, SN energy |
| Nucleosynthesis, element yields | deferred | — | — | — |
| Mass budget across the boundary | implemented | ASTRO-BUDGET-01 | Relative error about 3e-15 (300 Myr run) | Checked every step |
| Radiative equilibrium | implemented, calibrated | CLIM-TEQ-01 | 255 K for Earth within 1 K | Planet temperature labels |
| Energy-balance climate (0-D, 1-D) | approximated | CLIM-EBM0-01, CLIM-EBM1-01 | Present-day Earth coefficients; validity label outside 0.35–1.04 S_earth | Liquid-water state of planets |
| Atmosphere composition, greenhouse, carbon cycle | deferred | — | — | — |
| Solar elevation, day length | implemented | SKY-ELEV-01 | No equation of time; no refraction | Daylight hours, glare direction |
| Daylight illuminance | approximated | SKY-ILLUM-01 | Clear-sky factor ~1.5; no aerosols | Light on every outdoor place → vision |
| Twilight illuminance | approximated | SKY-TWILIGHT-01 | Order-of-magnitude table (gap) | Dusk recognition |
| Cloud attenuation | approximated | SKY-CLOUD-01 | One station's statistics | Light under cloud |
| Moonlight, starlight | deferred | — | Night floor 0.001 lux | — |
| Weather (rain occurrence, temperature) | approximated (design parameters) | ENV-WEATHER-01, ENV-TEMP-01 | Not fitted to a station | Mud, water, crops, pain hypothesis |
| Hydrology (well bucket, river) | approximated (design) | ENV-WATER-01 | Bucket model | Water fetching, well-low belief |
| Soil and crop growth | approximated (design) | ENV-CROP-01 | Bucket soil, 5 C base | Food in the market |
| Geology, terrain formation, rivers | outside (seeded map) | — | Hand-built settlement graph | Routes, steps and slopes |
| Optics of the eye (defocus, pupil, accommodation) | approximated | VIS-* | Spherical error only; K_BLUR not fitted | Who recognises whom |
| Sound propagation | approximated | AUD-SPREAD-01 | Free field; no reverberation | Who hears and recognises whom |
| Thermodynamics of bodies (heat stress) | deferred | — | — | — |
