[English](README.md) | [简体中文](README.zh-CN.md)

# PDFTrans 2.0

Translate research PDFs with your agent and a local **Python + PyMuPDF** workflow. The agent translates complete passages, then PDFTrans writes them back around the existing figures, formulas and tables.

Version 2 brings the previous Python Pro workflow to the standard edition. Codex, Claude Code, opencode and DSH now use one [pdftrans/](pdftrans/) directory. You can work in batches, keep a single resumable plan, inspect individual cells, and check the delivered PDF for missing content and link problems.

[Download the skill](https://github.com/palelunar/pdftrans-skill/releases/download/v2.0.0/pdftrans-v2.0.0.zip) · [Rust edition](https://github.com/palelunar/pdftrans-pro) · [Changes](CHANGELOG.md)

## Install or upgrade

Use Python 3.10+ and install PyMuPDF in the interpreter your agent uses with `python -m pip install pymupdf`. Remote installation uses PowerShell on Windows or Bash, curl and unzip on Unix. Both installers check the downloaded archive's SHA-256 digest.

~~~powershell
irm https://raw.githubusercontent.com/palelunar/pdftrans-skill/main/install.ps1 | iex
~~~

~~~bash
curl -fsSL https://raw.githubusercontent.com/palelunar/pdftrans-skill/main/install.sh | bash
~~~

The default installs into detected clients. From a checkout, run `./install.ps1 -Tool codex` or `./install.sh codex` to target one client. Other choices are `claude`, `opencode` and `dsh`. DSH uses `$DSH_HOME/skills` or `~/.dsh/skills`. A legacy checkout can use `-Tool dsh -HarnessPath PATH` or `./install.sh dsh PATH`.

The installer backs up changed files in `~/.pdftrans/backups/pdftrans/` and leaves unrelated files alone. Restart the session after updating. For manual installation, extract the release and copy the entire `pdftrans/` folder into your client's skills directory.

## Translate

Ask the agent to translate a PDF into your target language, preserve the layout and save a separate file. For a manual run, work from the installed skill directory and use absolute document paths.

~~~sh
python -m pip install pymupdf
python scripts/pdftrans.py paper.pdf --plan
python scripts/pdftrans.py paper.pdf --batch
python scripts/pdftrans.py paper.pdf --apply batch1.json
# Repeat batch and apply until src is empty.
python scripts/pdftrans.py paper.pdf translated.pdf
python scripts/verify.py paper.pdf translated.pdf --complete
~~~

Return the current batch token with a JSON object such as `{"batch":"<token>","dst":{"1":"Translated title"},"keep":[2]}`. Re-read the batch after each change. See the [workflow reference](pdftrans/references/format.md). Use a PDF with selectable text and fonts covering your target language. Set `PDFTRANS_SIMSUN` and `PDFTRANS_SIMHEI` to override body and heading font files. Scans need OCR first. Check meaning and layout separately, even if verification passes.

## Upgrading existing projects

Existing Python Pro plans can continue with the same PDF. For old Standard jobs, keep all previous files and use the [previous release](https://github.com/palelunar/pdftrans-skill/tree/pre-v2) to finish multi-file or executable translation jobs. Version 2 uses a single `paper.pdf.pdftrans/plan.jsonl`, and does not execute legacy translations.py files or merge directories. Pass `--plan-file FILE` consistently to use a separate JSONL. Keep Rust plans separate.

[Previous version](https://github.com/palelunar/pdftrans-skill/tree/pre-v2) · [License](LICENSE)
