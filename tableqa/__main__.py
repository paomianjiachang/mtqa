"""Command-line interface. Offline by default."""

import argparse
import json
from pathlib import Path

from .archive import DEFAULT_DATA, material, require, verify_files
from .workbooks import export, load_questions


def main():
    parser = argparse.ArgumentParser(description="MTQA | 文档问答与离线复现")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("demo", help="合成示例，无需比赛数据")
    for name, helptext in [
        ("verify", "核验私有包"),
        ("replay", "离线复现四轮"),
        ("scan", "用原始数据生成页面与文本"),
        ("infer", "预览或执行千问候选生成"),
    ]:
        cmd = commands.add_parser(name, help=helptext)
        if name in ("scan", "infer"):
            cmd.add_argument("--raw", type=Path, default=DEFAULT_DATA / "raw")
            cmd.add_argument("--out", type=Path, default=Path("runs/experiment"))
        else:
            cmd.add_argument("--data", type=Path, default=DEFAULT_DATA)
        if name == "scan":
            cmd.add_argument("--ocr", action="store_true")
        if name == "infer":
            cmd.add_argument("--ids", required=True, help="逗号分隔的题号，或 all")
            cmd.add_argument(
                "--send", action="store_true", help="向百炼发送原图与题目，可能计费"
            )
        if name == "replay":
            cmd.add_argument("--out", type=Path, default=Path("runs/replay"))
            cmd.add_argument(
                "--no-original",
                action="store_true",
                help="不读取 final/，仍校验四轮答案指纹",
            )
    args = parser.parse_args()
    if args.command == "demo":
        from .demo import run

        print(json.dumps(run(), ensure_ascii=False, indent=2))
    elif args.command == "verify":
        files = verify_files(args.data, include_final=True)
        qs, pages = material(args.data)
        print(f"校验通过 {len(files)} 个文件，{len(pages)} 页，{len(qs)} 题")
    elif args.command == "replay":
        from .replay import replay

        result = replay(args.data, args.out, verify_original=not args.no_original)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        require(
            not args.out.resolve().is_relative_to(args.raw.resolve()),
            "输出不能写入原始数据目录",
        )
        if args.command == "scan":
            from .vision import scan

            print("已渲染页数", scan(args.raw, args.out / "pages", args.ocr))
        else:
            from .qwen import infer

            qs = load_questions(args.raw)
            ids = (
                sorted(qs)
                if args.ids == "all"
                else [int(s) for s in args.ids.split(",")]
            )
            results = infer(qs, ids, args.raw, args.out, args.send)
            print(
                "已准备",
                len(ids),
                "已有有效答案",
                len(results),
                "已启用云端调用",
                args.send,
            )
            if len(results) == len(qs):
                export(args.out, results, args.raw / "submit-template.xlsx")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, FileNotFoundError, ImportError) as err:
        raise SystemExit(str(err)) from None
