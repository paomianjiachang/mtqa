"""Competition template I/O from the original pipeline."""

import hashlib
from dataclasses import dataclass
from pathlib import Path

import openpyxl


@dataclass(frozen=True)
class Question:
    id: int
    file_name: str
    source: str
    question_type: str
    question: str
    table_hint: str
    answer_format: str


def resolve_source(file_name: str, files: Path) -> str:
    """Resolve legacy names such as 58.pdf to the actual asset 058.pdf."""
    if Path(file_name).name != file_name:
        raise ValueError(file_name)
    p = files / file_name
    if p.exists():
        return file_name
    candidate = Path(file_name).stem if Path(file_name).stem.isdecimal() else ""
    if candidate:
        alt = str(int(candidate)).zfill(3) + Path(file_name).suffix.lower()
        if (files / alt).exists():
            return alt
    return file_name


def load_questions(raw: Path) -> dict[int, Question]:
    wb = openpyxl.load_workbook(raw / "tests.xlsx", read_only=True)
    rows = list(wb.active.values)
    wb.close()
    if not (
        list(rows[0])
        == [
            "id",
            "file_name",
            "question_type",
            "question",
            "table_hint",
            "answer_format",
            "answer",
        ]
    ):
        raise ValueError("Invalid schema or ID coverage")
    out: dict[int, Question] = {}
    for r in rows[1:]:
        i = r[0]
        if isinstance(i, str) and i.isdecimal():
            i = int(i)
        if type(i) is not int or i in out:
            raise ValueError(f"bad id {i}")
        q = Question(
            id=i,
            file_name=str(r[1]),
            source=resolve_source(str(r[1]), raw / "files"),
            question_type="extract"
            if r[2] == r[3] and r[5] == "json_array"
            else str(r[2]),
            question=str(r[3]),
            table_hint="" if r[4] is None else str(r[4]),
            answer_format=str(r[5]),
        )

        out[i] = q
    if not (set(out) == set(range(1, 909))):
        raise ValueError("Invalid schema or ID coverage")
    return out


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_xlsx_answers(path: Path) -> dict[int, str]:
    wb = openpyxl.load_workbook(path, read_only=True)
    if any(c.data_type in ("e", "f") for row in wb.active for c in row):
        wb.close()
        raise ValueError("formula or error in submission")
    if not (wb.sheetnames == ["Sheet1"]):
        raise ValueError("Invalid schema or ID coverage")
    rows = list(wb.active.values)
    wb.close()
    if not (len(rows) == 909):
        raise ValueError("Invalid schema or ID coverage")
    if not (list(rows[0]) == ["id", "answer"]):
        raise ValueError("Invalid schema or ID coverage")
    out: dict[int, str] = {}
    for index, (i, v) in enumerate(rows[1:], 1):
        if isinstance(i, str) and i.isdecimal():
            i = int(i)
        if type(i) is not int or i in out:
            raise ValueError(f"bad id {i}")
        if i != index:
            raise ValueError("Unexpected answer order")
        out[i] = "" if v is None else str(v)
    if not (set(out) == set(range(1, 909))):
        raise ValueError("Invalid schema or ID coverage")
    return out


def export(out, answers, template):
    wb = openpyxl.load_workbook(template)
    if wb.sheetnames != ["Sheet1"] or list(wb.active.values) != [("id", "answer")]:
        raise ValueError("Template changed")
    for i in sorted(answers):
        wb.active.append([str(i), answers[i]])
        wb.active.cell(i + 1, 2).data_type = "s"
    tmp = out / "pending.xlsx"
    wb.save(tmp)
    wb.close()
    if read_xlsx_answers(tmp) != answers:
        raise ValueError("XLSX round trip failed")
    tmp.replace(out / "submit.xlsx")
