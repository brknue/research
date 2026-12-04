"""Origins mode: a bounded star-forming region (rules ASTRO-SF-01, ASTRO-BUDGET-01,
ORIG-PLANET-01, ORIG-LIFE-HYP-01).

Initial conditions (all in the run manifest): gas mass, mean density,
composition label, inflow rate, ejecta outflow fraction. Boundary transfers:
gas inflow (in), a fixed fraction of stellar ejecta (out), supernova energy
leaving or radiated (out), starlight (out; the region is optically thin by
assumption).

Star formation per step: SFR = eps_ff * M_gas / t_ff (Krumholz & McKee 2005
style efficiency per free-fall time; eps_ff = 0.01 default). Gas cooling is NOT
modeled explicitly: the region is assumed to stay cold enough to form stars.

Life is NOT part of the baseline. The hypothesis experiment
``abiogenesis_rate_per_gyr`` (default 0 = off) applies a constant hazard to
planets that keep surface liquid water; its value is unknown (Spiegel & Turner
2012 show the single Earth datum barely constrains it). No transition beyond
microbial life is implemented; the run says so instead of inventing one.
"""
from __future__ import annotations

import heapq
import math

from ..rng import Stream
from ..units import M_H, M_SUN, PC, MYR, L_SUN, AU, S_EARTH, free_fall_time, Q
from ..events import EventLog
from . import stars, climate

DEFAULTS = {
    "gas_mass_msun": 1.0e4,
    "number_density_cm3": 100.0,
    "mean_molecular_mass_mh": 1.4,
    "composition": "solar-like metallicity (label only; not evolved)",
    "eps_ff": 0.01,
    "inflow_msun_per_myr": 0.0,
    "sn_ejecta_outflow_fraction": 0.5,
    "dt_myr": 1.0,
    "individual_star_min_msun": 0.5,
    "planet_host_range_msun": [0.6, 1.4],
    "planets_per_host_mean": 1.5,
    "detail_policy": "habitable-rocky",
    "abiogenesis_rate_per_gyr": 0.0,
}


class Region:
    def __init__(self, seed: int, params: dict | None = None):
        p = dict(DEFAULTS)
        p.update(params or {})
        self.p, self.seed = p, seed
        self.t_myr = 0.0
        self.step_i = 0
        self.gas = p["gas_mass_msun"]
        rho = Q(p["number_density_cm3"] * 1e6 * p["mean_molecular_mass_mh"] * M_H.v, (1, -3, 0, 0))
        self.volume_m3 = p["gas_mass_msun"] * M_SUN.v / rho.v
        self.radius_pc = (3 * self.volume_m3 / (4 * math.pi)) ** (1 / 3) / PC.v
        self.stars: list[dict] = []
        self.cohorts: list[dict] = []
        self.remnants = {"white_dwarf": [0, 0.0], "neutron_star": [0, 0.0], "black_hole": [0, 0.0]}
        self.planets: list[dict] = []
        self.deaths: list = []
        self.sf_debt = 0.0
        self.budget = {"m_init": self.gas, "m_in": 0.0, "m_out": 0.0,
                       "e_rad_j": 0.0, "e_sn_j": 0.0, "e_sn_out_j": 0.0, "max_rel_mass_error": 0.0}
        self.log = EventLog()
        self.log.add(0.0, "region_initialised", data={"params": p, "radius_pc": self.radius_pc})

    # --- mass bookkeeping ---
    def mass_now(self) -> float:
        alive = sum(s["m"] for s in self.stars if s["alive"])
        coh = sum(c["mass"] for c in self.cohorts)
        rem = sum(v[1] for v in self.remnants.values())
        return self.gas + alive + coh + rem

    def mass_expected(self) -> float:
        b = self.budget
        return b["m_init"] + b["m_in"] - b["m_out"]

    def t_ff_myr(self) -> float:
        rho = Q(max(self.gas, 1e-9) * M_SUN.v / self.volume_m3, (1, -3, 0, 0))
        return free_fall_time(rho).to(MYR)

    def step(self):
        p, dt = self.p, self.p["dt_myr"]
        t0, t1 = self.t_myr, self.t_myr + dt
        rng = Stream.derive(self.seed, "region-sf", self.step_i)
        inflow = p["inflow_msun_per_myr"] * dt
        self.gas += inflow
        self.budget["m_in"] += inflow
        sfr = p["eps_ff"] * self.gas / self.t_ff_myr()
        self.sf_debt += sfr * dt
        cohort = {"birth_myr": t0, "n": 0, "mass": 0.0, "lum_ref_lsun": 0.0}
        while self.sf_debt > 0 and self.gas > 1.0:
            m = stars.sample_imf(rng)
            if m > self.gas:
                break
            self.gas -= m
            self.sf_debt -= m
            birth = t0 + rng.random() * dt
            if m < p["individual_star_min_msun"]:
                cohort["n"] += 1
                cohort["mass"] += m
                cohort["lum_ref_lsun"] += stars.luminosity_ref_lsun(m)
                continue
            sid = len(self.stars)
            death = birth + stars.ms_lifetime_gyr(m) * 1000.0
            st = {"id": sid, "m": m, "birth_myr": birth, "death_myr": death, "alive": True, "planets": []}
            self.stars.append(st)
            heapq.heappush(self.deaths, (death, sid))
            lo, hi = p["planet_host_range_msun"]
            if lo <= m <= hi:
                self._form_planets(st)
        if cohort["n"]:
            self.cohorts.append(cohort)
        while self.deaths and self.deaths[0][0] <= t1:
            death, sid = heapq.heappop(self.deaths)
            self._kill(self.stars[sid], death)
        lum = sum(c["lum_ref_lsun"] for c in self.cohorts)
        for s in self.stars:
            if s["alive"] and s["birth_myr"] < t1:
                lum += stars.luminosity_lsun(s["m"], max(0.0, (t0 + 0.5 * dt - s["birth_myr"])) / 1000.0)
        self.budget["e_rad_j"] += lum * L_SUN.v * dt * MYR.v
        self._update_planets(t1)
        self.t_myr = t1
        self.step_i += 1
        err = abs(self.mass_now() - self.mass_expected()) / self.mass_expected()
        self.budget["max_rel_mass_error"] = max(self.budget["max_rel_mass_error"], err)

    def _form_planets(self, st):
        rng = Stream.derive(self.seed, "planets", st["id"])
        for k in range(rng.poisson(self.p["planets_per_host_mean"])):
            a = math.exp(rng.uniform(math.log(0.05), math.log(30.0)))
            mass = math.exp(rng.uniform(math.log(0.1), math.log(1000.0)))
            pl = {"id": len(self.planets), "star": st["id"], "a_au": a, "e": min(0.5, abs(rng.gauss(0, 0.05))),
                  "mass_mearth": mass, "rocky": mass < 2.0, "t_c": 15.0, "profile": None,
                  "state": "forming", "habitable_since": None, "habitable_myr_total": 0.0, "life": None,
                  "detail": "coarse"}
            self.planets.append(pl)
            st["planets"].append(pl["id"])

    def _kill(self, st, t):
        st["alive"] = False
        kind, mrem = stars.remnant(st["m"])
        ej = st["m"] - mrem
        out = 0.0
        if st["m"] >= 8.0:
            out = ej * self.p["sn_ejecta_outflow_fraction"]
            self.budget["e_sn_j"] += stars.SN_ENERGY_J
            self.budget["e_sn_out_j"] += stars.SN_ENERGY_J
        self.gas += ej - out
        self.budget["m_out"] += out
        self.remnants[kind][0] += 1
        self.remnants[kind][1] += mrem
        st["remnant"] = kind
        self.log.add(round(t, 3), "star_ended", data={"star": st["id"], "mass_msun": st["m"], "remnant": kind,
                                                       "ejecta_msun": ej, "ejecta_out_msun": out})

    def _update_planets(self, t):
        for pl in self.planets:
            st = self.stars[pl["star"]]
            if pl["state"] in ("sterile",):
                continue
            if not st["alive"]:
                pl["state"] = "sterile"
                pl["detail"] = "coarse"
                if pl["life"] and pl["life"]["alive"]:
                    pl["life"]["alive"] = False
                    self.log.add(t, "lineage_extinct", data={"planet": pl["id"], "cause": "host star ended"})
                self.log.add(t, "planet_sterilised", data={"planet": pl["id"], "cause": "host star ended (post-main-sequence not modeled)"})
                continue
            if st["birth_myr"] + 10.0 > t:
                continue  # planet assembly time, ~10 Myr (design value)
            lum = stars.luminosity_lsun(st["m"], (t - st["birth_myr"]) / 1000.0) * L_SUN.v
            flux = lum / (4 * math.pi * (pl["a_au"] * AU.v) ** 2 * math.sqrt(1 - pl["e"] ** 2))
            s_rel = flux / S_EARTH.v
            pl["s_rel"] = s_rel
            pl["validity"] = climate.validity(s_rel)
            pl["t_c"] = climate.ebm0(flux, pl["t_c"]) if pl["validity"] != "beyond_runaway_limit" else 100.0
            water = pl["rocky"] and pl["validity"] in ("within_calibration", "extrapolated") and 0.0 < pl["t_c"] < 100.0
            if water and self.p["detail_policy"] == "habitable-rocky":
                pl["detail"] = "detailed"
                r = climate.ebm1(flux, pl["profile"])
                pl["profile"] = r["profile_c"]
                pl["t_c"] = r["mean_c"]
                pl["ice_line"] = r["ice_line_sinlat"]
                water = any(x > 0 for x in r["profile_c"])
            else:
                pl["detail"] = "coarse"
            prev = pl["state"]
            pl["state"] = "liquid_water" if water else "no_surface_liquid_water"
            if pl["state"] != prev and prev != "forming" or (prev == "forming" and water):
                self.log.add(t, "planet_water_state", data={"planet": pl["id"], "state": pl["state"], "t_c": pl["t_c"]})
            if water:
                pl["habitable_myr_total"] += self.p["dt_myr"]
            self._life(pl, t, water)

    def _life(self, pl, t, water):
        rate = self.p["abiogenesis_rate_per_gyr"]
        life = pl["life"]
        if life is None:
            if rate > 0 and water:
                rng = Stream.derive(self.seed, "abiogenesis", pl["id"], self.step_i)
                if rng.chance(1 - math.exp(-rate * self.p["dt_myr"] / 1000.0)):
                    pl["life"] = {"alive": True, "since": t, "lineages": [pl["t_c"]] * 20}
                    self.log.add(t, "life_originated", data={"planet": pl["id"], "claim": "HYPOTHESIS experiment: abiogenesis hazard",
                                                             "rate_per_gyr": rate})
            return
        if not life["alive"]:
            return
        rng = Stream.derive(self.seed, "evolve", pl["id"], self.step_i)
        tc = pl["t_c"]
        fit = [math.exp(-((tc - x) / 8.0) ** 2 / 2) if water else 0.0 for x in life["lineages"]]
        if max(fit) < 1e-3:
            life["alive"] = False
            self.log.add(t, "lineage_extinct", data={"planet": pl["id"], "cause": "no lineage tolerates conditions", "t_c": tc})
            return
        n = len(life["lineages"])
        life["lineages"] = [life["lineages"][rng.weighted_index(fit)] + rng.gauss(0, 0.3) for _ in range(n)]
        if t - life["since"] >= 1000.0 and not life.get("noted_unimplemented"):
            life["noted_unimplemented"] = True
            self.log.add(t, "transition_not_modeled", data={"planet": pl["id"], "transition": "multicellularity and beyond",
                                                            "note": "no mechanism implemented; the run does not insert complex life"})

    def summary(self) -> dict:
        alive = [s for s in self.stars if s["alive"]]
        return {"t_myr": self.t_myr, "gas_msun": self.gas, "stars_individual_alive": len(alive),
                "stars_low_mass_cohorts": sum(c["n"] for c in self.cohorts),
                "remnants": self.remnants, "planets": len(self.planets),
                "planets_liquid_water": sum(1 for p in self.planets if p["state"] == "liquid_water"),
                "planets_with_life": sum(1 for p in self.planets if p["life"] and p["life"]["alive"]),
                "budget": self.budget, "mass_now": self.mass_now(), "mass_expected": self.mass_expected(),
                "radius_pc": self.radius_pc, "t_ff_myr": self.t_ff_myr()}
