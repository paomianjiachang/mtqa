"""Recompute all policies, validate offline and compare only after selection."""

import json

from .archive import (
    ANSWER_HASHES,
    FINAL_HASH,
    PROMPT_HASH,
    answer_digest,
    evidence,
    read,
    require,
    verify_files,
    write,
)
from .calibrate import clean, compare
from .compute import Engine, prove
from .policy import Policy
from .prompts import prompt, tasks
from .relations import check_relations
from .report import review
from .schema import valid
from .workbooks import export, read_xlsx_answers, sha256_file


def validate(questions, answers):
    require(set(questions) == set(answers), "题号集合不一致")
    for i, q in questions.items():
        v = answers[i]
        require(valid(q, v) and len(v) < 32768 and v == v.strip(), f"答案校验失败 {i}")
        if q.answer_format == "json_array":
            values = json.loads(v)
            require(
                all(type(x) in (int, float, str) for x in values), f"数组类型异常 {i}"
            )
            if "按表中顺序列出以下字段" in q.question:
                require(
                    len(values)
                    == len(q.question.split("：")[-1].rstrip("。").split("、")),
                    f"字段缺失 {i}",
                )
    checks = check_relations(answers)
    require(
        len(checks) == 55 and all(c["ok"] for c in checks),
        f"跨题关系失败 {[c['ids'] for c in checks if not c['ok']]}",
    )
    return checks


def recalculate(root, questions, pages, records):
    program = (root / "evidence/queries.txt").read_text(encoding="utf-8-sig")
    engine = Engine(questions, pages, program)
    require(
        set(engine.programs) == {i for i, r in records.items() if r.get("proof")},
        "坐标程序题号变化",
    )
    computed = {}
    for i in engine.programs:
        proof = prove(engine, i)
        require(
            proof["answer"] == records[i]["proof"]["answer"],
            f"坐标结果偏离运行快照 {i}",
        )
        computed[i] = proof
        records[i]["proof"] = proof
    return computed


def comparison(questions, computed, base, history, books, scores, answers):
    """Compare complete exported answers with the same 302 coordinate programs."""
    rows = []
    names = [row["name"] for row in history] + ["r1", "r2", "r3", "r4"]
    for name, book, score in zip(
        names, [*books, answers], [*scores, None], strict=True
    ):
        matched = 0
        for i, proof in computed.items():
            fmt = questions[i].answer_format
            matched += int(clean(fmt, book[i], 0) == clean(fmt, proof["answer"], 0))
        rows.append(
            dict(
                name=name,
                prior_score=score,
                changed=sum(book[i] != base[i] for i in base),
                coordinate_matches=matched,
                coordinate_total=len(computed),
            )
        )
    return rows


def replay(root, out, *, verify_original=True):
    root = root.resolve()
    out = out.resolve()
    require(not out.is_relative_to(root), "输出不得写入私有包")
    qs, pages, records, books, scores, u = evidence(root)
    prompts = {
        f"{mode}-{group[0].id}": prompt(mode, group) for mode, group in tasks(qs)
    }
    require(
        len(prompts) == 77 and answer_digest(prompts) == PROMPT_HASH,
        "复核提示词偏离历史请求",
    )
    computed = recalculate(root, qs, pages, records)
    base = books[9]
    policy = Policy(qs, records, base)
    rounds = []
    for k, method in enumerate(
        (policy.titles, policy.grids, policy.bold, policy.final), 1
    ):
        if k == 4:
            ranking = compare(policy, u, books, scores)
            changes = method(u, ranking)
        else:
            changes = method(u)
        answers = {i: changes[i][0] if i in changes else base[i] for i in base}
        checks = validate(qs, answers)
        require(
            answer_digest(answers) == ANSWER_HASHES[k - 1],
            f"第 {k} 轮输出与历史指纹不符",
        )
        changed = {
            i: dict(value=v, rule=rule, evidence=reason)
            for i, (v, rule, reason) in changes.items()
            if v != base[i]
        }
        rounds.append(changed)
        if k < 4:
            books.append(answers)
            scores.append((81.7, 82.6, 82.3)[k - 1])
    require([len(r) for r in rounds] == [11, 9, 68, 12], "轮次差异数量不符")
    out.mkdir(parents=True, exist_ok=True)
    export(out, answers, root / "raw/submit-template.xlsx")
    if verify_original:
        verify_files(root, include_final=True)
        original = root / "final/submit-83.5.xlsx"
        require(
            sha256_file(original)
            == FINAL_HASH
            == read(root / "final/receipts.json")["results"][-1]["sha256"],
            "提交原件指纹错误",
        )
        require(read_xlsx_answers(original) == answers, "回放与提交原件不一致")
    items = [
        dict(
            id=i,
            source=q.source,
            question=q.question,
            category=records[i]["category"],
            base=base[i],
            answer=answers[i],
            alternatives=policy.options(i, u),
            pages=records[i]["pages"],
            revisions={f"r{k}": rev[i] for k, rev in enumerate(rounds, 1) if i in rev},
            proof=computed.get(i),
        )
        for i, q in sorted(qs.items())
    ]
    summary = dict(
        questions=len(items),
        files=len({q.source for q in qs.values()}),
        pages=len({p for r in records.values() for p in r["pages"]}),
        coordinates=len(computed),
        expressions=sum(len(p["trace"]) for p in computed.values()),
        structures=sum(q.question_type == "structure" for q in qs.values()),
        checks=len(checks),
        historical_runs=len(books),
        changes=[len(r) for r in rounds],
        original_match=True if verify_original else None,
        answer_digest=answer_digest(answers),
    )
    write(out / "results.json", items)
    write(out / "changes.json", [r for r in items if r["base"] != r["answer"]])
    write(out / "checks.json", checks)
    history = read(root / "evidence/history.json.gz")
    write(
        out / "study.json",
        comparison(qs, computed, base, history, books, scores, answers),
    )
    write(out / "ranking.json", ranking)
    write(out / "prompts.json", prompts)
    write(out / "summary.json", summary)
    review(out, root, items, summary)
    return summary
