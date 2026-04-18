# -*- coding: utf-8 -*-
import yaml

# ---------------------------------------
# BOOLEAN NORMALIZER
# ---------------------------------------
def to_bool(val):
    if isinstance(val, bool):
        return val
    if val is None:
        return val
    v = str(val).strip().lower()
    if v in ("true", "yes", "y", "1"):
        return True
    if v in ("false", "no", "n", "0"):
        return False
    return val

# ---------------------------------------
# INTEGER NORMALIZER
# ---------------------------------------
def to_int(val, key):
    try:
        return int(float(str(val).replace(",", "").strip()))
    except Exception:
        raise AssertionError(f"{key} must be numeric, got '{val}'")

# ---------------------------------------
# JSON PATH SETTER
# ---------------------------------------
def set_by_path(obj, path, value):
    cur = obj
    keys = path.split(".")
    for k in keys[:-1]:
        cur = cur.setdefault(k, {})
    cur[keys[-1]] = value

# ---------------------------------------
# MAIN PAYLOAD BUILDER
# ---------------------------------------
def build_payload(inputs: dict, mapping_yaml_path: str) -> dict:
    mapping = yaml.safe_load(open(mapping_yaml_path, "r", encoding="utf-8"))

    payload = {
        "mode": "ADDCONFIG"
    }

    for excel_key, excel_val in inputs.items():

        # Skip
        if excel_key == "I_OpportunityType":
            continue

        # ---------------------------------------
        # Product Access Catalog
        # ---------------------------------------
        if excel_key == "I_Access":
            items = []
            for v in str(excel_val).split(","):
                v = v.strip()
                if v:
                    items.append({
                        "value": v,
                        "displayValue": v.upper()
                    })
            payload["productAccessCatalog"] = {
                "value": {"items": items},
                "locked": True
            }
            continue

        # ---------------------------------------
        # ✅ Advisor Plus (Postman-style)
        # Excel column: I_Advisor Plus
        # ---------------------------------------
        if excel_key == "I_Advisor Plus":
            payload["svc_SES_AdvisorPlus"] = {
                "value": to_bool(excel_val),
                "locked": False
            }
            continue

        # ---------------------------------------
        # ✅ Training Units (Postman-style)
        # Excel column: I_Tunits
        # ---------------------------------------
        if excel_key == "I_Tunits":
            payload["svc_trainingUnits"] = {
                "value": to_int(excel_val, excel_key),
                "locked": True
            }
            continue

        # ---------------------------------------
        # Normal mapping
        # ---------------------------------------
        mapping_entry = mapping.get(excel_key)
        if not mapping_entry:
            continue

        if "::" in mapping_entry:
            json_path, directive = mapping_entry.split("::", 1)
        else:
            json_path, directive = mapping_entry, ""

        # Numeric handling
        if (
            "qty" in json_path.lower()
            or "tb" in json_path.lower()
            or "term" in json_path.lower()
            or json_path.lower().endswith("days")
        ):
            value = to_int(excel_val, excel_key)
        else:
            value = to_bool(excel_val)

        # Nested dropdowns only
        if directive == "nested":
            value = {
                "value": {
                    "value": value
                }
            }

        set_by_path(payload, json_path, value)

    return payload