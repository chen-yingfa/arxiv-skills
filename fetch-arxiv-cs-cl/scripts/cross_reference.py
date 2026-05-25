#!/usr/bin/env python3
"""Cross-reference recently created paper notes against existing vault papers.

For each new note (created within --since-hours hours), finds topically similar
existing notes and writes wikilinks into the empty "# See also" section.

Similarity is scored by tag overlap (weight 3) + meaningful title-word overlap.
Notes whose "See also" section already has content are skipped.

Usage:
    python cross_reference.py                        # new notes from last 48h
    python cross_reference.py --since-hours 24
    python cross_reference.py --vault /path/to/vault
"""

import argparse
import os
import re
from datetime import datetime
from pathlib import Path


STOPWORDS = {
    'a', 'an', 'the', 'of', 'in', 'for', 'on', 'with', 'by', 'and', 'or',
    'to', 'is', 'are', 'via', 'from', 'at', 'as', 'its', 'that', 'this',
    'we', 'our', 'large', 'language', 'model', 'models', 'llm', 'llms',
    'based', 'using', 'towards', 'new', 'novel', 'study', 'approach',
}


def parse_frontmatter(content: str) -> tuple[dict, list[str]]:
    """Return (fields_dict, tags_list) from YAML frontmatter."""
    fields: dict = {}
    tags: list[str] = []
    if not content.startswith('---'):
        return fields, tags
    end = content.find('---', 3)
    if end == -1:
        return fields, tags
    fm = content[3:end]
    in_tags = False
    for line in fm.split('\n'):
        stripped = line.strip()
        if stripped.startswith('tags:'):
            in_tags = True
            continue
        if in_tags:
            if stripped.startswith('- '):
                tags.append(stripped[2:].strip().strip('"\''))
                continue
            elif stripped and not stripped.startswith('#'):
                in_tags = False
        if ':' in stripped and not stripped.startswith('-'):
            key, _, val = stripped.partition(':')
            fields[key.strip()] = val.strip().strip('"\'')
    return fields, tags


def title_keywords(title: str) -> set[str]:
    words = re.findall(r'\b[a-z]{3,}\b', title.lower())
    return {w for w in words if w not in STOPWORDS}


def score_pair(tags_a: list[str], kw_a: set[str], tags_b: list[str], kw_b: set[str]) -> int:
    tag_set_a = {t.lower() for t in tags_a if t != 'paper-note'}
    tag_set_b = {t.lower() for t in tags_b if t != 'paper-note'}
    return len(tag_set_a & tag_set_b) * 3 + len(kw_a & kw_b)


def wikilink_name(filepath: Path) -> str:
    """Stem of the file is exactly the wikilink target."""
    return filepath.stem


def cross_reference(vault_path: str, since_hours: int) -> None:
    papers_dir = Path(vault_path) / 'learn' / 'papers'
    if not papers_dir.exists():
        print(f"Papers directory not found: {papers_dir}")
        return

    now = datetime.now().timestamp()
    cutoff = now - since_hours * 3600

    # Load metadata for every paper note
    all_notes: list[tuple[Path, dict, list[str], set[str]]] = []
    for fpath in papers_dir.glob('*.md'):
        try:
            content = fpath.read_text(encoding='utf-8')
            fields, tags = parse_frontmatter(content)
            title = fields.get('paper-title', fpath.stem)
            kw = title_keywords(title)
            all_notes.append((fpath, fields, tags, kw))
        except Exception as e:
            print(f'  [!] Could not read {fpath.name}: {e}')

    updated = 0
    for (fpath, fields, tags, kw) in all_notes:
        if fpath.stat().st_mtime < cutoff:
            continue  # not new enough

        content = fpath.read_text(encoding='utf-8')

        # Skip if See also already populated
        see_also_match = re.search(r'#\s*See also\s*\n(.*)', content, re.DOTALL | re.IGNORECASE)
        if see_also_match and see_also_match.group(1).strip():
            continue

        # Score against every other note
        candidates: list[tuple[int, str]] = []
        for (other_path, _, other_tags, other_kw) in all_notes:
            if other_path == fpath:
                continue
            s = score_pair(tags, kw, other_tags, other_kw)
            if s >= 3:
                candidates.append((s, wikilink_name(other_path)))

        if not candidates:
            continue

        candidates.sort(reverse=True)
        top = candidates[:5]
        links = '\n'.join(f'- [[{name}]]' for _, name in top)

        new_content = re.sub(
            r'(#\s*See also\s*\n)',
            f'\\1\n{links}\n',
            content,
            count=1,
            flags=re.IGNORECASE,
        )
        if new_content != content:
            fpath.write_text(new_content, encoding='utf-8')
            updated += 1
            print(f'  [↗] {fpath.name}: {len(top)} link(s)')

    print(f'\nDone: {updated} note(s) updated with See also backlinks.')


def main() -> None:
    default_vault = os.path.expanduser('~/donny/notes/obsidian/cyf-vault')
    parser = argparse.ArgumentParser(description='Add See also backlinks to new paper notes.')
    parser.add_argument('--since-hours', type=int, default=48,
                        help='Cross-reference notes modified in the last N hours (default: 48)')
    parser.add_argument('--vault', default=default_vault,
                        help=f'Obsidian vault path (default: {default_vault})')
    args = parser.parse_args()
    cross_reference(args.vault, args.since_hours)


if __name__ == '__main__':
    main()
