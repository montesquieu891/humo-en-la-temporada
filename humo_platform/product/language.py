"""Rounding, dates and the forbidden-phrase check for text a person reads. Every number carries its uncertainty or says it has none."""
from __future__ import annotations

import math
import re
from datetime import datetime, timedelta, timezone

from humo_platform.epistemic.types import CalibratedProbability, Ensemble, Interval, Uncertainty

ART = timezone(timedelta(hours=-3))
M_PER_DEG = 111_320.0


class External(str):
    """Text written by someone else (titles, agencies, place names). Shown as a quote, always escaped, never checked as ours."""


# Claims HUMO cannot support. The look-behinds allow the sentence that denies the claim.
FORBIDDEN: dict[str, re.Pattern[str]] = {k: re.compile(v, re.IGNORECASE) for k, v in {
    "confirmation": r"\bconfirmad[oa]s?\b",
    "burned area from heat": r"(?<!no equivale a )(?<!no son )(\bhect[aá]reas|\bha|km²) quemad[oa]s",
    "absence of fire": r"(?<!no significa que )\bno (hubo|hay|existe) (un |ning[uú]n )?(incendio|fuego)|\bsin (incendio|fuego)\b|\bfalsa alarma|\bfalso positivo",
    "fire is out": r"(?<!no dice que el fuego se haya )\b(apagado|extinguido|controlado|sofocado)\b",
    "safety": r"\b(zona segura|sin riesgo|sin peligro)\b",
    "early warning": r"(?<!no es una )\balerta\b|tiempo real",
    "cause": r"\b(causad[oa] por|intencional|provocad[oa] por)\b",
    "validated": r"(?<!sin )(?<!no tiene )\bvalidaci[oó]n cient[ií]fica|\bcient[ií]ficamente validad",
    "uncalibrated probability": r"^(?!.*\bcalibrada\b).*\bprobab(ilidad|le|les|lemente)\b",
    "bare foco": r"\bfocos?\b(?! de calor)",  # to a brigade a "foco" is a fire, not a hot pixel
    "machine code": r"\b[a-z0-9]+_[a-z0-9_]+\b",
    "false precision": r"\d[.,]\d{4,}",
}.items()}


def forbidden_phrases(text: str) -> list[str]:
    return [name for name, rx in FORBIDDEN.items() if rx.search(text)]


def clean(text: object, limit: int = 300) -> External:
    """External text on one line: no control or direction-override characters, bounded length."""
    s = "".join(" " if c.isspace() else c for c in str(text))
    s = "".join(c for c in s if c.isprintable() and c not in "\u200e\u200f")
    s = " ".join(s.split())
    return External(s if len(s) <= limit else s[: limit - 1].rstrip() + "…")


def number(x: float, step: float = 1.0) -> str:
    """Spanish number, rounded to `step`."""
    decimals = max(0, -math.floor(math.log10(step) + 1e-9))
    s = f"{round(x / step) * step:,.{decimals}f}"
    return s.replace(",", "\0").replace(".", ",").replace("\0", ".")


def _step(x: float) -> float:
    return 10.0 ** math.floor(math.log10(x) + 1e-9)


def quantity(value: float, unit: str, uncertainty: Uncertainty) -> str:
    """One significant digit of the uncertainty decides the digits of the value; bounds are rounded outwards."""
    v = float(value)
    u = f" {unit}" if unit else ""
    if isinstance(uncertainty, Interval):
        lo, hi = uncertainty.lower, uncertainty.upper
        if not lo <= v <= hi:
            raise ValueError(f"value {v} outside its own interval [{lo}, {hi}]")
        half = (hi - lo) / 2
        if half == 0:
            raise ValueError("a zero-width interval is not an uncertainty: use not_quantified")
        s = _step(min(half, abs(v)) if v else half)
        low, high = math.floor(lo / s + 1e-9) * s, math.ceil(hi / s - 1e-9) * s
        level = f", intervalo del {uncertainty.level * 100:.0f} %" if uncertainty.level else ", rango sin nivel de confianza"
        return f"alrededor de {number(v, s)}{u} (entre {number(low, s)} y {number(high, s)}{u}{level})"
    if isinstance(uncertainty, Ensemble):
        q = uncertainty.quantiles.values()
        s = _step(max(max(q) - min(q), abs(v) / 10, 1e-6))
        return f"alrededor de {number(v, s)}{u} (entre {number(min(q), s)} y {number(max(q), s)}{u} en {uncertainty.n_members} corridas del modelo)"
    s = _step(abs(v)) / (10 if abs(v) >= 10 else 1) if v else 1.0
    return f"alrededor de {number(v, s)}{u} (margen de error no calculado)"


def share(p: float) -> str:
    """Nearest 5 %: no calibration here supports more."""
    if p < 0.05:
        return "menos del 5 %"
    if p > 0.95:
        return "más del 95 %"
    return f"alrededor del {round(p * 20) * 5} %"


def calibrated(u: CalibratedProbability, meaning: str, reference: str) -> str:
    return (f"Probabilidad calibrada de {meaning}: {share(u.p)}. Calibrada con: {reference}. "
            "El resto no es ausencia de fuego: incluye incendios chicos o sin mapear.")


def coordinates(lat: float, lon: float, uncertainty_m: float | None) -> str:
    """As many decimals as the position supports: 375 m gives 3 (one step is 111 m), 2 km gives 2."""
    m = uncertainty_m if uncertainty_m else 1500.0
    d = min(3, max(0, math.ceil(math.log10(M_PER_DEG / m) - 1e-9)))
    pm = "precisión sin dato" if not uncertainty_m else f"± {number(m / 1000, 0.1)} km" if m >= 1000 else f"± {number(math.ceil(m / 100) * 100)} m"
    return f"{lat:.{d}f}, {lon:.{d}f} ({pm})"


def when(t: datetime) -> str:
    return f"{t.astimezone(ART):%d/%m/%Y %H:%M}, hora de Argentina ({t.astimezone(timezone.utc):%d/%m %H:%M} UTC)"


def age(delta: timedelta) -> str:
    h = delta.total_seconds() / 3600
    if h < 1:
        return "menos de una hora"
    n, unit = (int(h), "hora") if h < 48 else (int(h // 24), "día")
    return f"{number(n)} {unit}{'s' if n != 1 else ''}"
