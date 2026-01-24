from pathlib import Path
from typing import Optional

import fitz  # pip install pymupdf

MEDIUM_TILE_W = 198.0 - 45.0   # 153
MEDIUM_TILE_H = 184.0 - 106.0  # 78
MEDIUM_TOL = 2.0

SMALL_TILE_W = 155.0
SMALL_TILE_H = 42.0
SMALL_TOL = 2.5

LARGE_NAME_MAX_GAP = 25.0
LARGE_NAME_X_PAD = 15.0


def safe(s: str) -> str:
    return "".join(c for c in (s or "") if c.isalnum() or c in ("_", "-")).strip("_-")


def is_tile_rect(r: fitz.Rect, w: float, h: float, tol: float) -> bool:
    return abs(r.width - w) <= tol and abs(r.height - h) <= tol


def get_all_tiles(page: fitz.Page, w: float, h: float, tol: float):
    tiles = []
    for d in page.get_drawings():
        r = d.get("rect")
        if d.get("fill") and r and is_tile_rect(r, w, h, tol):
            tiles.append(r)
    tiles.sort(key=lambda r: (r.y0, r.x0))
    return tiles


def find_photo_rect(page: fitz.Page, tile: fitz.Rect):
    for xref, *_ in page.get_images(full=True):
        for r in page.get_image_rects(xref):
            if tile.contains(r):
                return r
    return None


def _extract_lines_left_of_photo(page: fitz.Page, tile: fitz.Rect, photo_rect: fitz.Rect):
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
    return [t for _, t in left_lines]


def extract_student_from_tile_medium(
    page: fitz.Page,
    tile: fitz.Rect,
    out_dir: Optional[Path] = None,
):
    if out_dir is None:
        out_dir = Path("out")
    out_dir.mkdir(parents=True, exist_ok=True)

    photo_rect = find_photo_rect(page, tile)
    if not photo_rect:
        raise RuntimeError("No photo found inside tile")

    lines = _extract_lines_left_of_photo(page, tile, photo_rect)

    student_id = lines[0] if len(lines) > 0 else ""
    first_name = lines[1] if len(lines) > 1 else ""
    last_name = lines[2] if len(lines) > 2 else ""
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


def extract_student_from_tile_small(
    page: fitz.Page,
    tile: fitz.Rect,
    out_dir: Optional[Path] = None,
):
    if out_dir is None:
        out_dir = Path("out")
    out_dir.mkdir(parents=True, exist_ok=True)

    photo_rect = find_photo_rect(page, tile)
    if not photo_rect:
        raise RuntimeError("No photo found inside tile")

    lines = _extract_lines_left_of_photo(page, tile, photo_rect)

    student_id = lines[0] if len(lines) > 0 else ""
    if len(lines) >= 3:
        name_line = " ".join(lines[1:-1]).strip()
        class_code = lines[-1].strip()
    elif len(lines) == 2:
        name_line = lines[1].strip()
        class_code = ""
    else:
        name_line = ""
        class_code = ""

    if not student_id:
        raise RuntimeError(f"Missing student_id; got lines={lines}")

    words = name_line.split()
    if len(words) >= 2:
        first_name = " ".join(words[:-1])
        last_name = words[-1]
    else:
        first_name = name_line
        last_name = ""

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


def load_class_medium(source_path: str, out_dir: Optional[Path] = None) -> dict:
    pdf_path = Path(source_path)
    if not pdf_path.exists():
        raise FileNotFoundError(f"pdf not found: {pdf_path}")

    doc = fitz.open(str(pdf_path))
    students = []
    errors = []

    for page_index in range(len(doc)):
        page = doc[page_index]
        tiles = get_all_tiles(page, MEDIUM_TILE_W, MEDIUM_TILE_H, MEDIUM_TOL)

        for tile_index, tile in enumerate(tiles):
            try:
                rec = extract_student_from_tile_medium(page, tile, out_dir=out_dir)
                rec["page_index"] = page_index
                rec["tile_index"] = tile_index
                students.append(rec)
            except Exception as e:
                errors.append(
                    {
                        "page_index": page_index,
                        "tile_index": tile_index,
                        "error": str(e),
                        "tile_rect_pts": tuple(tile),
                    }
                )

    return {"students": students, "errors": errors, "parser": "medium"}


def load_class_small(source_path: str, out_dir: Optional[Path] = None) -> dict:
    pdf_path = Path(source_path)
    if not pdf_path.exists():
        raise FileNotFoundError(f"pdf not found: {pdf_path}")

    doc = fitz.open(str(pdf_path))
    students = []
    errors = []

    for page_index in range(len(doc)):
        page = doc[page_index]
        tiles = get_all_tiles(page, SMALL_TILE_W, SMALL_TILE_H, SMALL_TOL)

        # In small format, there are duplicate tiles; only use ones that contain a photo.
        tiles = [t for t in tiles if find_photo_rect(page, t)]

        for tile_index, tile in enumerate(tiles):
            try:
                rec = extract_student_from_tile_small(page, tile, out_dir=out_dir)
                rec["page_index"] = page_index
                rec["tile_index"] = tile_index
                students.append(rec)
            except Exception as e:
                errors.append(
                    {
                        "page_index": page_index,
                        "tile_index": tile_index,
                        "error": str(e),
                        "tile_rect_pts": tuple(tile),
                    }
                )

    return {"students": students, "errors": errors, "parser": "small"}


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


def _page_text_lines(page: fitz.Page):
    blocks = page.get_text("dict").get("blocks", [])
    lines = []
    for b in blocks:
        for l in b.get("lines", []):
            txt = "".join(s.get("text", "") for s in l.get("spans", [])).strip()
            if txt:
                lines.append({"bbox": fitz.Rect(l["bbox"]), "text": txt})
    lines.sort(key=lambda item: (item["bbox"].y0, item["bbox"].x0))
    return lines


def _filter_large_name_lines(lines: list[dict]) -> list[dict]:
    out = []
    for item in lines:
        t = item["text"]
        tl = t.lower()
        if "class list for" in tl:
            continue
        if tl.startswith("students:"):
            continue
        if tl.startswith("kamar"):
            continue
        if "(" in t and ")" in t and "am" in tl:
            continue
        # large format names include a comma
        if "," not in t:
            continue
        out.append(item)
    return out


def _parse_name_line(text: str):
    if "," in text:
        last, first = text.split(",", 1)
        return first.strip(), last.strip()
    parts = text.split()
    if len(parts) >= 2:
        return parts[0].strip(), " ".join(parts[1:]).strip()
    return text.strip(), ""


def load_class_large(source_path: str, out_dir: Optional[Path] = None) -> dict:
    pdf_path = Path(source_path)
    if not pdf_path.exists():
        raise FileNotFoundError(f"pdf not found: {pdf_path}")

    if out_dir is None:
        out_dir = Path("out")
    out_dir.mkdir(parents=True, exist_ok=True)

    doc = fitz.open(str(pdf_path))
    students = []
    errors = []
    global_index = 0

    for page_index in range(len(doc)):
        page = doc[page_index]
        image_rects = []
        for xref, *_ in page.get_images(full=True):
            for r in page.get_image_rects(xref):
                image_rects.append(r)
        image_rects.sort(key=lambda r: (r.y0, r.x0))

        lines = _filter_large_name_lines(_page_text_lines(page))

        for img_rect in image_rects:
            try:
                # Find closest name line beneath the image with horizontal alignment.
                candidates = []
                for item in lines:
                    bbox = item["bbox"]
                    if bbox.y0 < img_rect.y1:
                        continue
                    if bbox.y0 - img_rect.y1 > LARGE_NAME_MAX_GAP:
                        continue
                    cx = (bbox.x0 + bbox.x1) / 2.0
                    if cx < img_rect.x0 - LARGE_NAME_X_PAD or cx > img_rect.x1 + LARGE_NAME_X_PAD:
                        continue
                    candidates.append(item)

                if candidates:
                    candidates.sort(key=lambda item: item["bbox"].y0)
                    name_line = candidates[0]["text"]
                else:
                    # Fallback: closest line below by vertical distance.
                    below = [item for item in lines if item["bbox"].y0 >= img_rect.y1]
                    if not below:
                        raise RuntimeError("No name line found for image")
                    below.sort(key=lambda item: item["bbox"].y0)
                    name_line = below[0]["text"]

                first_name, last_name = _parse_name_line(name_line)

                student_id = f"LARGE-{global_index + 1:03d}"
                photo_file = f"{safe(student_id)}_{safe(first_name)}_{safe(last_name)}.png"
                photo_path = out_dir / photo_file
                page.get_pixmap(clip=img_rect, dpi=300).save(str(photo_path))

                students.append(
                    {
                        "student_id": student_id,
                        "first_name": first_name,
                        "last_name": last_name,
                        "class_code": "",
                        "photo_file": photo_file,
                        "page_index": page_index,
                    }
                )
                global_index += 1
            except Exception as e:
                errors.append(
                    {
                        "page_index": page_index,
                        "error": str(e),
                        "image_rect_pts": tuple(img_rect),
                    }
                )

    return {"students": students, "errors": errors, "parser": "large"}


def load_class(source_path: str, out_dir: Optional[Path] = None) -> dict:
    last_error = None
    try:
        result = load_class_medium(source_path, out_dir=out_dir)
        if result.get("students"):
            return result
    except Exception as e:
        last_error = str(e)

    try:
        result = load_class_small(source_path, out_dir=out_dir)
        if result.get("students"):
            return result
    except Exception as e:
        last_error = str(e)

    try:
        result = load_class_large(source_path, out_dir=out_dir)
        return result
    except Exception as e:
        last_error = str(e)

    raise RuntimeError(last_error or "Failed to parse PDF")
