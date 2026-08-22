#!/usr/bin/env bash
# pdftrans-skill 一键安装脚本 (macOS / Linux / WSL)
# 用法:
#   ./install.sh                 # 安装到所有能检测到的工具
#   ./install.sh claude          # 仅 Claude Code
#   ./install.sh opencode        # 仅 opencode
#   ./install.sh dsh /path/to/deepseek-harness   # 仅 DeepSeek Harness（需 checkout 路径）
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CLAUDE_SRC="$REPO_DIR/claude-code/pdftrans"
DSH_SRC="$REPO_DIR/deepseek-harness/pdftrans"

say()  { printf '\033[1;32m[install]\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m[warn]\033[0m %s\n' "$*"; }

installed=0

install_into() { # $1=源目录 $2=目标父目录 $3=工具名
  local src="$1" dst_dir="$2" tool="$3"
  if [ ! -d "$src" ]; then warn "找不到源目录 $src，跳过"; return; fi
  mkdir -p "$dst_dir"
  rm -rf "$dst_dir/pdftrans"
  cp -r "$src" "$dst_dir/pdftrans"
  say "$tool → $dst_dir/pdftrans (已安装，重启会话生效)"
  installed=1
}

if [ "$#" -ge 1 ] && [ "$1" = "claude" ]; then
  install_into "$CLAUDE_SRC" "$HOME/.claude/skills" "Claude Code"
elif [ "$#" -ge 1 ] && [ "$1" = "opencode" ]; then
  install_into "$CLAUDE_SRC" "$HOME/.config/opencode/skill" "opencode"
elif [ "$#" -ge 1 ] && [ "$1" = "dsh" ]; then
  [ "$#" -ge 2 ] || { echo "用法: ./install.sh dsh <deepseek-harness-checkout路径>"; exit 1; }
  install_into "$DSH_SRC" "${2%/}/.agents/skills" "DeepSeek Harness"
else
  # 默认：全部自动检测
  [ -d "$HOME/.claude" ] && install_into "$CLAUDE_SRC" "$HOME/.claude/skills" "Claude Code"
  [ -d "$HOME/.config/opencode" ] && install_into "$CLAUDE_SRC" "$HOME/.config/opencode/skill" "opencode"
  [ -n "${DSH_HOME:-}" ] && [ -d "$DSH_HOME" ] && install_into "$DSH_SRC" "$DSH_HOME/.agents/skills" "DeepSeek Harness"
  [ "$installed" -eq 0 ] && warn "未检测到已安装的工具目录。可用: ./install.sh claude | opencode | dsh <路径>"
fi

if [ "$installed" -eq 1 ]; then
  say "完成。请重启对应工具的会话后，用自然语言说"翻译这个 PDF"即可自动调用 pdftrans。"
fi
