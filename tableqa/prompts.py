"""Original replay of the final two prompt families."""

import json
from collections import defaultdict


def tasks(questions):
    groups = defaultdict(list)
    for q in questions.values():
        groups[q.source].append(q)
    for qs in groups.values():
        if any("按表中顺序列出以下字段" in q.question for q in qs):
            items = [
                q
                for q in qs
                if any(
                    w in q.question
                    for w in (
                        "主区域的标题",
                        "主要使用哪种语言",
                        "最左侧",
                        "最右侧",
                        "可见主表的列数",
                        "按表中顺序列出以下字段",
                        "对应的值",
                    )
                )
            ]
            yield "card", items
        for q in qs:
            if q.question_type == "structure" and "的表头行结构" in q.question:
                yield "header", [q]


def prompt(mode, qs):
    common = (
        "你是一名表格问答数据整理员。只依据原表和配套题干、主区域提示，生成简洁可自动比对的标准答案。不要根据文件编号、页码规律或来源猜答案。主区域提示为"
        + json.dumps(qs[0].table_hint, ensure_ascii=False)
        + "。"
    )
    rule = {
        "card": """本组题是由同一份结构化字段清单生成的。请从出题所指的表格范围作答。标题题若没有独立完整标题，且提示准确概括原表，优先用提供的主区域提示原文，不能自造新标题。有明确标题则去掉图号、题号和尾冒号，保持原文。表头用最简洁的字段名，优先首层真实字段，不拼接多级文本，不带脚注或冒号。列数按完整数据行的独立字段算，含行名。语言名称用中文、英语等，以和连接，只有大段内容都使用时才算双语。提取题按最短完整值输出，保留题目需要的部分，避免多余附注。多字段组合题每个顿号分隔的字段占一个元素，按题干顺序，是否题用是或否、纯数量用数字、空字段用空字符串。各字段应独立核实，尤其是数量、单位和角标。""",
        "header": """以原图做两步分析。先计数数据行和标题行，不把表外标题或脚注算入。再还原表头行结构。按照原图的主要数据区确定最底层列，排除独立行号水印、界面按钮。表头应覆盖完整表宽，包含必要多级表头，排除额外行头和仅用于文件或表格命名的标题。使用简洁的字段原文，折行合并成词或短句，去掉上标注释编号，保留单位、大小写、各级合并关系和真实空白格。a 是紧凑对象 {"rows":全表行数,"cols":全表列数,"cells":[[行,列,纵跨,横跨,"文字"]]}。行列从0起。真实单元格只写一次，不列数据行，维度仍按全表。e 包含行数算式和列结构。""",
    }[mode]
    return (
        common
        + rule
        + '\n仅输出一个JSON对象，键为题号字符串，值为{"a":答案,"e":"简短原表定位或依据","sure":true或false}。number为纯数字，string为字符串，json_array为原生数组。\n'
        + "\n".join(f"{q.id} {q.answer_format} {q.question}" for q in qs)
    )
