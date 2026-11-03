"""Inverse-time overcurrent (51) characteristics.

IEC 60255-151:   t = TMS * k / (M**a - 1)
IEEE C37.112:    t = TD  * (A / (M**p - 1) + B)

M = I / Is (multiple of pickup). Below M = 1 the relay does not operate.
Many numerical relays stop getting faster above a fixed multiple (often 20 x Is);
`m_max` reproduces that so the curve flattens instead of continuing to fall.
"""

from __future__ import annotations

import numpy as np

# name: (family, constant-1, constant-2, constant-3)
CURVES: dict[str, tuple[str, float, float, float]] = {
    # IEC 60255-151: (k, alpha)
    "IEC Standard Inverse": ("IEC", 0.14, 0.02, 0.0),
    "IEC Very Inverse": ("IEC", 13.5, 1.0, 0.0),
    "IEC Extremely Inverse": ("IEC", 80.0, 2.0, 0.0),
    "IEC Long-Time Inverse": ("IEC", 120.0, 1.0, 0.0),
    # IEEE C37.112: (A, p, B)
    "IEEE Moderately Inverse": ("IEEE", 0.0515, 0.02, 0.114),
    "IEEE Very Inverse": ("IEEE", 19.61, 2.0, 0.491),
    "IEEE Extremely Inverse": ("IEEE", 28.2, 2.0, 0.1217),
}


def unit_time(m, curve: str, m_max: float = 20.0):
    """Operating time at TMS/TD = 1 for multiple(s) of pickup `m`. Returns inf where m <= 1."""
    if curve not in CURVES:
        raise ValueError(f"Unknown curve '{curve}'. Choose from: {', '.join(CURVES)}")
    family, c1, c2, c3 = CURVES[curve]
    m = np.minimum(np.asarray(m, dtype=float), m_max)
    with np.errstate(divide="ignore", invalid="ignore"):
        denom = np.power(m, c2) - 1.0
        t = c1 / denom + (c3 if family == "IEEE" else 0.0)
    return np.where(m > 1.0, t, np.inf)


def trip_time(current_a, pickup_a: float, tms: float, curve: str,
              inst_a: float | None = None, inst_delay_s: float = 0.05, m_max: float = 20.0):
    """Relay operating time in seconds for primary current(s) `current_a`.

    pickup_a      51 element pickup, primary amps
    tms           time multiplier (IEC TMS or IEEE time dial)
    inst_a        optional 50 (instantaneous) pickup, primary amps; None = disabled
    inst_delay_s  definite time of the 50 element
    """
    if pickup_a <= 0 or tms <= 0:
        raise ValueError("pickup and TMS must be positive")
    i = np.asarray(current_a, dtype=float)
    t = tms * unit_time(i / pickup_a, curve, m_max)
    if inst_a:
        t = np.where(i >= inst_a, np.minimum(t, inst_delay_s), t)
    return t
