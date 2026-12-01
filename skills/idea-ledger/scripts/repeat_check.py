#!/usr/bin/env python3
"""Repeat gate for the daily app-ideas brief.

Compares the ideas in today's synthesized brief against everything
already presented: the ranked-ideas ledger and the ideas.md of every
open brief PR. An idea counts as new only when ledger.py's own
near-duplicate matcher finds no match for its title, so the gate
agrees with the ledger's dedup warnings.

Usage:
  repeat_check.py --brief ideas.md --ledger ledger.csv \
      --open-briefs-dir /tmp/open-briefs

The caller is responsible for what goes in --open-briefs-dir: in the
workflow that is every open brief PR except today's own branch (a
re-run must not match against its own earlier PR).

Exit code is 0 unless the brief cannot be parsed (then 1, so the
workflow fails loudly instead of opening a PR it should not).
Writes `has_new` and `new_count` to $GITHUB_OUTPUT when set, and a
verdict block to $GITHUB_STEP_SUMMARY when set.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger  # noqa: E402  (same skill: reuse its title matching)


def _titles_from_brief(path: Path) -> list[str]:
    return [row.title for row in ledger._parse_brief(path)]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--brief", required=True,
                        help="Today's synthesized ideas.md")
    parser.add_argument("--ledger", required=True,
                        help="ledger.csv from the ideas repo (main)")
    parser.add_argument("--open-briefs-dir", default=None,
                        help="Directory of *.md, one ideas.md per open brief PR")
    args = parser.parse_args(argv)

    brief_path = Path(args.brief)
    if not brief_path.exists():
        print(f"[repeat-check] Brief not found: {brief_path}", file=sys.stderr)
        return 1
    today = _titles_from_brief(brief_path)
    if not today:
        print(f"[repeat-check] No ideas parsed from {brief_path}; refusing to guess.",
              file=sys.stderr)
        return 1

    seen: list[ledger.Row] = []
    ledger_path = Path(args.ledger)
    if ledger_path.exists():
        seen.extend(ledger._read_ledger(ledger_path))
        print(f"[repeat-check] Ledger has {len(seen)} rows.")
    else:
        print(f"[repeat-check] WARNING: ledger not found at {ledger_path}; "
              "checking open briefs only.")

    open_count = 0
    if args.open_briefs_dir:
        briefs_dir = Path(args.open_briefs_dir)
        if briefs_dir.is_dir():
            for brief_file in sorted(briefs_dir.glob("*.md")):
                for title in _titles_from_brief(brief_file):
                    seen.append(ledger.Row(title=title, source_brief=str(brief_file)))
                    open_count += 1
        print(f"[repeat-check] Open briefs contribute {open_count} seen titles.")
    else:
        print("[repeat-check] No open-briefs dir given; checking ledger only.")

    new_titles: list[str] = []
    for title in today:
        matches = ledger._dedup_candidates(title, seen)
        if matches:
            best, ratio = matches[0]
            where = best.id or best.source_brief
            print(f"[repeat-check] REPEAT  '{title}'  ~ {ratio:.0%}  {where}  {best.title}")
        else:
            print(f"[repeat-check] NEW     '{title}'")
            new_titles.append(title)

    has_new = bool(new_titles)
    print()
    if has_new:
        print(f"[repeat-check] {len(new_titles)} of {len(today)} ideas are new "
              "- a PR will be opened.")
    else:
        print(f"[repeat-check] Repeat-only brief: all {len(today)} ideas already "
              "seen. No PR will be opened.")

    output_path = os.environ.get("GITHUB_OUTPUT")
    if output_path:
        with open(output_path, "a", encoding="utf-8") as fh:
            fh.write(f"has_new={'true' if has_new else 'false'}\n")
            fh.write(f"new_count={len(new_titles)}\n")

    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as fh:
            fh.write("### Repeat check\n\n")
            if has_new:
                fh.write(f"{len(new_titles)} of {len(today)} ideas are new:\n\n")
                for title in new_titles:
                    fh.write(f"- {title}\n")
                fh.write("\nA pull request will be opened.\n")
            else:
                fh.write(f"Repeat-only brief: all {len(today)} ideas were already "
                         "seen in an open brief or the ledger, so no pull request "
                         "was opened.\n\n")
                for title in today:
                    fh.write(f"- {title}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
