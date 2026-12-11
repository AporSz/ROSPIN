"""Export docs/paper_draft.md to a compact <=10-page PDF with KaTeX math and local figures."""

from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import markdown

ROOT = Path(__file__).resolve().parents[1]
MD_PATH = ROOT / "docs" / "paper_draft.md"
HTML_PATH = ROOT / "docs" / "paper_draft.html"
PDF_PATH = ROOT / "docs" / "Dr_Equator_Paper.pdf"

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>Dr. Equator — Research Paper</title>
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css">
  <script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js"></script>
  <script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/contrib/auto-render.min.js"
    onload="renderMathInElement(document.body, {
      delimiters: [
        {left: '$$', right: '$$', display: true},
        {left: '$', right: '$', display: false}
      ],
      throwOnError: false
    });"></script>
  <style>
    @page {
      size: A4 portrait;
      margin: 0.5in 0.55in;
    }
    body {
      font-family: "Segoe UI", "Times New Roman", Georgia, serif;
      font-size: 9.3pt;
      line-height: 1.38;
      color: #1a1f24;
      max-width: 100%;
      margin: 0;
    }
    h1 {
      font-size: 16pt;
      line-height: 1.22;
      color: #0f172a;
      border-bottom: 2px solid #0072B2;
      padding-bottom: 6px;
      margin: 0 0 8px 0;
    }
    h2 {
      font-size: 12pt;
      color: #0f172a;
      border-bottom: 1px solid #cbd5e1;
      padding-bottom: 2px;
      margin: 14px 0 6px 0;
      page-break-after: avoid;
    }
    h3 {
      font-size: 10.2pt;
      color: #005587;
      margin: 10px 0 4px 0;
      page-break-after: avoid;
    }
    p { margin: 0 0 6px 0; text-align: justify; }
    ul, ol { margin: 0 0 7px 0; padding-left: 18px; }
    li { margin-bottom: 3px; }
    code {
      font-family: "Consolas", "DejaVu Sans Mono", monospace;
      font-size: 8.3pt;
      background: #f1f5f9;
      padding: 1px 3px;
      border-radius: 3px;
    }
    img {
      display: block;
      max-width: 96%;
      max-height: 2.35in;
      width: auto;
      height: auto;
      margin: 6px auto 3px auto;
      border: 1px solid #e2e8f0;
      page-break-inside: avoid;
    }
    img + em, p > em:only-child {
      display: block;
      font-size: 8.2pt;
      color: #475569;
      text-align: center;
      margin-bottom: 8px;
    }
    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 7.3pt;
      line-height: 1.22;
      margin: 6px 0 10px 0;
    }
    th, td {
      border: 1px solid #cbd5e1;
      padding: 2.5px 5px;
      text-align: left;
    }
    th {
      background: #eef4fa;
      font-weight: 700;
      color: #0f172a;
    }
    tr:nth-child(even) { background: #f8fafc; }
    tr { page-break-inside: avoid; }
    blockquote {
      margin: 6px 0;
      padding: 5px 10px;
      background: #f8fafc;
      border-left: 3px solid #0072B2;
      font-size: 8.8pt;
    }
  </style>
</head>
<body>
__CONTENT__
</body>
</html>
"""


def shield_math(md_text: str) -> tuple[str, list[str]]:
    """Protect $...$ and $$...$$ spans from Markdown underscore/asterisk parsing."""
    tokens: list[str] = []

    def _repl(match: re.Match) -> str:
        tokens.append(match.group(0))
        return f"@@MATH_{len(tokens) - 1}@@"

    protected = re.sub(r"(\$\$[\s\S]+?\$\$|\$[^\n$]+?\$)", _repl, md_text)
    return protected, tokens


def restore_math(html_text: str, tokens: list[str]) -> str:
    for idx, tok in enumerate(tokens):
        html_text = html_text.replace(f"@@MATH_{idx}@@", tok)
    return html_text


def find_browser() -> str | None:
    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    for path in candidates:
        if Path(path).exists():
            return path
    return shutil.which("msedge") or shutil.which("chrome")


def main() -> None:
    raw_md = MD_PATH.read_text(encoding="utf-8")
    protected_md, math_tokens = shield_math(raw_md)
    body_html = markdown.markdown(protected_md, extensions=["tables", "fenced_code"])
    body_html = restore_math(body_html, math_tokens)

    HTML_PATH.write_text(HTML_TEMPLATE.replace("__CONTENT__", body_html), encoding="utf-8")
    print(f"Wrote intermediate HTML: {HTML_PATH}")

    browser = find_browser()
    if not browser:
        print("No Edge/Chrome executable found. Open docs/paper_draft.html and press Ctrl+P -> Save as PDF.")
        return

    tmp_profile = tempfile.mkdtemp(prefix="edge_pdf_")
    try:
        cmd = [
            browser,
            "--headless=new",
            f"--user-data-dir={tmp_profile}",
            "--disable-gpu",
            "--no-pdf-header-footer",
            "--virtual-time-budget=5000",
            f"--print-to-pdf={PDF_PATH.as_posix()}",
            HTML_PATH.resolve().as_uri(),
        ]
        subprocess.run(cmd, check=True)
    finally:
        shutil.rmtree(tmp_profile, ignore_errors=True)

    if PDF_PATH.exists():
        print(f"Exported PDF successfully: {PDF_PATH}")
    else:
        print("Headless print did not write PDF. Open docs/paper_draft.html in Edge and press Ctrl+P -> Save as PDF.")


if __name__ == "__main__":
    main()