"""The private evidence pack is immutable. Original XLSX answers are not replay inputs."""

import gzip
import hashlib
import json
from pathlib import Path

from .schema import convert, unique, valid
from .workbooks import load_questions, sha256_file

DEFAULT_DATA = Path(__file__).resolve().parents[2] / "competition-data"
MANIFEST_HASH = "f64ff04192b74917e9854d7dc25bfeb1e15340bcb5afe83363d032833099471f"
PROMPT_HASH = "c158916cece0811abb790f5e103129ddb07f2a66f9d049ff7300b2d8fbfa289b"
FINAL_HASH = "f83527fe56a342a4f853ff41e4f8f76a81c77fbe194c163ad031eb45815a28ee"
ANSWER_HASHES = (
    "7f82d6e56c02e4850ff2fc7a2bca195e4a7941db439311f300a5cd7a551c7ee1",
    "4a58094c13b04f4503510cba3aafc3201d0b38f66da56b739b537bb85bb00ffe",
    "de495456f084efe1a2609e06fc267cd1b93bebf01efc6bb68aed4e60694fda9b",
    "f3e740b7ad56d44c37ab49df6ed92079981b7b366e0dd46aa4dc77e6d06e8c23",
)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf8") as f:
        return json.load(f, object_pairs_hook=unique)


def write(path, content):
    path.write_text(
        json.dumps(content, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf8",
    )


def answer_digest(answers):
    payload = json.dumps(
        answers, ensure_ascii=False, separators=(",", ":"), sort_keys=True
    )
    return hashlib.sha256(payload.encode()).hexdigest()


def verify_files(root, *, include_final=False):
    m = root / "manifest.json"
    require(m.is_file(), f"未找到 {m}，请指定私有包 --data 或先运行 demo")
    require(sha256_file(m) == MANIFEST_HASH, "私有包清单指纹不匹配")
    files = read(m)
    for name, checksum in files.items():
        if not include_final and name.startswith("final/"):
            continue
        path = root / name
        require(
            path.resolve().is_relative_to(root.resolve())
            and path.is_file()
            and sha256_file(path) == checksum,
            f"文件缺失或指纹不匹配 {name}",
        )
    return files


def material(root):
    manifest = verify_files(root)
    raw = root / "raw"
    ev = root / "evidence"
    qs = load_questions(raw)
    pages = read(ev / "pages.json.gz")
    assets = {Path(k).name for k in manifest if k.startswith("raw/files/")}
    require(len(assets) == 92 and len(pages) == 107, "素材清单数量变化")
    for pid, p in pages.items():
        require(
            pid == p["source"] + "-" + str(p["page"])
            and manifest["raw/files/" + p["source"]] == p["source_hash"],
            f"页来源不匹配 {pid}",
        )
    require(assets == {p["source"] for p in pages.values()}, "未覆盖全部原始文件")
    require({q.source for q in qs.values()} <= assets, "题目引用缺失素材")
    return qs, pages


def evidence(root):
    questions, pages = material(root)
    ev = root / "evidence"
    batches = read(ev / "batches.json")
    require(
        len(batches) == 93
        and sorted(int(i) for ids in batches for i in ids) == sorted(questions),
        "初始批次存在遗漏或重复",
    )
    history = read(ev / "history.json.gz")
    require(
        [r["name"] for r in history]
        == [f"prior-{i}" for i in range(1, 10)]
        + ["base", "pure", "v4", "sprint", "attack", "geometry"],
        "版本顺序不匹配",
    )
    books = [{int(i): a for i, a in r["answers"].items()} for r in history]
    require(all(set(b) == set(questions) for b in books), "历史题号不匹配")
    items = read(ev / "candidates.json.gz")
    records = {r["id"]: r for r in items}
    require(set(records) == set(questions) and len(items) == 908, "候选题号不匹配")
    for i, q in questions.items():
        r = records[i]
        require(
            q.question == r["question"]
            and r["source"] == q.source
            and r["format"] == q.answer_format,
            f"候选和题意未对齐 {i}",
        )
        require(
            r["pages"] and all(pages[k]["source"] == q.source for k in r["pages"]),
            f"页索引错误 {i}",
        )
    recent = read(ev / "reread.json.gz")
    usable = {}
    requested = set()
    for batch in recent:
        require(batch["model"] == "qwen4-max", "模型不一致")
        for i in batch["ids"]:
            require(i not in requested and i in records, f"重读题号异常 {i}")
            requested.add(i)
            require(
                [pages[k]["png_hash"] for k in records[i]["pages"]] == batch["pages"],
                f"图像缓存错配 {i}",
            )
            u = batch["answers"].get(str(i))
            if not isinstance(u, dict) or "a" not in u:
                continue
            v = convert(questions[i], u["a"])
            if valid(questions[i], v):
                usable[i] = dict(
                    value=v,
                    evidence=u.get("e", ""),
                    sure=u.get("sure") in (True, "true"),
                    request=batch["batch"],
                )
    require(
        (len(recent), len(requested), len(usable)) == (77, 449, 440),
        "重读缓存计数不匹配",
    )
    return questions, pages, records, books, [r["score"] for r in history], usable
