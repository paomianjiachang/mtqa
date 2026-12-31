"""Four frozen policies, no hard-coded replacement IDs."""

import json
import re
from collections import Counter
from decimal import Decimal

from .schema import footprint, grid_info, header_extent, norm, string, valid


def key(x):
    if isinstance(x, list):
        return tuple(map(key, x))
    if (
        isinstance(x, (int, float))
        or isinstance(x, str)
        and re.fullmatch(r"-?(?:0|[1-9]\d*)(?:\.\d+)?", x)
    ):
        return Decimal(str(x))
    return norm(x)


class Policy:
    def __init__(self, questions, records, base):
        self.questions = questions
        self.records = records
        self.base = base

    def titles(self, u):
        # A component heading and the subject of the entire document may differ.
        out = {}
        for i, r in self.records.items():
            if r["category"] != "标题" or not self.questions[i].table_hint:
                continue
            h = self.questions[i].table_hint
            if h == self.base[i] or i not in u:
                continue
            val = u[i]["value"]
            if h == val:
                out[i] = (h, "主区域标题", u[i])
        return out

    def grids(self, u):
        res = {}
        for i, t in u.items():
            r = self.records[i]
            if r["category"] != "结构" or not t["sure"] or "body" not in r:
                continue
            v = t["value"]
            dims = (
                len(r["body"]["body"]) + int(r["body"]["head"]),
                int(r["body"]["width"]),
            )
            if footprint(v)[:2] != dims or not header_extent(v)[1]:
                continue
            if grid_info(v) == grid_info(self.base[i]):
                continue
            res[i] = (
                v,
                "全表行列与表头覆盖",
                dict(request=t["request"], evidence=t["evidence"], dimension=dims),
            )
        return res

    def options(self, i, u):
        d = {k: v for k, v in self.records[i]["opts"].items() if k != "base"}
        if i in u and u[i]["sure"]:
            d["reread"] = u[i]["value"]
        return d

    def liststyle(self, i, b, r):
        # Keep a single value in a cell. For multi-value fields test JSON serialization.
        if r["format"] != "string" or r["category"] != "文本":
            return
        if "、" in b or re.fullmatch(r"\d+(?:, *\d+){1,}", b):
            parts = b.split("、") if "、" in b else [int(t) for t in b.split(",")]
            for k, v in self.options(i, {}).items():
                if not v.startswith("["):
                    continue
                try:
                    vec = json.loads(v)
                except ValueError:
                    continue
                if key(vec) == key(parts):
                    return string(parts), "多值转数组", dict(stage=k, same_order=True)
        if "变量名" in r["question"] and b.count(",") >= 2:
            return (
                ", ".join(x.strip() for x in b.split(",")),
                "变量列表空格",
                "统一用逗号和空格分开原字段",
            )

    def fields(self, i, u):
        b = self.base[i]
        r = self.records[i]
        if r["category"] != "字段组合" or r["proof"]:
            return
        old = json.loads(b)
        data = self.options(i, u)
        pool = {
            k: json.loads(v) for k, v in data.items() if len(json.loads(v)) == len(old)
        }
        answer = old.copy()
        e = []
        for idx, x in enumerate(old):
            row = {
                k: v[idx] for k, v in pool.items() if type(v[idx]) in (str, float, int)
            }
            if not row:
                continue
            val, n = Counter(map(key, row.values())).most_common(1)[0]
            back = [k for k, v in row.items() if key(v) == val]
            if val == key(x) or len(back) < 3 or n * 2 <= len(row):
                continue
            new = row[back[0]]
            if isinstance(val, Decimal) and isinstance(x, (int, float)):
                new = float(val) if val != int(val) else int(val)
            answer[idx] = new
            e.append(dict(field=idx + 1, votes=back, all=len(row)))
        if e:
            return string(answer), "字段逐项多数", e

    def bold(self, u):
        result = {}
        for i, r in self.records.items():
            b = self.base[i]
            q = self.questions[i].question
            tag = r["category"]
            opt = self.options(i, u)
            t = u.get(i, {})
            v = t.get("value")

            def add(x, name, note):
                if x != b and valid(self.questions[i], x):
                    result[i] = (x, name, note)

            arr = self.liststyle(i, b, r) or self.fields(i, u)
            if arr:
                add(*arr)
                continue
            if tag == "结构" or tag == "标题":
                continue
            if tag in ("左表头", "右表头"):
                if (
                    v
                    and t["sure"]
                    and (
                        norm(b).startswith(norm(v))
                        or norm(v).replace("/", "") == norm(b).replace("/", "")
                        or b.count("*") > 0
                    )
                ):
                    add(v, "简短字段名", t)
                continue
            if tag == "语言":
                if (
                    t.get("sure")
                    and "和" in b
                    and v
                    and v in b.split("和") + ["中文和英语"]
                ):
                    add(v, "主语种", t)
                continue
            if tag == "列数" and t.get("sure") and list(opt.values()).count(v) >= 3:
                add(v, "列数重复确认", t)
            if tag == "数组":
                a = json.loads(b)
                if a and all(
                    isinstance(x, str) and re.fullmatch(r"Day \d+", x) for x in a
                ):
                    add(
                        string([int(x.split()[-1]) for x in a]),
                        "日序数字",
                        "保留原顺序，去掉重复 Day 前缀",
                    )
                elif not r["proof"] and a and all(type(x) in (float, int) for x in a):
                    # Unit conversions require the same digits from at least three independent reads.
                    counts = Counter(key(json.loads(w)) for w in opt.values())
                    if not counts:
                        continue
                    winner, n = counts.most_common(1)[0]
                    if (
                        n >= 3
                        and len(winner) == len(a)
                        and all(
                            isinstance(z, Decimal)
                            and abs(z * 100 - Decimal(str(x))) <= 5
                            for x, z in zip(a, winner)
                        )
                        and max(a) > 100
                    ):
                        add(
                            string([float(w) for w in winner]),
                            "与相邻收入列统一单位",
                            dict(votes=n, scale=100),
                        )
                elif not r["proof"] and not a:
                    choices = [v for v in opt.values() if json.loads(v)]
                    if choices and Counter(choices).most_common(1)[0][1] >= 2:
                        add(
                            Counter(choices).most_common(1)[0][0],
                            "空数组复核",
                            "至少两次返回相同非空答案",
                        )
                elif len(a) == 1 and isinstance(a[0], str):
                    for z in opt.values():
                        y = json.loads(z)
                        if (
                            len(y) > 1
                            and all(x == a[0] for x in y)
                            and list(opt.values()).count(z) >= 3
                        ):
                            add(z, "逐行保留重复值", "至少三次提取到重复的列值")
            if tag == "文本":
                if re.fullmatch(r"\$\s*[\d,.]+", b):
                    add(re.sub("[, ]", "", b), "金额去千分位", "保留币种和小数位")
                elif re.fullmatch(r"\d+\.0+%", b):
                    add(b.split(".")[0] + "%", "百分比去尾零", "数值不变")
                elif "～" in b and b.replace("～", "~") in opt.values():
                    add(
                        b.replace("～", "~"), "区间标点", "原数值区间，千问支持半角写法"
                    )
                elif b.startswith("不") and "否" in opt.values() and len(b) < 5:
                    add("否", "判断题统一", "千问判断为否")
                elif "±" in b and v and t["sure"] and list(opt.values()).count(v) >= 3:
                    add(v, "统计量核对", t)
                elif (
                    " / " in b
                    and v
                    and v == b.replace(" / ", " ")
                    and list(opt.values()).count(v) >= 2
                ):
                    add(v, "单位间隔", t)
                elif (
                    t.get("sure")
                    and b in ("是", "否")
                    and v in ("是", "否")
                    and list(opt.values()).count(v) >= 3
                ):
                    add(v, "字段存在性", t)
            if tag == "数值":
                if "差值" in q and r.get("proof") and r["proof"]["answer"] != b:
                    x = r["proof"]["answer"]
                    if list(opt.values()).count(x) >= 3 and key(x) == -key(b):
                        add(x, "按提问顺序求差", r["proof"])
                if (
                    not r["proof"]
                    and t.get("sure")
                    and sum(key(z) == key(v) for z in opt.values()) >= 3
                    and key(v) != key(b)
                ):
                    add(v, "交叉提取", t)
        return result

    def final(self, u, ranking):
        res = {}
        for alt in ranking:
            i = alt["id"]
            v = alt["value"]
            r = self.records[i]
            if i in res or len(alt["signals"]) < 2:
                continue
            # Do not inherit an unsupported area title or a unit conversion from previous variants.
            if r["category"] == "语言":
                if (
                    "和" not in self.base[i]
                    or v not in self.base[i].split("和")
                    or "reread" not in alt["signals"]
                ):
                    continue
                if alt["positive"] < 7 or alt["stable"] < 9:
                    continue
            elif alt["positive"] != 12 or alt["stable"] != 10:
                continue
            if r["format"] == "json_array":
                base, new = json.loads(self.base[i]), json.loads(v)
                if len(base) != len(new) or any(
                    type(x) is not type(y) for x, y in zip(base, new)
                ):
                    continue
                if any(
                    isinstance(x, (float, int)) and x != y for x, y in zip(base, new)
                ):
                    continue
            if r.get("proof") and v != r["proof"]["answer"]:
                continue
            if r["format"] == "number" and (
                not r["calc"] or key(r["calc"]["result"]) != key(v)
            ):
                continue
            evidence = {
                "stable": alt["stable"],
                "positive": alt["positive"],
                "signals": alt["signals"],
            }
            if "reread" in alt["signals"]:
                evidence["new"] = u[i]
            if "solo" in alt["signals"]:
                evidence["solo"] = dict(evidence=r.get("evidence"))
            if "map" in alt["signals"]:
                evidence["map"] = dict(evidence=r.get("e"))
            if "judge" in alt["signals"]:
                evidence["judge"] = r.get("judge", {})
            if r["format"] == "number":
                evidence["calc"] = r["calc"]
            evidence["base_evidence"] = r.get("judge", {}).get("e", "")
            res[i] = (
                v,
                "主语种按正文" if r["category"] == "语言" else "跨版本筛选与千问复核",
                evidence,
            )
        return res
