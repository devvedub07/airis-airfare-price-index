"""Split base / tax / UDF / convenience only when the source JSON already does."""

from __future__ import annotations

from typing import Any

from ..config import MAX_VALID_FARE, MIN_VALID_FARE
from ..scrapers.live import parse_money


def _num(value) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        return parse_money(value)
    return None


def _norm(key: str) -> str:
    return key.lower().replace(" ", "").replace("_", "").replace("-", "")


def _row_from_dict(obj: dict) -> dict | None:
    total = base = taxes = udf = conv = None
    for key, value in obj.items():
        num = _num(value)
        if num is None:
            continue
        k = _norm(str(key))
        if k in ("basefare", "baseamount", "base"):
            if MIN_VALID_FARE <= num <= MAX_VALID_FARE:
                base = num
        elif k in ("taxes", "tax", "totaltax", "taxamount"):
            if 0 <= num <= MAX_VALID_FARE:
                taxes = num
        elif "udf" in k or "userdevelopment" in k:
            if 0 <= num <= MAX_VALID_FARE:
                udf = num
        elif "convenience" in k:
            if 0 <= num <= MAX_VALID_FARE:
                conv = num
        elif k in ("totalfare", "grandtotal", "totalamount", "amount", "price", "fare"):
            if MIN_VALID_FARE <= num <= MAX_VALID_FARE:
                total = num
    if total is None and base is not None and taxes is not None:
        summed = base + taxes
        if MIN_VALID_FARE <= summed <= MAX_VALID_FARE:
            total = summed
    if total is None:
        return None
    return {
        "fare": total,
        "base_fare": base,
        "taxes": taxes,
        "udf_fee": udf,
        "convenience_fee": conv,
    }


def extract_split_rows(obj: Any, found: list | None = None) -> list[dict]:
    if found is None:
        found = []
    if isinstance(obj, dict):
        row = _row_from_dict(obj)
        if row:
            found.append(row)
        for value in obj.values():
            extract_split_rows(value, found)
    elif isinstance(obj, list):
        for item in obj:
            extract_split_rows(item, found)
    return found
