# -*- coding: utf-8 -*-
import os, sys, yaml, csv, re
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(__file__))
sys.path.insert(0, os.path.join(ROOT, "src"))

from excel_loader import load_cases, pair_qty_to_part
from payload_builder import build_payload
from postman_api import CPQClient, extract_lines
from validators import build_index, validate_oq_qty


# ========================
# REPORT CONFIG
# ========================
REPORT_DIR = os.path.join(ROOT, "report")
os.makedirs(REPORT_DIR, exist_ok=True)

TIMESTAMP = datetime.now().strftime("%Y%m%d_%H%M%S")
CSV_FILE = os.path.join(REPORT_DIR, f"api_validation_{TIMESTAMP}.csv")

CSV_HEADERS = [
    "CaseId",
    "Stage",
    "OQ Column",
    "Part",
    "Exp",
    "Act",
    "Result",
    "Reason",
    "bs_id"
]


# ======================================================
#           CONSOLE TABLE (VALIDATION ONLY)
# ======================================================
def print_table(title, headers, rows):
    print("\n" + "=" * 140)
    print(title)
    print("=" * 140)

    # calculate max width per column
    col_widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            col_widths[i] = max(col_widths[i], len(str(cell)))

    def fmt_row(row):
        return " | ".join(
            str(cell).ljust(col_widths[i]) for i, cell in enumerate(row)
        )

    header_line = fmt_row(headers)
    separator = "-" * len(header_line)

    print(header_line)
    print(separator)
    for row in rows:
        print(fmt_row(row))


def init_csv():
    with open(CSV_FILE, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow(CSV_HEADERS)


def normalize_reason(result, reason):
    if result == "FAIL" and reason == "BOM_qty_match":
        return "BOM_qty_mismatch"
    return reason


def extract_column_from_exception(msg: str):
    m = re.search(r"\[\s*([^\]]+)\s*\]", msg)
    return m.group(1) if m else None


def append_csv(rows, bs_id):
    with open(CSV_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        for r in rows:
            writer.writerow([
                r[0], r[1], r[2], r[3],
                r[4], r[5], r[6], r[7],
                bs_id
            ])


def main():
    init_csv()

    client = CPQClient(
        os.getenv("BASE"),
        {"Accept": "application/json"},
        60,
        os.getenv("BM_USER"),
        os.getenv("BM_PASS"),
    )

    cases = load_cases(os.getenv("EXCEL"), os.getenv("SHEET"))

    for case in cases:
        case_id = case.get("case_id")
        print("\n================ NEW CASE ================")

        try:
            os.environ["BS_ID"] = ""
            os.environ["CACHE_ID"] = "-1"
            client.cache_id_env = "-1"

            opp = case["inputs"].get("I_OpportunityType", "").upper()
            base_bs_id = os.getenv("BS_ID_ASP") if opp == "ASP" else os.getenv("BS_ID_NON_ASP")

            copy_json = client.copy_quote(base_bs_id).json()
            new_bs_id = copy_json["documents"]["bs_id"]
            os.environ["BS_ID"] = str(new_bs_id)

            payload = build_payload(case["inputs"], os.getenv("MAP"))
            cfg_json = client.configure_sg(payload).json()
            cache_id = cfg_json["cacheInstanceId"]
            client.cache_id_env = cache_id

            pairs = pair_qty_to_part(case)

            # ========================
            # UPDATE API
            # ========================
            upd_json = client.update(cache_id).json()

            upd_bom_lines = extract_lines(
                upd_json,
                "_bom.items",
                "partDisplayNumber",
                "quantity"
            )

            # ========================
            # BOM SNAPSHOT (AS-IS)
            # ========================
            print("\n===== BOM ITEMS (UPDATE API) =====")
            bom_snapshot_rows = []

            for pn, qty in upd_bom_lines:
                print(f"PN: {pn} | QTY: {qty}")
                bom_snapshot_rows.append([
                    case_id,
                    "BOM_SNAPSHOT",
                    None,
                    pn,
                    None,
                    qty,
                    "INFO",
                    "BOM from Update API"
                ])

            print("=================================\n")

            append_csv(bom_snapshot_rows, new_bs_id)

            # ========================
            # VALIDATION (UNCHANGED)
            # ========================
            upd_bom_idx = build_index(upd_bom_lines)

            rows = []
            for r in validate_oq_qty(pairs, upd_bom_idx, label="BOM"):
                result = "PASS" if r.get("pass") else "FAIL"
                reason = normalize_reason(result, r.get("type"))
                rows.append([
                    case_id,
                    "UPDATE_BOM",
                    r.get("column"),
                    r.get("part"),
                    r.get("expected"),
                    r.get("actual"),
                    result,
                    reason
                ])

            print_table(
                f"CASE {case_id} – UPDATE BOM VALIDATION",
                ["CaseId","Stage","OQ Column","Part","Exp","Act","Result","Reason"],
                rows
            )

            append_csv(rows, new_bs_id)
            client.add_to_quote(cache_id)
            print("✅ CASE COMPLETED SUCCESSFULLY")

        except Exception as e:
            raw = str(e)
            col = extract_column_from_exception(raw)

            reason = f"EXCEPTION: {raw}"
            if col:
                reason = f"EXCEPTION: {raw} | column={col}"

            print(f"❌ CASE {case_id} FAILED → {reason}")

            append_csv([[case_id, "EXCEPTION", None, None, None, None, "FAIL", reason]], os.getenv("BS_ID"))
            continue

    print(f"\n✅ REPORT GENERATED: {CSV_FILE}\n")


if __name__ == "__main__":
    main()
