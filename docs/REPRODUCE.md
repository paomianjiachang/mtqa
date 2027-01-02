# 复现与数据字典

**简体中文** · [English](REPRODUCE.en.md)

[项目首页](../README.md) · [比赛复盘](RETROSPECTIVE.md) · [优化思路](OPTIMIZATION.md)

## 选择入口

| 手里的材料 | 能执行的任务 |
| --- | --- |
| 仅 Git 源码 | 合成示例、公共测试、阅读算法 |
| 源码和授权获得的原始赛题 | 渲染、定位、改写、云端新实验 |
| 源码和私有回放包 | 重建历史策略、逐题比对、导出及审计 |
| 完整归档 | 直接查看原件与报告，或从依赖包离线重跑 |

### 目录与安装

```text
mtqa/                         Git 根目录，以下命令的执行位置
  tableqa/                    Python 包
  tests/                      单元与集成测试
  docs/                       方法、复现与后续实验
  scripts/check_public.py     Git 暂存范围检查
  runs/                       新生成结果，已忽略
competition-data/             私有包，与 Git 根目录平级
  manifest.json
  raw/
    files/
    tests.xlsx
    submit-template.xlsx
  evidence/
  final/
    receipts.json
    submit-83.5.xlsx
review/                       私有包预生成的报告与摘要
wheels/                       仅完整版，Windows x64 / CPython 3.13
```

建议在仓库根目录新建 Python 3.11、3.12 或 3.13 的虚拟环境。安装 `requirements.txt` 后，回放、校验、示例与测试均不需联网。Windows 上遇到 pip 缓存写入问题可附加 `--no-cache-dir`。完整版在 Windows x64 的 CPython 3.13 下可直接使用以下 PowerShell 命令。

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --no-index --find-links ..\wheels -r requirements.txt
.\.venv\Scripts\python.exe -m tableqa verify
.\.venv\Scripts\python.exe -m tableqa replay
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

其他系统可在联网环境运行 `python -m pip install -r requirements.txt`。要提前准备其他平台的离线包，可在与目标环境相同的机器上运行 `python -m pip download --only-binary=:all: -r requirements.txt -d ../local-wheels`，再用 `--no-index --find-links ../local-wheels` 安装。可选视觉依赖需另装。

### 完整回放

```sh
python -m tableqa verify --data ../competition-data
python -m tableqa replay --data ../competition-data --out runs/replay
python -m tableqa replay --data ../competition-data --no-original --out runs/blind
```

`--data` 可指定其他位置。集成测试默认检查源码目录的同级数据包。`verify` 要求原件和回执存在，`--no-original` 仅需清单、原始材料和历史证据。后者仍核对预存摘要，含历史候选与成绩信息，不能作为独立泛化测试。请为每次新实验指定单独的输出目录，重复运行会覆盖同名结果。

**核验次序**

1. 校验源码固定的清单指纹、原始文件与页面来源、题号和候选的题干对齐关系。核对重读图像摘要、批次与覆盖率。
2. 从原始题目重建 77 份历史提示，校验文本集合指纹。按缓存词框复算坐标程序。匹配历史计算结果是回归测试条件。
3. 分别计算三个策略，再把三个版本的答案和成绩加入先前的 15 份观测。第四轮使用这些历史数据和证据选择修改。每轮都检查答案摘要、结构和跨题关系。
4. 模板导出后回读所有行。标准模式再检查原提交的 SHA-256、回执关联和逐题答案。以运行退出码及 `summary.json` 为准。

### 回放产物

| 文件 | 用途 |
| --- | --- |
| `submit.xlsx` | 由模板生成的 908 行提交副本 |
| `report.html` | 离线查题，按轮次、撤销项和题型筛选，可跳转原表 |
| `results.json`、`changes.json` | 全量证据与最终修改子集。`revisions` 只保留相对基线有变化的轮次 |
| `prompts.json` | 44 组主表与 33 组表头的历史提示文本 |
| `ranking.json` | 历史候选比较，含支持信号、12 配置和 10 组敏感性统计 |
| `study.json` | 19 个版本的改动数和复算一致数，R4 的 `prior_score` 为 null，末轮成绩未用于选答案 |
| `checks.json` | 末轮 55 项关系、左右两侧值与判断 |
| `summary.json` | 汇总、原件比对状态与答案摘要 |

成功回放应有 `changes = [11, 9, 68, 12]`、`coordinates = 302`、`expressions = 367`、`structures = 39`、`checks = 55`。标准模式 `original_match` 为 true，跳过原件时为 null。每次打包的 XLSX 文件时间戳或压缩字节可能不同。可验证的两个 SHA-256 如下。

| 对象 | SHA-256 |
| --- | --- |
| 天池提交原件 | `f83527fe56a342a4f853ff41e4f8f76a81c77fbe194c163ad031eb45815a28ee` |
| 第四轮按整数 ID 排序后的紧凑 JSON 答案映射，UTF-8 | `f3e740b7ad56d44c37ab49df6ed92079981b7b366e0dd46aa4dc77e6d06e8c23` |

### 私有输入

原始目录保留 92 份素材、107 页。题目实际引用 89 份文件、97 页。首轮云端共 93 个批次。读取时允许原题短文件名补前导零。第 63 题的原始题型列重复了问题，读取时按数组提取处理，原工作簿保持不变。

归一后共 653 道提取、216 道推理、39 道结构题。按输出格式为 396 个字符串、365 个数字、107 个数组和 40 个 JSON。JSON 格式中另有 1 道非表格结构题。

| `evidence/` 文件 | 来源与作用 |
| --- | --- |
| `pages.json.gz` | 107 页的原件和 PNG 摘要、PDF 文字、OCR 框及版面信息 |
| `batches.json` | 首轮 93 个请求涉及的题号，覆盖 908 题 |
| `history.json.gz` | 15 份历史工作簿的原文件摘要、分数与答案映射 |
| `candidates.json.gz` | 逐题候选、题型、图页、可用的模型证据和计算摘要 |
| `reread.json.gz` | 77 个 Qwen4-Max 重读请求的模型、题号、图页摘要、答案和用量 |
| `queries.txt` | 302 题的坐标程序，绑定历史词框与题号 |

`queries.txt` 每行依次为题号、从 1 开始的页码和一个或多个表达式。`r:c` 取从 0 开始的视觉行及该行的数字序号，负列号从右向左数。例子 `1:1-1:0~2` 用第二行的第二个数字减第一个，最终保留两位。`_` 表示数组空位，尾部 `%` 只附加百分号。程序按已有词框选取 PDF 或 OCR 层，根据纵坐标聚行，使用受限运算符和 `min/max`。十进制结果再按有理数复核，指定精度用四舍五入，未指定时容差小于 10⁻¹⁷。

关系检查在副本上统一必要的单位和列表形式。题号绑定的计算与关系规则适用于这一份数据。新的 OCR 顺序可能改变索引，不能直接套用坐标程序。私有清单固定为这一份历史归档，适配新数据集时，请先调整输入格式和题号校验，再使用单题实验入口，并单独建立评估集。

## 单题实验

```sh
python -m pip install -e ".[vision]"
python -m tableqa scan --raw ../competition-data/raw --out runs/experiment
python -m tableqa infer --raw ../competition-data/raw --ids 1,63,549 --out runs/experiment
```

`scan` 使用 2.5 倍 PDF 渲染、图片方向修正与线段检测，四份历史横置 PDF 另做顺时针校正。输入为扫描件时，可安装 `python -m pip install -e ".[vision,ocr]"` 并加 `scan --ocr`。默认优先使用 PDF 文字层，未命中时为页面生成上下重叠区域。`infer` 生成带全图与裁剪图的请求，默认仅写预览元数据。

若已获得图片与题目外发授权，并接受按量计费，才在进程环境中提供 `DASHSCOPE_API_KEY` 并显式执行以下命令。切勿把密钥写进仓库、提示词或命令历史。

```sh
python -m tableqa infer --raw ../competition-data/raw --out runs/experiment --ids 1 --send
```

启用后将向阿里云百炼的 `qwen4-max` 发送原题改写、相应页面和局部图。若返回模型名不匹配、请求失败或答案无效，程序会中止。重跑相同命令会复用请求摘要相同且格式有效的缓存。`--ids all` 会处理整套题目，启用 `--send` 时可能产生大量费用。全题均通过基础格式检查后才生成实验版提交。新实验不会自动写回历史包或触发线上提交。

## 常见问题

- **找不到 manifest.json**　确认 `--data` 指向包含清单的目录。只有源码时运行 `demo`。
- **摘要不符**　从保留的压缩包恢复对应文件，确认没有被 Excel 自动保存。保留异常文件用于排查，不要更改摘要以绕过检查。
- **原表链接失效**　解压完整包后打开 HTML，保留 `review/` 与 `competition-data/` 相对位置，或重新运行回放。
- **只有源码如何验证**　公共测试覆盖合成计算、合并格、JSON、候选门槛、无费用预览、发布检查和 HTML 内容转义。GitHub Actions 配置在 Windows 和 Linux 上跑公共测试。真实归档只在本地验收。
