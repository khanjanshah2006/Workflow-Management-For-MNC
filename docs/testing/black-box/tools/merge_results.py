"""Merge the partner's results into docs/testing/black-box/system-test-cases.xlsx.

    python3 docs/testing/black-box/tools/merge_results.py docs/testing/black-box/results-partner.xlsx

Copies Actual, Result, Tester, Date, Screenshot and Notes for every case the partner ran,
matched by Test ID. It refuses to overwrite a case that already has a Result in the main
sheet, except ST-AUTH-01, whose Notes are appended. Partner defects are added to the
Defects tab with new numbers. Run it once; it stops if it finds the partner's defects
already merged.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from openpyxl import load_workbook  # noqa: E402

import record_result as rr  # noqa: E402

SHARED_ROW = "ST-AUTH-01"


def rows_by_id(wb):
    out = {}
    for name in rr.CASE_TABS:
        ws = wb[name]
        for r in range(2, ws.max_row + 1):
            tid = ws.cell(r, 1).value
            if tid:
                out[tid] = (ws, r)
    return out


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main_wb = load_workbook(rr.XLSX)
    part_wb = load_workbook(sys.argv[1])
    dst, src = rows_by_id(main_wb), rows_by_id(part_wb)

    conflicts, copied = [], 0
    for tid, (ws, r) in src.items():
        res = ws.cell(r, 12).value
        notes = ws.cell(r, 16).value
        if tid == SHARED_ROW:
            if notes:
                dws, dr = dst[tid]
                old = dws.cell(dr, 16).value
                dws.cell(dr, 16).value = f"{old}\n{notes}" if old else notes
            continue
        if not res:
            continue
        if ws.cell(r, 5).value != "B":
            conflicts.append(f"{tid}: partner recorded a case owned by A")
            continue
        if tid not in dst:
            conflicts.append(f"{tid}: not in the main sheet")
            continue
        dws, dr = dst[tid]
        if dws.cell(dr, 12).value:
            conflicts.append(f"{tid}: main sheet already has '{dws.cell(dr, 12).value}'")
            continue
        for c in range(11, 17):
            dws.cell(dr, c).value = ws.cell(r, c).value
        copied += 1
    if conflicts:
        sys.exit("Nothing saved. Fix these first:\n  " + "\n  ".join(conflicts))

    d_src, d_dst = part_wb["Defects"], main_wb["Defects"]
    src_defects = [[d_src.cell(r, c).value for c in range(1, 12)]
                   for r in range(2, d_src.max_row + 1) if d_src.cell(r, 2).value]
    existing = {(d_dst.cell(r, 2).value, d_dst.cell(r, 4).value) for r in range(2, d_dst.max_row + 1)}
    if any((d[1], d[3]) in existing for d in src_defects):
        sys.exit("Partner defects are already in the main sheet; nothing saved.")
    row = next(i for i in range(2, d_dst.max_row + 2) if not d_dst.cell(i, 1).value)
    for d in src_defects:
        d[0] = f"D-{row - 1:02d}"
        for c, v in enumerate(d, start=1):
            d_dst.cell(row, c).value = v
        row += 1

    rr.save(main_wb)
    print(f"Merged {copied} results and {len(src_defects)} defects from {sys.argv[1]}")


if __name__ == "__main__":
    main()
