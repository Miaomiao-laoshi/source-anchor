#!/usr/bin/env sh
set -eu

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
REPO_ROOT="$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)"
SKILL_SRC="$REPO_ROOT/skills/source-anchor"
RULE_SRC="$REPO_ROOT/rules/AGENTS.md"

TARGET="dsh"
HOME_DIR="${HOME:-}"
CUSTOM_HOME=0
DSH_HOME_OVERRIDE=""
UNINSTALL=0

usage() {
  cat <<'EOF'
Usage: install.sh [--target dsh|antigravity|claude|agents|all] [--home DIR] [--dsh-home DIR] [--uninstall]
EOF
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --target)
      TARGET="$2"
      shift 2
      ;;
    --home)
      HOME_DIR="$2"
      CUSTOM_HOME=1
      shift 2
      ;;
    --dsh-home)
      DSH_HOME_OVERRIDE="$2"
      shift 2
      ;;
    --uninstall)
      UNINSTALL=1
      shift 1
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      usage >&2
      exit 1
      ;;
  esac
done

if [ -z "$HOME_DIR" ]; then
  echo "Error: HOME is not set; pass --home DIR." >&2
  exit 1
fi

if [ -n "$DSH_HOME_OVERRIDE" ]; then
  RESOLVED_DSH_HOME="$DSH_HOME_OVERRIDE"
elif [ "$CUSTOM_HOME" -eq 0 ] && [ -n "${DSH_HOME:-}" ]; then
  RESOLVED_DSH_HOME="$DSH_HOME"
else
  RESOLVED_DSH_HOME="$HOME_DIR/.dsh"
fi

if [ "$CUSTOM_HOME" -eq 0 ] && [ -n "${DSH_AGENTS_HOME:-}" ]; then
  RESOLVED_AGENTS_HOME="$DSH_AGENTS_HOME"
else
  RESOLVED_AGENTS_HOME="$HOME_DIR/.agents"
fi

update_marked_file() {
  target_file="$1"
  mode="$2"
  python3 - "$target_file" "$RULE_SRC" "$mode" <<'PY'
from pathlib import Path
import re
import sys

target_path = Path(sys.argv[1])
rule_path = Path(sys.argv[2])
mode = sys.argv[3]

START = "<!-- source-anchor:start -->"
END = "<!-- source-anchor:end -->"
pattern = re.compile(r"\n*" + re.escape(START) + r".*?" + re.escape(END) + r"\n?", re.DOTALL)

if mode == "remove":
    if not target_path.exists():
        sys.exit(0)
    existing = target_path.read_text(encoding="utf-8")
    updated = pattern.sub("", existing).strip()
    if not updated:
        target_path.unlink()
    else:
        target_path.write_text(updated + "\n", encoding="utf-8")
    sys.exit(0)

body = rule_path.read_text(encoding="utf-8").strip()
block = f"{START}\n{body}\n{END}\n"
target_path.parent.mkdir(parents=True, exist_ok=True)
if not target_path.exists():
    target_path.write_text(block, encoding="utf-8")
else:
    existing = target_path.read_text(encoding="utf-8")
    if re.search(re.escape(START) + r".*?" + re.escape(END), existing, re.DOTALL):
        updated = re.sub(
            re.escape(START) + r".*?" + re.escape(END) + r"\n?",
            lambda _: block,
            existing,
            count=1,
            flags=re.DOTALL,
        )
    else:
        trimmed = existing.rstrip("\r\n")
        updated = f"{trimmed}\n\n{block}" if trimmed else block
    target_path.write_text(updated, encoding="utf-8")
PY
}

copy_clean_dir() {
  src="$1"
  dst="$2"
  rm -rf "$dst"
  mkdir -p "$(dirname "$dst")"
  cp -R "$src" "$dst"
}

install_one() {
  t="$1"
  case "$t" in
    dsh)
      skill_dst="$RESOLVED_DSH_HOME/skills/source-anchor"
      agents_dst="$RESOLVED_DSH_HOME/AGENTS.md"
      if [ "$UNINSTALL" -eq 1 ]; then
        rm -rf "$skill_dst"
        update_marked_file "$agents_dst" remove
        echo "[dsh] Removed $skill_dst and source-anchor block from $agents_dst"
      else
        copy_clean_dir "$SKILL_SRC" "$skill_dst"
        update_marked_file "$agents_dst" install
        echo "[dsh] Installed skill -> $skill_dst"
        echo "[dsh] Installed guardrails -> $agents_dst"
      fi
      ;;
    antigravity)
      plugin_dst="$HOME_DIR/.gemini/config/plugins/source-anchor"
      if [ "$UNINSTALL" -eq 1 ]; then
        rm -rf "$plugin_dst"
        echo "[antigravity] Removed $plugin_dst"
      else
        rm -rf "$plugin_dst"
        mkdir -p "$plugin_dst"
        cp "$REPO_ROOT/plugin.json" "$plugin_dst/plugin.json"
        cp -R "$REPO_ROOT/assets" "$plugin_dst/assets"
        cp -R "$REPO_ROOT/rules" "$plugin_dst/rules"
        cp -R "$REPO_ROOT/skills" "$plugin_dst/skills"
        echo "[antigravity] Installed plugin -> $plugin_dst"
      fi
      ;;
    claude)
      skill_dst="$HOME_DIR/.claude/skills/source-anchor"
      claude_md="$HOME_DIR/.claude/CLAUDE.md"
      if [ "$UNINSTALL" -eq 1 ]; then
        rm -rf "$skill_dst"
        update_marked_file "$claude_md" remove
        echo "[claude] Removed $skill_dst and source-anchor block from $claude_md"
      else
        copy_clean_dir "$SKILL_SRC" "$skill_dst"
        update_marked_file "$claude_md" install
        echo "[claude] Installed skill -> $skill_dst"
        echo "[claude] Installed guardrails -> $claude_md"
      fi
      ;;
    agents)
      skill_dst="$RESOLVED_AGENTS_HOME/skills/source-anchor"
      if [ "$UNINSTALL" -eq 1 ]; then
        rm -rf "$skill_dst"
        echo "[agents] Removed $skill_dst"
      else
        copy_clean_dir "$SKILL_SRC" "$skill_dst"
        echo "[agents] Installed shared skill -> $skill_dst"
      fi
      ;;
    *)
      echo "Unknown target: $t" >&2
      exit 1
      ;;
  esac
}

if [ "$TARGET" = "all" ]; then
  for item in dsh antigravity claude agents; do
    install_one "$item"
  done
else
  old_ifs="$IFS"
  IFS=','
  for item in $TARGET; do
    install_one "$item"
  done
  IFS="$old_ifs"
fi
