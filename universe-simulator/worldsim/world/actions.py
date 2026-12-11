"""The only actions an inhabitant can take (rule SEC-ACTIONS-01).

Inhabitants act exclusively through these typed actions. Each is validated
before any state changes. There is no action that reads host time, files,
network, processes or simulation controls, and none that executes text.
Utterances carry structured topics; any free text an utterance contains is
stored as data and never interpreted (rule SEC-UTTER-01).
"""
from __future__ import annotations

# Rules: SKILL-LEARN-01 adds the "apprentice" activity and the "ask_to_learn" topic; SOC-SHARE-01 adds
# "fetch_food_for", "deliver_food" and the "ask_for_food" topic; SOC-WORK-01 makes "work" name a chosen craft;
# SOC-NAME-01 adds the "introduce_self", "ask_name" and "ask_who" topics; SOC-GIFT-01 adds "offer_gift",
# "fetch_gift" and "deliver_gift".
ACTION_TYPES = {
    "sleep", "eat", "drink", "draw_water", "deliver_water", "collect_food", "harvest", "work", "market",
    "visit", "attend_gathering", "rest", "idle", "apprentice", "fetch_food_for", "deliver_food",
    "fetch_gift", "deliver_gift",
}
ALLOWED_DATA = {
    "draw_water": {"source", "for_household", "for_person"},
    "deliver_water": {"amount", "for_household", "for_person"},
    "work": {"craft"},
    "harvest": {"craft"},
    "apprentice": {"teacher", "craft"},
    "fetch_food_for": {"for_person", "for_household", "kcal"},
    "deliver_food": {"for_person", "for_household", "kcal"},
    "visit": {"friend"},
    "fetch_gift": {"for_person", "for_household", "object"},
    "deliver_gift": {"for_person", "for_household", "object"},
}
UTTERANCE_TOPICS = {"grievance", "ask_health", "mention_unwell", "ask_help_water", "news", "request_lenses", "ask_to_learn",
                    "ask_for_food", "small_talk", "joke", "introduce_self", "ask_name", "ask_who",
                    "offer_gift", "ask_for_item"}      # ask_for_item: SOC-ASK-01
MAX_TEXT = 500


class ActionRejected(ValueError):
    pass


def validate(action: dict, world, person: dict) -> None:
    if not isinstance(action, dict):
        raise ActionRejected("action must be a mapping")
    t = action.get("type")
    if t not in ACTION_TYPES:
        raise ActionRejected(f"unknown action type: {t!r}")
    place = action.get("place")
    if place not in world.places:
        raise ActionRejected(f"unknown place: {place!r}")
    minutes = action.get("minutes")
    if not isinstance(minutes, int) or isinstance(minutes, bool) or not (1 <= minutes <= 720):
        raise ActionRejected("minutes must be an integer between 1 and 720")
    data = action.get("data") or {}
    if not isinstance(data, dict):
        raise ActionRejected("data must be a mapping")
    extra = set(data) - ALLOWED_DATA.get(t, set())
    if extra:
        raise ActionRejected(f"unexpected fields for {t}: {sorted(extra)}")
    if t == "draw_water" and data.get("source") not in ("well", "river"):
        raise ActionRejected("water can only be drawn at the well or the river")
    if t == "draw_water" and data.get("source") != place:
        raise ActionRejected("draw_water must happen at its source")
    if not person.get("alive", True):
        raise ActionRejected("this inhabitant is not alive")


def validate_utterance(content: dict) -> dict:
    """Return a sanitised copy. Unknown topics are rejected; text stays inert data."""
    if not isinstance(content, dict) or content.get("topic") not in UTTERANCE_TOPICS:
        raise ActionRejected("unknown utterance topic")
    out = {}
    for k, v in content.items():
        if isinstance(v, str):
            out[k] = v[:MAX_TEXT]
        elif isinstance(v, (int, float, bool)) or v is None:
            out[k] = v
        elif isinstance(v, (dict, list)):
            out[k] = v
        else:
            raise ActionRejected("utterance values must be plain data")
    return out
