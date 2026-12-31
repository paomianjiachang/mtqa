"""Offline review with escaped text, local links and no third-party scripts."""

import json
import os
from html import escape
from pathlib import Path
from urllib.parse import quote

HEAD = """<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'">
<title>MTQA · 逐题复核</title>
<style>
body{margin:0;background:#f3f5f6;color:#182837;font:16px/1.65 system-ui,"Microsoft YaHei",sans-serif}
main{max-width:1050px;margin:auto;padding:28px 4% 80px}header{padding:24px 30px;background:#12324a;border-radius:12px;color:white}
small,b{color:#82dfcd}h1,h2,p{margin:6px 0}h1{font-size:28px}h2{font-size:18px;line-height:1.55}
nav{display:flex;flex-wrap:wrap;gap:8px;align-items:center;background:#f3f5f6;padding:16px 0;position:sticky;top:0}
input,select{font:inherit;border:1px solid #a5b4be;background:white;border-radius:6px;padding:6px 10px;max-width:100%}
input{flex:auto;min-width:110px}
article{background:white;padding:20px 24px;border-radius:10px;margin-bottom:14px;overflow-wrap:anywhere}
article.changed{border-left:5px solid #14806f}
a,summary,strong{color:#006b60}summary{cursor:pointer}a{float:right}
pre{background:#f1f5f7;padding:10px;max-height:38vh;overflow:auto;white-space:pre-wrap;font:14px/1.6 Consolas,monospace}
details{margin-top:8px}output{color:#426070;font-size:14px}
@media(max-width:600px){nav{position:static}header,article{padding:16px}h1{font-size:23px}}
</style><main><header><small>MTQA　/　天池 · 表格问答　/　私有归档</small>
<h1>82.6 → 83.5　逐题复核</h1>
<p>各轮均对照同一基线。得分来自历史提交明细，平台未提供逐题正误。</p>"""
FILTER = """</header>
<nav><select id="scope" aria-label="范围">
<option value="r4">第四轮 · 最终改动</option><option value="all">全部题目</option>
<option value="r1">第一轮 · 标题</option><option value="r2">第二轮 · 结构</option>
<option value="r3">第三轮 · 综合</option><option value="back">第三轮改后撤回</option>
<option value="proof">坐标复算</option><option value="grid">结构题</option></select>
<input type="search" id="search" aria-label="在当前范围内检索" placeholder="在当前范围输入题号、题干、文件名或类别">
<output id="count" aria-live="polite"></output></nav>
<noscript>当前已显示全部题目，启用 JavaScript 可筛选。</noscript>"""
TAIL = """</main><script>
const scope = document.getElementById('scope'), search = document.getElementById('search');
const cards = Array.from(document.querySelectorAll('article'));
function refresh(){
 const key = search.value.trim().toLowerCase();
 let n = 0;
 for (const el of cards){
   const match = /^[0-9]+$/.test(key) ? +key === +el.dataset.id : el.dataset.q.includes(key);
   el.hidden = !(match && el.dataset.tags.split(' ').includes(scope.value));
   if(!el.hidden)n++;
 }
 document.getElementById('count').textContent = n + ' / ' + cards.length + ' 题';
}
scope.onchange = search.oninput = refresh;
refresh();
</script></html>"""


def local_url(target, out):
    try:
        return quote(Path(os.path.relpath(target, out)).as_posix(), safe="/")
    except ValueError:  # Windows paths on different volumes.
        return target.resolve().as_uri()


def block(title, data):
    text = json.dumps(data, ensure_ascii=False, indent=2)
    return f"<details><summary>{escape(title)}</summary><pre>{escape(text)}</pre></details>"


def card(item, root, out):
    rev = item["revisions"]
    tags = ["all", *rev]
    if item["proof"]:
        tags.append("proof")
    if item["category"] == "结构":
        tags.append("grid")
    if "r3" in rev and "r4" not in rev:
        tags.append("back")
    i = item["id"]
    file = item["source"]
    url = local_url(root / "raw/files" / file, out)
    query = escape(
        " ".join(item[k] for k in ["source", "category", "question"]).lower()
    )
    style = "changed" if "r4" in rev else "kept"
    parts = [
        f"""<article class="{style}" data-tags="{" ".join(tags)}" data-id="{i}" data-q="{query}">""",
        f'<a href="{escape(url)}" target="_blank" rel="noopener">原表 ↗ {escape(file)}</a>',
        f"<strong>#{i:03d}　{escape(item['category'])}</strong>",
        f"<h2>{escape(item['question'])}</h2>",
    ]
    if "r4" in rev:
        parts.append(
            f"<p>基线　{escape(item['base'])}</p><strong>最终 · {escape(rev['r4']['rule'])}</strong>"
        )
    else:
        parts.append("最终 · 沿用基线")
    parts.append(f"<pre>{escape(item['answer'])}</pre>")
    for key in sorted(rev, reverse=True):
        parts.append(block(f"{key.upper()}　{rev[key]['rule']}", rev[key]))
    if item["proof"]:
        parts.append(block("复算 · 页码、坐标、原文与算式", item["proof"]))
    parts.append(
        block("候选对照与页面索引", {"pages": item["pages"], **item["alternatives"]})
    )
    return "\n".join(parts) + "</article>\n"


def review(out, root, items, summary):
    match = "已与提交原件逐行核对" if summary["original_match"] else "未读取提交原件"
    stats = (
        f"<p><b>{len(items)}</b> 题　<b>{summary['changes'][-1]}</b> 题改动　"
        f"<b>{summary['coordinates']}</b> 题坐标复算　{match}</p>"
    )
    body = "".join(card(item, root, out) for item in items)
    (out / "report.html").write_text(
        HEAD + stats + FILTER + body + TAIL, encoding="utf8"
    )
