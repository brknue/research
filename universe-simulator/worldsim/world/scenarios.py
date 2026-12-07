"""Seeded starting conditions for inhabited-world mode (rule SCEN-SEED-01).

Everything below is an ASSUMPTION placed into the world at time zero and copied
into the run manifest. Nothing here schedules what will happen later: there are
no planned encounters, couples or illnesses in the ordinary scenario. Controlled
scenarios used by the acceptance demonstrations live in tools/acceptance.py and
are labelled as controlled in their manifests.

Names are invented. Functional profiles describe what each body can do; no
condition assigns personality, occupation or outcome (roles were chosen
independently of bodies, and the coverage register says so).
"""
from __future__ import annotations

from .body import Body, Mobility
from .vision import Eye
from .hearing import Ears

SCENARIO_ID = "riverbend-0.1"


def _eyes(refr=0.0, mar=1.0, cf=1.0, glare=1.0, acc=1.0, field=90.0, functional=True, lp=True, n=2):
    return [Eye(refraction_d=refr, base_mar_arcmin=mar, contrast_factor=cf, glare_factor=glare,
                accommodation_scale=acc, field_deg=field, functional=functional, light_perception=lp)
            for _ in range(n)]


def people_spec():
    walk = lambda **k: Mobility(**k)
    P = []

    def add(pid, name, age, sex, home, household, role, work_place, eyes, ears=None, mob=None,
            traits=None, coat="dark", height=1.68, **extra):
        P.append({"id": pid, "name": name, "age": age, "sex": sex, "home": home, "household": household,
                  "role": role, "work_place": work_place, "eyes": eyes, "ears": ears or Ears(),
                  "mobility": mob or walk(), "traits": traits or {}, "coat": coat, "height": height, **extra})

    add(1, "Ana", 34, "f", "home_2", "h2", "potter", "home_2",
        [Eye(refraction_d=-2.5), Eye(refraction_d=-2.75)], coat="light",
        traits={"extraversion": 0.55, "agreeableness": 0.7, "neuroticism": 0.45, "conscientiousness": 0.5,
                "assertiveness": 0.4, "independence": 0.6},
        glasses_power=[-2.5, -2.75], glasses_habit=0.55,
        condition_note="myopia, about -2.5 D both eyes (congenital/developmental); owns spectacles")
    add(2, "Bo", 36, "m", "home_1", "h1", "gardener", "garden", _eyes(), coat="light", height=1.78,
        traits={"extraversion": 0.6, "agreeableness": 0.55, "neuroticism": 0.5, "conscientiousness": 0.6,
                "assertiveness": 0.55, "independence": 0.6})
    add(3, "Cai", 68, "m", "home_3", "h3", "storyteller", "square",
        _eyes(refr=0.5, cf=0.45, glare=2.5, acc=1.0), ears=Ears(loss_db_hl=38.0),
        traits={"extraversion": 0.75, "agreeableness": 0.6, "neuroticism": 0.3, "conscientiousness": 0.5,
                "assertiveness": 0.7, "independence": 0.7}, coat="dark",
        condition_note="age-related lens opacity (reduced contrast, more glare), presbyopia, "
                       "age-related hearing loss about 38 dB HL")
    add(4, "Dara", 29, "f", "home_4", "h4", "lens maker", "workshop", _eyes(),
        mob=Mobility(mode="wheelchair", speed_m_s=1.1, max_slope_pct=8.33, steps_ok=False, step_effort=99.0,
                     mud_factor=0.45, carry_l=10.0),
        traits={"extraversion": 0.5, "agreeableness": 0.6, "neuroticism": 0.35, "conscientiousness": 0.8,
                "assertiveness": 0.6, "independence": 0.8}, coat="dark", dexterity=1.3,
        condition_note="spinal cord injury at age 19 (acquired, stable); uses a manual wheelchair; "
                       "strong upper body; does not walk")
    add(5, "Eli", 61, "f", "home_3", "h3", "trader", "square", _eyes(refr=0.25, acc=0.9),
        mob=Mobility(speed_m_s=1.1, step_effort=2.2, max_slope_pct=18.0),
        traits={"extraversion": 0.65, "agreeableness": 0.5, "neuroticism": 0.5, "conscientiousness": 0.65,
                "assertiveness": 0.6, "independence": 0.7}, coat="light",
        knee_pain={"baseline": 2.5, "fluct": 0.0, "weather_gain": 1.0},
        condition_note="knee osteoarthritis with fluctuating pain (chronic); stairs costly, not impossible")
    add(6, "Fen", 40, "m", "home_5", "h5", "musician and teacher", "hall",
        _eyes(functional=False, lp=True),
        mob=Mobility(speed_m_s=1.05, uses_cane_tactile=True, step_effort=1.2),
        traits={"extraversion": 0.6, "agreeableness": 0.65, "neuroticism": 0.3, "conscientiousness": 0.6,
                "assertiveness": 0.5, "independence": 0.75}, coat="dark",
        condition_note="blind since early childhood (no pattern vision, light perception); long cane; "
                       "memorised routes; identifies people mainly by voice")
    add(7, "Gus", 12, "m", "home_1", "h1", "child", "home_1", _eyes(acc=1.0),
        mob=Mobility(speed_m_s=1.4), height=1.50,
        traits={"extraversion": 0.7, "agreeableness": 0.55, "neuroticism": 0.4, "conscientiousness": 0.35,
                "assertiveness": 0.5, "independence": 0.4}, coat="light")
    add(8, "Hana", 38, "f", "home_1", "h1", "gardener", "garden", _eyes(),
        traits={"extraversion": 0.45, "agreeableness": 0.65, "neuroticism": 0.4, "conscientiousness": 0.7,
                "assertiveness": 0.5, "independence": 0.6}, coat="dark")
    add(9, "Ivo", 55, "m", "home_5", "h5", "carpenter", "workshop", _eyes(refr=1.25, acc=0.9),
        traits={"extraversion": 0.35, "agreeableness": 0.55, "neuroticism": 0.45, "conscientiousness": 0.7,
                "assertiveness": 0.45, "independence": 0.7}, coat="dark", height=1.74,
        condition_note="hyperopia +1.25 D with reduced accommodation: near tasks blurred; no glasses")
    add(10, "Juno", 25, "f", "home_4", "h4", "water carrier", "well", _eyes(),
        traits={"extraversion": 0.7, "agreeableness": 0.6, "neuroticism": 0.35, "conscientiousness": 0.55,
                "assertiveness": 0.55, "independence": 0.55}, coat="light")
    return P


# Seeded relationships: (a, b, familiarity, affection) applied in both directions
# unless listed again. Kin and household ties are also recorded as such.
RELATIONSHIPS = [
    (1, 2, 0.9, 0.7), (1, 4, 0.7, 0.5), (1, 10, 0.6, 0.4), (1, 6, 0.6, 0.45),
    (2, 8, 0.95, 0.75), (2, 7, 0.95, 0.85), (8, 7, 0.95, 0.85), (2, 9, 0.6, 0.3),
    (3, 5, 0.95, 0.7), (3, 6, 0.7, 0.5), (3, 7, 0.6, 0.45),
    (4, 10, 0.95, 0.8), (4, 9, 0.8, 0.45), (4, 5, 0.6, 0.35),
    (6, 9, 0.95, 0.75), (6, 7, 0.7, 0.55), (5, 10, 0.5, 0.3), (8, 1, 0.6, 0.4),
]
# Default for any other pair in the settlement: they know each other a little.
DEFAULT_FAMILIARITY, DEFAULT_AFFECTION = 0.6, 0.1

KIN = {(2, 8): "partners", (2, 7): "parent", (8, 7): "parent", (3, 5): "partners",
       (4, 10): "siblings", (6, 9): "partners"}

# Seeded knowledge and skills.
SKILLS = {1: {"pottery": 0.8}, 2: {"gardening": 0.75}, 3: {"storytelling": 0.9}, 4: {"lens_grinding": 0.85,
          "glazing": 0.6}, 5: {"trading": 0.8}, 6: {"music": 0.9, "teaching": 0.7}, 7: {}, 8: {"gardening": 0.7},
          9: {"carpentry": 0.8}, 10: {"water_carrying": 0.6}}

# Apprenticeship (rule SKILL-LEARN-01; all values are design, compressed so that learning shows within months).
# Skill approaches 1 exponentially with sessions (shape: Heathcote et al. 2000); a session with the teacher present
# gains more than practice alone (direction: Ericsson et al. 1993); practice alone needs the method first.
LEARN_RATE_TAUGHT = 0.005           # fraction of the remaining gap closed per taught 90-min session, at teaching 0.5
LEARN_RATE_PRACTICE = 0.0015       # the same, practising alone after the method is known
TEACHING_DEFAULT = 0.3              # teaching skill of a maker who has never taught
TEACHING_GAIN = 0.003               # the teacher's teaching skill gains this fraction of its gap per lesson
TEACHING_COST = 0.7                 # the teacher's own order progress is multiplied by this while teaching
ORDER_SKILL_MIN = 0.5               # skill needed before someone takes lens orders
ASK_TO_LEARN_AGE = (14, 55)         # who might ask to learn a craft (years)
ASK_TO_LEARN_COOLDOWN_MIN = 30 * 1440   # after being declined, no new request to the same maker for 30 days

# Sharing food in a shortage (SOC-SHARE-01). Directions of the terms (kin, reciprocity, the giver's own need) follow
# the food-transfer literature summarised by Gurven (2004); every number here is a design value.
ASK_FOOD_BELOW_KCAL = 1500.0       # a household this low on food, with no food expected at the market, may ask
ASK_FOOD_COOLDOWN_MIN = 1440       # no second request to the same person within a day
SHARE_FRACTION = 0.3               # a giver offers this share of their household's store...
SHARE_MAX_KCAL = 2000.0            # ...but no more than this
SHARE_MIN_STOCK_KCAL = 1500.0      # below this store a household has nothing to spare

GATHERING_EVERY_DAYS = 7
GATHERING_HOUR = 18
SIGN = {"place": "square", "x": 0.0, "y": 19.0, "letter_height_m": 0.05, "contrast": 0.7,
        "text": "gathering at the hall every seventh evening"}
