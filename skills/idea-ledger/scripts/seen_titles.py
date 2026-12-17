#!/usr/bin/env python3
"""Already-surfaced idea titles, formatted for the synthesis prompt.

Collects every idea title already presented — the ranked-ideas
ledger plus the ideas.md of every open brief PR — using exactly the
same collection repeat_check.py uses for the repeat gate, and renders
them as a do-not-pick-again block for the Gemini synthesis prompt.
Without this, synthesis keeps re-picking the strongest old evidence
and the repeat gate then blocks the PR, so no new brief lands.

Usage:
  seen_titles.py --ledger ledger.csv \
      --open-briefs-dir /tmp/open-briefs \
      --out "$RUNNER_TEMP/seen-titles.md"

The caller is responsible for what goes in --open-briefs-dir: in the
workflow that is every open brief PR except today's own branch (a
re-run must not exclude its own earlier picks).

This script must never break the brief: on any problem (missing
ledger, missing dir, unparsable file) it writes an empty --out file
and exits 0, so synthesis runs exactly as it did before this list
existed. An empty title list also produces an empty file.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger  # noqa: E402  (same skill: reuse its title parsing)

# Protect the prompt if the ledger grows large: keep the most recent
# titles (ledger rows are chronological, open briefs are date-sorted).
MAX_TITLES = 300

HEADER = """\
## ALREADY SURFACED — DO NOT PICK AGAIN

The following app ideas have already been surfaced in earlier briefs
or recorded in the idea ledger. Do NOT propose any of them again, and
do not propose a reworded or lightly re-scoped version of any of
them. If the strongest evidence in the brief points at one of these,
skip it and pick the next-best different idea from the shortlist
instead. Every idea you pick must be a genuinely different
opportunity from everything on this list.
"""


def _collect_titles(ledger_path: Path, briefs_dir: Path | None) -> list[str]:
    titles: list[str] = []
    if ledger_path.exists():
        titles.extend(row.title for row in ledger._read_ledger(ledger_path))
    if briefs_dir is not None and briefs_dir.is_dir():
        for brief_file in sorted(briefs_dir.glob("*.md")):
            titles.extend(row.title for row in ledger._parse_brief(brief_file))

    seen: set[str] = set()
    unique: list[str] = []
    for title in titles:
        title = title.strip()
        key = title.lower()
        if title and key not in seen:
            seen.add(key)
            unique.append(title)
    return unique[-MAX_TITLES:]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", required=True,
                        help="ledger.csv from the ideas repo (main)")
    parser.add_argument("--open-briefs-dir", default=None,
                        help="Directory of *.md, one ideas.md per open brief PR")
    parser.add_argument("--out", default=None,
                        help="Write the prompt block here (default: stdout)")
    args = parser.parse_args(argv)

    block = ""
    try:
        titles = _collect_titles(
            Path(args.ledger),
            Path(args.open_briefs_dir) if args.open_briefs_dir else None,
        )
        print(f"[seen-titles] {len(titles)} already-surfaced titles.")
        if titles:
            lines = [HEADER]
            lines.extend(f"- {title}" for title in titles)
            block = "\n".join(lines) + "\n"
    except Exception as exc:  # never break the brief over this list
        print(f"[seen-titles] WARNING: {exc}; continuing without the list.",
              file=sys.stderr)
        block = ""

    if args.out:
        Path(args.out).write_text(block, encoding="utf-8")
    else:
        sys.stdout.write(block)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
