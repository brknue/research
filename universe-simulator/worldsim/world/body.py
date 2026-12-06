"""Bodies: physiology, capabilities, conditions and aids (rules BODY-*, ILL-*, MOB-*).

Four records are kept apart on purpose (rule BODY-SEP-01):

  body      the model's underlying state (only the engine and observer see it)
  felt      what the person experiences (interoception with individual noise)
  observed  what others perceive (visible or audible signs, via their senses)
  diagnosis a named explanation, only if someone in the society can make one

Capabilities are task- and environment-specific. There is no single health,
fitness or disability score anywhere in the model.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, asdict

from .vision import Eye, Lens
from .hearing import Ears

# Sleep homeostasis (BODY-SLEEP-01): two-process model, Borbely 1982 /
# Daan, Beersma & Borbely 1984. Time constants in hours.
TAU_RISE_H = 18.2
TAU_FALL_H = 4.2

# Hunger and dehydration (rules BODY-FAST-01, BODY-HYDR-01). The direction of each effect follows the
# sources in the register; the thresholds and slopes are DESIGN values, not fitted to data.
REFERENCE_BMI = 22.0                 # body mass for a given height (design: no mass is tracked)
HUNGER_EFFECT_KCAL = 2000.0          # unmet energy need (about a day's intake) before weakness is felt
HUNGER_FULL_EFFECT_KCAL = 8000.0     # additional unmet need at which the effect is at its maximum
DEHYDRATION_EFFECT_FRAC = 0.02       # water deficit as a fraction of body mass where performance drops
DEHYDRATION_FULL_FRAC = 0.05         # deficit at which the effect is at its maximum


@dataclass
class Mobility:
    mode: str = "walk"                 # walk | wheelchair | cane_walk
    speed_m_s: float = 1.3             # level, firm surface
    max_slope_pct: float = 25.0        # steepest sustained slope managed alone
    steps_ok: bool = True              # can negotiate steps unaided
    step_effort: float = 1.0           # relative cost per step
    mud_factor: float = 0.75           # speed multiplier on mud
    uses_cane_tactile: bool = False    # long cane for orientation (no sight)
    carry_l: float = 12.0              # water a person can carry per trip

    def to_dict(self):
        return asdict(self)


@dataclass
class Body:
    age_years: float
    sex: str
    height_m: float
    eyes: list
    ears: Ears
    mobility: Mobility
    pupil_scale: float = 1.0
    hand_dexterity: float = 1.0        # fine craft speed multiplier
    endurance_kj: float = 3000.0       # exertion reserve before fatigue dominates
    interoception_noise: float = 0.15  # how noisy the felt sense of the body is
    # dynamic state
    energy_kcal: float = 0.0           # deficit since last meal (positive = hungry)
    water_l: float = 0.0               # deficit since last drink
    sleep_s: float = 0.3               # homeostatic sleep pressure 0..1
    exertion_kj: float = 0.0           # accumulated recent exertion
    pain: float = 0.0                  # model pain intensity 0..10 (body record)
    asleep: bool = False
    conditions: list = field(default_factory=list)
    immune: dict = field(default_factory=dict)

    def to_dict(self):
        d = asdict(self)
        return d

    @classmethod
    def from_dict(cls, d):
        d = dict(d)
        d["eyes"] = [Eye(**e) for e in d["eyes"]]
        d["ears"] = Ears(**d["ears"])
        d["mobility"] = Mobility(**d["mobility"])
        return cls(**d)

    # --- conditions -----------------------------------------------------------
    def condition(self, kind: str):
        for c in self.conditions:
            if c["kind"] == kind and c.get("active", True):
                return c
        return None

    def illness_severity(self) -> float:
        return max([c.get("severity", 0.0) for c in self.conditions if c["kind"] == "respiratory_infection"] + [0.0])

    def body_mass_kg(self) -> float:
        """Body mass from height at REFERENCE_BMI (design; BODY-HYDR-01)."""
        return REFERENCE_BMI * self.height_m ** 2

    def hunger_effect(self) -> float:
        """0..1: weakness from unmet energy need beyond about a day (BODY-FAST-01, design slope)."""
        return max(0.0, min(1.0, (self.energy_kcal - HUNGER_EFFECT_KCAL) / HUNGER_FULL_EFFECT_KCAL))

    def dehydration_frac(self) -> float:
        """Water deficit as a fraction of body mass, taking 1 L of water as 1 kg (BODY-HYDR-01)."""
        return max(0.0, self.water_l) / self.body_mass_kg()

    def dehydration_effect(self) -> float:
        """0..1: effect of a water deficit above 2 % of body mass (BODY-HYDR-01, design slope)."""
        f = self.dehydration_frac()
        return max(0.0, min(1.0, (f - DEHYDRATION_EFFECT_FRAC) / (DEHYDRATION_FULL_FRAC - DEHYDRATION_EFFECT_FRAC)))

    def fatigue_multiplier(self) -> float:
        """Exertion cost multiplier from current state (illness, pain, sleep pressure)."""
        m = 1.0 + 1.5 * self.illness_severity()
        m *= 1.0 + 0.04 * self.pain
        m *= 1.0 + 0.6 * max(0.0, self.sleep_s - 0.6)
        return m

    def update_sleep(self, minutes: int):
        h = minutes / 60.0
        if self.asleep:
            self.sleep_s *= math.exp(-h / TAU_FALL_H)
        else:
            self.sleep_s = 1.0 - (1.0 - self.sleep_s) * math.exp(-h / TAU_RISE_H)
            self.sleep_s = min(1.0, self.sleep_s + 0.02 * h * self.illness_severity())


def circadian_c(t_min: int) -> float:
    """Process C: 24 h sinusoid, peak alertness late afternoon (amplitude 0.12)."""
    phase = ((t_min % 1440) / 1440.0 - 16.0 / 24.0) * 2 * math.pi
    return 0.12 * math.cos(phase)


# --- Illness: respiratory infection (ILL-RESP-01) ---------------------------------
# Incubation: lognormal, median 1.4 d, dispersion 1.51 (influenza A; Lessler et al.
# 2009 systematic review). Symptomatic duration median 5 d (DESIGN, typical
# uncomplicated influenza-like illness; source check pending). Severity varies
# between people (individual susceptibility draw).
RESP_INCUBATION_MEDIAN_D = 1.4
RESP_INCUBATION_DISPERSION = 1.51
RESP_SYMPTOM_MEDIAN_D = 5.0
RESP_TRANSMISSION_PER_HOUR_CLOSE = 0.05   # DESIGN: per hour of close contact with a symptomatic case


def new_infection(rng, t_min: int, source: str) -> dict:
    inc_d = RESP_INCUBATION_MEDIAN_D * math.exp(rng.gauss(0, math.log(RESP_INCUBATION_DISPERSION)))
    dur_d = RESP_SYMPTOM_MEDIAN_D * math.exp(rng.gauss(0, 0.3))
    peak = min(1.0, max(0.25, rng.gauss(0.6, 0.15)))
    onset = t_min + int(inc_d * 1440)
    return {"kind": "respiratory_infection", "active": True, "infected_at": t_min, "source": source,
            "onset_at": onset, "end_at": onset + int(dur_d * 1440), "peak": peak, "severity": 0.0,
            "stage": "incubating", "course": []}


def resp_severity(c: dict, t_min: int) -> tuple[str, float]:
    if t_min < c["onset_at"]:
        return "incubating", 0.0
    if t_min >= c["end_at"] + 3 * 1440:
        return "recovered", 0.0
    if t_min >= c["end_at"]:
        frac = (t_min - c["end_at"]) / (3 * 1440)
        return "convalescent", 0.15 * c["peak"] * (1 - frac)   # lingering fatigue
    dur = c["end_at"] - c["onset_at"]
    x = (t_min - c["onset_at"]) / dur
    shape = min(1.0, x / 0.25) if x < 0.25 else max(0.15, 1.0 - (x - 0.25) / 0.75 * 0.85)
    return "symptomatic", c["peak"] * shape


# --- Chronic knee pain, fluctuating (ILL-KNEE-01) ---------------------------------
# Pain = baseline + daily fluctuation (AR(1)) + recent joint load. The weather
# association is contested (mixed evidence; e.g. Jena et al. 2017 found none in
# claims data) and is OFF unless the hypothesis switch is set in the manifest.


def knee_pain(c: dict, load_steps_24h: float, damp_cold: bool, weather_hypothesis: bool) -> float:
    p = c["baseline"] + c["fluct"] + 0.04 * load_steps_24h
    if weather_hypothesis and damp_cold:
        p += c.get("weather_gain", 0.0)
    return max(0.0, min(10.0, p))
