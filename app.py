"""Streamlit app: IDMT overcurrent relay coordination for a radial feeder.

Run locally:  streamlit run app.py
"""

from datetime import datetime

import pandas as pd
import streamlit as st

from relaycalc.coordination import (check_chain, grade_chain, relays_from_table,
                                    relays_to_table)
from relaycalc.curves import CURVES
from relaycalc.plotting import tcc_figure
from relaycalc.report import excel_bytes

st.set_page_config(page_title="Relay Coordination Calculator", page_icon="⚡", layout="wide")

EXAMPLE = pd.DataFrame([
    {"Relay": "Feeder F1", "Curve": "IEC Standard Inverse", "Pickup (A)": 300.0, "TMS": 0.10,
     "Inst pickup (A)": None, "Max fault (A)": 8000.0},
    {"Relay": "Incomer I1", "Curve": "IEC Standard Inverse", "Pickup (A)": 800.0, "TMS": 0.10,
     "Inst pickup (A)": None, "Max fault (A)": 10000.0},
    {"Relay": "Transformer T1 (11 kV side)", "Curve": "IEC Standard Inverse", "Pickup (A)": 1200.0,
     "TMS": 0.10, "Inst pickup (A)": None, "Max fault (A)": 12000.0},
])

if "table" not in st.session_state:
    st.session_state.table = EXAMPLE.copy()
if "editor_key" not in st.session_state:
    st.session_state.editor_key = 0

# ---------- Sidebar ----------
with st.sidebar:
    st.header("Study settings")
    cti = st.number_input("Coordination time interval, CTI (s)", 0.1, 1.0, 0.30, 0.05,
                          help="Typical: 0.3 s for numerical relays, 0.4 s with electromechanical relays")
    tms_step = st.selectbox("TMS step for grading", [0.01, 0.025, 0.05], index=0)
    m_max = st.number_input("Curve saturates at (× pickup)", 10.0, 50.0, 20.0, 1.0,
                            help="Many relays stop getting faster above 20 × Is")
    st.divider()
    if st.button("Reset to example"):
        st.session_state.table = EXAMPLE.copy()
        st.session_state.editor_key += 1
        st.rerun()
    st.caption("Currents are primary amps referred to one voltage level. "
               "Order relays from the load end (top) to the source (bottom).")

# ---------- Main ----------
st.title("⚡ Relay Coordination Calculator")
st.write("IDMT overcurrent grading for a radial feeder: IEC 60255 and IEEE C37.112 curves, "
         "automatic CTI checks across the full fault range, and one-click TMS grading.")

edited = st.data_editor(
    st.session_state.table,
    key=f"editor_{st.session_state.editor_key}",
    num_rows="dynamic",
    use_container_width=True,
    column_config={
        "Curve": st.column_config.SelectboxColumn(options=list(CURVES), required=True, width="medium"),
        "Pickup (A)": st.column_config.NumberColumn(min_value=1.0, format="%.0f", required=True),
        "TMS": st.column_config.NumberColumn(min_value=0.01, max_value=10.0, step=0.01, format="%.3f", required=True),
        "Inst pickup (A)": st.column_config.NumberColumn(min_value=0.0, format="%.0f",
                                                         help="Leave blank to disable the 50 element"),
        "Max fault (A)": st.column_config.NumberColumn(min_value=1.0, format="%.0f", required=True),
    },
)

try:
    relays = relays_from_table(edited)
except (ValueError, TypeError, KeyError) as exc:
    st.error(f"Check the table: {exc}")
    st.stop()

if len(relays) < 2:
    st.info("Add at least two relays to check coordination.")
    st.stop()

results = check_chain(relays, cti, m_max)

col_btn, col_msg = st.columns([1, 3])
with col_btn:
    if st.button("Auto-grade TMS", type="primary",
                 help="Keeps the most downstream TMS and sets each upstream relay to the minimum TMS that meets the CTI"):
        graded, msgs = grade_chain(relays, cti, tms_step, m_max)
        st.session_state.table = relays_to_table(graded)
        st.session_state.grade_msgs = msgs
        st.session_state.editor_key += 1
        st.rerun()
with col_msg:
    for m in st.session_state.pop("grade_msgs", []):
        (st.warning if "cannot" in m else st.success)(m)

bad = (results["status"] == "MISCOORDINATED").sum()
c1, c2, c3 = st.columns(3)
c1.metric("Relay pairs", len(results))
c2.metric("Miscoordinated", int(bad))
worst = results["min_margin_s"].dropna()
c3.metric("Worst margin (s)", f"{worst.min():.3f}" if len(worst) else "–", help=f"Target ≥ {cti:.2f} s")

st.plotly_chart(tcc_figure(relays, m_max), use_container_width=True)

st.subheader("Coordination check")
st.dataframe(
    results.style.map(lambda v: "background-color: rgba(201,42,42,.25)" if v == "MISCOORDINATED"
                      else ("background-color: rgba(43,138,62,.25)" if v == "OK" else ""), subset=["status"]),
    use_container_width=True, hide_index=True,
    column_config={
        "pair": "Pair (downstream → upstream)", "status": "Status", "note": "Note",
        "min_margin_s": st.column_config.NumberColumn("Min margin (s)", format="%.3f"),
        "at_current_a": st.column_config.NumberColumn("At current (A)", format="%.0f"),
        "t_down_s": st.column_config.NumberColumn("Downstream t (s)", format="%.3f"),
        "t_up_s": st.column_config.NumberColumn("Upstream t (s)", format="%.3f"),
    },
)

study = {"Generated": datetime.now().strftime("%Y-%m-%d %H:%M"), "CTI (s)": cti,
         "Curve saturation (× Is)": m_max, "Relays": len(relays),
         "Miscoordinated pairs": int(bad)}
st.download_button("Download Excel report", excel_bytes(relays_to_table(relays), results, study),
                   file_name="relay_coordination.xlsx",
                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

with st.expander("How the check works"):
    st.markdown(f"""
- **Curves:** IEC 60255-151 `t = TMS·k / (M^α − 1)` and IEEE C37.112 `t = TD·(A / (M^p − 1) + B)`, where `M = I / Is`, capped at {m_max:g} × Is.
- **Check range:** for each pair, every through-fault current from 1.05 × the higher pickup up to the downstream relay's maximum fault current. The table reports the *worst* margin and where it occurs, which is not always at maximum fault.
- **Auto-grade:** the inverse-time part scales linearly with TMS, so the minimum upstream TMS is `max over I of (t_down(I) + CTI) / t_unit_up(I)`, rounded up to the chosen step. Grading runs from the load end upwards.
- **Instantaneous (50):** if an upstream 50 pickup is below the downstream max fault, no TMS can fix it; the app says so instead of grading.
- **Not modelled:** CT saturation, relay/breaker tolerance beyond the CTI, directional elements, earth-fault elements, fuses.
""")
st.caption("For study and learning. Verify settings against relay manuals and site data before use.")
