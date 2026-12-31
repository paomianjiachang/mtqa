"""A small fully synthetic example with no competition documents or cached answers."""

from .compute import Engine, prove
from .rewrite import rewrite
from .schema import convert, valid
from .workbooks import Question


def run():
    q = Question(
        1,
        "sample.png",
        "sample.png",
        "thinking",
        "第二期销量比第一期多多少？",
        "销量",
        "number",
    )
    grid = Question(
        2, q.file_name, q.source, "structure", "恢复两列表头", "销量", "json"
    )
    header = convert(
        grid,
        {
            "rows": 2,
            "cols": 2,
            "cells": [[0, 0, 1, 1, "第一期"], [0, 1, 1, 1, "第二期"]],
        },
    )
    tokens = [
        [0, 0, 80, 20, "第一期", 1],
        [90, 0, 170, 20, "第二期", 1],
        [0, 30, 80, 50, "124", 1],
        [90, 30, 170, 50, "163", 1],
    ]
    engine = Engine({1: q}, {"sample.png-1": {"pdf": [], "ocr": tokens}}, "1 1 1:1-1:0")
    calc = prove(engine, 1)
    return {
        "question": rewrite(q.question, q.table_hint, q.question_type, q.answer_format),
        "trace": calc["trace"],
        "answer": calc["answer"],
        "header": header,
        "valid": valid(q, calc["answer"]) and valid(grid, header),
    }
