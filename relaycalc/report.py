"""Excel export of settings and coordination results."""

from __future__ import annotations

from io import BytesIO

import pandas as pd
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

FILL = {"OK": "D3F9D8", "MISCOORDINATED": "FFC9C9", "NO OVERLAP": "FFF3BF"}


def excel_bytes(settings: pd.DataFrame, results: pd.DataFrame, study: dict) -> bytes:
    buf = BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xl:
        pd.DataFrame(list(study.items()), columns=["Setting", "Value"]).to_excel(
            xl, sheet_name="Study", index=False)
        settings.to_excel(xl, sheet_name="Relay settings", index=False)
        results.to_excel(xl, sheet_name="Coordination", index=False)

        for ws in xl.book.worksheets:
            for c in ws[1]:
                c.font = Font(bold=True)
            for col in ws.columns:
                width = max(len(str(c.value)) if c.value is not None else 0 for c in col) + 2
                ws.column_dimensions[get_column_letter(col[0].column)].width = min(width, 60)
            ws.freeze_panes = "A2"

        ws = xl.book["Coordination"]
        if len(results):
            status_col = list(results.columns).index("status")
            for row in ws.iter_rows(min_row=2):
                colour = FILL.get(row[status_col].value)
                if colour:
                    for c in row:
                        c.fill = PatternFill("solid", fgColor=colour)
    return buf.getvalue()
