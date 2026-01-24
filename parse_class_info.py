import re
import sys
from pathlib import Path

import fitz  # pip install pymupdf

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_PDF = BASE_DIR / "anonymous_student_list_002.pdf"


def iter_text_lines(page: fitz.Page):
    """Yield (bbox, text) lines in reading order (top to bottom)."""
    blocks = page.get_text("dict").get("blocks", [])
    lines = []
    for b in blocks:
        for l in b.get("lines", []):
            txt = "".join(s["text"] for s in l.get("spans", [])).strip()
            if txt:
                lines.append((l["bbox"], txt))
    lines.sort(key=lambda t: (t[0][1], t[0][0]))
    return lines


def extract_class_info_from_doc(doc: fitz.Document):
    if len(doc) == 0:
        raise RuntimeError("empty pdf")

    page = doc[0]
    lines = iter_text_lines(page)

    class_name = ""
    teacher_code = ""
    year = ""

    # Look for the header line that contains "class list for".
    header_line = next((t for _, t in lines if "class list for" in t.lower()), "")
    if header_line:
        m = re.match(r"^\s*([A-Z0-9]+)\b", header_line)
        if m:
            class_name = m.group(1)
        m = re.search(r"class\s+list\s+for\s+([A-Z]{2,6})\b", header_line, re.I)
        if m:
            teacher_code = m.group(1)

    # Bottom line often includes date and teacher code in parentheses.
    if lines:
        bottom_line = max(lines, key=lambda t: t[0][1])[1]
        m = re.search(r"\(([A-Z]{2,6})\)", bottom_line)
        if m:
            teacher_code = teacher_code or m.group(1)
        m = re.search(r"\b(20\d{2})\b", bottom_line)
        if m:
            year = m.group(1)

    # Fallback: scan all lines for a year if not found.
    if not year:
        for _, t in lines:
            m = re.search(r"\b(20\d{2})\b", t)
            if m:
                year = m.group(1)
                break

    return {
        "class_name": class_name,
        "teacher_code": teacher_code,
        "year": year,
    }


def extract_class_info_from_pdf_bytes(pdf_bytes: bytes):
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    return extract_class_info_from_doc(doc)


def extract_class_info(pdf_path: Path):
    doc = fitz.open(str(pdf_path))
    return extract_class_info_from_doc(doc)


def main():
    pdf_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_PDF
    if not pdf_path.exists():
        raise SystemExit(f"pdf not found: {pdf_path}")

    info = extract_class_info(pdf_path)

    print(f"class_name: {info['class_name']}")
    print(f"teacher_code: {info['teacher_code']}")
    print(f"year: {info['year']}")


if __name__ == "__main__":
    main()
