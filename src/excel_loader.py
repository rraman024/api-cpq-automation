# -*- coding: utf-8 -*-
import pandas as pd
from typing import Any, Dict, List

NA_TOKENS = {"NA", "_NA", "N/A"}

def is_na(val: Any) -> bool:
    if val is None:
        return True
    if isinstance(val, float) and pd.isna(val):
        return True
    s = str(val).strip()
    return s == "" or s.upper() in NA_TOKENS


def norm_suffix(col: str) -> str:
    suffix = col.split("_", 1)[1] if "_" in col else col
    return suffix.lower().replace(" ", "").replace("-", "")


# ✅ NEW: canonical suffix for OP/OQ pairing
def canon_suffix(col: str) -> str:
    """
    Normalize suffix for pairing OP_ and OQ_ columns.
    Removes business-only prefixes like QLOnly / QLQ.
    """
    suffix = col.split("_", 1)[1] if "_" in col else col
    s = suffix.lower().replace(" ", "").replace("-", "")

    if s.startswith("qlonly"):
        s = s[len("qlonly"):]
    if s.startswith("qlq"):
        s = s[len("qlq"):]

    return s


def _norm_name(s: str) -> str:
    return "".join(str(s).strip().lower().split())


def _is_yes(val: Any) -> bool:
    if is_na(val):
        return False
    t = str(val).strip().lower()
    return t in {"y", "yes", "true", "1"}


def load_cases(path: str, sheet: str = "Cases") -> List[Dict[str, Any]]:
    df = pd.read_excel(path, sheet_name=sheet, engine="openpyxl")
    cols = [str(c) for c in df.columns]

    # detect Testing Required
    testing_col = None
    for c in cols:
        if _norm_name(c).startswith("testingrequired"):
            testing_col = c
            break

    # ✅ NOTE:
    # We no longer block OP_QLOnly / OQ_QLQ here.
    # Pairing will be handled via canon_suffix()
    ignore = set()

    i_cols = [c for c in cols if c.startswith("I_")]
    op_cols = [c for c in cols if c.startswith("OP_")]
    oq_cols = [c for c in cols if c.startswith("OQ_")]

    cases: List[Dict[str, Any]] = []

    for _, row in df.iterrows():
        if testing_col and not _is_yes(row.get(testing_col)):
            continue

        has_i = any(not is_na(row[c]) for c in i_cols)
        has_o = any(not is_na(row[c]) for c in (op_cols + oq_cols))
        if not (has_i and has_o):
            continue

        inputs = {c: str(row[c]).strip() for c in i_cols if not is_na(row[c])}
        parts  = {c: str(row[c]).strip() for c in op_cols if not is_na(row[c])}

        qtys = {}
        for c in oq_cols:
            if not is_na(row[c]):
                try:
                    qtys[c] = int(float(str(row[c]).replace(",", "")))
                except Exception:
                    qtys[c] = str(row[c]).strip()

        case_id = None
        if "CaseId" in row.index and not is_na(row["CaseId"]):
            case_id = str(row["CaseId"]).strip()

        cases.append({
            "case_id": case_id,
            "inputs": inputs,
            "parts": parts,
            "qtys": qtys
        })

    return cases


def pair_qty_to_part(case: Dict[str, Any]):
    """
    ✅ FINAL FIX:
    Pair OP_QLOnly_xxx with OQ_QLQ_xxx correctly
    by using canonical suffix.
    """
    op_by_suf = {canon_suffix(c): c for c in case["parts"].keys()}
    pairs = []

    for oq_col, qty in case["qtys"].items():
        suf = canon_suffix(oq_col)
        op_col = op_by_suf.get(suf)
        part = case["parts"].get(op_col) if op_col else None
        pairs.append((oq_col, op_col, part, qty))

    return pairs