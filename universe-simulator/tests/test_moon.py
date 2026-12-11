"""Moonlight: the moon's phase and place in the sky, the light it gives, and what it lets people see at night."""
import math
import unittest

from worldsim.astro import sky
from worldsim.world.world import World

SYS = sky.StarSystem()


def midnight_with_phase(start_day, full: bool):
    for d in range(start_day, start_day + 40):
        a = sky.moon_state(SYS, d * 1440)["phase_angle_deg"]
        if (full and a < 8) or (not full and a > 172):
            return d * 1440
    raise AssertionError("no such night")


class TestMoon(unittest.TestCase):
    def test_brightness_follows_the_phase_law(self):
        """Rules: ASTRO-MOON-01. The moon's magnitude is -12.73 + 0.026 a + 4e-9 a^4 for phase angle a (degrees),
        and its illuminance at normal incidence above the air is 10^(-0.4 (m + 16.57)) footcandles (Krisciunas &
        Schaefer 1991). Full moon gives about 0.31 lux there; a quarter moon about a tenth of that."""
        for d in (0.0, 3.0, 7.4, 14.77, 20.0):
            st = sky.moon_state(SYS, int(d * 1440))
            a = st["phase_angle_deg"]
            self.assertAlmostEqual(st["magnitude"], -12.73 + 0.026 * a + 4e-9 * a ** 4, places=9)
        full = 10 ** (-0.4 * (-12.73 + 16.57)) * sky.LUX_PER_FOOTCANDLE
        self.assertAlmostEqual(full, 0.313, places=3)
        quarter = 10 ** (-0.4 * (-12.73 + 0.026 * 90 + 4e-9 * 90 ** 4 + 16.57)) * sky.LUX_PER_FOOTCANDLE
        self.assertTrue(0.05 < quarter / full < 0.15)

    def test_phase_and_place_in_the_sky(self):
        """Rules: ASTRO-MOON-01. The phase repeats every synodic month. A full moon stands high at midnight and
        lights the ground; a new moon is below the horizon at midnight. The moon's highest point comes later each
        day, by about a day divided by the synodic month."""
        t_full = midnight_with_phase(0, True)
        t_new = midnight_with_phase(0, False)
        self.assertGreater(sky.moon_state(SYS, t_full)["elev_deg"], 20)
        self.assertGreater(sky.moon_state(SYS, t_full)["lux"], 0.05)
        self.assertLess(sky.moon_state(SYS, t_new)["elev_deg"], 0)
        self.assertEqual(sky.moon_state(SYS, t_new)["lux"], 0.0)
        self.assertAlmostEqual(sky.MOON_SYNODIC_DAYS, 29.5306, places=4)   # Earth's synodic month, not the sidereal 27.32
        for day in (80, 170, 260, 350):                                      # full: opposite the star in the sky
            t = midnight_with_phase(day, True)
            st, sun_dec = sky.moon_state(SYS, t), sky.star_position(SYS, t)["dec_rad"]
            self.assertAlmostEqual(st["dec_deg"], -math.degrees(sun_dec), delta=4.0)
        for t in (t_full, t_full + 120, t_full + 240):
            st = sky.moon_state(SYS, t)
            self.assertAlmostEqual(st["lux"], st["e_normal_lux"] * math.sin(math.radians(st["elev_deg"]))
                                   * 0.7 ** (sky.air_mass(st["elev_deg"]) ** 0.678), places=12)
        a0 = sky.moon_state(SYS, 1000)["phase_angle_deg"]
        a1 = sky.moon_state(SYS, 1000 + int(round(sky.MOON_SYNODIC_DAYS * 1440)))["phase_angle_deg"]
        self.assertAlmostEqual(a0, a1, places=1)

        def culmination(day):
            return max(range(day * 1440, day * 1440 + 1440 + 120), key=lambda t: sky.moon_state(SYS, t)["elev_deg"])
        lag = culmination(11) - culmination(10) - 1440
        expected = 1440 / (1 - 1 / sky.MOON_SYNODIC_DAYS) - 1440
        self.assertAlmostEqual(lag, expected, delta=6)

    def test_moonlight_reaches_the_ground_through_cloud(self):
        """Rules: ASTRO-MOON-01. At midnight outdoor light is starlight (the night floor) plus moonlight, times the
        cloud factor, never below the floor: under a clear full moon far above it, under a new moon at it."""
        t_full, t_new = midnight_with_phase(0, True), midnight_with_phase(0, False)
        m = sky.moon_state(SYS, t_full)["lux"]
        night = sky.NIGHT_FLOOR_LUX
        self.assertAlmostEqual(sky.outdoor_lux(SYS, t_full, 0.0)["lux"], night + m, places=9)
        self.assertAlmostEqual(sky.outdoor_lux(SYS, t_full, 0.8)["lux"], max(night, (night + m) * sky.cloud_factor(0.8)), places=9)
        self.assertGreater(m, 30 * sky.NIGHT_FLOOR_LUX)
        self.assertEqual(sky.outdoor_lux(SYS, t_new, 0.0)["lux"], sky.NIGHT_FLOOR_LUX)

    def test_a_friend_is_easier_to_make_out_by_full_moon(self):
        """Rules: ASTRO-MOON-01, VIS-LOWLUM-01. In the square at midnight, 4 m apart, a friend is far more likely to be
        noticed and recognised under a clear full moon than under a new moon."""
        res = {}
        for full in (True, False):
            w = World(1)
            p, q = w.people[2], w.people[3]
            for x in (p, q):
                x["place"], x["act"] = "square", None
            p["pos"], q["pos"] = [0.0, 0.0], [4.0, 0.0]
            w.env["cloud"] = 0.0
            w.t = midnight_with_phase(w.t // 1440, full)
            res[full] = w.perceive(p, q)
        self.assertGreater(res[True]["p_detect"], res[False]["p_detect"] + 0.5)
        self.assertGreater(res[True]["p_face"], res[False]["p_face"])


if __name__ == "__main__":
    unittest.main()
