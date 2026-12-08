"""Build the arXiv package from the anonymous review source.

    python make_arxiv.py --paper paper --build ../build/arxiv --tectonic ../tools/tectonic/tectonic.exe \
        --author "Full Name" --out ../build/arxiv-submission.zip

paper/main.tex stays the anonymous review version (for double-blind venues). This script
writes a copy with the [final] option (no line numbers, no review header), the given author
block and no draft comments, compiles it, and zips the sources together with main.bbl,
which arXiv needs because it does not run BibTeX on every submission.
"""

import argparse
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

FILES = ["acl.sty", "acl_natbib.bst", "custom.bib", "fig_bars.pdf", "appendix_examples.tex"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--paper", required=True, type=Path)
    ap.add_argument("--build", required=True, type=Path)
    ap.add_argument("--tectonic", required=True, type=Path)
    ap.add_argument("--author", required=True)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()

    if a.build.exists():
        shutil.rmtree(a.build)
    a.build.mkdir(parents=True)
    for f in FILES:
        shutil.copy2(a.paper / f, a.build / f)

    tex = (a.paper / "main.tex").read_text(encoding="utf-8")
    assert tex.count(r"\usepackage[review]{acl}") == 1
    tex = tex.replace(r"\usepackage[review]{acl}", r"\usepackage[final]{acl}")
    tex = re.sub(r"\\author\{[^}]*\}", lambda _: r"\author{" + a.author + "}", tex, count=1)
    # drop leading draft comments
    lines = tex.split("\n")
    while lines and lines[0].startswith("%"):
        lines.pop(0)
    tex = "\n".join(lines)
    if re.search(r"\\todo\{", tex.split(r"\begin{document}", 1)[1]):
        raise SystemExit("a \\todo is still used in the document body")
    (a.build / "main.tex").write_text(tex, encoding="utf-8")

    r = subprocess.run([str(a.tectonic), "-X", "compile", "main.tex", "--keep-intermediates", "--keep-logs"],
                       cwd=a.build, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0 or not (a.build / "main.pdf").exists():
        print(r.stdout[-3000:], r.stderr[-3000:])
        raise SystemExit("compile failed")
    log = (a.build / "main.log").read_text(encoding="utf-8", errors="replace")
    bad = [l for l in log.splitlines() if re.search(r"undefined|Missing character|Overfull", l)]

    a.out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(a.out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in ["main.tex", "main.bbl"] + FILES:
            z.write(a.build / f, f)
    print("pdf:", a.build / "main.pdf")
    print("zip:", a.out, [n for n in zipfile.ZipFile(a.out).namelist()])
    print("log problems:", bad[:10] or "none")


if __name__ == "__main__":
    main()
