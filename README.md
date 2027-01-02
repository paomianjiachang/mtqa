# MTQA · 多模态表格问答

**简体中文** · [English](README.en.md) · [正式版](https://github.com/paomianjiachang/mtqa/releases/latest) · [更新日志](CHANGELOG.md) · [贡献指南](CONTRIBUTING.md) · [MIT](LICENSE)

[![Offline tests](https://github.com/paomianjiachang/mtqa/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/paomianjiachang/mtqa/actions/workflows/tests.yml)　**Python 3.11–3.13**　·　[运行示例](#效果展示)　·　[系统架构](#系统架构)　·　[比赛复盘](docs/RETROSPECTIVE.md)　·　[复现指南](docs/REPRODUCE.md)　·　[优化思路](docs/OPTIMIZATION.md)

当两个模型回答互相矛盾时，**什么证据足以支持改答案？** MTQA 把表格问答拆成定位、取值、计算和裁决四步。遇到争议，可以沿着算式查回原表，也可以查看哪一轮改过答案、后来为什么撤回。

在[天池表格问答比赛](https://tianchi.aliyun.com/competition/entrance/532510/information)的 **908 道题**上，最后一轮从 82.6 分基线出发，保留 12 项修改，提交明细得分 **83.5**。

![最后四轮对同一基线的测评。标题替换 81.7 分，表头结构 82.6 分，批量修改 82.3 分，证据筛选 83.5 分。](docs/figures/scores.svg)

> 83.5 是末次提交的测评记录。归档时排行榜仍显示 82.6，未取得最终排名和逐题标准答案。公开仓库可运行合成示例与测试，重建比赛提交需要私有归档。

## 效果展示

先用一张两列的合成表跑通计算。这个例子从带坐标的文字框开始，无需比赛数据、模型权重或 API Key。

![合成示例。定位第一期销量 124 和第二期销量 163，按题意计算 163 减去 124 得到 39，校验数值和表头格式。](docs/figures/demo.svg)

在 Python 3.11–3.13 的虚拟环境中运行以下命令。

```sh
git clone https://github.com/paomianjiachang/mtqa.git
cd mtqa
python -m pip install -r requirements.txt
python -m tableqa demo
```

[示例程序](tableqa/demo.py)用 `行号:数字序号` 定位，两者均从 0 开始。`1:1` 指第二行的第二个数字。下面是命令实际输出的三个字段。

```json
{
  "trace": ["1:1-1:0 → (163)-(124) = 39"],
  "answer": "39",
  "valid": true
}
```

`valid` 表示数值和两列表头均通过格式检查。交换两个取值位置，算术仍然成立，答案却会变成 −39。这也是系统同时保留**单元格位置、原文与运算顺序**的原因。

## 系统架构

系统有两个入口。`scan / infer` 从原始文档生成新候选，`replay` 使用冻结的比赛记录重建裁决。两条路径各自保存输出，便于比较新实验与历史结果。

![视觉实验路径从原始素材经过页面解析、单题请求得到候选。回放路径整合词框复算、历史候选和成绩，重建前三轮并筛选第四轮，导出后对照提交原件。](docs/figures/architecture.svg)

| 处理阶段 | 实现 | 可核验的输出 |
| --- | --- | --- |
| 文档解析 | [渲染与 OCR](tableqa/vision.py) · [题目读取](tableqa/workbooks.py) | 统一页面方向，保存 PDF 文字、OCR 词框和表格线段 |
| 候选生成 | [问题改写](tableqa/rewrite.py) · [Qwen4-Max 接口](tableqa/qwen.py) | 按题型生成提示，记录全图摘要和局部裁剪范围 |
| 计算验证 | [坐标查询](tableqa/compute.py) · [跨题关系](tableqa/relations.py) | 可追溯的单元格、算式、舍入规则和一致性检查 |
| 答案选择 | [四轮策略](tableqa/policy.py) · [跨版本比较](tableqa/calibrate.py) | 支持候选的来源、不同配置下的比较结果、每轮改动 |
| 导出与复核 | [格式检查](tableqa/schema.py) · [回放](tableqa/replay.py) · [报告](tableqa/report.py) | 回读 XLSX，生成可按题号、原表、轮次筛选的 HTML 报告 |

### 三个关键设计

**1. 让数值答案能回到原表。** 为 302 道题编写坐标查询，从归档的 PDF 或 OCR 词框中取值。367 个表达式分别用 `Decimal` 和 `Fraction` 计算，按题目精度核对。两次计算共享取值位置，因此还要用跨题关系排查选错行、单位和期间的问题。

**2. 分开验证整表尺寸与作答区域。** 题目可能只要求表头，输出仍需声明整表行列数。系统把合并单元格展开到占用网格，检查越界、重叠和跨度。要求整表时再检查空洞。四轮都验证了 39 道结构题和 55 项跨题关系。

**3. 先检查替换依据，再决定是否改动。** 以 15 份历史提交和重建的前三轮为输入，比较 18 个版本。一般候选至少需要两个支持信号，并通过 12 组参数配置与 10 组敏感性检查。主语种题另设条件，数值改动还须符合计算证据。[完整选择规则与限制](docs/RETROSPECTIVE.md)

## 比赛成绩与优化过程

早期归档从 **68.1 分**起步。下表选取后续有代表性的整卷测评，统一以 82.6 分版为参照。改动数比较导出的答案字符串，坐标一致数统计与同一组程序复算结果相符的题数。

| 版本 | 相对基线改动 | 坐标一致数 / 302 | 测评分 |
| --- | ---: | ---: | ---: |
| 混合基线 | 0 | 300 | 82.6 |
| 纯 Qwen4-Max，修复结构格式 | 210 | 291 | 76.4 |
| 全量复核 | 158 | 296 | 79.7 |
| 单题推理后筛选 | 84 | 300 | 80.3 |
| 几何复核 | 2 | 301 | 82.5 |
| 第三轮 · 批量修改 | 68 | 299 | 82.3 |
| **第四轮 · 证据筛选** | **12** | **301** | **83.5** |

**为什么最后只改了 12 题？** 第三轮把字段格式、语种、边界表头与数值等 68 项修改一起提交，较基线低 0.3 分。第四轮撤回其中 56 项，留下 5 道主语种、3 道边界表头、2 道文本、1 道字段组合和 1 道数值题。整卷比第三轮高 1.2 分。总分无法证明其中哪几题改对了。

**为什么还需要独立评测？** 几何复核版与第四轮都有 301 道坐标结果一致，整卷却相差 1.0 分。坐标程序只覆盖部分题型，候选筛选也使用了历史线上总分。下一步计划按文档留出测试集，固定模型和图像条件，单独比较单题、同表批量与高清裁剪的影响。[查看实验设计](docs/OPTIMIZATION.md)

## 运行与复现

### 公共测试

```sh
python -m unittest discover -s tests -v
```

[GitHub Actions](.github/workflows/tests.yml) 在 Linux 和 Windows 上分别使用 Python 3.11、3.13。仅有源码时运行 12 项公共测试，自动跳过 3 项需要私有数据的集成测试。

<details>
<summary><strong>从授权的原始资料生成候选</strong></summary>

按[数据目录说明](docs/REPRODUCE.md)准备原表、题目和模板，然后运行下列命令。

```sh
python -m pip install -e ".[vision]"
python -m tableqa scan --raw ../competition-data/raw
python -m tableqa infer --raw ../competition-data/raw --ids 1,63,549,616,908
```

默认只在 `runs/experiment/previews/` 保存请求预览。需要本地 OCR 时安装 `".[vision,ocr]"` 并为 `scan` 添加 `--ocr`。只有显式使用 `--send` 并提供 `DASHSCOPE_API_KEY` 才会向百炼发送题目和图像，可能产生费用。[单题实验与断点续跑](docs/REPRODUCE.md#单题实验)

</details>

<details>
<summary><strong>用私有归档重建 908 题并查看逐题报告</strong></summary>

将 `competition-data/` 与仓库目录放在同一级。归档包含 92 份原始素材、107 页，题目实际引用其中 89 份文件、97 页。

```sh
python -m tableqa verify
python -m tableqa replay --no-original --out runs/blind
python -m tableqa replay --out runs/replay
```

`--no-original` 跳过提交原件和回执，仍用历史候选、成绩与词框重算四轮。标准模式在导出后逐行核对原件。归档验收时 **908 行答案全部一致**。重新请求模型可能产生不同结果。

| `runs/replay/` 下的文件 | 核对内容 |
| --- | --- |
| `report.html` | 默认显示最后 12 项修改，可切换至全部题目、复算题或撤回项 |
| `results.json` · `changes.json` | 逐题候选、选择理由与最终改动 |
| `study.json` · `checks.json` | 19 个版本的比较与末轮跨题检查 |
| `submit.xlsx` · `summary.json` | 重新导出的工作簿与 `original_match` 状态 |

</details>

## 数据与发布边界

项目源码和随附文档采用 [MIT 许可证](LICENSE)。欢迎通过 [Issue](https://github.com/paomianjiachang/mtqa/issues) 提交合成用例或按[贡献指南](CONTRIBUTING.md)发起 Pull Request。

原始赛题、模型回答、带原表证据的报告与提交工作簿由持有人在本地保管。项目许可证不授予比赛数据的再分发权。第三方依赖各自适用其原有许可。

如需提交变更，请在暂存后运行 `python scripts/check_public.py`，再人工核对 `git diff --cached`。发布检查只允许已登记的中英文文档插图，替换时需要同步更新对应的 SHA-256。
