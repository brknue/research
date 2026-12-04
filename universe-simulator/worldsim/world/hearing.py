"""Hearing: speech level, distance, noise and hearing thresholds (rules AUD-*).

AUD-SPEECH-01   Speech levels at 1 m by vocal effort (ANSI S3.5-1997 standard
                speech spectrum overall levels: normal 62.35, raised 68.34,
                loud 74.85, shout 82.3 dB SPL). ESTABLISHED standard values;
                laughter treated as 'raised' (DESIGN).
AUD-SPREAD-01   Free-field spherical spreading: -20 log10(d / 1 m) dB.
                ESTABLISHED physics; reverberation and walls not modeled
                (indoor speech is therefore slightly pessimistic at distance).
AUD-SNR-01      Intelligibility as a logistic function of signal-to-noise
                ratio around a speech reception threshold of about -5 dB for
                normal hearing in steady noise (SIMPLIFIED). Hearing loss
                raises the audibility floor (dB HL) and adds an SNR loss of
                0.15 dB per dB HL (DESIGN approximation of 'distortion' loss).
AUD-VOICEID-01  Recognising a familiar voice needs less than full
                intelligibility (threshold 3 dB lower; DESIGN) and scales with
                voice familiarity.

Note what this does *not* do: a louder voice changes nothing in vision.py.
The test suite checks that separation directly.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, asdict

EFFORT_DB = {"whisper": 42.0, "normal": 62.35, "raised": 68.34, "loud": 74.85, "shout": 82.3}


@dataclass
class Ears:
    loss_db_hl: float = 0.0            # better-ear pure-tone average
    aid_gain_db: float = 0.0           # amplification from a hearing aid, if any
    functional: bool = True

    def to_dict(self):
        return asdict(self)


def level_at(effort: str, dist_m: float) -> float:
    return EFFORT_DB[effort] - 20.0 * math.log10(max(dist_m, 0.3))


def _logistic(x):
    return 1.0 / (1.0 + math.exp(-max(-40.0, min(40.0, x))))


def speech_task(ears: Ears, *, effort: str, dist_m: float, noise_db: float, familiarity: float = 0.0) -> dict:
    if not ears.functional:
        return {"p_intelligible": 0.0, "p_voice_id": 0.0, "p_audible": 0.0, "reason": "no functional hearing"}
    sig = level_at(effort, dist_m) + ears.aid_gain_db
    threshold_spl = 20.0 + max(0.0, ears.loss_db_hl)    # audibility floor for speech
    eff_noise = 10 * math.log10(10 ** ((noise_db + ears.aid_gain_db) / 10) + 10 ** (threshold_spl / 10))
    snr = sig - eff_noise
    srt = -5.0 + 0.15 * max(0.0, ears.loss_db_hl)
    p_aud = _logistic((sig - threshold_spl) / 2.0)
    p_int = _logistic((snr - srt) / 1.5)
    p_id = _logistic((snr - (srt - 3.0)) / 1.5) * max(0.0, min(1.0, familiarity))
    return {"signal_db": sig, "noise_db": noise_db, "effective_noise_db": eff_noise, "snr_db": snr,
            "srt_db": srt, "p_audible": p_aud, "p_intelligible": p_int, "p_voice_id": p_id}
