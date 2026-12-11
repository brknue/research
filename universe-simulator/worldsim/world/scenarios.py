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

# Free choice of work (SOC-WORK-01). Nobody is given a job: each working session the person chooses one of these
# crafts from their own skill, how much they have come to like it, and what they believe is needed. The "role" shown
# for a person is only a label for what they have done most lately. Place None means the person's own home.
# All weights are design values.
CRAFTS = {
    "gardening": {"place": "garden", "label": "gardener"},
    "pottery": {"place": None, "label": "potter", "detail_m": 0.001, "lenses": False, "goods": "pot"},
    "carpentry": {"place": "workshop", "label": "carpenter", "detail_m": 0.0008, "goods": "wooden bowl"},
    "lens_grinding": {"place": "workshop", "label": "lens maker", "detail_m": 0.0004, "needs_method": True},
    "storytelling": {"place": "square", "label": "storyteller"},
    "music": {"place": "hall", "label": "musician"},
    "trading": {"place": "square", "label": "trader"},
}
WORK_W_SKILL = 0.6                  # utility per unit of skill in the craft
WORK_W_LIKING = 0.6                 # utility per unit of liking above or below neutral
LIKING_START = 0.5                  # neutral: nobody starts out liking or disliking a craft
LIKING_RATE = 0.1                   # share of the gap to a session's satisfaction closed after each session
SKILL_PRACTICE_GAIN = 0.002         # share of the gap to full skill closed by one session of the craft itself
GOODS_PROGRESS = 0.25               # a session at full skill and quality makes this much of one item
GOODS_KEEP = 3                      # holding more than this many of one's own product lowers the wish to make more
GOODS_SATURATION = 0.3              # utility lost per item held beyond GOODS_KEEP
NEED_FOOD_GARDEN = 0.5              # gardening is more wanted when the market is believed empty
NEED_PER_ORDER = 0.3                # lens grinding is more wanted for each open order (at most two counted)
WORK_LOG_DECAY = 0.97               # daily decay of the session count behind the "role" label
ROLE_LABEL_MIN = 1.0                # sessions (decayed) needed before the label follows what the person does

# Names (SOC-NAME-01). A person knows another's name only by being told it, hearing it said, or (in the seeded
# village) from having lived together. A name heard but not understood is stored as a near miss, with low confidence.
NAME_CONF_SELF = 0.9                # told by its owner, or corrected by its owner
NAME_CONF_TOLD = 0.7                # told by someone else (who may be wrong)
NAME_CONF_OVERHEARD = 0.5           # heard someone being addressed
NAME_CONF_MISHEARD = 0.35           # heard but not understood: a near miss is kept
INTRO_FAMILIARITY_GAIN = 0.15       # an introduction makes two people a little familiar (design)
STRANGER_FAMILIARITY = 0.15         # below this a person does not recognise the other and treats them as a stranger
STRANGER_NOTICE_M = 8.0             # strangers closer than this may be approached
OVERHEAR_SEE_M = 10.0               # a bystander links an overheard name to the person addressed within this distance

# The newcomers scenario (SCEN-NEW-01): the same people arrive as five families who have never met. Only family
# members know each other; there is no gathering custom and no sign. Everything else (bodies, skills of their past,
# the site and its paths) is as in riverbend.
NEWCOMERS_ID = "newcomers-0.1"

# Gifts (SOC-GIFT-01). Nobody is told to give: a person who holds more than one of a kind of thing may offer one
# to someone of another household in conversation. Directions only: gratitude binds people and prompts giving back
# (Algoe 2012), and favours tend to be returned (Fehr & Gaechter 2000). Every number is a design value.
GIFT_BASE = -0.1                    # offering takes effort and parts with something
GIFT_W_AFFECTION = 0.6
GIFT_W_GRATITUDE = 0.6              # giving back to someone one is grateful to
GIFT_W_AGREEABLENESS = 0.2
ACCEPT_BASE = 0.4
ACCEPT_W_AFFECTION = 0.5
DECLINE_BASE = 0.2
DECLINE_W_RESENTMENT = 0.8
DECLINE_W_HOLDING = 0.3             # per item of that kind the recipient already holds beyond GOODS_KEEP
GIFT_GRATITUDE = 0.15               # on receiving the gift
GIFT_AFFECTION = 0.03

# Knowing someone is blind (SOC-BLIND-01). Familiar people know; others may notice a long cane. Someone believed blind
# cannot have seen me, so not being greeted by them is no snub; I greet them rather than wait, and say who I am.
CANE_NOTICE_M = 15.0                # a long cane is noticed within this distance when the person's appearance is seen
WAIT_IF_BLIND = 0.5                 # less reason to wait to be greeted by someone believed blind (design)
BLIND_BELIEF = "blind (uses a long cane)"
RETURN_GREETING_MAX_RESENTMENT = 0.5   # a greeting is returned unless the person greeted resents the greeter this much
GREET_BLIND_GAP_M = 1.0                 # someone believed blind is greeted from beside them, not across the room (design)

# Forgetting names (SOC-NAME-02). A name heard but rarely used fades: the chance of recalling it when needed is
# exp(-days since last heard or recalled / (NAME_TAU_DAYS x (1 + times rehearsed))). Names of people one has lived
# with (seeded) or knows well never fade. Direction: names are harder to recall than other facts about a person
# (McWeeny et al. 1987); the numbers are design.
NAME_TAU_DAYS = 3.0
NAME_SECURE_FAMILIARITY = 0.6
NAME_BLANK_MIN = 60                     # a name one could not recall can be asked for again within this time
NAME_ASK_AGAIN_COST = 0.2               # asking again is a little embarrassing (design)

# Mood and loneliness (MIND-MOOD-01, design; no source consulted on their size or time course: gap).
MOOD_TAU_MIN = 1440                     # mood drifts back to its bodily baseline over about a day
MOOD_W_UNWELL, MOOD_W_PAIN, MOOD_W_WEAK = 0.4, 0.03, 0.3
LONELY_TAU_MIN = 1440                   # time alone before loneliness is about 0.63, for extraversion 0.5
LONELY_RELIEF_MIN = 30                  # in conversation, loneliness falls by 1/e in this time
LONELY_GREET_RELIEF = 0.03              # a greeting exchanged (both noticed)
W_LONELY_VISIT, W_LONELY_MARKET, W_LONELY_TALK, W_LONELY_ACCEPT, W_LONELY_STRANGER, W_LONELY_GREET = 0.6, 0.3, 0.4, 0.3, 0.4, 0.2
W_LOW_MOOD_REST, W_LOW_MOOD_WORK, W_MOOD_TALK = 0.4, 0.2, 0.2

# Cold and heat (BODY-THERM-01, design; no thermal-comfort source consulted: gap). The temperature a person feels is
# the air temperature, warmer indoors, colder in the rain outdoors, warmer while exerting. Below COMFORT_LOW_C it is
# felt as cold (1 at COLD_SPAN_C below), above COMFORT_HIGH_C as heat (1 at HOT_SPAN_C above).
THERM_INDOOR_C, THERM_WET_C, THERM_EXERT_C = 4.0, 3.0, 2.0
COMFORT_LOW_C, COMFORT_HIGH_C, COLD_SPAN_C, HOT_SPAN_C = 16.0, 27.0, 10.0, 8.0
W_COLD_OUT, W_HOT_OUT, W_COLD_FETCH, MOOD_W_THERMAL = 0.6, 0.5, 0.3, 0.2
EXERTING = ("travel", "fetch_water", "draw_water", "deliver_water", "work", "harvest")

# Pots keep food, and people ask for things (SOC-ASK-01, design; no source on storage losses or on asking: gap).
# Food kept at home spoils at SPOIL_RATE_PER_DAY of what is not protected; each intact pot a household holds
# protects POT_PROTECT_KCAL. A household that sees food spoil wants a pot and may ask someone it believes is a potter.
SPOIL_RATE_PER_DAY = 0.02
POT_PROTECT_KCAL = 3000.0
SPOIL_NOTICE_KCAL = 50.0
ASK_ITEM_BASE, ASK_ITEM_W_AFFECTION, ASK_ITEM_W_INDEPENDENCE = 0.3, 0.3, 0.3
ASK_ITEM_COOLDOWN_MIN = 7 * 1440
GIVE_ASKED_BASE, GIVE_ASKED_W_AFFECTION, GIVE_ASKED_W_GRATITUDE, GIVE_ASKED_W_AGREEABLENESS = 0.1, 1.0, 0.4, 0.2
REFUSE_ASKED_BASE, REFUSE_ASKED_W_RESENTMENT, REFUSE_ASKED_OWN_NEED = 0.4, 0.8, 0.5
REQUEST_NEED = 0.3                      # a request remembered by the maker counts like an order (per request, up to 2)
REQUEST_MEMORY_MIN = 14 * 1440

GATHERING_EVERY_DAYS = 7
GATHERING_HOUR = 18
SIGN = {"place": "square", "x": 0.0, "y": 19.0, "letter_height_m": 0.05, "contrast": 0.7,
        "text": "gathering at the hall every seventh evening"}
