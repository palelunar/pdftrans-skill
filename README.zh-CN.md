[English](README.md) | [简体中文](README.zh-CN.md)

# PDFTrans 2.0

让智能体按段翻译论文，**Python 和 PyMuPDF** 负责把译文写回原页，尽量保留图表、公式和版式。

标准版 2.0 承接原 Python Pro 工作流。Codex、Claude Code、opencode 和 DSH 共用一份 [pdftrans/](pdftrans/)，无需再按智能体选择目录。支持分批翻译、单份计划续译、表格单元格编辑、原译局部预览和成品链接检查。

[下载通用技能包](https://github.com/palelunar/pdftrans-skill/releases/download/v2.0.0/pdftrans-v2.0.0.zip) · [Rust Pro 版](https://github.com/palelunar/pdftrans-pro) · [更新记录](CHANGELOG.md)

## 安装与升级

使用 Python 3.10 或更高版本，在智能体实际使用的 Python 环境中执行 `python -m pip install pymupdf`。远程安装需要 PowerShell 或 Bash、curl、unzip。两种脚本都会校验下载包的 SHA-256。

~~~powershell
irm https://raw.githubusercontent.com/palelunar/pdftrans-skill/main/install.ps1 | iex
~~~

~~~bash
curl -fsSL https://raw.githubusercontent.com/palelunar/pdftrans-skill/main/install.sh | bash
~~~

默认安装到检测到的客户端。在仓库目录执行 `./install.ps1 -Tool codex` 或 `./install.sh codex` 可单独安装，也可选择 `claude`、`opencode`、`dsh`。DSH 默认使用 `~/.dsh/skills`，可通过 `DSH_HOME` 指定根目录。旧版检出目录可用 `-Tool dsh -HarnessPath 路径` 或 `./install.sh dsh 路径`。

更新前把有变化的同名文件备份到 `~/.pdftrans/backups/pdftrans/`，保留用户其他文件。安装后重启会话。手动安装可从发行包解压，把整个 `pdftrans/` 放进客户端的技能目录。

## 使用

可以直接告诉智能体“把这篇论文翻译成简体中文，保留原版式和引用，另存 PDF 并验证”。手动操作时在安装后的技能目录中运行，文档使用绝对路径。

~~~sh
python -m pip install pymupdf
python scripts/pdftrans.py paper.pdf --plan
python scripts/pdftrans.py paper.pdf --batch
python scripts/pdftrans.py paper.pdf --apply batch1.json
# 重复取批和提交，直到 src 为空。
python scripts/pdftrans.py paper.pdf translated.pdf
python scripts/verify.py paper.pdf translated.pdf --complete
~~~

每次提交原样带回批次凭据，例如 `{"batch":"本批凭据","dst":{"1":"译文标题"},"keep":[2]}`。修改后重新取批。详见[工作流说明](pdftrans/references/format.md)。需要可选中文字的 PDF 和覆盖目标语言的字体。用 `PDFTRANS_SIMSUN`、`PDFTRANS_SIMHEI` 指定正文和标题字体。扫描件需先 OCR。技术验证通过后仍要核对语义和版面。

## 旧任务迁移

原 Python Pro 的计划可配合原件继续使用。旧标准版若依赖多个翻译文件或 translations.py，请保留全部文件并使用[升级前版本](https://github.com/palelunar/pdftrans-skill/tree/pre-v2)完成。2.0 只使用一份 `paper.pdf.pdftrans/plan.jsonl`，不会执行旧翻译脚本或自动合并目录。指定其他 JSONL 时，每条命令都传同一个 `--plan-file 文件名`。与 Rust Pro 共用原件时请使用不同的计划文件。

标准版沿用 MITNC-1.0，使用和再分发请阅读许可证中的排除条款。

[升级前版本](https://github.com/palelunar/pdftrans-skill/tree/pre-v2) · [许可证](LICENSE)
