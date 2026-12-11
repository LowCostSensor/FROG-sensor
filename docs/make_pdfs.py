"""Build the PDF versions of the guides in docs/pdf/ (one per guide, plus the whole manual).

    pip install markdown pymdown-extensions
    python docs/make_pdfs.py

Markdown -> HTML with python-markdown, HTML -> PDF with a headless Chrome or Edge
(set CHROME to its path if it is not found). Links to other files of the repository point to
GitHub at the release tag, so they work in the PDF too.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import markdown

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = HERE / "pdf"
sys.path.insert(0, str(ROOT / "firmware"))
from frog_core import VERSION  # noqa: E402

GITHUB = f"https://github.com/LowCostSensor/FROG-sensor/blob/v{VERSION}/"
GUIDES = [  # (markdown file, pdf name, title)
    ("1-build.md", "FROG_1_build_guide.pdf", "Build guide"),
    ("2-raspberry-setup.md", "FROG_2_raspberry_setup.pdf", "Raspberry Pi setup"),
    ("3-calibration.md", "FROG_3_calibration.pdf", "Calibration"),
    ("4-field-use.md", "FROG_4_field_use.pdf", "Field use"),
    ("5-measurement-protocol.md", "FROG_5_measurement_protocol.pdf", "Measurement protocol"),
    ("troubleshooting.md", "FROG_6_troubleshooting.pdf", "Troubleshooting"),
]
MANUAL = f"FROG_v{VERSION}_manual.pdf"

CSS = """
@page { size: A4; margin: 16mm 15mm 16mm 15mm; }
body { font-family: "Segoe UI", "DejaVu Sans", Arial, sans-serif; font-size: 10.5pt; line-height: 1.45;
       color: #1d1d1d; }
.head { border-bottom: 2px solid #5a9a50; padding-bottom: 4px; margin-bottom: 14px; color: #555;
        font-size: 9pt; display: flex; justify-content: space-between; }
h1 { font-size: 21pt; margin: 0 0 10px 0; }
h2 { font-size: 14.5pt; margin: 20px 0 6px 0; border-bottom: 1px solid #ccc; padding-bottom: 2px;
     break-after: avoid; }
h3 { font-size: 12pt; margin: 14px 0 4px 0; break-after: avoid; }
p, li { orphans: 3; widows: 3; }
img { max-width: 100%; height: auto; }
p[align=center] { text-align: center; break-inside: avoid; margin: 8px 0; }
table { border-collapse: collapse; width: 100%; margin: 8px 0; font-size: 9.5pt; break-inside: auto; }
tr { break-inside: avoid; }
th, td { border: 1px solid #bbb; padding: 3px 6px; vertical-align: top; text-align: left; }
th { background: #eef5ec; }
code { font-family: Consolas, "DejaVu Sans Mono", monospace; font-size: 9pt; background: #f2f2f2;
       padding: 0 2px; border-radius: 2px; }
pre { background: #f4f4f4; border: 1px solid #ddd; padding: 6px 8px; font-size: 8.8pt; white-space: pre-wrap;
      break-inside: avoid; }
pre code { background: none; padding: 0; }
a { color: #2b6cb0; text-decoration: none; }
blockquote { border-left: 3px solid #5a9a50; margin: 8px 0; padding: 2px 10px; color: #444; }
.guide + .guide { break-before: page; }
summary { font-weight: bold; list-style: none; margin: 8px 0 4px 0; }
.cover { text-align: center; padding-top: 30mm; break-after: page; }
.cover h1 { font-size: 30pt; } .cover p { font-size: 13pt; color: #444; }
.cover ol { text-align: left; display: inline-block; font-size: 13pt; line-height: 1.8; }
"""


def find_chrome():
    cands = [os.environ.get("CHROME", ""), shutil.which("chrome") or "", shutil.which("msedge") or "",
             shutil.which("google-chrome") or "", shutil.which("chromium") or "",
             r"C:\Program Files\Google\Chrome\Application\chrome.exe",
             r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
             "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]
    for c in cands:
        if c and os.path.exists(c):
            return c
    sys.exit("Chrome or Edge not found: set CHROME to its path")


def fix_links(md_text, md_dir):
    """Relative image paths -> absolute file URLs; relative links to repo files -> GitHub."""
    def img(m):
        p = (md_dir / m.group(2)).resolve()
        return f'{m.group(1)}{p.as_uri()}"'

    def link(m):
        target = m.group(2)
        if re.match(r"^(https?:|mailto:|#)", target):
            return m.group(0)
        path, _, anchor = target.partition("#")
        rel = (md_dir / path).resolve().relative_to(ROOT).as_posix()
        return f"{m.group(1)}({GITHUB}{rel}{'#' + anchor if anchor else ''})"

    md_text = re.sub(r'(<img[^>]*?src=")([^":]+)"', img, md_text)
    md_text = re.sub(r"(!?\[[^\]]*\])\(([^)\s]+)\)", lambda m: m.group(0) if m.group(1).startswith("!")
                     else link(m), md_text)
    md_text = re.sub(r"^ {3}(?=\S)", "    ", md_text, flags=re.M)   # list items: GitHub takes 3, python-markdown 4
    return md_text.replace("<details>", '<details open markdown="1">')   # paper has no clicks


def guide_html(md_file, title):
    src = HERE / md_file
    body = markdown.markdown(fix_links(src.read_text(encoding="utf-8"), src.parent),
                             extensions=["tables", "pymdownx.superfences", "toc", "sane_lists", "md_in_html"])
    head = f'<div class="head"><span>FROG v{VERSION} · {title}</span><span>github.com/LowCostSensor/FROG-sensor</span></div>'
    return f'<section class="guide">{head}{body}</section>'


def to_pdf(chrome, html, pdf):
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / "page.html"
        page.write_text(f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{CSS}</style></head>"
                        f"<body>{html}</body></html>", encoding="utf-8")
        subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                        "--print-to-pdf-no-header", f"--user-data-dir={Path(tmp) / 'profile'}",
                        f"--print-to-pdf={pdf}", page.as_uri()],
                       check=True, capture_output=True, timeout=180)
    print("wrote", pdf.relative_to(ROOT))


def main():
    chrome = find_chrome()
    OUT.mkdir(exist_ok=True)
    parts = []
    for md_file, pdf, title in GUIDES:
        html = guide_html(md_file, title)
        parts.append(html)
        to_pdf(chrome, html, OUT / pdf)
    toc = "".join(f"<li>{t}</li>" for _, _, t in GUIDES)
    cover = (f'<div class="cover"><img src="{(HERE / "images" / "frog2_exploded.png").as_uri()}" '
             f'style="width:62%"><h1>FROG v{VERSION}</h1>'
             f"<p>Low-cost fluorometer for chlorophyll-a and turbidity</p><ol>{toc}</ol>"
             f"<p>github.com/LowCostSensor/FROG-sensor · GPL-3.0</p></div>")
    to_pdf(chrome, cover + "".join(parts), OUT / MANUAL)


if __name__ == "__main__":
    main()
