# MTQA · 多模态表格问答

**908 道题 · 107 页素材 · 302 道坐标复算 · 最后一轮提交明细 83.5 分**

这套代码整理自[天池表格问答比赛](https://tianchi.aliyun.com/competition/entrance/532510/information)。它将原表、候选答案、可执行算式和提交回执分开保存，方便追查一次修改用了什么证据。最后一轮从 82.6 分基线出发，只保留了 12 项修改。

[比赛复盘](docs/RETROSPECTIVE.md) · [复现与数据字典](docs/REPRODUCE.md) · [下一轮实验设计](docs/OPTIMIZATION.md)

## 先跑一个例子

使用 Python 3.11–3.13。以下命令在含 `pyproject.toml` 的目录执行。建议先创建并激活虚拟环境。

```sh
python -m pip install -r requirements.txt
python -m tableqa demo
python -m unittest discover -s tests -v
```

示例用合成表格计算两期销量差。程序从词框读取 163 和 124，用十进制和分数各算一次，输出 `answer = "39"`、算式及一份两列表头。无需账号或比赛文件。仅有源码时，3 项私有数据集成测试自动跳过。

## 复现最后四轮

完整归档将 `competition-data/` 与 `mtqa/` 放在同一级。仅分发源码时不附带比赛材料。持有私有包的复现者可以直接打开同级 `review/report.html`，或在 `mtqa/` 下执行以下命令。

```sh
python -m tableqa verify
python -m tableqa replay --no-original --out runs/blind
python -m tableqa replay --out runs/replay
python -m unittest discover -s tests -v
```

- `verify` 核对私有清单的 102 个文件、107 页和题号覆盖。
- `replay --no-original` 无需 `final/` 文件夹。算法用冻结的历史答案、成绩、模型候选和词框重算四轮，逐轮比对内容指纹。
- `replay` 在裁决、导出及回读之后再检查 83.5 分提交原件。预期得到 `original_match: true`。`runs/replay/submit.xlsx` 的题号与答案逐行一致。原始提交保存在 `../competition-data/final/submit-83.5.xlsx`。
- `report.html` 默认列出最后 12 项改动。切到“全部题目”可按题号、题干、类别或原文件查询。`study.json` 展开 19 个版本的差异与坐标复算一致数。

离线回放使用的是比赛期间已经产生的候选和历史分数。它复现了当时的裁决过程。仅用原图重新请求模型并不能保证得到当时的回答或线上成绩。83.5 来自第四次提交明细，最后留存的榜单页面仍显示 82.6。没有逐题标准答案或最终排名确认。

## 处理流程

```mermaid
flowchart LR
  A[原表和题目] --> B[渲染与文字定位]
  B --> C[局部截图和候选生成]
  D[归档词框] --> E[坐标取值和双重复算]
  F[历史候选和成绩] --> G[重建前三轮]
  E --> G
  G --> H[第四轮筛选]
  H --> I[格式与跨题检查]
  I --> J[XLSX 及逐题报告]
  K[原始提交] -.导出后核对.-> J
```

| 入口 | 主要文件 | 责任 |
| --- | --- | --- |
| 数据 | `archive.py`、`workbooks.py` | 校验清单、题号、来源、题目与工作簿 |
| 视觉 | `vision.py`、`rewrite.py`、`qwen.py` | 渲染、PDF 文字、可选 OCR、单题请求 |
| 复算 | `compute.py`、`relations.py` | 坐标查询、十进制与分数校验、跨题约束 |
| 选择 | `prompts.py`、`policy.py`、`calibrate.py` | 历史提示重建、四轮策略、跨版本比较 |
| 验收 | `schema.py`、`replay.py`、`report.py` | 格式、表格边界、回放和可检索的离线报告 |

模块均位于 `tableqa/`。视觉实验和冻结回放各写各的输出，不会相互更新历史记录。

## 从原表生成新候选

```sh
python -m pip install -e ".[vision]"
python -m tableqa scan --raw ../competition-data/raw
python -m tableqa infer --raw ../competition-data/raw --ids 1,63,549,616,908
```

`infer` 默认只准备请求，将改写题、页面摘要与裁剪范围写入 `runs/experiment/previews/`。要启用本地 OCR，安装 `".[vision,ocr]"` 并在 `scan` 后加 `--ocr`。接入百炼的方式、计费边界与断点续跑见[复现说明](docs/REPRODUCE.md#单题实验)。仓库不自动提交到天池。

## 发布边界

Git 仓库仅收录代码、合成测试和文档。请把原始资料、题目、提示与回答缓存、带证据的 HTML、工作簿和运行日志保留在私有位置。部分原表含个人或业务信息，未确认比赛数据的公开再分发许可。本仓库不授予数据使用权。代码许可由作者另行决定。

提交源码前，暂存文件后运行 `python scripts/check_public.py`。脚本检查 Git 索引的路径、文件类型、常见凭据和本机路径，不能替代人工审核。
