"""Coordination checks for a radial chain of overcurrent relays.

Relays are listed from the load end (most downstream) to the source end.
For each adjacent pair, the upstream relay must be slower than the downstream relay by at
least the coordination time interval (CTI) for every through-fault current the downstream
relay can see - from where both relays start to operate up to the maximum fault current at
the downstream relay's location.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .curves import trip_time, unit_time


@dataclass
class Relay:
    name: str
    pickup_a: float          # 51 pickup, primary A
    tms: float               # time multiplier / time dial
    curve: str
    max_fault_a: float       # maximum fault current at this relay's location, primary A
    inst_a: float | None = None
    inst_delay_s: float = 0.05

    def time(self, current_a, m_max: float = 20.0):
        return trip_time(current_a, self.pickup_a, self.tms, self.curve,
                         self.inst_a, self.inst_delay_s, m_max)


def _check_range(down: Relay, up: Relay, points: int = 200) -> np.ndarray:
    """Through-fault currents where both relays would operate, log-spaced."""
    low = max(down.pickup_a, up.pickup_a) * 1.05
    high = down.max_fault_a
    if high <= low:
        return np.array([])
    return np.geomspace(low, high, points)


def check_pair(down: Relay, up: Relay, cti_s: float, m_max: float = 20.0) -> dict:
    """Worst-case margin between one downstream/upstream pair."""
    currents = _check_range(down, up)
    if currents.size == 0:
        return {"pair": f"{down.name} -> {up.name}", "status": "NO OVERLAP",
                "min_margin_s": None, "at_current_a": None,
                "t_down_s": None, "t_up_s": None,
                "note": "Downstream max fault is below where both relays pick up"}

    t_down = down.time(currents, m_max)
    t_up = up.time(currents, m_max)
    margin = t_up - t_down
    k = int(np.argmin(margin))
    ok = margin[k] >= cti_s - 1e-9
    note = ""
    if up.inst_a and up.inst_a <= down.max_fault_a:
        note = (f"{up.name} instantaneous ({up.inst_a:.0f} A) operates for faults below "
                f"{down.name}'s max fault ({down.max_fault_a:.0f} A)")
    return {
        "pair": f"{down.name} -> {up.name}",
        "status": "OK" if ok else "MISCOORDINATED",
        "min_margin_s": round(float(margin[k]), 3),
        "at_current_a": round(float(currents[k]), 0),
        "t_down_s": round(float(t_down[k]), 3),
        "t_up_s": round(float(t_up[k]), 3),
        "note": note,
    }


def check_chain(relays: list[Relay], cti_s: float, m_max: float = 20.0) -> pd.DataFrame:
    rows = [check_pair(relays[i], relays[i + 1], cti_s, m_max) for i in range(len(relays) - 1)]
    return pd.DataFrame(rows, columns=["pair", "status", "min_margin_s", "at_current_a",
                                       "t_down_s", "t_up_s", "note"])


def required_tms(down: Relay, up: Relay, cti_s: float, step: float = 0.01,
                 m_max: float = 20.0) -> float | None:
    """Smallest upstream TMS (rounded up to `step`) that achieves the CTI over the full range.

    The inverse-time part scales linearly with TMS, so the requirement at each current is
    (t_down + CTI) / t_unit_up. Returns None if the upstream instantaneous element makes
    coordination impossible regardless of TMS.
    """
    currents = _check_range(down, up)
    if currents.size == 0:
        return up.tms
    if up.inst_a and up.inst_a <= down.max_fault_a:
        return None
    need = (down.time(currents, m_max) + cti_s) / unit_time(currents / up.pickup_a, up.curve, m_max)
    tms = float(np.max(need))
    return math.ceil(tms / step - 1e-9) * step


def grade_chain(relays: list[Relay], cti_s: float, step: float = 0.01,
                m_max: float = 20.0) -> tuple[list[Relay], list[str]]:
    """Set each upstream TMS to the minimum that coordinates with the relay below it.

    Works from the load end upwards, so each grading uses the already-graded relay below.
    The most downstream relay keeps its TMS. Returns (new relays, messages).
    """
    graded = [Relay(**vars(relays[0]))]
    messages = []
    for r in relays[1:]:
        new = Relay(**vars(r))
        tms = required_tms(graded[-1], new, cti_s, step, m_max)
        if tms is None:
            messages.append(f"{r.name}: cannot grade - its instantaneous pickup is below "
                            f"{graded[-1].name}'s max fault current. Raise or disable the 50 element.")
        else:
            new.tms = round(tms, 4)
            messages.append(f"{r.name}: TMS {r.tms:g} -> {new.tms:g}")
        graded.append(new)
    return graded, messages


def relays_from_table(df: pd.DataFrame) -> list[Relay]:
    """Build relays from a table with the column names used in the app."""
    out = []
    for _, row in df.iterrows():
        if pd.isna(row["Relay"]) or str(row["Relay"]).strip() == "":
            continue
        inst = row.get("Inst pickup (A)")
        out.append(Relay(
            name=str(row["Relay"]).strip(),
            pickup_a=float(row["Pickup (A)"]),
            tms=float(row["TMS"]),
            curve=str(row["Curve"]),
            max_fault_a=float(row["Max fault (A)"]),
            inst_a=None if inst is None or pd.isna(inst) or float(inst) <= 0 else float(inst),
        ))
    return out


def relays_to_table(relays: list[Relay]) -> pd.DataFrame:
    return pd.DataFrame([{
        "Relay": r.name, "Curve": r.curve, "Pickup (A)": r.pickup_a, "TMS": r.tms,
        "Inst pickup (A)": r.inst_a, "Max fault (A)": r.max_fault_a,
    } for r in relays])
