#!/usr/bin/env python3
"""Fetch cs.CL papers from arXiv and create Obsidian paper notes.

Usage:
    python fetch_papers.py                          # newest batch (last 2 days)
    python fetch_papers.py --start-date 2026-04-15 --end-date 2026-04-16
    python fetch_papers.py --max-results 200
    python fetch_papers.py --request-size 25
    python fetch_papers.py --vault /path/to/vault
"""

import arxiv
import argparse
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

DEFAULT_REQUEST_SIZE = 25


def sanitize_filename(name: str) -> str:
    return re.sub(r'[<>:"/\\|?*\n\r]', '', name).strip()


def make_note(paper: arxiv.Result) -> tuple[str, str]:
    first_author_last = paper.authors[0].name.split()[-1] if paper.authors else "Unknown"
    year = paper.published.year
    title = paper.title.replace('\n', ' ').strip()
    arxiv_id = paper.entry_id.split('/')[-1]
    url = f"https://arxiv.org/abs/{arxiv_id}"

    authors_yaml = '\n'.join(f'  - "{a.name}"' for a in paper.authors)
    abstract = paper.summary.replace('\n', ' ').strip()
    date_str = paper.published.strftime('%Y-%m-%d')
    month = paper.published.month

    alias_short = f"{first_author_last} et al., {year}"
    alias_paren = f"{first_author_last} et al. ({year})"

    title_escaped = title.replace('"', '\\"')
    filename = sanitize_filename(f"{title} ({first_author_last} et al., {year}).md")

    content = f"""---
paper-title: "{title_escaped}"
authors:
{authors_yaml}
date: {date_str}
year: {year}
month: {month:02d}
url: {url}
venue: ""
tags:
  - paper-note
aliases:
  - "{title_escaped}"
  - "{alias_short}"
  - "{alias_paren}"
code:
importance:
---
TLDR: 

Abstract:

{abstract}

# Method



# Result



---

# Thoughts



---

# See also

"""
    return filename, content


def fetch_papers(
    start_date: str | None,
    end_date: str | None,
    max_results: int,
    request_size: int,
    vault_path: str,
) -> None:
    output_dir = Path(vault_path) / "learn" / "papers"
    output_dir.mkdir(parents=True, exist_ok=True)

    query = "cat:cs.CL"
    if start_date and end_date:
        start = datetime.strptime(start_date, "%Y-%m-%d").strftime("%Y%m%d")
        end = datetime.strptime(end_date, "%Y-%m-%d").strftime("%Y%m%d")
        query += f" AND submittedDate:[{start}0000 TO {end}2359]"
        print(
            f"Fetching cs.CL papers from {start_date} to {end_date} "
            f"(max {max_results}, request size {request_size})..."
        )
    else:
        # Default: papers submitted in the last 2 days to capture the newest batch
        now = datetime.now(timezone.utc)
        default_start = (now - timedelta(days=2)).strftime("%Y%m%d")
        default_end = now.strftime("%Y%m%d")
        query += f" AND submittedDate:[{default_start}0000 TO {default_end}2359]"
        print(
            f"Fetching newest cs.CL batch (last 2 days, "
            f"max {max_results}, request size {request_size})..."
        )

    # Use smaller paged requests to reduce HTTP 429 rate-limit spikes.
    client = arxiv.Client(num_retries=5, delay_seconds=3, page_size=request_size)
    search = arxiv.Search(
        query=query,
        max_results=max_results,
        sort_by=arxiv.SortCriterion.SubmittedDate,
        sort_order=arxiv.SortOrder.Descending,
    )

    created, skipped = [], []

    for paper in client.results(search):
        try:
            filename, content = make_note(paper)
            filepath = output_dir / filename
            if filepath.exists():
                skipped.append(filename)
                continue
            filepath.write_text(content, encoding="utf-8")
            created.append(filename)
            print(f"  [+] {filename}")
        except Exception as e:
            print(f"  [!] Error processing '{paper.title[:60]}': {e}", file=sys.stderr)

    print(f"\nDone: {len(created)} created, {len(skipped)} already existed.")
    if created:
        print(f"Notes written to: {output_dir}")


def main() -> None:
    default_vault = os.path.expanduser("~/donny/notes/obsidian/cyf-vault")

    parser = argparse.ArgumentParser(
        description="Fetch arXiv cs.CL papers and create Obsidian notes."
    )
    parser.add_argument("--start-date", metavar="YYYY-MM-DD", help="Start of date range")
    parser.add_argument("--end-date", metavar="YYYY-MM-DD", help="End of date range")
    parser.add_argument(
        "--max-results", type=int, default=100, help="Max papers to fetch (default: 100)"
    )
    parser.add_argument(
        "--request-size",
        type=int,
        default=DEFAULT_REQUEST_SIZE,
        help=(
            "Per-request page size sent to arXiv API (default: 25). "
            "Lower this when hitting HTTP 429."
        ),
    )
    parser.add_argument(
        "--vault", default=default_vault, help=f"Obsidian vault path (default: {default_vault})"
    )
    args = parser.parse_args()

    if bool(args.start_date) != bool(args.end_date):
        parser.error("Provide both --start-date and --end-date, or neither.")

    if args.request_size <= 0 or args.request_size > 100:
        parser.error("--request-size must be between 1 and 100.")

    fetch_papers(
        args.start_date,
        args.end_date,
        args.max_results,
        args.request_size,
        args.vault,
    )


if __name__ == "__main__":
    main()
