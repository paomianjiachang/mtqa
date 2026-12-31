"""Exact-decimal invariants. Report contradictory observations without overwriting a source."""

import json
import re
from decimal import ROUND_HALF_UP
from decimal import Decimal as D


def check_relations(values):
    answer = values.copy()
    # Align units and list representations on a scratch copy only.
    if json.loads(answer[630])[0] > 1000:
        answer[630] = json.dumps(
            [
                float(D(v).scaleb(-2).quantize(D(".1"), rounding=ROUND_HALF_UP))
                for v in json.loads(answer[630])
            ]
        )
    if not answer[704].startswith("["):
        answer[704] = json.dumps(answer[704].split("、"))
    out = []

    def n(i):
        return D(re.sub(r"[, %$￥]", "", str(answer[i])))

    def a(i):
        return json.loads(answer[i], parse_float=D)

    def v(i):
        return [D(str(x or 0).replace("%", "")) for x in a(i)]

    def check(ids, title, left, right, tol=None):
        ok = (left == right) if tol is None else abs(left - right) <= D(tol)
        out.append(dict(ids=ids, title=title, left=str(left), right=str(right), ok=ok))

    def pct(x, y, d=1):
        return (100 * x / y).quantize(D(1).scaleb(-d), rounding=ROUND_HALF_UP)

    for i, j in [(26, 28), (27, 29)]:
        check([i, j], "同一账龄期末减期初", v(i)[0] - v(i)[1], n(j))
    for i in (33, 36):
        check([i, i + 2], "单项金额与首分类一致", v(i)[0], v(i + 2)[0])
        check([i + 1, i + 2], "分类金额加总", sum(v(i + 2)), n(i + 1))
    check([39, 40], "重复问题", n(39), n(40))
    check([33, 36, 39], "两期单项准备差值", v(33)[0] - v(36)[0], n(39))
    check(
        [35, 38, 39, 34, 37], "分类变化合计", n(39) + v(35)[1] - v(38)[1], n(34) - n(37)
    )
    check([63, 64], "两期薪酬差", v(63)[1] - v(63)[0], n(64))
    check([74, 79], "复盘分钟与小时", n(74), 60 * n(79))
    for i, j in [
        (75, 90),
        (78, 91),
        (81, 97),
        (82, 93),
        (620, 641),
        (626, 647),
        (716, 717),
        (735, 738),
    ]:
        check([i, j], "相同字段或等义提问", answer[i], answer[j])
    check([83, 94], "下午绿色标签应属于全天集合", set(a(94)) <= set(a(83)), True)
    check([239, 247], "住宅与商用总样本", sum(v(239)), n(247))
    check([249, 258], "Wrong Dose 季度数与年度值", sum(v(249)), v(258)[2])
    check(
        [255, 256, 257, 258],
        "季度合并与年度值",
        sum(n(i) for i in (255, 256, 257)) + v(258)[0],
        v(258)[1],
    )
    check(
        [552, 557, 549],
        "最高分与模型列",
        max(v(552)),
        v(552)[-1]
        if any(
            t["text"].replace(" ", "") == answer[557].replace(" ", "")
            and t["col"] == a(549)["col_count"] - 1
            for t in a(549)["cells"]
        )
        else "表头未对齐",
    )
    for i in (570, 580):
        check([i], "胜平负总数", sum(v(i)[1:4]), v(i)[0])
    check([570, 576], "胜场差", v(570)[1] - v(570)[2], n(576))
    for j in (1, 2, 3):
        check(
            [580], "明细与百分率 " + str(j), pct(v(580)[j], v(580)[0], 2), v(580)[j + 3]
        )
    check([620, 630], "百万元换算亿元", n(620) / 100, v(630)[0], ".05")
    check([626, 630], "收入增幅两表口径", n(626) / 100, v(630)[2] - v(630)[0], ".1")
    check([627, 638], "利润单位换算", n(627) / 100, n(638), ".15")
    check([630, 631, 636], "调整前后收入差", v(631)[2] - v(630)[2], n(636))
    check([640, 644, 646], "资产减负债", n(640) - n(644), n(646))
    check([681, 686], "杂质限额相加", v(681)[0] + v(681)[4], n(686))
    if answer[704].startswith("["):
        check([700, 704], "材料数与 Al 列长度", n(700), len(a(704)))
    check([714], "单价乘数量", v(714)[0] * v(714)[1], v(714)[2])
    check([715, 718], "含税金额", n(715), n(718))
    check([717, 718], "税前小计乘税率系数", n(717) * D("1.08"), n(718))
    check([721, 722, 726], "融资后估值", n(721) + n(722), n(726))
    check([730, 731, 732], "两类收入", n(730) + n(731), n(732))
    check([732, 733, 736], "毛利润", n(732) + n(733), n(736))
    check([736, 737, 734], "毛利润加带符号费用", n(736) + n(737), n(734))
    grid = a(869)
    check([869, 875], "整表行数", grid["row_count"], n(875))
    check(
        [869],
        "全表无空洞",
        sum(t["rowspan"] * t["colspan"] for t in grid["cells"]),
        grid["row_count"] * grid["col_count"],
    )
    check(
        [869, 876],
        "跨三行标记的实际覆盖数与题设",
        sum(t["rowspan"] for t in grid["cells"] if 'RowSpan="3"' in t["text"]),
        n(876),
    )
    check(
        [869, 878],
        "特定行跨两列标记数",
        sum(
            t["row"] in [0, 6, 7] and 'ColumnSpan="2"' in t["text"]
            for t in grid["cells"]
        ),
        n(878),
    )
    check(
        [880, 881, 882, 883, 886],
        "混淆矩阵总计",
        sum(n(i) for i in range(880, 884)),
        n(886),
    )
    check([880, 883, 887], "对角线之和", n(880) + n(883), n(887))
    for i, j, k in [(883, 882, 884), (880, 882, 885), (881, 880, 888)]:
        check([i, j, k], "混淆矩阵比例", pct(n(i), n(i) + n(j)), n(k))
    for i in (903, 904):
        check([i, i + 3], "变量个数", len(answer[i].split(",")), n(i + 3))
    return out
