"""Validation and canonicalization without access to expected answers."""

import json
import re
import unicodedata
from decimal import Decimal, InvalidOperation
from typing import Any


def _structure_errors(value: Any) -> list[str]:
    errors: list[str] = []
    if not isinstance(value, dict):
        return ["structure answer must be a JSON object"]
    for key in ("row_count", "col_count", "cells"):
        if key not in value:
            errors.append(f"missing structure key: {key}")
    if errors:
        return errors
    R, C = value["row_count"], value["col_count"]
    for name, n in (("row_count", R), ("col_count", C)):
        if isinstance(n, bool) or not isinstance(n, int) or n <= 0:
            errors.append(f"{name} must be a positive integer")
    if not isinstance(value["cells"], list) or not value["cells"]:
        errors.append("cells must be a non-empty list")
    if errors:
        return errors
    if R * C > 1000000:
        return ["grid too large"]
    seen: dict[tuple[int, int], int] = {}
    for k, c in enumerate(value["cells"]):
        if not isinstance(c, dict):
            errors.append(f"cells[{k}] must be an object")
            continue
        miss = [
            key for key in ("text", "row", "col", "rowspan", "colspan") if key not in c
        ]
        if miss:
            errors.append(f"cells[{k}] missing {miss}")
            continue
        if not isinstance(c["text"], str):
            errors.append(f"cells[{k}].text must be a string")
        nums = [c["row"], c["col"], c["rowspan"], c["colspan"]]
        if any(isinstance(v, bool) or not isinstance(v, int) for v in nums):
            errors.append(f"cells[{k}] coordinates/spans must be integers")
            continue
        y, x, h, w = nums
        if y < 0 or x < 0 or h <= 0 or w <= 0:
            errors.append(f"cells[{k}] has negative coordinate or non-positive span")
            continue
        if y + h > R or x + w > C:
            errors.append(f"cells[{k}] exceeds declared row_count/col_count")
            continue
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                if (yy, xx) in seen:
                    return [f"cells[{k}] overlaps at ({yy},{xx})"]
                seen[(yy, xx)] = k
    return errors


def reject(token):
    raise ValueError(token)


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate key")
    return obj


def validate_answer(fmt: str, qtype: str, value: Any) -> dict:
    """Return {ok, errors, warnings}. Format validation only, not correctness."""
    errors: list[str] = []
    warnings: list[str] = []
    if not isinstance(value, str):
        return {"ok": False, "errors": ["answer must be a string"], "warnings": []}
    if value != value.strip():
        warnings.append("leading/trailing whitespace")
    if not value.strip():
        errors.append("blank answer")
        warnings.append("empty answer")
        if fmt in ("number",):
            errors.append("number answer is empty")
    parsed: Any = None
    if fmt == "string":
        pass
    elif fmt == "number":
        s = value.strip()
        if s:
            try:
                d = (
                    Decimal(s.replace(",", ""))
                    if re.fullmatch(
                        r"[+-]?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?(?:[eE][+-]?\d+)?", s
                    )
                    else None
                )
                if d is None:
                    errors.append("not a plain numeric string")
                elif not d.is_finite():
                    errors.append("non-finite number")
                elif "," in s:
                    warnings.append("thousands separators present")
            except InvalidOperation:
                errors.append("not a valid number")
    elif fmt in ("json", "json_array"):
        try:
            parsed = json.loads(
                value,
                parse_constant=reject,
                object_pairs_hook=unique,
                parse_float=Decimal,
            )
            if parsed is None:
                errors.append("JSON null")
        except Exception as e:
            errors.append(f"invalid JSON: {type(e).__name__}")
        if parsed is not None:
            if fmt == "json_array":
                if not isinstance(parsed, list):
                    errors.append("json_array answer is not a JSON array")
                else:
                    if not parsed:
                        warnings.append("empty array")
                    if any(v is None for v in parsed):
                        errors.append(
                            "array contains null (use empty string for blank cells)"
                        )
            else:
                if qtype == "structure":
                    errors.extend(_structure_errors(parsed))
                elif isinstance(parsed, (dict, list)):
                    warnings.append("non-structure JSON is object/array")
    elif fmt not in ("string",):
        errors.append(f"unknown answer_format: {fmt}")
    return {"ok": not errors, "errors": errors, "warnings": warnings}


def string(a):
    return (
        a.strip()
        if isinstance(a, str)
        else json.dumps(a, ensure_ascii=False, separators=(",", ":"))
    )


def norm(x):
    if isinstance(x, list):
        return tuple(map(norm, x))
    s = unicodedata.normalize("NFKC", str(x)).casefold()
    return re.sub(r"\s+", "", s).strip("。:;")


def convert(q, x):
    if q.question_type == "structure" and isinstance(x, dict) and "rows" in x:
        cells = [
            dict(
                row=y, col=z, rowspan=h, colspan=w, text=str(t) if t is not None else ""
            )
            for y, z, h, w, t in x["cells"]
        ]
        x = dict(row_count=x["rows"], col_count=x["cols"], cells=cells)
    return string(x)


def grid_info(x):
    v = json.loads(x)
    cells = sorted(v["cells"], key=lambda c: (c["row"], c["col"]))
    shape = tuple((c["row"], c["col"], c["rowspan"], c["colspan"]) for c in cells)
    text = tuple(norm(c["text"]) for c in cells)
    return (v["row_count"], v["col_count"]), shape, text


def header_extent(x):
    t = json.loads(x)
    end = max(c["row"] + c["rowspan"] for c in t["cells"])
    h, w, n, area, _ = footprint(x)
    return end, area == w * end and end < h


def footprint(val):
    g = json.loads(val)
    occupied = set()
    for t in g["cells"]:
        for y in range(t["row"], t["row"] + t["rowspan"]):
            for x in range(t["col"], t["col"] + t["colspan"]):
                if (y, x) in occupied or not (
                    0 <= y < g["row_count"] and 0 <= x < g["col_count"]
                ):
                    raise ValueError((y, x))
                occupied.add((y, x))
    return (
        g["row_count"],
        g["col_count"],
        len(g["cells"]),
        len(occupied),
        sum(t["row"] < 1 and t["colspan"] or 0 for t in g["cells"]),
    )


def valid(q, a):
    try:
        if (
            not a
            or a in ("null", "None")
            or not validate_answer(q.answer_format, q.question_type, a)["ok"]
        ):
            return False
        if q.question_type == "structure":
            h, w, n, area, width = footprint(a)
            return n > 0 and ("整个表格" not in q.question or area == h * w)
        return True
    except Exception:
        return False
