# -*- coding: utf-8 -*-
from typing import Any, Dict, List, Tuple

def normalize_part(p: Any) -> str:
    # Used ONLY for comparison / keying
    return "".join(ch for ch in str(p) if ch.isalnum()).upper()

def to_num(x: Any):
    try:
        s = str(x).replace(",", "").strip()
        return int(float(s))
    except Exception:
        return x

def build_index(lines: List[Tuple[Any, Any]], dedup: str = "sum") -> Dict[str, Any]:
    """
    BOM side:
    - key   = normalized part (for comparison)
    - value = summed quantity
    """
    idx: Dict[str, Any] = {}
    for pn, qty in lines:
        if pn is None:
            continue
        key = normalize_part(pn)
        q = to_num(qty)
        if key in idx:
            if dedup == "sum" and isinstance(q, (int, float)) and isinstance(idx[key], (int, float)):
                idx[key] += q
        else:
            idx[key] = q
    return idx

def validate_oq_qty(
    pairs: List[Tuple[str, str, Any, Any]],
    idx: Dict[str, Any],
    label: str = "bom"
) -> List[Dict[str, Any]]:

    results: List[Dict[str, Any]] = []

    # ✅ Aggregate Excel expected qty per part
    excel_exp: Dict[str, int] = {}
    excel_cols: Dict[str, List[str]] = {}
    excel_part_display: Dict[str, str] = {}

    for oq_col, op_col, pn, qty in pairs:
        if not pn:
            continue

        # ✅ Rule‑1: Ignore OC parts
        if "OC" in str(oq_col).upper():
            continue

        norm_key = normalize_part(pn)
        q = to_num(qty)

        if not isinstance(q, (int, float)):
            continue

        # sum expected qty
        excel_exp[norm_key] = excel_exp.get(norm_key, 0) + q
        excel_cols.setdefault(norm_key, []).append(oq_col)

        # ✅ store ORIGINAL part number for display (first occurrence)
        excel_part_display.setdefault(norm_key, str(pn))

    # ✅ Compare aggregated Excel vs BOM
    for norm_key, exp_sum in excel_exp.items():
        display_pn = excel_part_display.get(norm_key, norm_key)

        if norm_key not in idx:
            results.append({
                "type": f"{label}_qty_part_missing",
                "column": ",".join(excel_cols.get(norm_key, [])),
                "part": display_pn,          # ✅ ORIGINAL FORMAT
                "expected": exp_sum,
                "actual": "missing",
                "pass": False
            })
            continue

        act = idx[norm_key]
        results.append({
            "type": f"{label}_qty_match",
            "column": ",".join(excel_cols.get(norm_key, [])),
            "part": display_pn,              # ✅ ORIGINAL FORMAT
            "expected": exp_sum,
            "actual": act,
            "pass": exp_sum == act
        })

    return results