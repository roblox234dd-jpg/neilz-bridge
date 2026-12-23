"""Run: python -m unittest test_neilz_tween"""

import io
import json
import math
import os
import tempfile
import unittest
from pathlib import Path

import neilz_tween as nt
from neilz_tween import Curve, Easing, Project, TweenError, easing

# Values of the reference functions from github.com/ai/easings.net at these times.
TIMES = (0.1, 0.25, 0.45, 0.6, 0.9)
REFERENCE = {
    "easeInQuad": (0.01, 0.0625, 0.2025, 0.36, 0.81),
    "easeOutQuad": (0.19, 0.4375, 0.6975, 0.84, 0.99),
    "easeInOutQuad": (0.02, 0.125, 0.405, 0.68, 0.98),
    "easeInCubic": (0.001, 0.015625, 0.091125, 0.216, 0.729),
    "easeOutCubic": (0.271, 0.578125, 0.833625, 0.936, 0.999),
    "easeInOutCubic": (0.004, 0.0625, 0.3645, 0.744, 0.996),
    "easeInQuart": (0.0001, 0.00390625, 0.04100625, 0.1296, 0.6561),
    "easeOutQuart": (0.3439, 0.68359375, 0.90849375, 0.9744, 0.9999),
    "easeInOutQuart": (0.0008, 0.03125, 0.32805, 0.7952, 0.9992),
    "easeInQuint": (1e-05, 0.000976563, 0.018452813, 0.07776, 0.59049),
    "easeOutQuint": (0.40951, 0.762695313, 0.949671562, 0.98976, 0.99999),
    "easeInOutQuint": (0.00016, 0.015625, 0.295245, 0.83616, 0.99984),
    "easeInSine": (0.012311659, 0.076120467, 0.239594034, 0.412214748, 0.843565535),
    "easeOutSine": (0.156434465, 0.382683432, 0.649448048, 0.809016994, 0.987688341),
    "easeInOutSine": (0.024471742, 0.146446609, 0.421782767, 0.654508497, 0.975528258),
    "easeInExpo": (0.001953125, 0.005524272, 0.022097087, 0.0625, 0.5),
    "easeOutExpo": (0.5, 0.823223305, 0.955805826, 0.984375, 0.998046875),
    "easeInOutExpo": (0.001953125, 0.015625, 0.25, 0.875, 0.998046875),
    "easeInCirc": (0.005012563, 0.031754163, 0.106971445, 0.2, 0.564110106),
    "easeOutCirc": (0.435889894, 0.661437828, 0.835164654, 0.916515139, 0.994987437),
    "easeInOutCirc": (0.010102051, 0.066987298, 0.282055053, 0.8, 0.989897949),
    "easeInBack": (-0.01431422, -0.064136563, -0.098388472, -0.02902752, 0.59117202),
    "easeOutBack": (0.40882798, 0.817409688, 1.065252577, 1.09935168, 1.01431422),
    "easeInOutBack": (-0.037518552, -0.099681844, 0.259406165, 0.910074208, 1.037518552),
    "easeInElastic": (0.001953125, -0.005524272, 0.011048543, -0.03125, -0.25),
    "easeOutElastic": (1.25, 0.911611652, 1.044194174, 0.984375, 0.998046875),
    "easeInOutElastic": (0.000339157, 0.011969444, 0.043412044, 1.117461578, 0.999660843),
    "easeInBounce": (0.011875, 0.02734375, 0.24984375, 0.09, 0.924375),
    "easeOutBounce": (0.075625, 0.47265625, 0.81890625, 0.7725, 0.988125),
    "easeInOutBounce": (0.03, 0.1171875, 0.4621875, 0.65125, 0.97),
}


class Base(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        old = os.environ.get("NEILZ_TWEEN_HOME")
        os.environ["NEILZ_TWEEN_HOME"] = folder.name
        self.addCleanup(lambda: os.environ.pop("NEILZ_TWEEN_HOME") if old is None else os.environ.update(NEILZ_TWEEN_HOME=old))

    def close(self, a, b, tolerance=1e-6):
        self.assertAlmostEqual(a, b, delta=tolerance)


class Easings(Base):
    def test_matches_easings_net(self):
        for name, values in REFERENCE.items():
            # Expo and Elastic are normalised here to remove the reference's small jump at the ends.
            tolerance = 0.0011 if "Expo" in name or "Elastic" in name else 1e-8
            for t, expected in zip(TIMES, values):
                with self.subTest(name=name, t=t):
                    self.close(easing(name)(t), expected, tolerance)

    def test_every_type_and_mode_hits_both_ends(self):
        for type in nt.EASINGS:
            extra = {"chain": {"parts": ["quad.in", "bounce.out"]}, "mix": {"parts": ["sine", "back"]}, "curve": {"points": Curve().points}}
            for mode in nt.MODES:
                ease = Easing(type, mode, **extra.get(type, {}))
                with self.subTest(type=type, mode=mode):
                    self.close(ease(0), 0)
                    self.close(ease(1), 1)
                    self.assertTrue(all(math.isfinite(ease(i / 200)) for i in range(201)))
                    self.assertEqual(easing(json.loads(json.dumps(ease.to_dict())))(0.37), ease(0.37))

    def test_continuous_types_do_not_jump(self):
        specs = ["expo.in(1)", "elastic.out(decay=0)", "elastic.out(amplitude=0.2)", "elastic.out(amplitude=3, decay=2)", "elastic.out(period=5)",
                 "bounce.out(bounces=8, height=0.9, decay=0.1)", "bounce.out(gravity=4)", "spring(1, 300, 4)", "spring(1, 50, 60)", "spring(1, 100, 20)"]
        for spec in specs:
            ease = easing(spec)
            with self.subTest(spec=spec):
                self.assertLess(max(abs(ease((i + 1) / 20000) - ease(i / 20000)) for i in range(20000)), 0.02)

    def test_elastic_parameters(self):
        peak = lambda spec: nt.preview(spec)["overshoot"]
        self.close(peak("elastic.out(amplitude=0.5)"), peak("elastic.out") / 2, 1e-4)
        self.assertGreater(peak("elastic.out(amplitude=2)"), peak("elastic.out"))
        self.assertGreater(peak("elastic.out"), peak("elastic.out(decay=20)"))
        self.assertEqual(easing("elastic.out(frequency=4)")(0.3), easing("elastic.out(period=0.25)")(0.3))
        with self.assertRaises(TweenError):
            easing("elastic.out(frequency=4, period=0.3)")

    def test_bounce_parameters(self):
        def rebounds(spec):
            ease = easing(spec)
            y = [ease(i / 5000) for i in range(5001)]
            return [1 - y[i] for i in range(1, 5000) if y[i] < y[i - 1] and y[i] <= y[i + 1]]

        self.assertEqual(len(rebounds("bounce.out")), 3)
        self.assertEqual(len(rebounds("bounce.out(bounces=5, decay=0.4)")), 5)
        self.close(rebounds("bounce.out(height=0.6)")[0], 0.6, 1e-4)
        first = lambda spec: next(i for i in range(5001) if easing(spec)(i / 5000) > 0.998)
        self.assertGreater(first("bounce.out(gravity=4)"), first("bounce.out"))

    def test_steps_positions_follow_css(self):
        for position, expected in {"end": (0, 0.25, 0.5), "start": (0.25, 0.5, 0.75), "none": (0, 1 / 3, 2 / 3), "both": (0.2, 0.4, 0.6), "0.5": (0, 0.25, 0.5)}.items():
            ease = easing(f"steps(4, {position})")
            for t, value in zip((0.05, 0.3, 0.55), expected):
                with self.subTest(position=position, t=t):
                    self.close(ease(t), value)
        self.close(easing("steps(10)")(0.3), 0.3)  # 0.3 * 10 is not exactly 3 in floating point

    def test_bezier(self):
        self.close(easing("cubic-bezier(0.25, 0.1, 0.25, 1)")(0.5), 0.802403, 1e-5)
        wild = nt.preview("cubic-bezier(0.5, -1, 0.5, 2)")
        self.assertGreater(wild["overshoot"], 0.1)
        self.assertGreater(wild["undershoot"], 0.1)
        self.close(easing("bezier(1, 0, 0, 1)")(0.5), 0.5)
        with self.assertRaises(TweenError):
            easing("bezier(1.2, 0, 0, 1)")

    def test_published_bezier_equivalents_are_close(self):
        for name, handles in nt.BEZIER_EQUIVALENTS.items():
            pair = easing(name), Easing("bezier", x1=handles[0], y1=handles[1], x2=handles[2], y2=handles[3])
            with self.subTest(name=name):
                self.assertLess(max(abs(pair[0](i / 100) - pair[1](i / 100)) for i in range(101)), 0.08)
        self.assertIsNone(easing("back.out(3)").bezier())

    def test_combining(self):
        chain = easing({"type": "chain", "parts": [{"easing": "linear", "weight": 1, "to": 1.2}, {"easing": "linear", "weight": 3}]})
        self.close(chain(0.25), 1.2)
        self.close(chain(0.625), 1.1)
        mix = easing({"type": "mix", "parts": [{"easing": "quad.in", "weight": 3}, {"easing": "linear", "weight": 1}]})
        self.close(mix(0.5), (0.25 * 3 + 0.5) / 4)

    def test_bad_specs_are_explained(self):
        for spec, hint in [("nope", "types:"), ("back.out(foo=1)", "overshoot"), ("quad(1)", "too many"), ("back.out(1", "bracket"), ({"type": "quad", "mode": "up"}, "in_out"),
                           ({}, "types:"), (5, "text"), ({"type": "chain", "parts": []}, "parts"), ({"type": "power", "exponent": float("nan")}, "finite"), ({"type": "power", "exponent": 10**400}, "finite")]:
            with self.subTest(spec=spec), self.assertRaisesRegex(TweenError, hint):
                easing(spec)


class Graph(Base):
    def test_conversion_keeps_the_shape(self):
        for spec in ("elastic.out", "bounce.in_out", "back.in", "spring", "ease-in-out", {"type": "bezier", "mode": "out", "x1": 0.9, "y1": 0, "x2": 1, "y2": 0.3}):
            curve, ease = Curve.from_easing(spec), easing(spec)
            with self.subTest(spec=spec):
                self.assertLess(max(abs(curve(i / 333) - ease(i / 333)) for i in range(334)), 0.01)

    def test_adding_a_point_keeps_the_shape(self):
        curve = Curve.from_easing("tween_overshoot")
        before = [curve(i / 50) for i in range(51)]
        self.assertEqual(curve.add_point(0.4), 1)
        for a, b in zip(before, (curve(i / 50) for i in range(51))):
            self.close(a, b)

    def test_dragging(self):
        curve = Curve()
        curve.add_point(0.5, 1.4)
        curve.move_point(1, x=0.3, y=1.3).set_handle(1, "out", 0.5, 1.6, mirror=True)
        self.close(curve(0.3), 1.3)
        self.close(curve.points[1]["in"][1], -0.3)
        self.assertGreater(max(curve(i / 100) for i in range(101)), 1.3)
        self.close(curve.copy().reverse()(0.7), 1 - 1.3)
        curve.smooth_point(1).remove_point(1)
        self.assertEqual(len(curve.points), 2)

    def test_edits_are_all_or_nothing(self):
        curve = Curve()
        for bad in ({"op": "move_point", "index": 9}, {"op": "move_point", "index": 0, "x": 0.2}, {"op": "remove_point", "index": 0}, {"op": "set_handle", "index": 0, "side": "in", "x": 0, "y": 0},
                    {"op": "set_handle", "index": 0, "side": "out", "x": 2, "y": 0}, {"op": "explode"}, {"op": "add_point"}, "text"):
            with self.subTest(bad=bad), self.assertRaisesRegex(TweenError, "edit 1"):
                curve.edit([{"op": "add_point", "x": 0.5, "y": 2}, bad])
            self.assertEqual(len(curve.points), 2)


class Tweens(Base):
    def run_tween(self, t, **options):
        obj = Project().object("a")
        obj.tween("glow", 0, 100, **{"duration": 1, "easing": "linear", **options})
        return obj.at(t)["glow"]

    def test_timing(self):
        for t, options, expected in [
            (0.25, {}, 25), (-1, {}, 0), (9, {}, 100),
            (1.25, {"delay": 1}, 25), (0.5, {"delay": 1}, 0), (1.25, {"at": 1}, 25),
            (0.25, {"speed": 2}, 50), (1.25, {"speed": 2, "delay": 1}, 50),
            (1.25, {"repeat": 1}, 25), (1.99, {"repeat": 1}, 99), (2, {"repeat": 1}, 100), (1.25, {}, 100),
            (1000.25, {"repeat": -1}, 25), (1000.25, {"repeat": "inf"}, 25),
            (0.25, {"reverse": True}, 75), (5, {"reverse": True}, 0),
            (0.75, {"ping_pong": True}, 75), (1.25, {"ping_pong": True}, 75), (2, {"ping_pong": True}, 0), (2.25, {"ping_pong": True, "repeat": 1}, 25),
            (0.25, {"ping_pong": True, "reverse": True}, 75),
            (0, {"duration": 0}, 100),
        ]:
            with self.subTest(t=t, options=options):
                self.close(self.run_tween(t, **options), expected)

    def test_reverse_plays_the_easing_backwards(self):
        self.close(self.run_tween(0.3, easing="quad.in", reverse=True), 49)

    def test_duration(self):
        obj = Project().object("a")
        obj.tween("x", 0, 1, at=1, delay=0.5, duration=2, speed=2, repeat=2, ping_pong=True)
        self.close(obj.duration, 7.5)
        obj.tween("y", 0, 1, repeat=-1)
        self.assertEqual(obj.duration, math.inf)

    def test_all_properties(self):
        obj = Project().object("a", scale=2, power=5)
        obj.tween("position", [0, 0, 0], [10, 20, 30], duration=1, easing="linear")
        obj.tween("rotation", 0, 90, duration=1, easing="linear")
        obj.tween("scale", None, 4, duration=1, easing="linear")
        obj.tween("opacity", 0, 1, duration=1, easing="linear")
        obj.tween("color", "#000000", "#ff8000", duration=1, easing="linear")
        obj.tween("skew", [0, 0], [10, -10], duration=1, easing="linear")
        obj.tween("power", None, 15, duration=1, easing="linear")
        self.assertEqual(
            obj.at(0.5),
            {"position.x": 5, "position.y": 10, "position.z": 15, "rotation.z": 45, "scale.x": 3, "scale.y": 3, "scale.z": 3, "opacity": 0.5, "color": "#804000", "skew.x": 5, "skew.y": -5, "power": 10},
        )
        self.assertEqual(obj.at(0, full=True)["bend"], 0)

    def test_limits_survive_overshoot(self):
        obj = Project().object("a")
        obj.tween("opacity", 0, 1, duration=1, easing="back.out(8)")
        obj.tween("color", "#000", "#fff", duration=1, easing="back.out(8)")
        self.assertEqual(obj.at(0.6), {"opacity": 1, "color": "#ffffff"})

    def test_open_start_continues_from_the_current_value(self):
        obj = Project().object("a", x=7)
        obj.tween("x", end=100, duration=1, easing="linear", at=1)
        obj.tween("x", end=0, duration=1, easing="linear", at=1.5)
        self.close(obj.at(0)["position.x"], 7)
        self.close(obj.at(1.5)["position.x"], 53.5)
        self.close(obj.at(2)["position.x"], 26.75)

    def test_blending(self):
        obj = Project().object("a", x=10)
        obj.tween("x", 0, 100, duration=1, easing="linear")
        obj.tween("x", 1, 3, duration=1, easing="linear", blend="multiply")
        obj.tween("x", 0, 8, duration=1, easing="linear", blend="add")
        self.close(obj.at(0.5)["position.x"], 50 * 2 + 4)

    def test_spring_auto_duration(self):
        obj = Project().object("a")
        id = obj.tween("x", 0, 1, duration="auto", easing="spring")
        self.close(obj.get(id)["duration"], nt.spring_duration(), 1e-4)
        with self.assertRaises(TweenError):
            obj.tween("x", 0, 1, duration="auto")

    def test_editing(self):
        obj = Project().object("a")
        id = obj.tween("x", 0, 100, duration=1)
        obj.update(id, easing="linear", duration=2)
        self.close(obj.at(1)["position.x"], 50)
        for bad in ({"duration": -1}, {"easing": "nope"}, {"bogus": 1}, {"end": "#fff"}, {"repeat": 0.5}, {"reverse": "no"}, {"id": "z"}, {"end": None}):
            with self.subTest(bad=bad), self.assertRaises(TweenError):
                obj.update(id, **bad)
            self.close(obj.at(1)["position.x"], 50)
        obj.remove(id)
        self.assertEqual(obj.items, [])

    def test_colors_and_numbers_do_not_mix(self):
        obj = Project().object("a", tint="#ff0000")
        for add in (lambda: obj.effect("wiggle", property="color"), lambda: obj.effect("pulse", property="tint"), lambda: obj.tween("tint", 0, 1, blend="add"), lambda: obj.tween("tint", None, 5)):
            with self.assertRaises(TweenError):
                add()
        obj.effect("wiggle", property="blur")
        with self.assertRaises(TweenError):
            obj.set(blur="#ffffff")
        obj.at(0.5)


class Effects(Base):
    def one(self, type, t, base=None, **options):
        obj = Project().object("a", **(base or {}))
        obj.effect(type, **options)
        return obj.at(t)

    def test_every_effect_runs_is_repeatable_and_stops(self):
        for type in nt.EFFECTS:
            with self.subTest(type=type):
                for t in (0, 0.13, 1.7):
                    self.assertEqual(self.one(type, t), self.one(type, t))
                rest = self.one(type, 5, duration=1)
                self.assertEqual(rest, {k: nt.CHANNELS[k] for k in self.one(type, 0)})

    def test_oscillate(self):
        self.close(self.one("oscillate", 0.125, direction=0)["position.x"], 25)
        self.close(self.one("oscillate", 0.125, direction=90)["position.y"], 25)
        self.close(self.one("oscillate", 0, direction=0, phase=0.25)["position.x"], 25)
        self.close(self.one("oscillate", 0.0625, direction=0, wave="triangle")["position.x"], 12.5)
        self.assertEqual(set(self.one("oscillate", 0, property="blur")), {"blur"})

    def test_swing_keeps_the_pivot_still(self):
        pose = self.one("swing", 0.25, angle=90, pivot_y=-100)
        self.close(pose["rotation.z"], 90)
        self.close(pose["position.x"], -100)
        self.close(pose["position.y"], -100)

    def test_pulse_range_and_start(self):
        for wave in ("sine", "triangle"):
            values = [self.one("pulse", i / 200, min=0.8, max=1.5, wave=wave)["scale.x"] for i in range(200)]
            self.close(values[0], 1)
            self.close(min(values), 0.8, 0.02)
            self.close(max(values), 1.5, 0.02)
        with self.assertRaises(TweenError):
            self.one("pulse", 0, min=2, max=1)

    def test_shake_direction_and_strength(self):
        for i in range(100):
            pose = self.one("shake", i / 37, direction=90, strength=10)
            self.close(pose["position.x"], 0)
            self.assertLessEqual(abs(pose["position.y"]), 10)
        self.assertNotEqual(self.one("shake", 0.3, seed=1), self.one("shake", 0.3, seed=2))

    def test_wiggle_smoothness(self):
        step = lambda s: max(abs(self.one("wiggle", (i + 1) / 500, smoothness=s)["position.x"] - self.one("wiggle", i / 500, smoothness=s)["position.x"]) for i in range(500))
        self.assertGreater(step(0), 5)
        self.assertLess(step(1), 0.6)

    def test_spring_settles(self):
        self.close(self.one("spring", 0)["position.y"], 100)
        self.close(self.one("spring", 5)["position.y"], 0, 1e-3)
        for damping in (4, 20, 60):  # under, critically and over damped: x'' = -k x - c x'
            f = lambda t: nt.spring_offset(t, 1, 2, 1, 100, damping)
            h, t = 1e-4, 0.13
            speed, pull = (f(t + h) - f(t - h)) / (2 * h), (f(t + h) - 2 * f(t) + f(t - h)) / h**2
            self.close(pull, -100 * f(t) - damping * speed, 1e-2)
            self.close((f(h) - f(0)) / h, 2, 0.02)

    def test_wave(self):
        crest = lambda x, t: self.one("wave", t, base={"x": x, "y": 0})["position.y"]
        self.close(crest(50, 0.25), 0)  # the crest pattern travels 200 px per second
        self.close(crest(0, 0.25), crest(100, 0.75))
        obj = Project().object("a")
        obj.effect("wave", apply="mesh")
        self.assertEqual(obj.at(0.3), {})
        self.assertEqual(obj.displace([[0, 0], [50, 5]], 0.25), [[0, 20], [50, 5]])

    def test_fades(self):
        self.close(self.one("spin", 0.5, fade_in=1)["rotation.z"], 45)
        self.close(self.one("spin", 1.5, duration=2, fade_out=1)["rotation.z"], 135)
        with self.assertRaises(TweenError):
            self.one("spin", 0, fade_out=1)


class Projects(Base):
    def test_every_preset_plays_and_round_trips(self):
        for name, preset in nt.BUILTIN_ANIMATIONS.items():
            for amount in (1, 2):
                with self.subTest(name=name, amount=amount):
                    project = Project()
                    obj = project.object("a", x=5)
                    obj.preset(name, at=1, duration=preset["duration"] * 2, amount=amount)
                    self.close(project.duration, 1 + preset["duration"] * 2)
                    self.assertEqual(Project.from_dict(json.loads(json.dumps(project.to_dict()))).frames(), project.frames())
                    if "out" not in name and "whip" not in name:  # arrives where the layer belongs
                        for channel, value in obj.at(99).items():
                            rest = 5 if channel == "position.x" else nt.CHANNELS[channel]
                            self.close(value % 360 if channel.startswith("rotation") else value, rest)

    def test_sequence_and_stagger(self):
        project = Project()
        a, b = project.object("a"), project.object("b")
        a.sequence([{"property": "x", "end": 100, "duration": 1}, {"property": "x", "end": 0, "duration": 1}], gap=0.5)
        self.assertEqual([i["at"] for i in a.items], [0, 1.5])
        project.stagger(["a", "b"], "pop_in", each=0.2)
        self.close(b.items[0]["at"], 0.2)
        with self.assertRaises(TweenError):
            b.sequence([{"type": "spin"}, {"type": "blink"}])
        self.assertEqual(len(b.items), 2)

    def test_apply_is_all_or_nothing(self):
        project = Project()
        project.apply([{"op": "object", "id": "a"}])
        with self.assertRaisesRegex(TweenError, "edit 2"):
            project.apply([{"op": "tween", "object": "a", "property": "x", "end": 1}, {"op": "save_preset", "object": "a", "name": "half"}, {"op": "effect", "object": "a", "type": "nope"}])
        self.assertEqual(project.objects["a"].items, [])
        self.assertNotIn("half", nt.presets().names("animation"))

    def test_presets(self):
        store = nt.presets()
        store.save("easing", "mine", "back.out(3)")
        self.assertEqual(easing("mine").to_dict(), easing("back.out(3)").to_dict())
        project = Project()
        project.object("a").preset("tada")
        project.object("b")
        project.apply([{"op": "save_preset", "object": "a", "name": "my_tada"}, {"op": "copy", "object": "a", "to": "b", "at": 2}])
        project.object("c").preset("my_tada")
        self.assertEqual(project.at(0.3)["a"], project.at(0.3)["c"])
        self.assertEqual(project.at(0.3)["a"], project.at(2.3)["b"])
        store.delete("easing", "mine")
        for name in ("quad", "easeOutBack", "ease-in", "../x", "", "spring_out"):
            with self.subTest(name=name), self.assertRaises(TweenError):
                store.save("easing", name, "linear")

    def test_frames(self):
        project = Project(fps=10)
        project.object("a").tween("x", 0, 1, duration=0.3, easing="linear")
        self.assertEqual([f["t"] for f in project.frames()], [0, 0.1, 0.2, 0.3])
        project.object("a").effect("spin")
        with self.assertRaisesRegex(TweenError, "end"):
            project.frames()
        nt.export_frames(project.frames(end=0.2), self.home / "f.csv")
        self.assertEqual((self.home / "f.csv").read_text().splitlines()[0], "t,object,position.x,rotation.z")


class Mcp(Base):
    def talk(self, *messages):
        out = io.StringIO()
        nt.serve_mcp([m if isinstance(m, str) else json.dumps({"jsonrpc": "2.0", **m}) for m in messages], out)
        return [json.loads(line) for line in out.getvalue().splitlines()]

    def call(self, name, **arguments):
        result = self.talk({"id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}})[0]["result"]
        text = result["content"][0]["text"]
        return text if result["isError"] else json.loads(text)

    def test_protocol(self):
        replies = self.talk({"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}}, {"method": "notifications/initialized"}, {"id": 2, "method": "nope"}, "{bad", {"id": 3, "method": "tools/list"})
        self.assertEqual(replies[0]["result"]["protocolVersion"], "2025-06-18")
        self.assertEqual([r.get("error", {}).get("code") for r in replies], [None, -32601, -32700, None])
        self.assertEqual({t["name"] for t in replies[-1]["result"]["tools"]}, set(nt.TOOLS))

    def test_agent_workflow(self):
        curve = self.call("tween_curve", easing="quint.out", edits=[{"op": "add_point", "x": 0.4, "y": 1.2}], save_as="my_curve")["curve"]
        self.assertEqual(self.call("tween_preview", easing=curve)["samples"], self.call("tween_preview", easing="my_curve")["samples"])
        state = self.call("tween_project", project="demo", ops=[{"op": "object", "id": "a"}, {"op": "tween", "object": "a", "property": "x", "start": 0, "end": 10, "easing": "my_curve"}])
        self.assertEqual(state["results"][1], {"id": "t1"})
        self.assertEqual(self.call("tween_render", project="demo", times=[1])["frames"][0]["objects"]["a"], {"position.x": 10})
        self.assertEqual(self.call("tween_render", project="demo", export="demo", format="csv")["frames"], 61)

    def test_help_examples_work(self):
        ops = [{"op": "object", "id": i} for i in ("a", "b", "other")]
        for op, example in nt.PROJECT_OPS_HELP.items():
            ops.append({"op": op, **example, **({"id": "t1"} if op == "remove" else {})})
        ops.sort(key=lambda o: o["op"] == "remove")
        self.assertIsInstance(self.call("tween_project", project="help", ops=ops), dict)

    def test_errors_are_readable(self):
        self.assertIn("unknown easing", self.call("tween_preview", easing="zzz"))
        self.assertIn("missing argument: easing", self.call("tween_preview"))
        self.assertIn("name may use", self.call("tween_project", project="../../etc/x"))
        self.assertIn("name may use", self.call("tween_project", project="a/b", ops=[]))
        self.assertIn("must be a list", self.call("tween_project", project="a", ops="x"))
        self.assertIn("no project", self.call("tween_render", project="ghost"))
        self.assertIn("unknown tool", self.call("rm"))


if __name__ == "__main__":
    unittest.main()
