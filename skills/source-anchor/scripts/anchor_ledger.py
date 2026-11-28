#!/usr/bin/env python3
"""Manage an externalized Source Anchor ledger for provenance isolation and anti-drift audits."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from typing import Any

VALID_TIERS = (
    "USER-ANCHOR",
    "VERIFIED-TOOL",
    "WEB-UNVERIFIED",
    "AI-HYPOTHESIS",
)


def _configure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8")
            except Exception:
                pass


def _now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _load_ledger(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Ledger not found: {path}. Run 'init' first.")
    return json.loads(path.read_text(encoding="utf-8"))


def _save_ledger(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md_path = path.with_suffix(".md")
    md_path.write_text(_render_markdown(data), encoding="utf-8")


def _render_markdown(data: dict[str, Any]) -> str:
    lines = [
        "# Source Anchor Ledger",
        "",
        f"- **Core Topic (`USER-ANCHOR`)**: {data['core_topic']}",
        f"- **Updated At**: {data['updated_at']}",
        "",
    ]
    by_tier: dict[str, list[dict[str, Any]]] = {t: [] for t in VALID_TIERS}
    for entry in data.get("entries", []):
        by_tier.setdefault(entry["tier"], []).append(entry)

    labels = {
        "USER-ANCHOR": "## [USER-ANCHOR] 用户提交核心基准（不可篡改）",
        "VERIFIED-TOOL": "## [VERIFIED-TOOL] 工具与一手实测证据",
        "WEB-UNVERIFIED": "## [WEB-UNVERIFIED] 外部未核实 / 防AI污染隔离区",
        "AI-HYPOTHESIS": "## [AI-HYPOTHESIS] AI 推测与待验证假设（禁止直接当事实回灌）",
    }
    for tier in VALID_TIERS:
        lines.append(labels[tier])
        items = by_tier.get(tier, [])
        if not items:
            lines.append("- _(none)_")
        else:
            for item in items:
                src = f" *(source: {item['source']})*" if item.get("source") else ""
                risk = f" `[synthetic-risk: {item['synthetic_risk']}]`" if item.get("synthetic_risk") else ""
                lines.append(f"- `{item['id']}` {item['content']}{src}{risk}")
        lines.append("")
    return "\n".join(lines)


def cmd_init(args: argparse.Namespace) -> int:
    ledger_path = Path(args.ledger)
    if ledger_path.exists() and not args.overwrite:
        print(f"Error: Ledger already exists at {ledger_path}. Pass --overwrite to reset.", file=sys.stderr)
        return 1
    now = _now_iso()
    data = {
        "schema_version": 1,
        "core_topic": args.topic,
        "created_at": now,
        "updated_at": now,
        "next_id": 1,
        "entries": [],
    }
    _save_ledger(ledger_path, data)
    print(f"Initialized anchor ledger at {ledger_path} (markdown view: {ledger_path.with_suffix('.md')})")
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    ledger_path = Path(args.ledger)
    data = _load_ledger(ledger_path)
    entry_id = f"A{data['next_id']:03d}"
    data["next_id"] += 1
    data["updated_at"] = _now_iso()
    entry: dict[str, Any] = {
        "id": entry_id,
        "tier": args.tier,
        "content": args.content,
        "source": args.source or ("user-submission" if args.tier == "USER-ANCHOR" else ""),
        "immutable": args.tier == "USER-ANCHOR",
        "synthetic_risk": args.synthetic_risk or "",
        "created_at": data["updated_at"],
    }
    data["entries"].append(entry)
    _save_ledger(ledger_path, data)
    print(f"Added {entry_id} [{args.tier}]: {args.content}")
    return 0


def cmd_update(args: argparse.Namespace) -> int:
    ledger_path = Path(args.ledger)
    data = _load_ledger(ledger_path)
    for entry in data["entries"]:
        if entry["id"] != args.id:
            continue
        if entry["tier"] == "USER-ANCHOR" and not args.user_confirmed_revision:
            print(
                f"Blocked: {args.id} is an immutable USER-ANCHOR. "
                "Pass --user-confirmed-revision only when the user explicitly revises it.",
                file=sys.stderr,
            )
            return 2
        if args.tier == "VERIFIED-TOOL" and not args.evidence:
            print(
                "Blocked: Promoting an entry to VERIFIED-TOOL requires --evidence from a primary source or tool output.",
                file=sys.stderr,
            )
            return 2
        if args.tier:
            entry["tier"] = args.tier
            entry["immutable"] = args.tier == "USER-ANCHOR"
        if args.content:
            entry["content"] = args.content
        if args.evidence:
            entry["source"] = args.evidence
        if args.synthetic_risk is not None:
            entry["synthetic_risk"] = args.synthetic_risk
        data["updated_at"] = _now_iso()
        _save_ledger(ledger_path, data)
        print(f"Updated {args.id} -> [{entry['tier']}]")
        return 0
    print(f"Error: Entry {args.id} not found.", file=sys.stderr)
    return 1


def cmd_show(args: argparse.Namespace) -> int:
    ledger_path = Path(args.ledger)
    data = _load_ledger(ledger_path)
    entries = data.get("entries", [])
    if args.tier:
        entries = [e for e in entries if e["tier"] == args.tier]
    output = {
        "core_topic": data["core_topic"],
        "tier_filter": args.tier or "ALL",
        "entries": entries,
    }
    print(json.dumps(output, ensure_ascii=False, indent=2))
    return 0


def cmd_audit(args: argparse.Namespace) -> int:
    ledger_path = Path(args.ledger)
    data = _load_ledger(ledger_path)
    counts = {t: 0 for t in VALID_TIERS}
    high_risk = []
    for entry in data.get("entries", []):
        counts[entry["tier"]] = counts.get(entry["tier"], 0) + 1
        if entry["tier"] in ("WEB-UNVERIFIED", "AI-HYPOTHESIS"):
            high_risk.append(entry)

    summary = {
        "core_topic": data["core_topic"],
        "updated_at": data["updated_at"],
        "counts": counts,
        "anchor_items": [e for e in data.get("entries", []) if e["tier"] == "USER-ANCHOR"],
        "unverified_or_hypothesis_count": len(high_risk),
        "warnings": [
            "Do not treat AI-HYPOTHESIS or WEB-UNVERIFIED entries as established premises."
        ]
        if high_risk
        else [],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Manage a Source Anchor provenance ledger.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Initialize a new anchor ledger with the user's core topic.")
    p_init.add_argument("--topic", required=True, help="Exact user-submitted core topic.")
    p_init.add_argument("--ledger", default="anchor_ledger.json", help="Path to ledger JSON file.")
    p_init.add_argument("--overwrite", action="store_true", help="Overwrite an existing ledger.")
    p_init.set_defaults(func=cmd_init)

    p_add = sub.add_parser("add", help="Add a provenance-tagged entry.")
    p_add.add_argument("--ledger", default="anchor_ledger.json")
    p_add.add_argument("--tier", required=True, choices=VALID_TIERS)
    p_add.add_argument("--content", required=True)
    p_add.add_argument("--source", default="")
    p_add.add_argument("--synthetic-risk", default="", help="Optional risk note (e.g. unverified-comment, suspected-ai-image).")
    p_add.set_defaults(func=cmd_add)

    p_upd = sub.add_parser("update", help="Update or promote an entry with provenance guards.")
    p_upd.add_argument("--ledger", default="anchor_ledger.json")
    p_upd.add_argument("--id", required=True)
    p_upd.add_argument("--tier", choices=VALID_TIERS)
    p_upd.add_argument("--content")
    p_upd.add_argument("--evidence", default="")
    p_upd.add_argument("--synthetic-risk", default=None)
    p_upd.add_argument("--user-confirmed-revision", action="store_true")
    p_upd.set_defaults(func=cmd_update)

    p_show = sub.add_parser("show", help="Show ledger entries, optionally filtered by tier.")
    p_show.add_argument("--ledger", default="anchor_ledger.json")
    p_show.add_argument("--tier", choices=VALID_TIERS)
    p_show.set_defaults(func=cmd_show)

    p_aud = sub.add_parser("audit", help="Output a ground-truth audit summary.")
    p_aud.add_argument("--ledger", default="anchor_ledger.json")
    p_aud.set_defaults(func=cmd_audit)

    return parser


def main() -> int:
    _configure_utf8_stdio()
    parser = build_parser()
    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
