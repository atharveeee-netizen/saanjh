"""Check that relative links and images in README.md and docs/*.md resolve.

    python scripts/check_doc_links.py

Checks Markdown links and images ``[text](target)`` and HTML ``src=``/``href=``
attributes whose target is a relative path (http(s) and mailto links are skipped).
For ``file.md#anchor`` the file must exist and, if it is Markdown, contain a heading
whose GitHub slug matches the anchor; a pure ``#anchor`` must match a heading in the
same file. Covers README.md, docs/*.md, remediation/*.md and the component READMEs.
Exit code 1 on any broken link.
"""
from __future__ import annotations

import glob
import os
import re
import sys
from urllib.parse import unquote

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MD_LINK = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
HTML_LINK = re.compile(r"""(?:src|href)=["']([^"']+)["']""")
FENCE = re.compile(r"^(```|~~~)")


def slug(heading: str) -> str:
    h = heading.strip().lower()
    h = re.sub(r"[`*_~]", "", h)
    h = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", h)
    h = re.sub(r"[^\w\- ]", "", h, flags=re.UNICODE)
    return h.replace(" ", "-")


def anchors(path: str) -> set[str]:
    out, seen, in_fence = set(), {}, False
    with open(path, encoding="utf-8") as f:
        for line in f:
            if FENCE.match(line.strip()):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            m = re.match(r"^#{1,6}\s+(.*?)\s*#*\s*$", line)
            if m:
                s = slug(m.group(1))
                n = seen.get(s, 0)
                out.add(s if n == 0 else f"{s}-{n}")
                seen[s] = n + 1
    return out


def targets(path: str):
    in_fence = False
    with open(path, encoding="utf-8") as f:
        for no, line in enumerate(f, 1):
            if FENCE.match(line.strip()):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            for rx in (MD_LINK, HTML_LINK):
                for m in rx.finditer(line):
                    yield no, m.group(1)


def main() -> int:
    files = [os.path.join(ROOT, "README.md")] + sorted(glob.glob(os.path.join(ROOT, "docs", "*.md")))
    files += sorted(glob.glob(os.path.join(ROOT, "remediation", "*.md")))
    files += [os.path.join(ROOT, *p) for p in (("ai_forecasting", "README.md"), ("data", "samples", "README.md"),
                                               ("firmware", "rak4631_node", "README.md"),
                                               ("firmware", "rak4631_node", "BENCH_ONE_BOARD.md"))]
    broken, checked = [], 0
    for md in files:
        if not os.path.exists(md):
            continue
        base = os.path.dirname(md)
        for no, t in targets(md):
            if re.match(r"^[a-z][a-z0-9+.-]*:", t, re.I) or t.startswith("//"):
                continue
            if t.startswith("#"):
                checked += 1
                if unquote(t[1:]) not in anchors(md):
                    broken.append(f"{os.path.relpath(md, ROOT)}:{no}: no heading for {t} in this file")
                continue
            checked += 1
            file_part, _, anchor = unquote(t).partition("#")
            dest = os.path.normpath(os.path.join(base, file_part))
            rel = os.path.relpath(md, ROOT)
            if not os.path.exists(dest):
                broken.append(f"{rel}:{no}: missing {t}")
            elif anchor and dest.endswith(".md") and anchor not in anchors(dest):
                broken.append(f"{rel}:{no}: no heading for #{anchor} in {os.path.relpath(dest, ROOT)}")
    for b in broken:
        print(b)
    print(f"{checked} relative links checked, {len(broken)} broken")
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())
