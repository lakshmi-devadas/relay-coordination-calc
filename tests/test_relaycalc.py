import math

import numpy as np
import pytest

from relaycalc.coordination import Relay, check_chain, grade_chain, required_tms
from relaycalc.curves import trip_time, unit_time


@pytest.mark.parametrize("curve, expected", [
    # Reference values at 10 x pickup, TMS 1 (IEC 60255-151 / IEEE C37.112)
    ("IEC Standard Inverse", 2.971),
    ("IEC Very Inverse", 1.500),
    ("IEC Extremely Inverse", 0.808),
    ("IEC Long-Time Inverse", 13.333),
    ("IEEE Very Inverse", 0.689),
])
def test_curve_reference_values(curve, expected):
    assert float(trip_time(1000, 100, 1.0, curve)) == pytest.approx(expected, abs=1e-3)


def test_no_trip_at_or_below_pickup():
    assert math.isinf(float(unit_time(1.0, "IEC Standard Inverse")))
    assert math.isinf(float(unit_time(0.5, "IEC Very Inverse")))


def test_time_scales_linearly_with_tms():
    t1 = trip_time(2000, 200, 0.1, "IEC Very Inverse")
    t2 = trip_time(2000, 200, 0.3, "IEC Very Inverse")
    assert float(t2) == pytest.approx(3 * float(t1))


def test_curve_saturates_above_m_max():
    assert float(trip_time(4000, 100, 1, "IEC Standard Inverse")) == pytest.approx(
        float(trip_time(2000, 100, 1, "IEC Standard Inverse")))


def test_instantaneous_element_overrides():
    t = trip_time([1500, 5000], 300, 0.2, "IEC Standard Inverse", inst_a=4000, inst_delay_s=0.05)
    assert t[0] > 0.05 and t[1] == pytest.approx(0.05)


@pytest.fixture
def chain():
    return [Relay("F1", 300, 0.10, "IEC Standard Inverse", 8000),
            Relay("I1", 800, 0.10, "IEC Standard Inverse", 10000),
            Relay("T1", 1200, 0.10, "IEC Standard Inverse", 12000)]


def test_equal_tms_is_flagged_as_miscoordinated(chain):
    res = check_chain(chain, cti_s=0.3)
    assert (res.status == "MISCOORDINATED").all()


def test_grading_achieves_cti_everywhere(chain):
    graded, _ = grade_chain(chain, cti_s=0.3)
    res = check_chain(graded, cti_s=0.3)
    assert (res.status == "OK").all()
    assert (res.min_margin_s >= 0.3 - 1e-3).all()
    assert graded[0].tms == chain[0].tms  # most downstream relay untouched


def test_graded_tms_is_minimum(chain):
    tms = required_tms(chain[0], chain[1], cti_s=0.3)
    lower = Relay("I1", 800, tms - 0.01, "IEC Standard Inverse", 10000)
    assert check_chain([chain[0], lower], 0.3).status.iloc[0] == "MISCOORDINATED"


def test_upstream_instantaneous_below_fault_cannot_be_graded(chain):
    chain[1].inst_a = 5000  # below F1's 8000 A max fault
    assert required_tms(chain[0], chain[1], 0.3) is None
    _, msgs = grade_chain(chain, 0.3)
    assert "cannot grade" in msgs[0]


def test_worst_margin_can_be_below_max_fault():
    # Very inverse downstream under standard inverse upstream: curves converge at low currents
    down = Relay("D", 400, 0.3, "IEC Very Inverse", 6000)
    up = Relay("U", 500, 0.15, "IEC Standard Inverse", 8000)
    res = check_chain([down, up], 0.3)
    assert res.at_current_a.iloc[0] < down.max_fault_a
