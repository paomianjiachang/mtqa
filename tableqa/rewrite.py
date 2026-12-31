"""Deterministic, answer-blind question rewriting."""

import re


def rewrite(question, hint, task, fmt):
    instructions = []
    if hint:
        instructions.append(f"优先定位提示为「{hint}」的表格，核对表名与上下文")
    labels = re.findall(r'“([^”]+)”|「([^」]+)」|"([^"]+)"', question)
    if labels:
        instructions.append(
            "逐一核对题中引用的字段或内容：" + "、".join("".join(x) for x in labels)
        )
    if task == "structure":
        instructions.append(
            "先数整表行列，再按题目限定范围恢复单元格，区分空白与跨行跨列，合并格只记录一次"
        )
    elif task == "thinking":
        instructions.append("先定位每个条件涉及的行列，在内部完成推理并用原表复核")
    else:
        instructions.append("沿多级表头和行标签定位交叉格，核对同名字段所属分组")
    rules = [
        ("最左|最右", "从指定一侧检查边界列，辨别行名列和数据列"),
        ("本期|上期|本年|上年|期末|期初|同比", "逐项匹配期间，避免交换当期和比较期"),
        ("率|百分|占比|除以", "若需计算比率，先明确分子分母，区分百分数、小数和百分点"),
        ("增加|减少|差额|相差|变化", "确认比较基准与方向，区分绝对差和相对变化"),
        ("最大|最小|最高|最低|排名", "限定比较范围，统一单位后比较并检查并列项"),
        ("颜色|红色|蓝色|绿色|方块", "以图中颜色与实际边框为准，检查合并区域"),
        ("多少个|几个|数量|计数", "若需计数，按题目指定对象逐一枚举并排除重复"),
        ("小数|保留|四舍五入", "计算中保留精度，只对最终结果按题意舍入"),
    ]
    instructions.extend(
        action for pattern, action in rules if re.search(pattern, question)
    )
    if fmt == "json_array":
        instructions.append("先确定应答项目及顺序，逐项对应输出，不能因空值错位")
    if fmt == "number":
        instructions.append("核对单位、负号和数量级，按要求换算")
    return (
        "请完成以下任务：" + question + "\n核对步骤：" + "；".join(instructions) + "。"
    )
