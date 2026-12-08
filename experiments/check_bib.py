"""Cross-check \\cite keys in the paper against the bibliography.

    python check_bib.py paper/main.tex paper/custom.bib
Exits with status 1 if a cited key is missing or an entry lacks required fields.
"""
import re
import sys

tex = open(sys.argv[1], encoding="utf-8").read()
bib = open(sys.argv[2], encoding="utf-8").read()

cited = {k.strip() for group in re.findall(r"\\cite[pt]?\{([^}]*)\}", tex) for k in group.split(",")}
blocks = [b for b in re.split(r"\n(?=@)", bib) if b.strip().startswith("@")]
entries = {}
problems = []
REQUIRED = {"article": {"title", "author", "journal", "year"},
            "inproceedings": {"title", "author", "booktitle", "year"}}
for blk in blocks:
    m = re.match(r"@(\w+)\{([^,]+),", blk.strip())
    kind, key = m.group(1).lower(), m.group(2).strip()
    if key in entries:
        problems.append(f"duplicate entry: {key}")
    entries[key] = kind
    fields = set(re.findall(r"^\s*(\w+)\s*=", blk, re.M))
    missing = REQUIRED.get(kind, {"title", "author", "year"}) - fields
    if missing:
        problems.append(f"{key}: missing {sorted(missing)}")
    if "TODO" in blk:
        problems.append(f"{key}: contains TODO")

missing_keys = sorted(cited - set(entries))
unused = sorted(set(entries) - cited)
print(f"cited {len(cited)}, entries {len(entries)}")
print("cited but missing:", missing_keys)
print("entries not cited:", unused)
for p in problems:
    print("problem:", p)
sys.exit(1 if missing_keys or problems else 0)
