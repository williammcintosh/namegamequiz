import fitz  # pip install pymupdf
from pathlib import Path
import json
import shutil
from typing import Optional

BASE_DIR = Path(__file__).resolve().parent
PDF_PATH = BASE_DIR / "StudentList_20260122_161410.pdf"

OUT_DIR = BASE_DIR / "out"
OUT_DIR.mkdir(exist_ok=True)

WEB_DIR = BASE_DIR / "web"
WEB_DATA_DIR = WEB_DIR / "data"
WEB_PHOTOS_DIR = WEB_DIR / "photos"
WEB_DATA_DIR.mkdir(parents=True, exist_ok=True)
WEB_PHOTOS_DIR.mkdir(parents=True, exist_ok=True)

# Tile size in PDF points (from your debug)
TILE_W = 198.0 - 45.0   # 153
TILE_H = 184.0 - 106.0  # 78
TOL = 2.0               # size tolerance in points

def is_tile_rect(r: fitz.Rect) -> bool:
    return abs(r.width - TILE_W) <= TOL and abs(r.height - TILE_H) <= TOL

def safe(s: str) -> str:
    return "".join(c for c in (s or "") if c.isalnum() or c in ("_", "-")).strip("_-")

def get_all_tiles(page: fitz.Page):
    tiles = []
    for d in page.get_drawings():
        r = d.get("rect")
        if d.get("fill") and r and is_tile_rect(r):
            tiles.append(r)
    tiles.sort(key=lambda r: (r.y0, r.x0))
    return tiles

def find_photo_rect(page: fitz.Page, tile: fitz.Rect):
    for xref, *_ in page.get_images(full=True):
        for r in page.get_image_rects(xref):
            if tile.contains(r):
                return r
    return None

def extract_student_from_tile(
    page: fitz.Page,
    tile: fitz.Rect,
    out_dir: Optional[Path] = None
):
    if out_dir is None:
        out_dir = OUT_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    photo_rect = find_photo_rect(page, tile)
    if not photo_rect:
        raise RuntimeError("No photo found inside tile")

    mid_x = photo_rect.x0
    blocks = page.get_text("dict", clip=tile)["blocks"]

    left_lines = []
    for b in blocks:
        for l in b.get("lines", []):
            x0, y0, x1, y1 = l["bbox"]
            if x1 <= mid_x:
                txt = "".join(s["text"] for s in l["spans"]).strip()
                if txt:
                    left_lines.append((y0, txt))

    left_lines.sort(key=lambda t: t[0])
    lines = [t for _, t in left_lines]

    student_id = lines[0] if len(lines) > 0 else ""
    first_name = lines[1] if len(lines) > 1 else ""
    last_name  = lines[2] if len(lines) > 2 else ""
    class_code = lines[3] if len(lines) > 3 else ""

    if not student_id:
        raise RuntimeError(f"Missing student_id; got lines={lines}")

    photo_file = f"{safe(student_id)}_{safe(first_name)}_{safe(last_name)}.png"
    photo_path = out_dir / photo_file
    page.get_pixmap(clip=photo_rect, dpi=300).save(str(photo_path))

    return {
        "student_id": student_id,
        "first_name": first_name,
        "last_name": last_name,
        "class_code": class_code,
        "photo_file": photo_file,
    }


def load_class(source_path: str, out_dir: Optional[Path] = None) -> dict:
    pdf_path = Path(source_path)
    if not pdf_path.exists():
        raise FileNotFoundError(f"pdf not found: {pdf_path}")

    doc = fitz.open(str(pdf_path))
    students = []
    errors = []

    for page_index in range(len(doc)):
        page = doc[page_index]
        tiles = get_all_tiles(page)

        for tile_index, tile in enumerate(tiles):
            try:
                rec = extract_student_from_tile(page, tile, out_dir=out_dir)
                rec["page_index"] = page_index
                rec["tile_index"] = tile_index
                students.append(rec)
            except Exception as e:
                errors.append({
                    "page_index": page_index,
                    "tile_index": tile_index,
                    "error": str(e),
                    "tile_rect_pts": tuple(tile),
                })

    return {
        "students": students,
        "errors": errors,
    }


def get_students(class_data: dict) -> list[dict]:
    return list(class_data.get("students", []) or [])


def next_student(state: dict) -> dict:
    students = state.get("students") or []
    index = int(state.get("index", 0))

    if index >= len(students):
        return {"done": True}

    student = students[index]
    state["index"] = index + 1
    return {"done": False, "student": student, "index": state["index"], "total": len(students)}


def check_answer(actual: str, guess: str) -> bool:
    actual_norm = " ".join((actual or "").strip().lower().split())
    guess_norm = " ".join((guess or "").strip().lower().split())
    return actual_norm == guess_norm

def build_web_assets(students: list):
    # write JSON for the web app
    json_path = WEB_DATA_DIR / "students.json"
    json_path.write_text(json.dumps(students, indent=2), encoding="utf-8")

    # copy photos into web/photos
    # wipe old photos first so you don’t keep stale files
    for p in WEB_PHOTOS_DIR.glob("*.png"):
        p.unlink()

    for s in students:
        src = OUT_DIR / s["photo_file"]
        dst = WEB_PHOTOS_DIR / s["photo_file"]
        if not src.exists():
            print("missing photo", src)
            continue
        shutil.copy2(src, dst)

    print("wrote", json_path)
    print("copied", len(list(WEB_PHOTOS_DIR.glob("*.png"))), "photos to", WEB_PHOTOS_DIR)

def main():
    doc = fitz.open(str(PDF_PATH))
    students = []
    errors = []

    for page_index in range(len(doc)):
        page = doc[page_index]
        tiles = get_all_tiles(page)

        for tile_index, tile in enumerate(tiles):
            try:
                rec = extract_student_from_tile(page, tile)
                rec["page_index"] = page_index
                rec["tile_index"] = tile_index
                students.append(rec)
            except Exception as e:
                errors.append({
                    "page_index": page_index,
                    "tile_index": tile_index,
                    "error": str(e),
                    "tile_rect_pts": tuple(tile),
                })

    print(f"extracted {len(students)} students")
    if errors:
        print(f"errors {len(errors)}")
        for e in errors[:10]:
            print(e)

    # build web assets every run
    build_web_assets(students)

    return students, errors

if __name__ == "__main__":
    main()
