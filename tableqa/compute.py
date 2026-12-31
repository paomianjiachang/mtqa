"""Rebuild the coordinate queries from cached OCR and PDF word rectangles."""

import ast
import json
import operator
import re
import unicodedata
from decimal import ROUND_HALF_UP, Decimal
from fractions import Fraction

from .schema import validate_answer


def number(s):
    text = unicodedata.normalize("NFKC", s).strip().replace("−", "-").replace(" ", "")
    if not re.fullmatch(r"[(+-]?[$¥]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?[%)]?", text):
        return None
    return text.translate(
        str.maketrans({"(": "-", ")": "", ",": "", "$": "", "¥": "", "%": ""})
    )


def cluster(tokens):
    rows = []
    for t in sorted(tokens, key=lambda t: t[1] + t[3]):
        y = (t[1] + t[3]) / 2
        if rows and abs(rows[-1][0] - y) <= max(
            3, 0.44 * min(t[3] - t[1], rows[-1][1])
        ):
            rows[-1][2].append(t)
        else:
            rows.append([y, t[3] - t[1], [t]])
    return [sorted(ts, key=lambda t: t[0]) for y, h, ts in rows]


def arithmetic(text):
    if len(text) > 350:
        raise ValueError("length")

    def visit(t):
        if isinstance(t, ast.Constant) and type(t.value) in (int, float):
            return Decimal(ast.get_source_segment(text, t))
        if isinstance(t, ast.UnaryOp) and isinstance(t.op, (ast.USub, ast.UAdd)):
            return -visit(t.operand) if isinstance(t.op, ast.USub) else visit(t.operand)
        if isinstance(t, ast.BinOp):
            a, b = visit(t.left), visit(t.right)
            if isinstance(t.op, ast.Add):
                return a + b
            if isinstance(t.op, ast.Sub):
                return a - b
            if isinstance(t.op, ast.Mult):
                return a * b
            if isinstance(t.op, ast.Div):
                return a / b
        if (
            isinstance(t, ast.Call)
            and isinstance(t.func, ast.Name)
            and t.func.id in ("min", "max")
            and not t.keywords
        ):
            return {"min": min, "max": max}[t.func.id](visit(v) for v in t.args)
        raise ValueError("operator")

    return visit(ast.parse(text, mode="eval").body)


def fmt(n, places=None):
    if places is not None:
        return format(
            n.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP), "f"
        )
    return format(n.normalize(), "f")


def dump(v):
    if isinstance(v, Decimal):
        return fmt(v)
    if isinstance(v, list):
        return "[" + ",".join(map(dump, v)) + "]"
    return json.dumps(v, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


ops = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}


def fraction(expr):
    def walk(t):
        if isinstance(t, ast.Constant) and type(t.value) in (int, float):
            return Fraction(ast.get_source_segment(expr, t))
        if isinstance(t, ast.UnaryOp) and type(t.op) in (ast.USub, ast.UAdd):
            return (-1 if isinstance(t.op, ast.USub) else 1) * walk(t.operand)
        if isinstance(t, ast.BinOp) and type(t.op) in ops:
            return ops[type(t.op)](walk(t.left), walk(t.right))
        if (
            isinstance(t, ast.Call)
            and isinstance(t.func, ast.Name)
            and t.func.id in ("min", "max")
            and not t.keywords
        ):
            return {"min": min, "max": max}[t.func.id](walk(a) for a in t.args)
        raise ValueError("unsupported arithmetic")

    return walk(ast.parse(expr, mode="eval").body)


def rounded(f, d):
    k = 10**d
    return Fraction((1 if f >= 0 else -1) * int(abs(f) * k + Fraction(1, 2)), k)


def prove(e, i):
    p = e.query(i)
    checks = []
    for s in p["trace"]:
        lhs, val = s.rsplit(" = ", 1)
        op, expr = lhs.split(" → ")
        exact = fraction(expr)
        d = re.search(r"~(\d+)", op)
        if d:
            if rounded(exact, int(d[1])) != Fraction(val.rstrip("%")):
                raise ValueError((i, s))
        elif abs(exact - Fraction(val.rstrip("%"))) >= Fraction(1, 10**17):
            raise ValueError((i, s))
        checks.append(str(exact))
    p["rational"] = checks
    return p


class Engine:
    def __init__(self, questions, pages, program):
        self.qs = questions
        self.pages = pages
        self.programs = {}
        for line in program.splitlines():
            if not line.strip() or line.startswith("#"):
                continue
            i, page, *ops = line.split()
            if int(i) in self.programs or not ops:
                raise ValueError(line)
            self.programs[int(i)] = int(page), ops

    def row(self, pid, r):
        d = self.pages[pid]
        layer = "pdf" if d["pdf"] else "ocr"
        tokens = cluster(d[layer])[r]
        return [
            dict(
                page=pid, engine=layer, r=r, c=c, box=t[:4], txt=t[4], val=number(t[4])
            )
            for c, t in enumerate(tokens)
        ]

    def query(self, i):
        q = self.qs[i]
        page, ops = self.programs[i]
        pid = q.source + "-" + str(page)
        cells = []
        expr = []

        def read(m):
            r, c = map(int, m.groups())
            row = self.row(pid, r)
            if any(
                re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+\.\d\d", v["txt"])
                and v["val"] is None
                for v in row
            ):
                for v in row:
                    if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+\.\d\d", v["txt"]):
                        v["val"] = re.sub("[.,]", "", v["txt"][:-3]) + v["txt"][-3:]
            t = [t for t in row if t["val"] is not None][c]
            cells.append(t)
            return "(" + t["val"] + ")"

        vals = []
        for op in ops:
            if op == "_":
                vals.append("")
                continue
            text, _, digits = op.rstrip("%").partition("~")
            formula = re.sub(r"(\d+):(-?\d+)", read, text)
            v = fmt(arithmetic(formula), int(digits) if digits else None)
            if op.endswith("%"):
                v += "%"
            expr.append(f"{op} → {formula} = {v}")
            vals.append(
                Decimal(v)
                if q.answer_format == "json_array" and not v.endswith("%")
                else v
            )
        answer = dump(vals) if q.answer_format == "json_array" else vals[0]
        if not validate_answer(q.answer_format, q.question_type, answer)["ok"]:
            raise ValueError(answer)
        return dict(answer=answer, method="坐标查询", trace=expr, cells=cells)
