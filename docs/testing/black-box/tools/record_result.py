"""Record test results into the system test sheet.

Run from the repository root. Uses docs/testing/black-box/system-test-cases.xlsx unless the
environment variable SHEET points at another copy (the partner uses their own copy):
    SHEET=docs/testing/black-box/results-partner.xlsx python3 docs/testing/black-box/tools/record_result.py ...

python3 docs/testing/black-box/tools/record_result.py result  TEST-ID Pass|Fail|Blocked|"Not run" "actual text" [screenshot.png] [notes]
python3 docs/testing/black-box/tools/record_result.py defect  TEST-ID High|Medium|Low "what happens" "expected" [screenshot.png] [note]
python3 docs/testing/black-box/tools/record_result.py input   TEST-ID "new Input / test data text"
python3 docs/testing/black-box/tools/record_result.py show    TEST-ID
python3 docs/testing/black-box/tools/record_result.py status
"""
import datetime
import os
import subprocess
import sys

from openpyxl import load_workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.series import SeriesLabel

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
XLSX = os.path.abspath(os.environ.get("SHEET", os.path.join(ROOT, "docs/testing/black-box/system-test-cases.xlsx")))
CASE_TABS = ("Acceptance", "Black-box")
TESTER = subprocess.run(["git", "config", "user.name"], capture_output=True, text=True,
                        cwd=ROOT).stdout.strip() or "Tester"
TODAY = datetime.date.today().isoformat()


def add_chart(wb):
    sm = wb["Summary"]
    chart = BarChart()
    chart.type, chart.grouping = "col", "clustered"
    chart.title, chart.y_axis.title = "Test results", "Test cases"
    chart.add_data(Reference(sm, min_col=2, max_col=3, min_row=5, max_row=8), titles_from_data=False)
    chart.set_categories(Reference(sm, min_col=1, min_row=5, max_row=8))
    chart.series[0].tx = SeriesLabel(v="Acceptance")
    chart.series[1].tx = SeriesLabel(v="Black-box")
    chart.height, chart.width = 7.5, 14
    sm._charts = []
    sm.add_chart(chart, "F3")


def save(wb):
    add_chart(wb)
    wb.calculation.fullCalcOnLoad = True
    wb.save(XLSX)


def find(wb, tid):
    for name in CASE_TABS:
        ws = wb[name]
        for r in range(2, ws.max_row + 1):
            if ws.cell(r, 1).value == tid:
                return ws, r
    sys.exit(f"Unknown test id {tid}")


def main():
    cmd, args = sys.argv[1], sys.argv[2:]
    wb = load_workbook(XLSX)
    if cmd == "result":
        tid, res, actual = args[:3]
        assert res in ("Pass", "Fail", "Blocked", "Not run"), res
        shot = args[3] if len(args) > 3 else None
        notes = args[4] if len(args) > 4 else None
        if res == "Fail" and not shot:
            sys.exit("A Fail needs a screenshot file name")
        ws, r = find(wb, tid)
        ws.cell(r, 11).value, ws.cell(r, 12).value = actual, res
        ws.cell(r, 13).value, ws.cell(r, 14).value = TESTER, TODAY
        if shot:
            ws.cell(r, 15).value = shot
        if notes:
            ws.cell(r, 16).value = notes
        save(wb)
        print(f"{tid}: {res}")
    elif cmd == "defect":
        tid, sev, what, expected = args[:4]
        assert sev in ("High", "Medium", "Low"), sev
        shot = args[4] if len(args) > 4 else None
        note = args[5] if len(args) > 5 else None
        ws, r = find(wb, tid)
        story = ws.cell(r, 2).value
        d = wb["Defects"]
        row = next(i for i in range(2, d.max_row + 1) if not d.cell(i, 1).value)
        for existing in range(2, row):
            if d.cell(existing, 2).value == tid:
                sys.exit(f"Defect for {tid} already logged in row {existing}")
        did = f"D-{row - 1:02d}"
        for c, v in enumerate([did, tid, story, what, expected, sev, "Open", TESTER, TODAY, shot, note], start=1):
            d.cell(row, c).value = v
        save(wb)
        print(f"{did} logged for {tid}")
    elif cmd == "input":
        ws, r = find(wb, args[0])
        ws.cell(r, 9).value = args[1]
        save(wb)
    elif cmd == "show":
        ws, r = find(wb, args[0])
        hdr = [c.value for c in ws[1]]
        for h, c in zip(hdr, ws[r]):
            print(f"{h}: {c.value}")
    elif cmd == "status":
        from collections import Counter
        for name in CASE_TABS:
            ws = wb[name]
            print(name, dict(Counter(ws.cell(r, 12).value or "not yet" for r in range(2, ws.max_row + 1))))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
