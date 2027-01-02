# 更新日志

**简体中文** · [English](CHANGELOG.en.md)

[项目首页](README.md) · [贡献指南](CONTRIBUTING.md) · [全部发行版](https://github.com/paomianjiachang/mtqa/releases)

## [1.0.0](https://github.com/paomianjiachang/mtqa/releases/tag/v1.0.0) · 2027-01-02

MTQA 首个正式版，提供公开可运行的表格问答示例和基于私有证据的比赛回放流程。

### 本版功能

- 运行 `python -m tableqa demo`，从合成词框定位两个数值，查看取值、算式与表头校验结果。
- 使用 `scan` 渲染 PDF 和图片、提取文字与表格线段，可选本地 OCR。`infer` 按问题类型准备整页和局部图，默认只预览。云端请求需显式使用 `--send`，可能产生费用。
- 使用 `verify` 和 `replay` 校验私有归档，重建四轮裁决。302 道题的坐标程序共复算 367 个表达式，同时检查 39 道结构题和 55 项跨题关系。
- 按模板导出 XLSX，回读答案，并生成可按题号、原表与轮次查询的离线 HTML 报告。
- 提供双语 [比赛复盘](docs/RETROSPECTIVE.md)、[复现指南](docs/REPRODUCE.md)、[优化思路](docs/OPTIMIZATION.md) 和贡献指南。源码与随附文档采用 [MIT 许可证](LICENSE)。

### 验证与限制

在 Windows 和 Linux 上使用 Python 3.11、3.13 运行 12 项公共测试。另有 3 项集成测试需要私有归档。本地回放的 908 行答案与末次提交逐行一致。

末次提交明细为 83.5 分，归档时榜单仍显示 82.6 分。回放依赖历史候选与成绩，重新调用模型可能产生不同答案。公开发行版不含原始赛题、模型响应、提交工作簿或私有复核报告。
