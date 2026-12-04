# relay-coordination-calc ⚡

![Tests](https://github.com/lakshmi-devadas/relay-coordination-calc/actions/workflows/tests.yml/badge.svg)

**A Streamlit web app for IDMT overcurrent relay coordination on a radial feeder.**
Enter relay settings in a table and the app plots the time-current curves. It checks the coordination time interval (CTI) across the full through-fault range and can grade every upstream TMS in one click.

**▶ Live app:** https://relay-coordination.streamlit.app

| Before grading (equal TMS 0.1) | After one click on **Auto-grade TMS** |
|---|---|
| ![Before](docs/before.png) | ![After](docs/after.png) |

---

## Features

- **Curves:** IEC 60255-151 (Standard, Very, Extremely and Long-Time Inverse) and IEEE C37.112 (Moderately, Very and Extremely Inverse)
- **Instantaneous (50) element**, with a configurable definite time
- **Curve saturation** at a set multiple of pickup (default 20 × Is), as numerical relays do
- **Full-range CTI check:** every adjacent pair is checked from where both relays pick up up to the downstream maximum fault, and the result reports the *worst* margin and the current where it occurs
- **Auto-grade:** keeps the most downstream TMS and sets each upstream relay to the minimum TMS (rounded up to your relay's step) that meets the CTI
- **Excel export** of the settings and the colour-coded coordination results

## Worked example (built into the app)

An 11 kV radial system with three Standard Inverse relays, all set to TMS 0.1:

| Relay | Pickup (A) | Max fault at location (A) | TMS before | TMS after grading |
|---|---|---|---|---|
| Feeder F1 | 300 | 8,000 | 0.10 | 0.10 (reference) |
| Incomer I1 | 800 | 10,000 | 0.10 | **0.18** |
| Transformer T1 (11 kV side) | 1,200 | 12,000 | 0.10 | **0.25** |

Before grading, both pairs fail with margins of only 0.070 s and 0.053 s against a 0.3 s CTI. After grading, both pass, and the worst margin is 0.308 s.

## How the check works

```
IEC:   t = TMS · k / (M^α − 1)                M = I / Is, capped at M_max
IEEE:  t = TD  · (A / (M^p − 1) + B)
```

For each downstream → upstream pair, the app evaluates both curves at 200 log-spaced currents. The range runs from 1.05 × the higher pickup up to the downstream relay's maximum fault current, and `margin(I) = t_up(I) − t_down(I)` must be at least the CTI everywhere.

The inverse-time part scales linearly with TMS, so the minimum upstream TMS has a closed form:

```
TMS_up = max over I of  (t_down(I) + CTI) / t_unit_up(I)
```

If an upstream instantaneous pickup is below the downstream maximum fault current, no TMS can fix the problem. The app says so instead of grading.

**Not modelled:** CT saturation, directional and earth-fault elements, fuses, and transformer damage curves. This tool is for study and learning; always verify settings against relay manuals and site data.

## Run it locally

```bash
git clone https://github.com/lakshmi-devadas/relay-coordination-calc.git
cd relay-coordination-calc
pip install -r requirements.txt
streamlit run app.py
```

Run the tests with `python -m pytest -q`. There are 16 tests, including two that click through the app headlessly with Streamlit's `AppTest`.

## Project layout

```
relaycalc/
├── curves.py        IEC / IEEE curve equations, 50 element, saturation
├── coordination.py  pair checks, worst-margin search, closed-form TMS grading
├── plotting.py      log-log TCC plot (Plotly)
└── report.py        Excel export
app.py               Streamlit UI
tests/               curve reference values, grading logic, app click-through
```

## What I learned

- **The worst margin isn't always at maximum fault.** I first assumed checking the CTI at the downstream relay's max fault current was enough. One of my tests proved otherwise: with a Very Inverse relay (400 A) under a Standard Inverse relay (500 A), the worst margin was at about 631 A, far below the 6,000 A max fault. The two curve shapes converge near pickup, so a single-point check would have passed a miscoordinated pair. That's why the app scans the whole through-fault range and reports where the worst margin occurs.
- **Curve saturation changes the grading.** Numerical relays stop getting faster above about 20 × Is. In the example, Feeder F1 (300 A pickup) saturates at 6,000 A, but its max fault is 8,000 A, so between those currents its time stays flat instead of falling. That makes F1 slower than the pure equation suggests, which shrinks the margin to the incomer. Ignoring saturation would under-estimate the TMS the incomer needs.
- **What I'd add next:** earth-fault (51N) grading as a second chain. Earth faults are the most common fault type and have much lower currents, so phase-overcurrent settings alone don't prove the system is protected.

## Roadmap

- [ ] Earth-fault (51N) grading as a second chain
- [ ] Fuse curves for the downstream device
- [ ] Transformer damage curve and inrush point on the TCC
- [ ] Import settings from CSV

## License

MIT
