#!/usr/bin/env python3
"""Neilz Tween: a headless, Alight Motion style tween engine for AI agents.

One file, standard library only, Python 3.9 or newer. There is no window: an
agent drives it through the Python API, the command line or MCP.

    MCP:     claude mcp add neilz-tween -- python /absolute/path/neilz_tween.py mcp
             codex mcp add neilz-tween -- python /absolute/path/neilz_tween.py mcp
    CLI:     python neilz_tween.py catalog [section]
             python neilz_tween.py preview "elastic.out(amplitude=1.3, period=0.4)"
             python neilz_tween.py call tween_project '{"project": "demo", "ops": [...]}'
    Python:  from neilz_tween import Project
             p = Project(fps=60)
             box = p.object("box", x=100)
             box.tween("position.x", 100, 600, duration=0.8, easing="back.out")
             box.effect("shake", at=0.8, duration=0.4, strength=18, fade_out=0.3)
             box.preset("pop_in", duration=0.5)
             box.at(0.4)      # {'position.x': ..., 'opacity': ..., ...}

Conventions
  Time is in seconds, frequency in Hz, angles in degrees, distance in pixels.
  Y points down and angles turn clockwise, as in Alight Motion.
  repeat = extra plays after the first one; -1 or "inf" means forever.
  ping_pong = every play goes there and back, so it lasts 2 * duration.
  An easing is a string ("quint.in_out", "easeOutBack", "cubic-bezier(.9,0,.1,1)",
  "steps(6, end)", any preset name) or a dict ({"type": "back", "overshoot": 3}).
  value = (last "replace" tween) * ("multiply" tweens) + ("add" tweens) + effects.

Saved presets, projects and exports live in ~/.neilz_tween, or in the folder
named by the NEILZ_TWEEN_HOME environment variable.

References: easings.net (formulas and Bezier equivalents), CSS Easing Level 1
(steps positions), guide.alightmotion.com (Oscillate, Spin, Blink, Pulse, Swing).
"""

from __future__ import annotations

import bisect
import copy
import csv
import json
import math
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable, Iterable, NamedTuple, Optional, Union

__version__ = "1.0.0"

INF = math.inf
TAU = math.tau
EPS = 1e-9
MODES = ("in", "out", "in_out", "out_in")


class TweenError(ValueError):
    """The request is invalid; the message says how to fix it."""


# ---------------------------------------------------------------- validation


class Param(NamedTuple):
    default: Any
    doc: str
    lo: float = -INF
    hi: float = INF
    kind: str = "number"  # number | integer | choice | other
    choices: tuple = ()

    def describe(self) -> dict:
        out: dict = {"default": self.default, "doc": self.doc}
        if self.lo > -INF:
            out["min"] = self.lo
        if self.hi < INF:
            out["max"] = self.hi
        if self.choices:
            out["choices"] = list(self.choices)
        return out


def _number(value: Any, name: str, lo: float = -INF, hi: float = INF) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not abs(value) <= 1e300:
        raise TweenError(f"{name} must be a finite number, got {value!r}")
    if not lo <= value <= hi:
        raise TweenError(f"{name} must be between {lo:g} and {hi:g}, got {value:g}")
    return value


def _flag(value: Any, name: str) -> bool:
    if not isinstance(value, bool):
        raise TweenError(f"{name} must be true or false, got {value!r}")
    return value


def _check_params(owner: str, spec: dict[str, Param], given: dict) -> dict:
    unknown = sorted(set(given) - set(spec))
    if unknown:
        raise TweenError(
            f"{owner} has no parameter {', '.join(map(repr, unknown))}; it accepts: {', '.join(spec) or 'none'}"
        )
    out = {}
    for name, param in spec.items():
        value = given.get(name, param.default)
        label = f"{owner}.{name}"
        if value is None and param.default is None:
            out[name] = None
        elif param.kind in ("number", "integer"):
            value = _number(value, label, param.lo, param.hi)
            if param.kind == "integer":
                if value != int(value):
                    raise TweenError(f"{label} must be a whole number, got {value}")
                value = int(value)
            out[name] = value
        elif param.kind == "choice":
            if value not in param.choices:
                raise TweenError(f"{label} must be one of {', '.join(map(str, param.choices))}, got {value!r}")
            out[name] = value
        else:
            out[name] = copy.deepcopy(value)
    return out


# --------------------------------------------------------------- seeded noise


def _random(seed: int, stream: int, cell: int) -> float:
    """Repeatable value in [-1, 1) on every platform (SplitMix64)."""
    mask = (1 << 64) - 1
    z = (seed * 0x9E3779B97F4A7C15 + stream * 0xD1B54A32D192ED03 + cell * 0x94D049BB133111EB) & mask
    z = (z + 0x9E3779B97F4A7C15) & mask
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & mask
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & mask
    return (z ^ (z >> 31)) / (1 << 63) - 1.0


def _noise(seed: int, stream: int, x: float, smoothness: float) -> float:
    """Value noise. Smoothness 0 jumps between values, 1 glides all the time."""
    cell = math.floor(x + EPS)
    here = _random(seed, stream, cell)
    if smoothness <= 0:
        return here
    if cell <= 0:
        here = 0.0  # smooth noise starts at rest instead of popping
    f = max(0.0, (x - cell - (1 - smoothness)) / smoothness)
    f = min(f, 1.0)
    return here + (_random(seed, stream, cell + 1) - here) * f * f * (3 - 2 * f)


# -------------------------------------------------------------- cubic Bezier


def _bezier(t: float, a: float, b: float, c: float, d: float) -> float:
    m = 1 - t
    return m * m * m * a + 3 * m * m * t * b + 3 * m * t * t * c + t * t * t * d


def _solve_bezier(x: float, x1: float, x2: float) -> float:
    """Bezier parameter whose X is `x`, for X going 0 -> x1 -> x2 -> 1."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    t = x
    for _ in range(8):  # Newton
        err = _bezier(t, 0, x1, x2, 1) - x
        if abs(err) < 1e-12:
            return t
        slope = 3 * ((1 - t) ** 2 * x1 + 2 * (1 - t) * t * (x2 - x1) + t * t * (1 - x2))
        if abs(slope) < 1e-7:
            break
        t -= err / slope
        if not 0 <= t <= 1:
            break
    lo, hi = 0.0, 1.0
    for _ in range(60):  # bisection always converges because X never goes back
        t = (lo + hi) / 2
        if _bezier(t, 0, x1, x2, 1) < x:
            lo = t
        else:
            hi = t
    return (lo + hi) / 2


# ------------------------------------------------------------ spring physics


def spring_offset(t: float, displacement: float, velocity: float, mass: float, stiffness: float, damping: float) -> float:
    """Distance from rest after t seconds of a damped spring."""
    w = math.sqrt(stiffness / mass)
    z = damping / (2 * math.sqrt(stiffness * mass))
    if abs(z - 1) < 1e-6:
        return (displacement + (velocity + w * displacement) * t) * math.exp(-w * t)
    if z < 1:
        wd = w * math.sqrt(1 - z * z)
        b = (velocity + z * w * displacement) / wd
        return math.exp(-z * w * t) * (displacement * math.cos(wd * t) + b * math.sin(wd * t))
    root = w * math.sqrt(z * z - 1)
    r1, r2 = -z * w + root, -z * w - root
    c2 = (velocity - r1 * displacement) / (r2 - r1)
    return (displacement - c2) * math.exp(r1 * t) + c2 * math.exp(r2 * t)


def spring_duration(
    mass: float = 1, stiffness: float = 100, damping: float = 10, velocity: float = 0, displacement: float = 1, tolerance: float = 0.001
) -> float:
    """Seconds until the spring stays within `tolerance` of rest; inf without damping."""
    if damping <= 0:
        return INF
    w = math.sqrt(stiffness / mass)
    z = damping / (2 * math.sqrt(stiffness * mass))
    if abs(z - 1) < 1e-6:
        a, b = abs(displacement), abs(velocity + w * displacement)
        envelope = lambda t: (a + b * t) * math.exp(-w * t)
    elif z < 1:
        wd = w * math.sqrt(1 - z * z)
        size = math.hypot(displacement, (velocity + z * w * displacement) / wd)
        envelope = lambda t: size * math.exp(-z * w * t)
    else:
        root = w * math.sqrt(z * z - 1)
        r1, r2 = -z * w + root, -z * w - root
        c2 = (velocity - r1 * displacement) / (r2 - r1)
        envelope = lambda t: abs(displacement - c2) * math.exp(r1 * t) + abs(c2) * math.exp(r2 * t)
    lo, hi = 0.0, 1 / w
    while envelope(hi) >= tolerance:
        lo, hi = hi, hi * 2
    for _ in range(50):
        mid = (lo + hi) / 2
        if envelope(mid) >= tolerance:
            lo = mid
        else:
            hi = mid
    return hi


# ------------------------------------------------------------- easing shapes
#
# Every builder returns the "in" shape: a function on [0, 1]. The other modes
# are derived from it in Easing. `half` is True for in_out, where easings.net
# widens Back and Elastic so that the visible overshoot stays the same.

Shape = Callable[[float], float]


def _power(exponent: float) -> Shape:
    return lambda t: t**exponent


def _expo(p: dict, half: bool) -> Shape:
    k = p["coefficient"]
    if k < 1e-6:
        return lambda t: t
    floor = 2.0**-k  # normalised, so there is no jump at t = 0
    return lambda t: (2 ** (k * (t - 1)) - floor) / (1 - floor)


def _back(p: dict, half: bool) -> Shape:
    s = p["overshoot"] * (1.525 if half else 1)
    return lambda t: t * t * ((s + 1) * t - s)


def _elastic(p: dict, half: bool) -> Shape:
    amp, decay = p["amplitude"], p["decay"]
    period = _elastic_period(p) * (1.5 if half else 1)
    w = TAU / period
    shift = math.asin(1 / amp) if amp >= 1 else 0.0
    floor = 2.0**-decay

    def shape(t: float) -> float:
        u = 1 - t  # time since release
        env = 1 - u if decay < 1e-6 else (2 ** (-decay * u) - floor) / (1 - floor)
        if amp >= 1:
            return -amp * env * math.sin(w * u - shift)
        # Below 1 only the overshoot shrinks; the first swing blends into a plain stop.
        settle = (1 - amp) * (1 - math.sin(w * u)) if u < period / 4 else 0.0
        return env * (amp * math.cos(w * u) + settle)

    return shape


def _elastic_period(p: dict) -> float:
    period, frequency = p["period"], p["frequency"]
    if frequency is None:
        return 0.3 if period is None else period
    if period is not None and abs(period * frequency - 1) > 1e-6:
        raise TweenError("elastic: period and frequency describe the same thing (period = 1 / frequency); pass only one")
    return 1 / frequency


def _bounce(p: dict, half: bool) -> Shape:
    heights = [p["height"] * (1 - p["decay"]) ** i for i in range(p["bounces"])]
    hang = [2 * math.sqrt(h / p["gravity"]) for h in heights]
    fall = 1 / (1 + sum(hang))
    arcs, start = [], fall
    for h, width in zip(heights, hang):
        arcs.append((start, start + width * fall, h))
        start += width * fall

    def shape(t: float) -> float:
        u = 1 - t
        if u <= fall:
            return 1 - (u / fall) ** 2
        for a, b, h in arcs:
            if u < b:
                return h * (1 - ((2 * u - a - b) / (b - a)) ** 2)
        return 0.0

    return shape


def _steps(p: dict, half: bool) -> Shape:
    n, position = p["count"], p["position"]
    if isinstance(position, str):
        if position not in ("start", "end", "none", "both"):
            raise TweenError("steps.position must be start, end, none, both or a number from 0 (end) to 1 (start)")
        if position == "none" and n < 2:
            raise TweenError("steps with position 'none' needs count >= 2")
    else:
        _number(position, "steps.position", 0, 1)
    shift = {"start": 1, "end": 0, "none": 0, "both": 1}.get(position, position)
    levels = {"none": n - 1, "both": n + 1}.get(position, n)
    return lambda t: 1.0 if t >= 1 else min(math.floor(t * n + shift + EPS), levels) / levels


def _elastic_steps(p: dict, half: bool) -> Shape:
    n = p["count"]
    local = _elastic({**p, "frequency": None}, False)

    def shape(t: float) -> float:
        i = min(math.floor(t * n + EPS), n - 1)
        return (i + 1 - local(1 - min(max(t * n - i, 0), 1))) / n

    return shape


def _cyclic(p: dict, half: bool) -> Shape:
    turns = 2 * p["cycles"] - 1  # odd, so the last pass ends on the end value
    if p["wave"] == "sine":
        return lambda t: (1 - math.cos(math.pi * turns * t)) / 2
    return lambda t: 1 - abs((turns * t) % 2 - 1)


def _random_shape(p: dict, half: bool) -> Shape:
    def shape(t: float) -> float:
        noise = _noise(p["seed"], 0, 1 + t * p["frequency"], p["smoothness"])
        return t + p["intensity"] * noise * 4 * t * (1 - t)

    return shape


def _spring_shape(p: dict, half: bool) -> Shape:
    total = spring_duration(**p)
    end = 1 - spring_offset(total, 1, -p["velocity"], p["mass"], p["stiffness"], p["damping"])

    def shape(t: float) -> float:  # the "in" shape is the mirrored spring
        u = 1 - t
        y = 1 - spring_offset(u * total, 1, -p["velocity"], p["mass"], p["stiffness"], p["damping"])
        return 1 - (y + (1 - end) * u)

    return shape


def _bezier_shape(p: dict, half: bool) -> Shape:
    return lambda t: _bezier(_solve_bezier(t, p["x1"], p["x2"]), 0, p["y1"], p["y2"], 1)


def _curve_shape(p: dict, half: bool) -> Shape:
    return Curve(p["points"]).value


def _parts(name: str, value: Any) -> list:
    if not isinstance(value, (list, tuple)) or not value:
        raise TweenError(f'{name}.parts must be a list such as [{{"easing": "quad.in", "weight": 1}}, ...]')
    out = []
    for part in value:
        part = dict(part) if isinstance(part, dict) and "easing" in part else {"easing": part}
        extra = set(part) - ({"easing", "weight", "to"} if name == "chain" else {"easing", "weight"})
        if extra:
            raise TweenError(f"{name} part has unknown field {', '.join(map(repr, sorted(extra)))}")
        out.append((easing(part["easing"]), _number(part.get("weight", 1), f"{name} weight", 0), part.get("to")))
    if sum(w for _, w, _ in out) <= 0:
        raise TweenError(f"{name}: at least one weight must be above 0")
    return out


def _chain(p: dict, half: bool) -> Shape:
    parts = [part for part in _parts("chain", p["parts"]) if part[1] > 0]
    total = sum(w for _, w, _ in parts)
    pieces, time, level = [], 0.0, 0.0
    for i, (ease, weight, to) in enumerate(parts):
        stop = 1.0 if i == len(parts) - 1 else time + weight / total
        target = stop if to is None else _number(to, "chain to")
        pieces.append((time, stop, level, target, ease))
        time, level = stop, target

    def shape(t: float) -> float:
        for a, b, y0, y1, ease in pieces:
            if t < b or b >= 1:
                return y0 + (y1 - y0) * ease((t - a) / (b - a))
        raise AssertionError("unreachable")

    return shape


def _mix(p: dict, half: bool) -> Shape:
    parts = _parts("mix", p["parts"])
    total = sum(w for _, w, _ in parts)
    return lambda t: sum(ease(t) * w for ease, w, _ in parts) / total


class Kind(NamedTuple):
    build: Callable[[dict, bool], Shape]
    mode: str
    doc: str
    params: dict[str, Param] = {}


_ELASTIC = {
    "amplitude": Param(1, "overshoot size; 1 is standard, below 1 damps the overshoot, above 1 exaggerates it", 0, 100),
    "period": Param(None, "length of one swing as a share of the duration (0.3 when omitted)", 0.01, 10),
    "frequency": Param(None, "swings per duration, same as 1 / period; pass only one of the two", 0.1, 100),
    "decay": Param(10, "how fast the swings die out; 0 fades them linearly", 0, 100),
}

EASINGS: dict[str, Kind] = {
    "linear": Kind(lambda p, h: lambda t: t, "in", "constant speed"),
    "sine": Kind(lambda p, h: lambda t: 1 - math.cos(t * math.pi / 2), "out", "gentle"),
    "quad": Kind(lambda p, h: _power(2), "out", "power of 2"),
    "cubic": Kind(lambda p, h: _power(3), "out", "power of 3"),
    "quart": Kind(lambda p, h: _power(4), "out", "power of 4"),
    "quint": Kind(lambda p, h: _power(5), "out", "power of 5"),
    "power": Kind(lambda p, h: _power(p["exponent"]), "out", "any power", {"exponent": Param(2, "1 is linear, higher is sharper", 0.01, 100)}),
    "expo": Kind(_expo, "out", "exponential", {"coefficient": Param(10, "0 is linear, 10 is standard, higher is sharper", 0, 100)}),
    "circ": Kind(lambda p, h: lambda t: 1 - math.sqrt(max(0.0, 1 - t * t)), "out", "quarter circle"),
    "back": Kind(_back, "out", "goes past the target and returns", {"overshoot": Param(1.70158, "0 has none, 1.70158 is about 10%", 0, 100)}),
    "elastic": Kind(_elastic, "out", "rubber band", _ELASTIC),
    "bounce": Kind(
        _bounce,
        "out",
        "falls and bounces",
        {
            "bounces": Param(3, "number of rebounds", 0, 50, "integer"),
            "height": Param(0.25, "height of the first rebound as a share of the fall", 0, 1),
            "gravity": Param(1, "pull during the rebounds relative to the first fall; higher is snappier, lower floats", 0.01, 100),
            "decay": Param(0.75, "share of height lost on every following rebound", 0, 1),
        },
    ),
    "steps": Kind(
        _steps,
        "in",
        "jumps between levels",
        {
            "count": Param(5, "number of steps", 1, 10000, "integer"),
            "position": Param("end", "when it switches: start, end, none, both (as in CSS), or a number from 0 (end) to 1 (start)", kind="other"),
        },
    ),
    "bezier": Kind(
        _bezier_shape,
        "in",
        "custom cubic Bezier; Y may leave 0..1",
        {
            "x1": Param(0.25, "first handle X", 0, 1),
            "y1": Param(0.1, "first handle Y"),
            "x2": Param(0.25, "second handle X", 0, 1),
            "y2": Param(1, "second handle Y"),
        },
    ),
    "curve": Kind(_curve_shape, "in", "graph with any number of points and handles, see tween_curve", {"points": Param(None, "list of points", kind="other")}),
    "spring": Kind(
        _spring_shape,
        "out",
        'real spring; use duration "auto" for its natural length',
        {
            "mass": Param(1, "heavier is slower", 0.001, 10000),
            "stiffness": Param(100, "higher is faster", 0.001, 1e6),
            "damping": Param(10, "resistance; lower wobbles longer", 0.01, 1e5),
            "velocity": Param(0, "initial speed towards the target, in full distances per second", -1000, 1000),
        },
    ),
    "elastic_steps": Kind(
        _elastic_steps,
        "in",
        "steps with an elastic settle on each one",
        {"count": Param(4, "number of steps", 1, 1000, "integer"), **{k: v for k, v in _ELASTIC.items() if k != "frequency"}},
    ),
    "cyclic": Kind(
        _cyclic,
        "in",
        "goes to the end and back several times, then stops at the end",
        {"cycles": Param(3, "how many times the end is reached", 1, 1000, "integer"), "wave": Param("sine", "motion type", kind="choice", choices=("sine", "triangle"))},
    ),
    "random": Kind(
        _random_shape,
        "in",
        "wanders on the way to the end",
        {
            "intensity": Param(0.3, "how far it wanders", 0, 100),
            "frequency": Param(8, "direction changes per duration", 0.1, 1000),
            "smoothness": Param(1, "0 jumps, 1 glides", 0, 1),
            "seed": Param(1, "same seed, same motion", kind="integer"),
        },
    ),
    "chain": Kind(
        _chain, "in", "easings one after another", {"parts": Param(None, "[{easing, weight: share of time, to: level reached}]", kind="other")}
    ),
    "mix": Kind(_mix, "in", "weighted average of easings", {"parts": Param(None, "[{easing, weight}]", kind="other")}),
}

# Bezier equivalents published on easings.net, for editors that only take handles.
BEZIER_EQUIVALENTS: dict[str, tuple] = {
    "sine.in": (0.12, 0, 0.39, 0), "sine.out": (0.61, 1, 0.88, 1), "sine.in_out": (0.37, 0, 0.63, 1),
    "quad.in": (0.11, 0, 0.5, 0), "quad.out": (0.5, 1, 0.89, 1), "quad.in_out": (0.45, 0, 0.55, 1),
    "cubic.in": (0.32, 0, 0.67, 0), "cubic.out": (0.33, 1, 0.68, 1), "cubic.in_out": (0.65, 0, 0.35, 1),
    "quart.in": (0.5, 0, 0.75, 0), "quart.out": (0.25, 1, 0.5, 1), "quart.in_out": (0.76, 0, 0.24, 1),
    "quint.in": (0.64, 0, 0.78, 0), "quint.out": (0.22, 1, 0.36, 1), "quint.in_out": (0.83, 0, 0.17, 1),
    "expo.in": (0.7, 0, 0.84, 0), "expo.out": (0.16, 1, 0.3, 1), "expo.in_out": (0.87, 0, 0.13, 1),
    "circ.in": (0.55, 0, 1, 0.45), "circ.out": (0, 0.55, 0.45, 1), "circ.in_out": (0.85, 0, 0.15, 1),
    "back.in": (0.36, 0, 0.66, -0.56), "back.out": (0.34, 1.56, 0.64, 1), "back.in_out": (0.68, -0.6, 0.32, 1.6),
}


class Easing:
    """A callable easing curve: progress 0..1 in, eased progress out."""

    def __init__(self, type: str, mode: Optional[str] = None, **params: Any):
        kind = EASINGS.get(type) if isinstance(type, str) else None
        if kind is None:
            raise TweenError(f"unknown easing type {type!r}; types: {', '.join(EASINGS)}")
        mode = kind.mode if mode is None else str(mode).lower().replace("-", "_")
        if mode not in MODES:
            raise TweenError(f"easing mode must be one of {', '.join(MODES)}, got {mode!r}")
        self.type, self.mode = type, mode
        self.params = _check_params(type, kind.params, params)
        if type == "curve":
            self.params["points"] = Curve(self.params["points"]).points
        elif type in ("chain", "mix"):  # store parts expanded, so the easing is self-contained
            self.params["parts"] = [
                {"easing": e.to_dict(), "weight": w, **({} if to is None else {"to": to})} for e, w, to in _parts(type, self.params["parts"])
            ]
        self._shape = kind.build(self.params, mode == "in_out")

    def __call__(self, t: float) -> float:
        f, t = self._shape, min(max(t, 0.0), 1.0)
        if self.mode == "in":
            return f(t)
        if self.mode == "out":
            return 1 - f(1 - t)
        if self.mode == "in_out":
            return f(2 * t) / 2 if t < 0.5 else 1 - f(2 - 2 * t) / 2
        return (1 - f(1 - 2 * t)) / 2 if t < 0.5 else (1 + f(2 * t - 1)) / 2

    def to_dict(self) -> dict:
        given = {k: copy.deepcopy(v) for k, v in self.params.items() if v is not None}
        return {"type": self.type, "mode": self.mode, **given}

    def bezier(self) -> Optional[tuple]:
        """X1, Y1, X2, Y2 of the closest cubic Bezier, when one exists."""
        p = self.params
        if self.type == "bezier" and self.mode == "in":
            return p["x1"], p["y1"], p["x2"], p["y2"]
        if self.type == "linear":
            return 0, 0, 1, 1
        standard = all(p[k] == v.default for k, v in EASINGS[self.type].params.items())
        return BEZIER_EQUIVALENTS.get(f"{self.type}.{self.mode}") if standard else None

    def __repr__(self) -> str:
        return f"Easing({self.to_dict()!r})"


EasingLike = Union[str, dict, Easing, "Curve"]

_NAME = re.compile(r"([a-z][a-z0-9_]*?)(?:[._ ](in_out|out_in|in|out))?")
_CSS_NAME = re.compile(r"ease(InOut|OutIn|In|Out)([A-Z][a-z]+)")
_CSS_MODES = {"In": "in", "Out": "out", "InOut": "in_out", "OutIn": "out_in"}


def easing(spec: EasingLike) -> Easing:
    """Build an easing from a name, "name.mode(param=value)", CSS text, dict or Curve."""
    if isinstance(spec, Easing):
        return spec
    if isinstance(spec, Curve):
        return Easing("curve", points=spec.points)
    if isinstance(spec, dict):
        fields = dict(spec)
        name = fields.pop("type", None)
        if isinstance(name, str) and name not in EASINGS:  # {"type": "easeOutBack", "overshoot": 3}
            base = easing(name).to_dict()
            return Easing(**{**base, **fields})
        return Easing(name, fields.pop("mode", None), **fields)
    if not isinstance(spec, str):
        raise TweenError(f"easing must be text or an object, got {spec!r}")

    text = spec.strip()
    css = _CSS_NAME.fullmatch(text)
    if css:
        text = f"{css[2]}.{_CSS_MODES[css[1]]}"
    head, bracket, tail = text.partition("(")
    head = head.strip().lower().replace("-", "_")
    match = _NAME.fullmatch("bezier" if head == "cubic_bezier" else head)
    if not match or match[1] not in EASINGS:
        preset = presets().easing(text)
        if preset is None:
            raise TweenError(f"unknown easing {spec!r}; types: {', '.join(EASINGS)}; presets: {', '.join(presets().names('easing'))}")
        return easing(preset)
    if bracket and not tail.endswith(")"):
        raise TweenError(f"{spec!r}: closing bracket is missing")
    params: dict = {}
    names = list(EASINGS[match[1]].params)
    for i, arg in enumerate(a for a in tail[:-1].split(",") if a.strip()):
        key, found, raw = arg.partition("=")
        if not found:
            if i >= len(names):
                raise TweenError(f"{spec!r}: too many values, {match[1]} accepts {', '.join(names) or 'none'}")
            key, raw = names[i], arg
        raw = raw.strip().strip("'\"")
        try:
            params[key.strip()] = float(raw) if re.search(r"[.eE]", raw) else int(raw)
        except ValueError:
            params[key.strip()] = re.sub(r"^jump-", "", raw)
    return Easing(match[1], match[2], **params)


def preview(spec: EasingLike, samples: int = 11, width: int = 56, height: int = 14) -> dict:
    """Text preview of a curve: samples, key facts and an ASCII graph."""
    samples = int(_number(samples, "samples", 2, 1001))
    ease = easing(spec)
    n = 1000
    ys = [ease(i / n) for i in range(n + 1)]
    lo, hi = min(ys), max(ys)
    speed = [abs(ys[i + 1] - ys[i]) * n for i in range(n)]
    fastest = max(range(n), key=speed.__getitem__)
    settled = next((i for i in range(n, -1, -1) if abs(ys[i] - ys[-1]) > 0.01), -1) + 1
    bottom, top = min(lo, 0.0), max(hi, 1.0)
    rows = [[" "] * width for _ in range(height)]

    def row(y: float) -> int:
        return round((top - y) / (top - bottom) * (height - 1))

    for level in (0.0, 1.0):
        rows[row(level)] = ["."] * width
    for col in range(width):
        rows[row(ease(col / (width - 1)))][col] = "#"
    labels = {row(0.0): "0", row(1.0): "1"}
    out = {
        "easing": ease.to_dict(),
        "samples": [[round(i / (samples - 1), 4), round(ease(i / (samples - 1)), 5)] for i in range(samples)],
        "min": round(lo, 5),
        "max": round(hi, 5),
        "overshoot": round(max(0.0, hi - 1), 5),
        "undershoot": round(max(0.0, -lo), 5),
        "monotonic": all(ys[i + 1] >= ys[i] - 1e-9 for i in range(n)),
        "peak_speed": {"at": round((fastest + 0.5) / n, 3), "times_linear": round(speed[fastest], 3)},
        "settled_at": settled / n,
        "bezier": list(ease.bezier()) if ease.bezier() else None,
        "graph": "\n".join(f"{labels.get(i, ' ')} |{''.join(r).rstrip()}" for i, r in enumerate(rows)),
    }
    if ease.type == "spring":
        out["natural_duration"] = round(spring_duration(**ease.params), 4)
    return out


# ------------------------------------------------------------- graph editing


class Curve:
    """Editable easing graph: points with Bezier handles, all in 0..1 time.

    A point is {"x", "y", "in": [dx, dy], "out": [dx, dy]}; handles are stored
    relative to their point, so they travel with it. The first and last points
    stay at x = 0 and x = 1. Y is free, so curves may overshoot.
    """

    GAP = 1e-4

    def __init__(self, points: Optional[list] = None):
        if points is None:
            points = [{"x": 0, "y": 0, "out": [1 / 3, 1 / 3]}, {"x": 1, "y": 1, "in": [-1 / 3, -1 / 3]}]
        if not isinstance(points, (list, tuple)) or len(points) < 2:
            raise TweenError("a curve needs a list of at least two points")
        self.points = [self._point(p) for p in points]
        xs = [p["x"] for p in self.points]
        if xs[0] != 0 or xs[-1] != 1:
            raise TweenError("the first curve point must be at x = 0 and the last at x = 1")
        if any(b - a < self.GAP for a, b in zip(xs, xs[1:])):
            raise TweenError(f"curve points must be sorted by x and at least {self.GAP} apart")
        self._fit_handles()

    @staticmethod
    def _point(p: Any) -> dict:
        if not isinstance(p, dict) or "x" not in p or "y" not in p or set(p) - {"x", "y", "in", "out"}:
            raise TweenError('a curve point looks like {"x": 0.5, "y": 0.8, "in": [-0.1, 0], "out": [0.1, 0]}')
        out = {"x": _number(p["x"], "point x", 0, 1), "y": _number(p["y"], "point y")}
        for side in ("in", "out"):
            handle = p.get(side, (0, 0))
            if not isinstance(handle, (list, tuple)) or len(handle) != 2:
                raise TweenError(f'handle "{side}" must be [dx, dy]')
            out[side] = [_number(v, f"handle {side}") for v in handle]
        return out

    def _fit_handles(self) -> None:
        """Keep handle X inside its segment, so time never runs backwards."""
        for a, b in zip(self.points, self.points[1:]):
            gap = b["x"] - a["x"]
            a["out"][0] = min(max(a["out"][0], 0), gap)
            b["in"][0] = min(max(b["in"][0], -gap), 0)
        self.points[0]["in"] = [0, 0]
        self.points[-1]["out"] = [0, 0]

    @classmethod
    def from_easing(cls, spec: EasingLike, tolerance: float = 0.002, max_points: int = 65) -> "Curve":
        """Turn any easing into editable points. Exact for bezier and curve types."""
        ease = easing(spec)
        if ease.mode == "in" and ease.type == "curve":
            return cls(ease.params["points"])
        if ease.mode == "in" and ease.type in ("bezier", "linear"):
            x1, y1, x2, y2 = ease.bezier() if ease.type == "bezier" else (1 / 3, 1 / 3, 2 / 3, 2 / 3)
            return cls([{"x": 0, "y": 0, "out": [x1, y1]}, {"x": 1, "y": 1, "in": [x2 - 1, y2 - 1]}])
        if ease.mode == "out" and ease.type in ("curve", "bezier", "linear"):
            return cls.from_easing({**ease.to_dict(), "mode": "in"}).reverse()
        h = 1e-5

        def piece(a: float, b: float) -> tuple:
            third = (b - a) / 3
            return ease(a), (ease(a + h) - ease(a)) / h * third, (ease(b - h) - ease(b)) / h * third, ease(b)

        def error(a: float, b: float) -> float:
            y0, d0, d1, y1 = piece(a, b)
            return max(abs(_bezier(k / 16, y0, y0 + d0, y1 + d1, y1) - ease(a + (b - a) * k / 16)) for k in range(1, 16))

        spans = [(error(a, b), a, b) for a, b in ((0.0, 0.5), (0.5, 1.0))]
        while len(spans) < max_points - 1:
            worst = max(spans)
            if worst[0] <= tolerance or worst[2] - worst[1] < 4 * cls.GAP:
                break
            spans.remove(worst)
            mid = (worst[1] + worst[2]) / 2
            spans += [(error(worst[1], mid), worst[1], mid), (error(mid, worst[2]), mid, worst[2])]
        spans.sort(key=lambda s: s[1])
        points = [{"x": a, "y": ease(a), "in": [0, 0], "out": [0, 0]} for _, a, _ in spans]
        points.append({"x": 1.0, "y": ease(1.0), "in": [0, 0], "out": [0, 0]})
        for i, (_, a, b) in enumerate(spans):
            _, d0, d1, _ = piece(a, b)
            points[i]["out"] = [(b - a) / 3, d0]
            points[i + 1]["in"] = [(a - b) / 3, d1]
        return cls(points)

    def value(self, x: float) -> float:
        xs = [p["x"] for p in self.points]
        i = min(max(bisect.bisect_right(xs, x) - 1, 0), len(xs) - 2)
        a, b = self.points[i], self.points[i + 1]
        gap = b["x"] - a["x"]
        t = _solve_bezier((x - a["x"]) / gap, a["out"][0] / gap, 1 + b["in"][0] / gap)
        return _bezier(t, a["y"], a["y"] + a["out"][1], b["y"] + b["in"][1], b["y"])

    __call__ = value

    def _index(self, index: Any) -> int:
        n = len(self.points)
        if isinstance(index, bool) or not isinstance(index, int) or not -n <= index < n:
            raise TweenError(f"point index must be from 0 to {n - 1}, got {index!r}")
        return index % n

    def add_point(self, x: float, y: Optional[float] = None) -> int:
        """Split the curve at x without changing its shape; then drag to y if given."""
        _number(x, "x", 0, 1)
        xs = [p["x"] for p in self.points]
        i = bisect.bisect_right(xs, x)
        if min(abs(x - v) for v in xs) < self.GAP:
            raise TweenError(f"there is already a point at x = {x:g}")
        a, b = self.points[i - 1], self.points[i]
        gap = b["x"] - a["x"]
        t = _solve_bezier((x - a["x"]) / gap, a["out"][0] / gap, 1 + b["in"][0] / gap)
        lerp = lambda p, q: [p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t]
        p0, p3 = [a["x"], a["y"]], [b["x"], b["y"]]
        p1, p2 = [p0[0] + a["out"][0], p0[1] + a["out"][1]], [p3[0] + b["in"][0], p3[1] + b["in"][1]]
        q0, q1, q2 = lerp(p0, p1), lerp(p1, p2), lerp(p2, p3)
        r0, r1 = lerp(q0, q1), lerp(q1, q2)
        s = lerp(r0, r1)
        a["out"] = [q0[0] - p0[0], q0[1] - p0[1]]
        b["in"] = [q2[0] - p3[0], q2[1] - p3[1]]
        self.points.insert(i, {"x": x, "y": s[1], "in": [r0[0] - s[0], r0[1] - s[1]], "out": [r1[0] - s[0], r1[1] - s[1]]})
        self._fit_handles()
        if y is not None:
            self.points[i]["y"] = _number(y, "y")
        return i

    def move_point(self, index: int, x: Optional[float] = None, y: Optional[float] = None) -> "Curve":
        i = self._index(index)
        p = self.points[i]
        if x is not None:
            lo = hi = p["x"]
            if 0 < i < len(self.points) - 1:
                lo, hi = self.points[i - 1]["x"] + self.GAP, self.points[i + 1]["x"] - self.GAP
            x = _number(x, f"x of point {i}", lo, hi)
        if y is not None:
            p["y"] = _number(y, "y")
        if x is not None:
            p["x"] = x
        self._fit_handles()
        return self

    def set_handle(self, index: int, side: str, x: float, y: float, mirror: bool = False) -> "Curve":
        """Drag a handle to graph position (x, y). mirror keeps the point smooth."""
        i, last = self._index(index), len(self.points) - 1
        if side not in ("in", "out") or (i == 0 and side == "in") or (i == last and side == "out"):
            raise TweenError('side must be "in" (left) or "out" (right); the first point has only "out", the last only "in"')
        p = self.points[i]
        lo, hi = (self.points[i - 1]["x"], p["x"]) if side == "in" else (p["x"], self.points[i + 1]["x"])
        dx, dy = _number(x, f"{side} handle x", lo, hi) - p["x"], _number(y, "handle y") - p["y"]
        p[side] = [dx, dy]
        if _flag(mirror, "mirror") and 0 < i < last:
            p["out" if side == "in" else "in"] = [-dx, -dy]
        self._fit_handles()
        return self

    def smooth_point(self, index: int) -> "Curve":
        """Aim both handles along the line between the neighbours."""
        i = self._index(index)
        if not 0 < i < len(self.points) - 1:
            raise TweenError("only points between the first and the last can be smoothed")
        a, p, b = self.points[i - 1 : i + 2]
        slope = (b["y"] - a["y"]) / (b["x"] - a["x"])
        left, right = (p["x"] - a["x"]) / 3, (b["x"] - p["x"]) / 3
        p["in"], p["out"] = [-left, -left * slope], [right, right * slope]
        return self

    def remove_point(self, index: int) -> "Curve":
        i = self._index(index)
        if not 0 < i < len(self.points) - 1:
            raise TweenError("the first and last points cannot be removed")
        del self.points[i]
        self._fit_handles()
        return self

    def reverse(self) -> "Curve":
        """Mirror in time and value: ease-in becomes ease-out."""
        flip = lambda h: [-h[0], -h[1]]
        self.points = [{"x": 1 - p["x"], "y": 1 - p["y"], "in": flip(p["out"]), "out": flip(p["in"])} for p in reversed(self.points)]
        return self

    def copy(self) -> "Curve":
        return Curve(self.points)

    EDITS = {
        "add_point": add_point,
        "move_point": move_point,
        "set_handle": set_handle,
        "smooth_point": smooth_point,
        "remove_point": remove_point,
        "reverse": reverse,
    }

    def edit(self, ops: Iterable[dict]) -> "Curve":
        """Apply edits such as {"op": "move_point", "index": 1, "y": 1.2}; all or nothing."""
        draft = self.copy()
        for n, op in enumerate(ops):
            _run_op(draft, self.EDITS, op, n)
        self.points = draft.points
        return self


def _run_op(target: Any, table: dict[str, Callable], op: Any, n: int) -> Any:
    """Run {"op": name, **arguments}, turning any misuse into a readable error."""
    if not isinstance(op, dict) or op.get("op") not in table:
        raise TweenError(f"edit {n}: op must be one of {', '.join(table)}, got {op!r}")
    args = {k: v for k, v in op.items() if k != "op"}
    try:
        return table[op["op"]](target, **args)
    except TweenError as error:
        raise TweenError(f"edit {n} ({op['op']}): {error}") from None
    except TypeError as error:
        raise TweenError(f"edit {n} ({op['op']}): {re.sub(r'^[^ ]+ ', '', str(error))}") from None


# -------------------------------------------------------------- object values

CHANNELS: dict[str, Any] = {
    **{f"position.{a}": 0 for a in "xyz"},
    **{f"rotation.{a}": 0 for a in "xyz"},
    **{f"scale.{a}": 1 for a in "xyz"},
    "opacity": 1,
    "color": "#ffffff",
    "skew.x": 0,
    "skew.y": 0,
    "bend": 0,
    "twist": 0,
    "squeeze": 0,
}
ALIASES = {"x": "position.x", "y": "position.y", "z": "position.z", "angle": "rotation.z", "alpha": "opacity"}
GROUPS = {"position": "xyz", "rotation": "xyz", "scale": "xyz", "skew": "xy"}


def _channels(prop: Any, value: Any) -> dict[str, Any]:
    """Expand a property and its value to single channels, e.g. scale 2 -> scale.x/y/z."""
    if not isinstance(prop, str) or not re.fullmatch(r"[A-Za-z_][\w\-]*(\.[\w\-]+)*", prop):
        raise TweenError(f"invalid property name {prop!r}")
    prop = ALIASES.get(prop, prop)
    if prop not in GROUPS:
        return {prop: value}
    axes = GROUPS[prop]
    if value is None:
        return {f"{prop}.{a}": None for a in ("z" if prop == "rotation" else axes)}
    if isinstance(value, (list, tuple)):
        if not 2 <= len(value) <= len(axes):
            raise TweenError(f"{prop} takes {' or '.join(str(n) for n in range(2, len(axes) + 1))} numbers")
        return {f"{prop}.{a}": v for a, v in zip(axes, value)}
    if prop == "scale":
        return {f"scale.{a}": value for a in axes}
    if prop == "rotation":
        return {"rotation.z": value}
    raise TweenError(f"{prop} needs a list such as [0, 100], or use {prop}.x")


def _color(value: Any) -> Optional[tuple]:
    if not isinstance(value, str):
        return None
    text = value.lstrip("#")
    if len(text) in (3, 4):
        text = "".join(c * 2 for c in text)
    if not value.startswith("#") or not re.fullmatch(r"[0-9a-fA-F]{6}([0-9a-fA-F]{2})?", text):
        raise TweenError(f"color must look like #ff8800 or #ff8800cc, got {value!r}")
    return tuple(int(text[i : i + 2], 16) for i in range(0, len(text), 2))


def _check_value(channel: str, value: Any) -> Any:
    if isinstance(value, str):
        _color(value)
        return value
    if channel == "color":
        raise TweenError(f"color must look like #ff8800, got {value!r}")
    return _number(value, channel)


def _lerp(channel: str, a: Any, b: Any, t: float) -> Any:
    ca, cb = _color(a), _color(b)
    if ca is None and cb is None:
        return a + (b - a) * t
    if ca is None or cb is None:
        raise TweenError(f"{channel}: cannot animate between a color and a number")
    if len(ca) != len(cb):
        ca, cb = (c if len(c) == 4 else (*c, 255) for c in (ca, cb))
    return "#" + "".join(f"{min(max(round(x + (y - x) * t), 0), 255):02x}" for x, y in zip(ca, cb))


# --------------------------------------------------------- automatic effects


def _wave(kind: str, cycles: float) -> float:
    if kind == "sine":
        return math.sin(TAU * cycles)
    return 1 - 4 * abs((cycles + 0.25) % 1 - 0.5)


def _along(angle: float, distance: float) -> dict:
    a = math.radians(angle)
    return {"position.x": math.cos(a) * distance, "position.y": math.sin(a) * distance}


def _fx_shake(p: dict, t: float, here: dict) -> dict:
    x, r, size, cycles = p["randomness"], p["seed"], p["strength"], p["frequency"] * t
    a = _wave("sine", cycles) * (1 - x) + _noise(r, 0, cycles * 2, 1) * x
    if p["direction"] is not None:
        return _along(p["direction"], a * size)
    b = _wave("sine", cycles * 2) * (1 - x) + _noise(r, 1, cycles * 2, 1) * x
    return {"position.x": a * size, "position.y": b * size}


def _fx_swing(p: dict, t: float, here: dict) -> dict:
    turn = p["angle"] * _wave("sine", p["speed"] * t + p["phase"])
    px, py, a = p["pivot_x"], p["pivot_y"], math.radians(turn)
    return {
        "rotation.z": turn,
        "position.x": px - (px * math.cos(a) - py * math.sin(a)),
        "position.y": py - (px * math.sin(a) + py * math.cos(a)),
    }


def _fx_oscillate(p: dict, t: float, here: dict) -> dict:
    move = p["amplitude"] * _wave(p["wave"], p["frequency"] * t + p["phase"])
    if p["property"] is None:
        return _along(p["direction"], move)
    return dict.fromkeys(_channels(p["property"], None), move)


def _fx_pulse(p: dict, t: float, here: dict) -> dict:
    lo, hi = p["min"], p["max"]
    if hi < lo:
        raise TweenError("pulse.max must not be below pulse.min")
    rest = min(max((1 - lo) / (hi - lo), 0), 1) if hi > lo else 0  # start where the layer already is
    if p["wave"] == "sine":
        level = (1 - math.cos(TAU * (p["frequency"] * t + math.acos(1 - 2 * rest) / TAU))) / 2
    else:
        level = 1 - abs((2 * p["frequency"] * t + rest) % 2 - 1)
    return dict.fromkeys(_channels(p["property"], None), lo + (hi - lo) * level)


def _fx_float(p: dict, t: float, here: dict) -> dict:
    cycles = p["speed"] * t
    return {"position.x": p["drift"] * _wave("sine", cycles), "position.y": -p["height"] * (1 - math.cos(TAU * cycles)) / 2}


def _fx_spring(p: dict, t: float, here: dict) -> dict:
    move = spring_offset(t, p["displacement"], p["velocity"], p["mass"], p["stiffness"], p["damping"])
    return dict.fromkeys(_channels(p["property"], None), move)


def _fx_wave(p: dict, t: float, here: dict) -> dict:
    if p["apply"] == "mesh":
        return {}
    return _wave_at(p, here.get("position.x", 0), here.get("position.y", 0), t)


def _wave_at(p: dict, x: float, y: float, t: float) -> dict:
    """Sideways push at a place: the wave runs along direction and moves across it."""
    a = math.radians(p["direction"])
    distance = x * math.cos(a) + y * math.sin(a)
    return _along(p["direction"] + 90, p["amplitude"] * _wave("sine", (p["speed"] * t - distance) / p["wavelength"]))


def _fx_wiggle(p: dict, t: float, here: dict) -> dict:
    names = ["position.x", "position.y"] if p["property"] is None else list(_channels(p["property"], None))
    same = p["property"] == "scale"  # keep proportions
    return {n: p["intensity"] * _noise(p["seed"], 0 if same else i, t * p["frequency"], p["smoothness"]) for i, n in enumerate(names)}


_PROPERTY = "any numeric property"
_WAVES = Param("sine", "sine slows down before turning, triangle keeps its speed", kind="choice", choices=("sine", "triangle"))
_SEED = Param(1, "same seed, same motion", kind="integer")


class Effect(NamedTuple):
    run: Callable[[dict, float, dict], dict]
    doc: str
    params: dict[str, Param]
    multiplies: bool = False


EFFECTS: dict[str, Effect] = {
    "shake": Effect(
        _fx_shake,
        "position shake",
        {
            "strength": Param(20, "largest distance, px"),
            "frequency": Param(8, "shakes per second", 0, 1000),
            "randomness": Param(1, "0 is regular, 1 is chaotic", 0, 1),
            "direction": Param(None, "angle to shake along; null shakes in all directions"),
            "seed": _SEED,
        },
    ),
    "swing": Effect(
        _fx_swing,
        "rotates back and forth around a pivot",
        {
            "angle": Param(15, "largest angle"),
            "speed": Param(1, "swings per second", 0, 1000),
            "pivot_x": Param(0, "pivot relative to the object, px"),
            "pivot_y": Param(0, "pivot relative to the object, px; negative is above it"),
            "phase": Param(0, "offset in cycles, 0.25 starts at the far side"),
        },
    ),
    "oscillate": Effect(
        _fx_oscillate,
        "moves back and forth",
        {
            "amplitude": Param(25, "furthest distance from the original value"),
            "frequency": Param(2, "cycles per second", 0, 1000),
            "direction": Param(45, "0 is horizontal, 90 is vertical (down first)"),
            "phase": Param(0, "offset in cycles"),
            "wave": _WAVES,
            "property": Param(None, _PROPERTY + "; null moves along direction", kind="other"),
        },
    ),
    "pulse": Effect(
        _fx_pulse,
        "grows and shrinks (multiplies the property)",
        {
            "min": Param(1, "smallest scale"),
            "max": Param(1.2, "largest scale"),
            "frequency": Param(2, "pulses per second", 0, 1000),
            "wave": _WAVES,
            "property": Param("scale", _PROPERTY, kind="other"),
        },
        True,
    ),
    "float": Effect(
        _fx_float,
        "hovers in the air",
        {
            "height": Param(20, "how high it rises, px"),
            "speed": Param(0.5, "cycles per second", 0, 1000),
            "drift": Param(6, "horizontal shift, px"),
        },
    ),
    "spring": Effect(
        _fx_spring,
        "kicks a property and lets it settle back",
        {
            "displacement": Param(100, "offset at the start"),
            "mass": Param(1, "heavier is slower", 0.001, 10000),
            "stiffness": Param(100, "higher is faster", 0.001, 1e6),
            "damping": Param(10, "resistance; 0 never stops", 0, 1e5),
            "velocity": Param(0, "initial speed, units per second"),
            "property": Param("position.y", _PROPERTY, kind="other"),
        },
    ),
    "wave": Effect(
        _fx_wave,
        "travelling wave; objects ride it according to their position",
        {
            "amplitude": Param(20, "wave height, px"),
            "wavelength": Param(200, "distance between crests, px", 0.001),
            "speed": Param(200, "how fast crests travel, px per second"),
            "direction": Param(0, "travel direction; the push is across it"),
            "apply": Param("object", "object moves the whole object, mesh only bends points passed to displace", kind="choice", choices=("object", "mesh")),
        },
    ),
    "wiggle": Effect(
        _fx_wiggle,
        "seeded random drift",
        {
            "intensity": Param(20, "largest offset"),
            "frequency": Param(3, "new values per second", 0, 1000),
            "smoothness": Param(1, "0 jumps, 1 glides", 0, 1),
            "seed": _SEED,
            "property": Param(None, _PROPERTY + "; null moves position x and y", kind="other"),
        },
    ),
    "spin": Effect(lambda p, t, here: {"rotation.z": p["speed"] * t}, "constant rotation", {"speed": Param(180, "degrees per second")}),
    "blink": Effect(
        lambda p, t, here: {"opacity": 1.0 if (p["frequency"] * t + EPS) % 1 < 0.5 else 0.0},
        "switches between visible and invisible",
        {"frequency": Param(2, "blinks per second", 0, 1000)},
        True,
    ),
}


# -------------------------------------------------------------------- presets


def _t(prop: str, start: Any, end: Any, duration: float, ease: EasingLike, at: float = 0, **more: Any) -> dict:
    blend = "multiply" if prop.startswith(("scale", "opacity")) else "add"
    return {"kind": "tween", "property": prop, "start": start, "end": end, "at": at, "duration": duration, "easing": ease, "blend": blend, **more}


def _fx(type: str, duration: float, at: float = 0, **more: Any) -> dict:
    return {"kind": "effect", "type": type, "at": at, "duration": duration, **more}


BUILTIN_EASINGS: dict[str, Any] = {
    "ease": "cubic-bezier(0.25, 0.1, 0.25, 1)",
    "ease-in": "cubic-bezier(0.42, 0, 1, 1)",
    "ease-out": "cubic-bezier(0, 0, 0.58, 1)",
    "ease-in-out": "cubic-bezier(0.42, 0, 0.58, 1)",
    "tween_soft": "cubic-bezier(0.65, 0, 0.35, 1)",
    "tween_smooth": "cubic-bezier(0.85, 0, 0.15, 1)",
    "tween_hard": "cubic-bezier(1, 0, 0, 1)",
    "tween_snap": "cubic-bezier(0.16, 1, 0.3, 1)",
    "tween_launch": "cubic-bezier(0.7, 0, 0.84, 0)",
    "tween_overshoot": "cubic-bezier(0.34, 1.56, 0.64, 1)",
    "tween_anticipate": "cubic-bezier(0.68, -0.6, 0.32, 1.6)",
    "spring_soft": {"type": "spring", "stiffness": 120, "damping": 14},
    "spring_bouncy": {"type": "spring", "stiffness": 300, "damping": 10},
    "bounce_soft": {"type": "bounce", "bounces": 2, "height": 0.12},
    "elastic_soft": {"type": "elastic", "amplitude": 0.5, "period": 0.4},
    "stop_motion": "steps(8, end)",
}

BUILTIN_ANIMATIONS: dict[str, dict] = {
    name: {"duration": duration, "items": items}
    for name, duration, items in [
        ("fade_in", 0.5, [_t("opacity", 0, 1, 0.5, "sine.out")]),
        ("fade_out", 0.5, [_t("opacity", 1, 0, 0.5, "sine.in")]),
        ("zoom_in", 0.6, [_t("scale", 0.3, 1, 0.6, "expo.out"), _t("opacity", 0, 1, 0.2, "linear")]),
        ("zoom_out", 0.6, [_t("scale", 1, 0.3, 0.6, "expo.in"), _t("opacity", 1, 0, 0.2, "linear", 0.4)]),
        ("zoom_punch", 0.5, [_t("scale", 1, 1.35, 0.12, "quad.out"), _t("scale", 1, 1 / 1.35, 0.38, "elastic_soft", 0.12)]),
        ("pop_in", 0.5, [_t("scale", 0, 1, 0.5, "back.out"), _t("opacity", 0, 1, 0.12, "linear")]),
        ("pop_out", 0.4, [_t("scale", 1, 0, 0.4, "back.in")]),
        ("elastic_in", 1.0, [_t("scale", 0, 1, 1.0, "elastic.out")]),
        ("slide_in_left", 0.7, [_t("position.x", -800, 0, 0.7, "tween_snap")]),
        ("slide_in_right", 0.7, [_t("position.x", 800, 0, 0.7, "tween_snap")]),
        ("slide_in_top", 0.7, [_t("position.y", -800, 0, 0.7, "tween_snap")]),
        ("slide_in_bottom", 0.7, [_t("position.y", 800, 0, 0.7, "tween_snap")]),
        ("slide_out_left", 0.6, [_t("position.x", 0, -800, 0.6, "tween_launch")]),
        ("slide_out_right", 0.6, [_t("position.x", 0, 800, 0.6, "tween_launch")]),
        ("slide_out_top", 0.6, [_t("position.y", 0, -800, 0.6, "tween_launch")]),
        ("slide_out_bottom", 0.6, [_t("position.y", 0, 800, 0.6, "tween_launch")]),
        ("whip_left", 0.6, [_t("position.x", 0, -800, 0.6, "tween_hard"), _t("skew.x", 0, 18, 0.3, "sine.in_out", ping_pong=True)]),
        ("whip_right", 0.6, [_t("position.x", 0, 800, 0.6, "tween_hard"), _t("skew.x", 0, -18, 0.3, "sine.in_out", ping_pong=True)]),
        ("spin_in", 0.8, [_t("rotation.z", -360, 0, 0.8, "expo.out"), _t("scale", 0, 1, 0.8, "expo.out")]),
        ("spin_out", 0.7, [_t("rotation.z", 0, 360, 0.7, "expo.in"), _t("scale", 1, 0, 0.7, "expo.in")]),
        ("full_turn", 0.9, [_t("rotation.z", 0, 360, 0.9, "tween_smooth")]),
        ("flip_x", 0.8, [_t("rotation.y", 0, 360, 0.8, "tween_smooth")]),
        ("flip_y", 0.8, [_t("rotation.x", 0, 360, 0.8, "tween_smooth")]),
        ("drop_bounce", 1.0, [_t("position.y", -600, 0, 1.0, "bounce.out")]),
        ("squash_land", 0.9, [_t("position.y", -600, 0, 0.35, "quad.in"), _t("scale.y", 1, 0.6, 0.08, "quad.out", 0.35), _t("scale.x", 1, 1.35, 0.08, "quad.out", 0.35),
                              _t("scale.y", 1, 1 / 0.6, 0.47, "elastic.out", 0.43), _t("scale.x", 1, 1 / 1.35, 0.47, "elastic.out", 0.43)]),
        ("hit_shake", 0.5, [_fx("shake", 0.5, strength=28, frequency=14, fade_out=0.45)]),
        ("earthquake", 1.5, [_fx("shake", 1.5, strength=16, frequency=10, fade_in=0.2, fade_out=0.5), _fx("wiggle", 1.5, property="rotation.z", intensity=2, frequency=12, fade_in=0.2, fade_out=0.5)]),
        ("jitter", 1.0, [_fx("wiggle", 1.0, intensity=12, frequency=20, smoothness=0)]),
        ("flicker", 1.0, [_fx("wiggle", 1.0, property="opacity", intensity=0.6, frequency=18, smoothness=0)]),
        ("heartbeat", 0.52, [_t("scale", 1, 1.25, 0.12, "sine.out", ping_pong=True), _t("scale", 1, 1.15, 0.12, "sine.out", 0.28, ping_pong=True)]),
        ("tada", 1.0, [_t("scale", 1, 1.15, 0.5, "sine.in_out", ping_pong=True), _fx("swing", 1.0, angle=6, speed=5, fade_in=0.1, fade_out=0.3)]),
        ("wobble", 1.2, [_fx("oscillate", 1.2, property="skew.x", amplitude=14, frequency=2.5, fade_out=1.0)]),
    ]
}


class PresetStore:
    """Built-in presets plus the user's own ones in a JSON file."""

    BUILTIN = {"easing": BUILTIN_EASINGS, "animation": BUILTIN_ANIMATIONS}

    def __init__(self, path: Path):
        self.path = path

    def _user(self) -> dict:
        try:
            data = json.loads(self.path.read_text("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("not a preset file")
        except FileNotFoundError:
            data = {}
        except (OSError, ValueError) as error:
            raise TweenError(f"cannot read presets from {self.path}: {error}") from None
        return {kind: data.get(kind, {}) for kind in self.BUILTIN}

    def _table(self, kind: str) -> dict:
        if kind not in self.BUILTIN:
            raise TweenError(f"preset kind must be easing or animation, got {kind!r}")
        return self.BUILTIN[kind]

    def easing(self, name: str) -> Any:
        return BUILTIN_EASINGS.get(name) or self._user()["easing"].get(name)

    def names(self, kind: str) -> list[str]:
        return [*self._table(kind), *self._user()[kind]]

    def get(self, kind: str, name: str) -> Any:
        found = self._table(kind).get(name) or self._user()[kind].get(name)
        if found is None:
            raise TweenError(f"no {kind} preset {name!r}; available: {', '.join(self.names(kind))}")
        return copy.deepcopy(found)

    def save(self, kind: str, name: str, value: Any) -> None:
        if not isinstance(name, str) or not re.fullmatch(r"[\w\-]{1,64}", name):
            raise TweenError("a preset name may use letters, digits, _ and -, up to 64 characters")
        reserved = name in self._table(kind)
        if kind == "easing" and not reserved:
            css = _CSS_NAME.fullmatch(name)
            match = _NAME.fullmatch(name.lower().replace("-", "_"))
            reserved = bool(match and match[1] in EASINGS) or bool(css and css[2].lower() in EASINGS)
        if reserved:
            raise TweenError(f"{name!r} is a built-in name; choose another one")
        value = easing(value).to_dict() if kind == "easing" else _check_animation(value)
        data = self._user()
        data[kind][name] = value
        _write_json(self.path, data)

    def delete(self, kind: str, name: str) -> None:
        if name in self._table(kind):
            raise TweenError(f"{name!r} is built in and cannot be deleted")
        data = self._user()
        if data[kind].pop(name, None) is None:
            raise TweenError(f"no saved {kind} preset {name!r}")
        _write_json(self.path, data)


def _check_animation(value: Any) -> dict:
    if not isinstance(value, dict) or not isinstance(value.get("items"), list) or not value["items"]:
        raise TweenError('an animation preset looks like {"duration": 0.5, "items": [{"kind": "tween", ...}]}')
    duration = _number(value.get("duration"), "preset duration", 1e-6)
    return {"duration": duration, "items": [_strip(_check_item(item)) for item in value["items"]]}


def _write_text(path: Path, text: str) -> None:
    """Replace the file in one step, so a crash never leaves half of it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temp = tempfile.mkstemp(dir=path.parent, prefix=path.name, suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="") as file:
            file.write(text)
        os.replace(temp, path)
    except BaseException:
        os.unlink(temp)
        raise


def _write_json(path: Path, data: Any) -> None:
    _write_text(path, json.dumps(data, ensure_ascii=False, indent=1, allow_nan=False))


def home() -> Path:
    return Path(os.environ.get("NEILZ_TWEEN_HOME") or Path.home() / ".neilz_tween")


def presets() -> PresetStore:
    return PresetStore(home() / "presets.json")


# ------------------------------------------------------------ timeline items

_TIMING = {
    "at": Param(0, "when it begins on the timeline, s", 0),
    "delay": Param(0, "extra wait before the first play, s; not affected by speed", 0),
    "duration": Param(1, 'length of one play, s; "auto" uses the natural length of a spring', kind="other"),
    "speed": Param(1, "time multiplier: 2 plays twice as fast", 0.0001, 10000),
    "repeat": Param(0, 'extra plays; -1 or "inf" is forever', kind="other"),
    "reverse": Param(False, "play backwards, from end to start", kind="other"),
    "ping_pong": Param(False, "every play goes there and back", kind="other"),
}
TWEEN_FIELDS = {
    "property": Param(None, "what to animate: position, rotation, scale, opacity, color, skew, bend, twist, squeeze or any number", kind="other"),
    "start": Param(None, "start value; null continues from the current value", kind="other"),
    "end": Param(None, "end value", kind="other"),
    **_TIMING,
    "easing": Param("quad.out", "easing name, CSS text or object", kind="other"),
    "blend": Param("replace", "replace sets the value; add and multiply combine with other animations", kind="choice", choices=("replace", "add", "multiply")),
}
EFFECT_FIELDS = {
    "at": _TIMING["at"],
    "duration": Param(None, "length, s; null is forever", 0),
    "fade_in": Param(0, "seconds to reach full strength", 0),
    "fade_out": Param(0, "seconds to die out before the end", 0),
}


def _check_item(item: Any) -> dict:
    """Validate a tween or effect and fill in every default."""
    if not isinstance(item, dict):
        raise TweenError(f"an item must be an object, got {item!r}")
    fields = {k: v for k, v in item.items() if k not in ("kind", "id")}
    head = {"kind": item.get("kind"), "id": item.get("id")}
    if item.get("kind") == "effect":
        type = fields.pop("type", None)
        if type not in EFFECTS:
            raise TweenError(f"unknown effect {type!r}; effects: {', '.join(EFFECTS)}")
        out = {**head, "type": type, **_check_params(type, {**EFFECT_FIELDS, **EFFECTS[type].params}, fields)}
        if out["fade_out"] and out["duration"] is None:
            raise TweenError(f"{type}.fade_out needs a duration")
        EFFECTS[type].run(out, 0.0, {})  # reports parameters that do not fit together
        return out
    if item.get("kind") != "tween":
        raise TweenError('item kind must be "tween" or "effect"')

    out = {**head, **_check_params("tween", TWEEN_FIELDS, fields)}
    ease = easing(out["easing"])
    out["easing"] = ease.to_dict()
    if out["duration"] == "auto":
        if ease.type != "spring":
            raise TweenError('duration "auto" only works with a spring easing')
        out["duration"] = round(spring_duration(**ease.params), 4)
    _number(out["duration"], "tween.duration", 0)
    if out["repeat"] in ("inf", "infinite", "forever", INF):
        out["repeat"] = -1
    if out["repeat"] != int(_number(out["repeat"], "tween.repeat", -1)):
        raise TweenError(f"tween.repeat must be a whole number, got {out['repeat']}")
    out["repeat"] = int(out["repeat"])
    if out["repeat"] and not out["duration"]:
        raise TweenError("a repeated tween needs a duration above 0")
    for name in ("reverse", "ping_pong"):
        _flag(out[name], f"tween.{name}")

    if out["property"] is None or out["end"] is None:
        raise TweenError("a tween needs a property and an end value")
    ends = _channels(out["property"], out["end"])
    for channel, value in ends.items():
        _check_value(channel, value)
        if out["blend"] != "replace" and isinstance(value, str):
            raise TweenError("colors can only use blend replace")
    if out["start"] is not None:
        starts = _channels(out["property"], out["start"])
        if starts.keys() != ends.keys():
            raise TweenError(f"{out['property']}: start and end must have the same number of values")
        for channel, value in starts.items():
            _check_value(channel, value)
            _lerp(channel, value, ends[channel], 0)
    return out


def _strip(item: dict) -> dict:
    return {k: v for k, v in item.items() if k != "id"}


def _span(item: dict) -> float:
    """Timeline seconds an item takes, counted from its `at`."""
    if item["kind"] == "effect":
        return INF if item["duration"] is None else item["duration"]
    if item["repeat"] < 0:
        return INF
    return item["delay"] + item["duration"] / item["speed"] * (2 if item["ping_pong"] else 1) * (item["repeat"] + 1)


def _progress(item: dict, t: float) -> float:
    """Raw progress 0..1 of a tween at timeline time t, before easing."""
    elapsed = (t - item["at"] - item["delay"]) * item["speed"]
    length = item["duration"] * (2 if item["ping_pong"] else 1)
    if elapsed < 0:
        p = 0.0
    elif length <= 0 or (item["repeat"] >= 0 and elapsed >= length * (item["repeat"] + 1) - EPS):
        p = 0.0 if item["ping_pong"] else 1.0
    else:
        cycle = elapsed / length
        p = max(0.0, cycle - math.floor(cycle + EPS))
        if item["ping_pong"]:
            p = 1 - abs(2 * p - 1)
    return 1 - p if item["reverse"] else p


# ------------------------------------------------------------------- project


class TweenObject:
    """One animated object: base values plus a list of tweens and effects."""

    def __init__(self, id: str, base: Optional[dict] = None):
        self.id = id
        self.base: dict[str, Any] = {}
        self.items: list[dict] = []
        self._tracks: Optional[dict] = None
        self._next = 1
        self.set(**(base or {}))

    # editing

    def set(self, **values: Any) -> "TweenObject":
        """Set values the object has without animation: x=10, scale=2, color="#f00", params."""
        checked = {}
        for prop, value in values.items():
            for channel, v in _channels(prop, value).items():
                checked[channel] = _check_value(channel, v)
        before, self.base = self.base, {**self.base, **checked}
        try:
            self._compile(self.items)
        except TweenError:
            self.base = before
            raise
        self._tracks = None
        return self

    def _add(self, item: dict) -> str:
        item = _check_item(item)
        if item["id"] is None:
            taken = {i["id"] for i in self.items}
            while f"{item['kind'][0]}{self._next}" in taken:
                self._next += 1
            item["id"] = f"{item['kind'][0]}{self._next}"
            self._next += 1
        elif not isinstance(item["id"], str) or not item["id"]:
            raise TweenError("an item id must be text")
        elif any(i["id"] == item["id"] for i in self.items):
            raise TweenError(f"{self.id} already has an item {item['id']!r}")
        self._commit([*self.items, item])
        return item["id"]

    def _commit(self, items: list[dict]) -> None:
        self._compile(items)  # raises before anything changes
        self.items, self._tracks = items, None

    def tween(self, property: str, start: Any = None, end: Any = None, **options: Any) -> str:
        """Animate a property; returns the item id. Options: see TWEEN_FIELDS."""
        return self._add({"kind": "tween", "property": property, "start": start, "end": end, **options})

    def effect(self, type: str, **options: Any) -> str:
        """Add an automatic animation; returns the item id. Types: see EFFECTS."""
        return self._add({"kind": "effect", "type": type, **options})

    def preset(self, name: Union[str, dict], at: float = 0, duration: Optional[float] = None, amount: float = 1) -> list[str]:
        """Add a ready-made animation. amount scales distances, angles and strength."""
        _number(at, "at", 0), _number(amount, "amount")
        data = presets().get("animation", name) if isinstance(name, str) else _check_animation(name)
        ratio = 1 if duration is None else _number(duration, "duration", 1e-6) / data["duration"]
        before, ids = self.items, []
        try:
            for item in data["items"]:
                ids.append(self._add(_retime(item, at, ratio, amount)))
        except TweenError:
            self.items, self._tracks = before, None
            raise
        return ids

    def sequence(self, items: list[dict], at: float = 0, gap: float = 0) -> list[str]:
        """Add items one after another; each `at` becomes an extra offset."""
        _number(gap, "gap")
        before, ids = self.items, []
        try:
            for item in items:
                item = _check_item(item if "kind" in item else {"kind": "effect" if "type" in item else "tween", **item})
                item["at"] = max(0, at + item["at"])
                ids.append(self._add(item))
                at = item["at"] + _span(item) + gap
                if at == INF and len(ids) < len(items):
                    raise TweenError(f"item {len(ids) - 1} never ends, so nothing can follow it")
        except TweenError:
            self.items, self._tracks = before, None
            raise
        return ids

    def get(self, id: str) -> dict:
        for item in self.items:
            if item["id"] == id:
                return copy.deepcopy(item)
        raise TweenError(f"{self.id} has no item {id!r}; items: {', '.join(i['id'] for i in self.items) or 'none'}")

    def update(self, id: str, /, **changes: Any) -> dict:
        """Change any field of a tween or effect, e.g. update("t1", easing="expo.out")."""
        old = self.get(id)
        if set(changes) & {"id", "kind"}:
            raise TweenError("id and kind cannot be changed; remove the item and add a new one")
        if "type" in changes and changes["type"] != old.get("type"):
            raise TweenError("the effect type cannot be changed; remove the item and add a new one")
        new = _check_item({**old, **changes})
        self._commit([new if i["id"] == id else i for i in self.items])
        return copy.deepcopy(new)

    def remove(self, id: str) -> None:
        self.get(id)
        self._commit([i for i in self.items if i["id"] != id])

    def animation(self, ids: Optional[list[str]] = None) -> dict:
        """Copy tweens and effects as a preset, timed from the earliest one."""
        items = [self.get(i) for i in ids] if ids else copy.deepcopy(self.items)
        if not items:
            raise TweenError(f"{self.id} has nothing to copy")
        first = min(i["at"] for i in items)
        for item in items:
            item["at"] -= first
        ends = [i["at"] + _span(i) for i in items if _span(i) < INF]
        return {"duration": max([*ends, 1e-6]) if ends else 1, "items": [_strip(i) for i in items]}

    # evaluation

    def _compile(self, items: list[dict]) -> dict:
        """Group tweens by channel and resolve start values that were left open."""
        tracks: dict = {}
        order = sorted((i for i in items if i["kind"] == "tween"), key=lambda i: i["at"] + i["delay"])
        for item in order:
            ease = easing(item["easing"])
            ends = _channels(item["property"], item["end"])
            starts = _channels(item["property"], item["start"]) if item["start"] is not None else dict.fromkeys(ends)
            for channel, end in ends.items():
                track = tracks.setdefault(channel, {"replace": [], "add": [], "multiply": []})
                start = starts[channel]
                if start is None:
                    if item["blend"] == "replace":
                        start = self._replaced(channel, track["replace"], item["at"] + item["delay"])
                    else:
                        start = 0 if item["blend"] == "add" else 1
                _lerp(channel, start, end, 0)
                track[item["blend"]].append((item, ease, start, end))
        for item in items:
            if item["kind"] == "effect":
                for channel in EFFECTS[item["type"]].run(item, 0.0, {}):
                    tracks.setdefault(channel, {"replace": [], "add": [], "multiply": []})["effect"] = True
        for channel, track in tracks.items():
            mixed = track["add"] or track["multiply"] or "effect" in track
            if mixed and isinstance(self._replaced(channel, track["replace"], 0), str):
                raise TweenError(f"{channel} is a color; only replace tweens can animate it")
        return tracks

    def _default(self, channel: str) -> Any:
        return self.base.get(channel, CHANNELS.get(channel, 0))

    def _replaced(self, channel: str, track: list, t: float) -> Any:
        """Value set by "replace" tweens: the latest started one wins."""
        if not track:
            return self._default(channel)
        active = track[0]
        for entry in track:
            if entry[0]["at"] + entry[0]["delay"] <= t + EPS:
                active = entry
        item, ease, start, end = active
        return _lerp(channel, start, end, ease(_progress(item, t)))

    def _pose(self, t: float) -> dict[str, Any]:
        """Values from tweens only, without effects."""
        if self._tracks is None:
            self._tracks = self._compile(self.items)
        out = dict(self.base)
        for channel, track in self._tracks.items():
            value = self._replaced(channel, track["replace"], t)
            for item, ease, start, end in track["multiply"]:
                value = value * _lerp(channel, start, end, ease(_progress(item, t)))
            for item, ease, start, end in track["add"]:
                value = value + _lerp(channel, start, end, ease(_progress(item, t)))
            out[channel] = value
        return out

    def _effects(self, t: float) -> Iterable[tuple]:
        """Running effects with their local time and current strength."""
        for item in self.items:
            local = t - item["at"]
            if item["kind"] != "effect" or local < -EPS:
                continue
            strength, local = 1.0, max(local, 0.0)
            if item["fade_in"] > 0:
                strength = min(1.0, local / item["fade_in"])
            if item["duration"] is not None:
                if local >= item["duration"] - EPS:
                    continue
                if item["fade_out"] > 0:
                    strength *= min(1.0, (item["duration"] - local) / item["fade_out"])
            yield item, local, strength

    def at(self, t: float, full: bool = False) -> dict[str, Any]:
        """Every animated value at time t; full adds the untouched standard ones."""
        _number(t, "time")
        out = self._pose(t)
        here = dict(out)
        added: dict[str, float] = {}
        for item, local, strength in self._effects(t):
            effect = EFFECTS[item["type"]]
            for channel, move in effect.run(item, local, here).items():
                if effect.multiplies:
                    out[channel] *= 1 + (move - 1) * strength
                else:
                    added[channel] = added.get(channel, 0) + move * strength
        for channel, move in added.items():
            out[channel] += move
        if "opacity" in out:
            out["opacity"] = min(max(out["opacity"], 0), 1)
        if full:
            out = {**CHANNELS, **out}
        return {k: v if isinstance(v, str) else round(v, 6) + 0.0 for k, v in out.items()}

    def displace(self, points: Iterable, t: float) -> list[list[float]]:
        """Push mesh points [x, y] (relative to the object) by its wave effects."""
        out = [[_number(v, "mesh point") for v in p] for p in points]
        if any(len(p) != 2 for p in out):
            raise TweenError("mesh points look like [[x, y], ...]")
        moves = [[0.0, 0.0] for _ in out]
        for item, local, strength in self._effects(_number(t, "time")):
            if item["type"] == "wave" and item["apply"] == "mesh":
                for (x, y), move in zip(out, moves):
                    push = _wave_at(item, x, y, local)
                    move[0] += push["position.x"] * strength
                    move[1] += push["position.y"] * strength
        return [[round(x + dx, 6), round(y + dy, 6)] for (x, y), (dx, dy) in zip(out, moves)]

    @property
    def duration(self) -> float:
        return max((i["at"] + _span(i) for i in self.items), default=0.0)

    def to_dict(self) -> dict:
        return {"base": dict(self.base), "items": copy.deepcopy(self.items)}


def _retime(item: dict, at: float, ratio: float, amount: float) -> dict:
    """Move and stretch a preset item, and scale how strong it is."""
    item = copy.deepcopy(item)
    for name in ("at", "delay", "duration", "fade_in", "fade_out"):
        if item.get(name) is not None:
            item[name] *= ratio
    item["at"] = at + item.get("at", 0)
    if amount == 1:
        return item
    # Factors use a power, so a zoom of 1.35 and its return of 1 / 1.35 still cancel out.
    factor = lambda v: math.copysign(abs(v) ** abs(amount), v)
    if item["kind"] == "effect":
        for name in _AMOUNT.get(item["type"], ()):
            if name in item:
                item[name] *= amount
        if item["type"] == "pulse":
            item["min"], item["max"] = factor(item.get("min", 1)), factor(item.get("max", 1.2))
    elif item["blend"] != "replace" and item["property"] != "opacity":
        scale = factor if item["blend"] == "multiply" else lambda v: v * amount
        for name in ("start", "end"):
            value = item[name]
            if value is not None:
                item[name] = [scale(v) for v in value] if isinstance(value, (list, tuple)) else scale(value)
    return item


# Effect parameters that say how strong the motion is.
_AMOUNT = {
    "shake": ("strength",),
    "swing": ("angle",),
    "oscillate": ("amplitude",),
    "float": ("height", "drift"),
    "spring": ("displacement", "velocity"),
    "wave": ("amplitude",),
    "wiggle": ("intensity",),
    "spin": ("speed",),
}


class Project:
    """A set of animated objects that share a timeline."""

    MAX_FRAMES = 200_000

    def __init__(self, fps: float = 60):
        self.fps = _number(fps, "fps", 0.01, 1000)
        self.objects: dict[str, TweenObject] = {}
        self._saves: list[tuple] = []  # presets to write once every edit has passed

    def object(self, id: str, **base: Any) -> TweenObject:
        """Get an object, creating it if needed; base values update it."""
        if not isinstance(id, str) or not re.fullmatch(r"[\w\-. ]{1,64}", id):
            raise TweenError("an object id may use letters, digits, spaces, _ . and -, up to 64 characters")
        if id in self.objects:
            return self.objects[id].set(**base)
        self.objects[id] = TweenObject(id, base)
        return self.objects[id]

    def _get(self, id: Any) -> TweenObject:
        if id not in self.objects:
            raise TweenError(f"no object {id!r}; objects: {', '.join(self.objects) or 'none'}")
        return self.objects[id]

    def stagger(self, objects: list[str], preset: Union[str, dict], at: float = 0, each: float = 0.05, **options: Any) -> dict:
        """Give several objects the same preset, each one a bit later."""
        _number(each, "each", 0)
        return {id: self._get(id).preset(preset, at=at + i * each, **options) for i, id in enumerate(objects)}

    @property
    def duration(self) -> float:
        """Length in seconds; inf when something repeats forever."""
        return max((o.duration for o in self.objects.values()), default=0.0)

    def at(self, t: float, full: bool = False) -> dict[str, dict]:
        return {id: o.at(t, full) for id, o in self.objects.items()}

    def frames(self, start: float = 0, end: Optional[float] = None, fps: Optional[float] = None) -> list[dict]:
        """Bake the timeline: [{"t": 0.0, "objects": {...}}, ...], end included."""
        fps = _number(self.fps if fps is None else fps, "fps", 0.01, 1000)
        _number(start, "start")
        if end is None:
            end = max(self.duration, start)
            if end == INF:
                raise TweenError("the animation never ends; pass end in seconds")
        count = math.floor((_number(end, "end", start) - start) * fps + 1e-6) + 1
        if count > self.MAX_FRAMES:
            raise TweenError(f"{count} frames is too many (limit {self.MAX_FRAMES}); shorten the range or lower fps")
        times = [round(start + i / fps, 6) for i in range(count)]
        return [{"t": t, "objects": self.at(t)} for t in times]

    # agent operations

    def _op_object(self, id: str, base: Optional[dict] = None) -> dict:
        return {"object": self.object(id, **(base or {})).id}

    def _op_tween(self, object: str, **fields: Any) -> dict:
        return {"id": self._get(object)._add({"kind": "tween", **fields})}

    def _op_effect(self, object: str, **fields: Any) -> dict:
        return {"id": self._get(object)._add({"kind": "effect", **fields})}

    def _op_preset(self, object: str, name: Union[str, dict], **options: Any) -> dict:
        return {"ids": self._get(object).preset(name, **options)}

    def _op_sequence(self, object: str, items: list, **options: Any) -> dict:
        return {"ids": self._get(object).sequence(items, **options)}

    def _op_stagger(self, objects: list, name: Union[str, dict], **options: Any) -> dict:
        return {"ids": self.stagger(objects, name, **options)}

    def _op_update(self, object: str, id: str, **changes: Any) -> dict:
        return {"item": self._get(object).update(id, **changes)}

    def _op_remove(self, object: str, id: Optional[str] = None) -> dict:
        if id is None:
            self._get(object)
            del self.objects[object]
        else:
            self._get(object).remove(id)
        return {"removed": object if id is None else id}

    def _op_copy(self, object: str, to: str, ids: Optional[list] = None, at: float = 0) -> dict:
        return {"ids": self._get(to).preset(self._get(object).animation(ids), at=at)}

    def _op_save_preset(self, object: str, name: str, ids: Optional[list] = None) -> dict:
        self._saves.append((name, self._get(object).animation(ids)))
        return {"saved": name}

    def _op_settings(self, fps: float) -> dict:
        self.fps = _number(fps, "fps", 0.01, 1000)
        return {"fps": fps}

    OPS = {
        "object": _op_object,
        "tween": _op_tween,
        "effect": _op_effect,
        "preset": _op_preset,
        "sequence": _op_sequence,
        "stagger": _op_stagger,
        "update": _op_update,
        "remove": _op_remove,
        "copy": _op_copy,
        "save_preset": _op_save_preset,
        "settings": _op_settings,
    }

    def apply(self, ops: Iterable[dict]) -> list[dict]:
        """Apply {"op": ...} edits. If one fails, the project stays as it was."""
        draft = Project.from_dict(self.to_dict())
        results = [_run_op(draft, self.OPS, op, n) for n, op in enumerate(ops)]
        for name, animation in draft._saves:
            presets().save("animation", name, animation)
        self.fps, self.objects = draft.fps, draft.objects
        return results

    # storage

    def to_dict(self) -> dict:
        return {"version": 1, "fps": self.fps, "objects": {id: o.to_dict() for id, o in self.objects.items()}}

    @classmethod
    def from_dict(cls, data: Any) -> "Project":
        if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(data.get("objects"), dict):
            raise TweenError("this is not a Neilz Tween project (version 1)")
        project = cls(data.get("fps", 60))
        for id, saved in data["objects"].items():
            obj = project.object(id, **saved.get("base", {}))
            obj._commit([_check_item(item) for item in saved.get("items", [])])
        return project

    def save(self, path: Union[str, Path]) -> None:
        _write_json(Path(path), self.to_dict())

    @classmethod
    def load(cls, path: Union[str, Path]) -> "Project":
        try:
            data = json.loads(Path(path).read_text("utf-8"))
        except (OSError, ValueError) as error:
            raise TweenError(f"cannot read project {path}: {error}") from None
        return cls.from_dict(data)


def export_frames(frames: list[dict], path: Union[str, Path]) -> None:
    """Write baked frames as .json, or as .csv with one row per object and frame."""
    path = Path(path)
    if path.suffix == ".json":
        _write_json(path, frames)
    elif path.suffix == ".csv":
        columns = sorted({c for f in frames for o in f["objects"].values() for c in o})
        rows = _CsvText()
        table = csv.DictWriter(rows, ["t", "object", *columns])
        table.writeheader()
        table.writerows({"t": f["t"], "object": id, **values} for f in frames for id, values in f["objects"].items())
        _write_text(path, "".join(rows.parts))
    else:
        raise TweenError("export to a .json or .csv file")


class _CsvText:
    def __init__(self) -> None:
        self.parts: list[str] = []

    def write(self, text: str) -> None:
        self.parts.append(text)


# --------------------------------------------------------- tools for an agent


def catalog(section: Optional[str] = None) -> Any:
    """Everything the engine offers, with parameters, defaults and limits."""
    describe = lambda params: {k: v.describe() for k, v in params.items()}
    sections = {
        "easings": lambda: {k: {"doc": v.doc, "default_mode": v.mode, "params": describe(v.params)} for k, v in EASINGS.items()},
        "modes": lambda: list(MODES),
        "effects": lambda: {k: {"doc": v.doc, "params": describe(v.params)} for k, v in EFFECTS.items()},
        "effect_timing": lambda: describe(EFFECT_FIELDS),
        "tween": lambda: describe(TWEEN_FIELDS),
        "properties": lambda: {"standard": CHANNELS, "groups": list(GROUPS), "aliases": ALIASES, "custom": "any other name with a numeric or #color value"},
        "easing_presets": lambda: presets().names("easing"),
        "animation_presets": lambda: presets().names("animation"),
        "bezier_equivalents": lambda: BEZIER_EQUIVALENTS,
        "curve_edits": lambda: list(Curve.EDITS),
        "project_ops": lambda: PROJECT_OPS_HELP,
    }
    if section is None:
        return {k: build() for k, build in sections.items()}
    if section not in sections:
        raise TweenError(f"unknown section {section!r}; sections: {', '.join(sections)}")
    return sections[section]()


PROJECT_OPS_HELP = {
    "object": {"id": "box", "base": {"x": 100, "scale": 1, "color": "#ff0000"}},
    "tween": {"object": "box", "property": "position.x", "start": 0, "end": 500, "duration": 0.8, "easing": "back.out"},
    "effect": {"object": "box", "type": "shake", "at": 0.8, "duration": 0.4, "strength": 20, "fade_out": 0.3},
    "preset": {"object": "box", "name": "pop_in", "at": 0, "duration": 0.5, "amount": 1},
    "sequence": {"object": "box", "items": [{"property": "x", "end": 300, "duration": 0.4}, {"property": "x", "end": 0, "duration": 0.4}], "gap": 0.1},
    "stagger": {"objects": ["a", "b"], "name": "pop_in", "each": 0.05},
    "update": {"object": "box", "id": "t1", "easing": "expo.out", "duration": 1.2},
    "remove": {"object": "box", "id": "t1 (omit to remove the whole object)"},
    "copy": {"object": "box", "to": "other", "ids": ["t1"], "at": 0},
    "save_preset": {"object": "box", "name": "my_entrance", "ids": ["t1"]},
    "settings": {"fps": 60},
}


def _stored(folder: str, name: Any, suffix: str) -> Path:
    if not isinstance(name, str) or not re.fullmatch(r"[\w\-]{1,64}", name):
        raise TweenError("a name may use letters, digits, _ and -, up to 64 characters")
    return home() / folder / (name + suffix)


def tool_catalog(section: Optional[str] = None) -> Any:
    return catalog(section)


def tool_preview(easing: EasingLike, samples: int = 11) -> dict:
    return preview(easing, samples)


def tool_curve(easing: EasingLike = "linear", edits: Iterable[dict] = (), save_as: Optional[str] = None) -> dict:
    curve = Curve.from_easing(easing).edit(edits)
    if save_as is not None:
        presets().save("easing", save_as, curve)
    points = [{"x": round(p["x"], 6), "y": round(p["y"], 6), **{s: [round(v, 6) for v in p[s]] for s in ("in", "out")}} for p in curve.points]
    shown = preview(curve)
    del shown["easing"]
    return {"curve": {"type": "curve", "points": points}, "saved_as": save_as, **shown}


def tool_preset(action: str, kind: str = "easing", name: Optional[str] = None, value: Any = None) -> Any:
    store = presets()
    if action == "list":
        return {"easing": store.names("easing"), "animation": store.names("animation")}
    if action == "get":
        return {"name": name, "value": store.get(kind, name)}
    if action == "save":
        store.save(kind, name, value)
        return {"saved": name}
    if action == "delete":
        store.delete(kind, name)
        return {"deleted": name}
    raise TweenError("action must be list, get, save or delete")


def tool_project(project: str, ops: Iterable[dict] = (), reset: bool = False) -> dict:
    path = _stored("projects", project, ".json")
    current = Project() if reset or not path.exists() else Project.load(path)
    results = current.apply(ops)
    if results or reset:
        current.save(path)
    total = current.duration
    return {"results": results, "duration": None if total == INF else round(total, 6), "infinite": total == INF, "state": current.to_dict(), "file": str(path)}


INLINE_FRAMES = 240


def tool_render(
    project: str, times: Optional[list] = None, start: float = 0, end: Optional[float] = None, fps: Optional[float] = None, export: Optional[str] = None, format: str = "json"
) -> dict:
    path = _stored("projects", project, ".json")
    if not path.exists():
        raise TweenError(f"no project {project!r}; create it with tween_project first")
    current = Project.load(path)
    if times is not None:
        frames = [{"t": t, "objects": current.at(t)} for t in times]
    else:
        frames = current.frames(start, end, fps)
    if export is not None:
        if format not in ("json", "csv"):
            raise TweenError("format must be json or csv")
        file = _stored("exports", export, "." + format)
        export_frames(frames, file)
        return {"file": str(file), "frames": len(frames)}
    if len(frames) > INLINE_FRAMES:
        raise TweenError(f"{len(frames)} frames is too many to return here (limit {INLINE_FRAMES}); pass export, or a lower fps")
    return {"frames": frames}


_EASING_SCHEMA = {
    "type": ["string", "object"],
    "description": 'Name with optional mode and parameters ("back.out", "easeInOutQuint", "elastic.out(amplitude=1.3, period=0.4)", "cubic-bezier(0.9,0,0.1,1)", "steps(6,end)", a preset name) or an object ({"type":"bounce","mode":"out","bounces":4}). chain and mix combine easings.',
}
_OPS_SCHEMA = {"type": "array", "items": {"type": "object", "properties": {"op": {"type": "string"}}, "required": ["op"]}}

TOOLS: dict[str, tuple[Callable, str, dict]] = {
    "tween_catalog": (
        tool_catalog,
        "Lists every easing, effect, property, preset and project operation with parameters, defaults and limits. Read the needed section before animating.",
        {
            "properties": {
                "section": {
                    "type": "string",
                    "enum": "easings modes effects effect_timing tween properties easing_presets animation_presets bezier_equivalents curve_edits project_ops".split(),
                }
            }
        },
    ),
    "tween_preview": (
        tool_preview,
        "Shows an easing as text: samples, overshoot, peak speed, settle time, cubic-bezier equivalent and an ASCII graph.",
        {"properties": {"easing": _EASING_SCHEMA, "samples": {"type": "integer", "minimum": 2, "maximum": 1001}}, "required": ["easing"]},
    ),
    "tween_curve": (
        tool_curve,
        "Graph editor. Converts any easing to editable points, applies edits and returns the new curve with its preview. Pass the returned curve as easing to keep editing or to use it in a tween. Points are numbered from 0; handles are returned relative to their point. Edits: "
        "add_point{x,y?}, move_point{index,x?,y?}, set_handle{index,side:in|out,x,y,mirror?} (x, y are graph positions), smooth_point{index}, remove_point{index}, reverse{}. save_as stores it as an easing preset.",
        {"properties": {"easing": _EASING_SCHEMA, "edits": _OPS_SCHEMA, "save_as": {"type": "string"}}},
    ),
    "tween_preset": (
        tool_preset,
        "Lists, reads, saves or deletes presets. kind easing holds curves, kind animation holds groups of tweens and effects.",
        {
            "properties": {
                "action": {"type": "string", "enum": ["list", "get", "save", "delete"]},
                "kind": {"type": "string", "enum": ["easing", "animation"]},
                "name": {"type": "string"},
                "value": {"type": ["string", "object"], "description": "What to save: an easing, or {duration, items} for an animation"},
            },
            "required": ["action"],
        },
    ),
    "tween_project": (
        tool_project,
        "Creates, edits and reads a saved project. Call without ops to read it. Edits apply together or not at all. Operations: "
        + "; ".join(f"{op} {json.dumps(args)}" for op, args in PROJECT_OPS_HELP.items()),
        {"properties": {"project": {"type": "string"}, "ops": _OPS_SCHEMA, "reset": {"type": "boolean", "description": "Start from an empty project"}}, "required": ["project"]},
    ),
    "tween_render": (
        tool_render,
        f"Computes object values of a saved project, at given times or for every frame. Returns up to {INLINE_FRAMES} frames; use export to write any number to a JSON or CSV file.",
        {
            "properties": {
                "project": {"type": "string"},
                "times": {"type": "array", "items": {"type": "number"}, "description": "Exact seconds; ignores start, end and fps"},
                "start": {"type": "number"},
                "end": {"type": "number", "description": "Required when the animation repeats forever"},
                "fps": {"type": "number"},
                "export": {"type": "string", "description": "File name without extension"},
                "format": {"type": "string", "enum": ["json", "csv"]},
            },
            "required": ["project"],
        },
    ),
}


def call_tool(name: str, arguments: Any) -> Any:
    if name not in TOOLS:
        raise TweenError(f"unknown tool {name!r}; tools: {', '.join(TOOLS)}")
    run, _, schema = TOOLS[name]
    arguments = {} if arguments is None else arguments
    if not isinstance(arguments, dict):
        raise TweenError("tool arguments must be an object")
    unknown = sorted(set(arguments) - set(schema["properties"]))
    missing = sorted(set(schema.get("required", ())) - set(arguments))
    if unknown or missing:
        raise TweenError("; ".join(f"{label} argument: {', '.join(names)}" for label, names in (("unknown", unknown), ("missing", missing)) if names))
    for key in ("ops", "edits", "times"):
        if key in arguments and not isinstance(arguments[key], list):
            raise TweenError(f"{key} must be a list")
    return run(**arguments)


# ----------------------------------------------------------------------- MCP

PROTOCOLS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")


def _mcp_reply(message: dict) -> dict:
    method, params = message.get("method"), message.get("params") or {}
    if method == "initialize":
        wanted = params.get("protocolVersion")
        return {
            "protocolVersion": wanted if wanted in PROTOCOLS else PROTOCOLS[0],
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "Neilz Tween", "version": __version__},
        }
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": [{"name": n, "description": d, "inputSchema": {"type": "object", **s}} for n, (_, d, s) in TOOLS.items()]}
    if method == "tools/call":
        try:
            text, failed = json.dumps(call_tool(params.get("name"), params.get("arguments")), ensure_ascii=False, allow_nan=False), False
        except (TweenError, OSError) as error:
            text, failed = str(error), True
        except Exception as error:  # an odd request must not end the session
            text, failed = f"internal error: {type(error).__name__}: {error}", True
        return {"content": [{"type": "text", "text": text}], "isError": failed}
    raise LookupError(method)


def serve_mcp(source: Iterable[str], sink: Any) -> None:
    """MCP over stdio: one JSON-RPC message per line."""

    def send(payload: dict) -> None:
        sink.write(json.dumps({"jsonrpc": "2.0", **payload}, ensure_ascii=False) + "\n")
        sink.flush()

    for line in source:
        if not line.strip():
            continue
        try:
            message = json.loads(line)
        except ValueError:
            send({"id": None, "error": {"code": -32700, "message": "invalid JSON"}})
            continue
        if not isinstance(message, dict) or "method" not in message:
            send({"id": None, "error": {"code": -32600, "message": "invalid request"}})
            continue
        if "id" not in message:
            continue  # notification
        try:
            send({"id": message["id"], "result": _mcp_reply(message)})
        except LookupError as error:
            send({"id": message["id"], "error": {"code": -32601, "message": f"unknown method {error}"}})


def main(argv: list[str]) -> int:
    for stream in (sys.stdin, sys.stdout):
        stream.reconfigure(encoding="utf-8")  # Windows defaults to a legacy code page
    command, args = (argv[0], argv[1:]) if argv else ("help", [])
    try:
        if command == "mcp" and not args:
            serve_mcp(sys.stdin, sys.stdout)
        elif command == "catalog" and len(args) <= 1:
            print(json.dumps(catalog(*args), ensure_ascii=False, indent=1))
        elif command == "preview" and len(args) == 1:
            result = preview(json.loads(args[0]) if args[0].lstrip().startswith("{") else args[0])
            graph = result.pop("graph")
            print(graph, json.dumps(result, ensure_ascii=False), sep="\n")
        elif command == "call" and 1 <= len(args) <= 2:
            text = args[1] if len(args) == 2 else "{}"
            arguments = json.loads(sys.stdin.read() if text == "-" else text)
            print(json.dumps(call_tool(args[0], arguments), ensure_ascii=False, indent=1))
        else:
            print(__doc__)
            return 0 if command in ("help", "-h", "--help") else 2
    except (TweenError, OSError, json.JSONDecodeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
