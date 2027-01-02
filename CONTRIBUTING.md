# 参与 MTQA

**简体中文** · [English](CONTRIBUTING.en.md)

[项目首页](README.md) · [复现指南](docs/REPRODUCE.md) · [优化思路](docs/OPTIMIZATION.md) · [更新日志](CHANGELOG.md)

欢迎提交能复现的问题、合成测试、算法改进和文档修订。参与公开项目只需要 Python 和源码，无需比赛数据或付费 API。

## 报告问题

先在 [Issues](https://github.com/paomianjiachang/mtqa/issues) 搜索已有讨论。提交新问题时，请写明操作系统、Python 版本、Git 提交号、最短复现命令、预期结果和实际结果。

尽量用最小的合成表格说明问题。例如，如果相减的次序出错，可以给出两期销量 124 和 163，预期结果为 `163 - 124 = 39`，实际却得到 `-39`。请说明错在取值位置、运算顺序还是输出格式。结构问题可提供虚构表头、行列数和合并跨度。

请勿向公开 Issue、PR 或附件粘贴真实赛题、原表截图、提交答案、私有报告、密钥、请求头或原始日志。如发现凭据泄露，请先撤销相关凭据，避免在公开讨论中复述其内容。

## 搭建开发环境

在 GitHub 上创建自己的 Fork。把下列命令中的 `YOUR-USERNAME` 换成你的账号，使用 Python 3.11、3.12 或 3.13。

```sh
git clone https://github.com/YOUR-USERNAME/mtqa.git
cd mtqa
git remote add upstream https://github.com/paomianjiachang/mtqa.git
git switch -c fix/table-header
python -m venv .venv
```

在 PowerShell 中运行 `.\.venv\Scripts\Activate.ps1`，在 macOS 或 Linux 中运行 `source .venv/bin/activate`。随后安装依赖并验证环境。

```sh
python -m pip install -e .
python -m tableqa demo
python -m unittest discover -s tests -v
```

示例应返回 `"answer": "39"` 和 `"valid": true`。纯源码环境会跳过 3 项私有回放测试。修改渲染模块时可安装 `python -m pip install -e ".[vision]"`，需要 OCR 时改用 `".[vision,ocr]"`。公开测试请使用合成输入和模拟响应，避免联网推理和计费。

## 编写与验证改动

- **定位与计算**　保留输入坐标、原始字串、单位和运算顺序。修改舍入规则时增加负数与临界值用例，同时检查十进制和有理数结果。
- **表格结构**　测试越界、重叠、空白与合并单元格。区分整表尺寸和题目要求返回的区域。
- **候选与裁决**　写明支持或否决某个替换的证据。明确区分格式通过、程序复算一致和独立标注准确率。请勿为了让测试通过而改写归档指纹。
- **双语文档**　同步修改同名的 `.md` 与 `.en.md`，检查语言切换、相对路径和标题锚点。可见行为发生变化时，在两份更新日志中补充“未发布”条目。

修复缺陷时先写一个能触发问题的测试，再确认修复后通过。通用测试放在 [tests/test_core.py](tests/test_core.py)，依赖私有归档的测试放在 [tests/test_replay.py](tests/test_replay.py) 并保留无数据时的跳过逻辑。

## 提交 Pull Request

只暂存本次改动的文件，按实际路径调整首行示例。

```sh
git add -- tableqa/schema.py tests/test_core.py
git diff --cached --check
python scripts/check_public.py
git diff --cached
python -m unittest discover -s tests -v
```

发布检查读取 Git 索引，会检查允许的文件路径、常见凭据和本机路径。替换文档图时请先确认它只含可公开的合成内容或汇总数据，再核对并更新登记的 SHA-256。请人工检查完整差异。

向上游 `main` 发起 [Pull Request](https://github.com/paomianjiachang/mtqa/pulls)，说明问题、改动依据、验证命令与结果，并标注未覆盖的情况。涉及准确率时附上对照版本、样本数和回退数。CI 在 Linux 与 Windows 上使用 Python 3.11 和 3.13。

本项目的代码与随附文档采用 [MIT 许可证](LICENSE)。请只提交你有权按该许可分享的内容。
