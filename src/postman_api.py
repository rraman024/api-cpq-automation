# -*- coding: utf-8 -*-
import os
import requests
from typing import Dict, Any, List, Tuple


class CPQClient:
    def __init__(self, base_url, headers, timeout, user, pwd):
        self.base_url = base_url.rstrip("/")
        self.headers = headers
        self.timeout = timeout
        self.auth = (user, pwd)

        self.configure_path = os.getenv("CONFIGURE_PATH")
        self.add_to_quote_path = os.getenv("ADD_TO_QUOTE_PATH")
        self.copy_quote_path = os.getenv("COPY_QUOTE_PATH")
        self.update_path = os.getenv("UPDATE_PATH")

        self.cache_id_env = os.getenv("CACHE_ID", "-1")

    def _post(self, path: str, body: Dict[str, Any]):
        url = f"{self.base_url}{path}"
        print(f"[DEBUG] POST {url}")
        print(f"[DEBUG] BODY: {body}")

        resp = requests.post(
            url,
            json=body,
            headers=self.headers,
            auth=self.auth,
            timeout=self.timeout
        )
        print(f"[DEBUG] STATUS={resp.status_code}")
        print(f"[DEBUG] RESP={resp.text[:600]}")
        return resp

    # 1) Copy Quote
    def copy_quote(self, bs_id: str):
        path = self.copy_quote_path.replace("{bs_id}", str(bs_id))
        body = {
            "criteria": {
                "fields": ["transactionID_t", "bs_id"]
            }
        }
        return self._post(path, body)

    # 2) Configure SG   documentId is REQUIRED
    def configure_sg(self, config_data: Dict[str, Any]):
        body = {
            "documentId": int(os.getenv("DOCUMENT_ID")),   #  ALWAYS REQUIRED
            "cacheInstanceId": self.cache_id_env,
            "bsId": int(os.getenv("BS_ID")),
            "fromPunchin": False,
            "criteria": {
                "state": True,
                "childDefs": [{"name": "_bom"}]
            },
            "configData": config_data
        }
        return self._post(self.configure_path, body)

    # 3) Update
    def update(self, cache_id: str):
        body = {
            "cacheInstanceId": cache_id,
            "configData": {},
            "criteria": {
                "state": True,
                "childDefs": [{"name": "_bom"}]
            }
        }
        return self._post(self.update_path, body)

    # 4) Add To Quote
    def add_to_quote(self, cache_id: str):
        body = {
            "cacheInstanceId": cache_id,
            "configData": {},
            "criteria": {
                "state": True,
                "childDefs": [{"name": "_bom"}]
            }
        }
        return self._post(self.add_to_quote_path, body)


# ✅ BOM extractor 
def extract_lines(json_obj: Dict[str, Any], path: str, part_field: str, qty_field: str):
    def resolve(o, p):
        cur = o
        for k in p.split("."):
            if not isinstance(cur, dict) or k not in cur:
                return None
            cur = cur[k]
        return cur

    cur = resolve(json_obj, path)
    if not isinstance(cur, list):
        cur = resolve(json_obj, f"configData.{path}")

    if not isinstance(cur, list):
        raise RuntimeError(f"BOM not found at {path} or configData.{path}")

    return [(i.get(part_field), i.get(qty_field)) for i in cur]