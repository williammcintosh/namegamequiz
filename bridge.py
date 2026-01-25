import json
import os
import random
import sys
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QObject, Slot
from PySide6.QtWidgets import QFileDialog

import pdf_parser as core
from parse_class_info import extract_class_info


APP_NAME = "NameGameQuiz"


def safe(s: str) -> str:
    return "".join(c for c in (s or "") if c.isalnum() or c in ("_", "-")).strip("_-")


def class_id_for_name(class_name: str) -> str:
    safe_name = safe(class_name).lower()
    if not safe_name:
        return ""
    import hashlib

    name_hash = hashlib.sha256(class_name.strip().encode("utf-8")).hexdigest()[:6]
    return f"{safe_name}-{name_hash}"


def now_iso() -> str:
    return datetime.utcnow().isoformat(timespec="seconds") + "Z"


def get_app_data_dir() -> Path:
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    elif os.name == "nt":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    else:
        base = Path.home() / ".local" / "share"
    app_dir = base / APP_NAME
    app_dir.mkdir(parents=True, exist_ok=True)
    return app_dir


def full_name(student: dict) -> str:
    return f"{student.get('first_name', '')} {student.get('last_name', '')}".strip()


def read_json(path: Path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data):
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def students_with_paths(students: list[dict], photos_dir: Path) -> list[dict]:
    for s in students:
        photo_file = s.get("photo_file")
        if photo_file:
            s["photo_path"] = (photos_dir / photo_file).resolve().as_uri()
    return students


def read_wrong_ids(path: Path) -> list[str]:
    data = read_json(path, [])
    if not isinstance(data, list):
        return []
    return [str(item) for item in data if item]


class Bridge(QObject):
    def __init__(self):
        super().__init__()
        self.app_dir = get_app_data_dir()
        self.runs_dir = self.app_dir / "runs"
        self.classes_dir = self.runs_dir / "classes"
        self.classes_dir.mkdir(parents=True, exist_ok=True)

        self.active_class_id = None
        self.students = []
        self.order = []
        self.index = 0
        self.correct = 0
        self.attempts = 0

    @Slot(result="QVariant")
    def pickPdf(self):
        path, _ = QFileDialog.getOpenFileName(None, "Select Class PDF", "", "PDF Files (*.pdf)")
        return path or ""

    @Slot(str, result="QVariant")
    def suggestName(self, pdfPath: str):
        try:
            parts = extract_class_info(Path(pdfPath))
        except Exception:
            return {"suggestion": "", "parts": {}}

        suggestion = "-".join(
            [
                p
                for p in [
                    parts.get("class_name"),
                    parts.get("teacher_code"),
                    parts.get("year"),
                ]
                if p
            ]
        ).strip()
        return {"suggestion": suggestion, "parts": parts}

    @Slot(str, result="QVariant")
    def loadClass(self, pdfPath: str):
        return self._load_class(pdfPath, "")

    @Slot(str, str, result="QVariant")
    def loadClassWithName(self, pdfPath: str, className: str):
        return self._load_class(pdfPath, className)

    def _load_class(self, pdfPath: str, className: str):
        pdf_path = Path(pdfPath)
        if not pdf_path.exists():
            return {"error": "pdf not found"}

        class_name = (className or "").strip() or pdf_path.stem
        if not className:
            try:
                parts = extract_class_info(pdf_path)
                suggestion = "-".join(
                    [
                        p
                        for p in [
                            parts.get("class_name"),
                            parts.get("teacher_code"),
                            parts.get("year"),
                        ]
                        if p
                    ]
                ).strip()
                if suggestion:
                    class_name = suggestion
            except Exception:
                pass

        class_id = class_id_for_name(class_name) or safe(class_name) or "class"
        class_dir = self.classes_dir / class_id
        class_dir.mkdir(parents=True, exist_ok=True)

        input_pdf = class_dir / "input.pdf"
        input_pdf.write_bytes(pdf_path.read_bytes())

        photos_dir = class_dir / "photos"
        data_dir = class_dir / "data"
        photos_dir.mkdir(parents=True, exist_ok=True)
        data_dir.mkdir(parents=True, exist_ok=True)

        try:
            result = core.load_class(str(pdf_path), out_dir=photos_dir)
        except Exception as e:
            return {"error": str(e)}

        students = core.get_students(result)
        students_with_paths(students, photos_dir)

        write_json(data_dir / "students.json", students)

        meta_path = class_dir / "meta.json"
        meta = read_json(meta_path, {})
        meta.update(
            {
                "class_name": class_name,
                "class_id": class_id,
                "updated_at": now_iso(),
                "student_count": len(students),
                "best_accuracy": meta.get("best_accuracy", 0),
            }
        )
        if not meta.get("created_at"):
            meta["created_at"] = now_iso()
        write_json(meta_path, meta)

        self.active_class_id = class_id
        self.students = students
        self.resetQuiz()

        return {
            "class_id": class_id,
            "class_name": class_name,
            "student_count": len(students),
            "students": students,
        }

    @Slot(result="QVariant")
    def listClasses(self):
        items = []
        for class_dir in self.classes_dir.iterdir():
            if not class_dir.is_dir():
                continue
            meta = read_json(class_dir / "meta.json", None)
            if not meta:
                continue
            data_dir = class_dir / "data"
            results_path = class_dir / "results.json"
            wrong_path = data_dir / "wrong.json"
            results = read_json(results_path, [])
            has_results = isinstance(results, list) and len(results) > 0
            wrong_ids = read_wrong_ids(wrong_path)
            items.append(
                {
                    "class_id": meta.get("class_id"),
                    "class_name": meta.get("class_name"),
                    "student_count": meta.get("student_count", 0),
                    "best_accuracy": meta.get("best_accuracy", 0),
                    "has_results": has_results,
                    "wrong_count": len(wrong_ids),
                }
            )
        items.sort(key=lambda c: (c.get("class_name") or "").lower())
        return items

    @Slot(str, result="QVariant")
    def getStudents(self, classId: str):
        if not classId:
            return []
        students_path = self.classes_dir / classId / "data" / "students.json"
        students = read_json(students_path, [])
        photos_dir = self.classes_dir / classId / "photos"
        students_with_paths(students, photos_dir)

        self.active_class_id = classId
        self.students = students
        self.resetQuiz()
        return students

    @Slot(str, result="QVariant")
    def getWrongIds(self, classId: str):
        if not classId:
            return []
        wrong_path = self.classes_dir / classId / "data" / "wrong.json"
        return read_wrong_ids(wrong_path)

    @Slot(str, "QVariant", result="QVariant")
    def saveWrong(self, classId: str, wrongIds):
        if not classId:
            return {"ok": False}
        class_dir = self.classes_dir / classId
        if not class_dir.exists():
            return {"ok": False}
        data_dir = class_dir / "data"
        data_dir.mkdir(parents=True, exist_ok=True)
        wrong_path = data_dir / "wrong.json"
        ids = [str(item) for item in (wrongIds or []) if item]
        write_json(wrong_path, ids)
        return {"ok": True, "count": len(ids)}

    @Slot(str, result="QVariant")
    def deleteClass(self, classId: str):
        if not classId:
            return {"ok": False}
        class_dir = self.classes_dir / classId
        if not class_dir.exists():
            return {"ok": False}
        for p in sorted(class_dir.rglob("*"), reverse=True):
            if p.is_file():
                p.unlink()
            elif p.is_dir():
                p.rmdir()
        class_dir.rmdir()
        return {"ok": True}

    @Slot(str, str, result="QVariant")
    def renameClass(self, classId: str, newName: str):
        if not classId:
            return {"ok": False}
        class_dir = self.classes_dir / classId
        if not class_dir.exists():
            return {"ok": False}
        meta_path = class_dir / "meta.json"
        meta = read_json(meta_path, None)
        if not meta:
            return {"ok": False}
        name = (newName or "").strip()
        if not name:
            return {"ok": False, "error": "name required"}
        meta["class_name"] = name
        meta["updated_at"] = now_iso()
        write_json(meta_path, meta)
        return {"ok": True}

    @Slot(result="QVariant")
    def resetQuiz(self):
        self.order = list(self.students or [])
        random.shuffle(self.order)
        self.index = 0
        self.correct = 0
        self.attempts = 0
        return {"ok": True, "total": len(self.order)}

    @Slot("QVariant", result="QVariant")
    def resetQuizWithIds(self, studentIds):
        ids = {str(item) for item in (studentIds or []) if item}
        if not ids:
            return self.resetQuiz()
        self.order = [s for s in (self.students or []) if str(s.get("student_id")) in ids]
        random.shuffle(self.order)
        self.index = 0
        self.correct = 0
        self.attempts = 0
        return {"ok": True, "total": len(self.order)}

    @Slot(result="QVariant")
    def nextStudent(self):
        state = {"students": self.order, "index": self.index}
        result = core.next_student(state)
        self.index = state.get("index", self.index)

        if result.get("done"):
            return {"done": True}

        student = result.get("student") or {}
        return {
            "done": False,
            "id": student.get("student_id", ""),
            "name": full_name(student),
            "imagePath": student.get("photo_path", ""),
            "student": student,
            "index": result.get("index", self.index),
            "total": result.get("total", len(self.order)),
        }

    @Slot(str, result="QVariant")
    def checkAnswer(self, guess: str):
        if self.index == 0 or not self.order:
            return {"error": "no active student"}

        current = self.order[self.index - 1]
        actual = full_name(current)
        correct = core.check_answer(actual, guess)
        self.attempts += 1
        if correct:
            self.correct += 1

        score = self.getScore()
        return {"correct": correct, "actualName": actual, "score": score}

    @Slot(result="QVariant")
    def getScore(self):
        percent = int(round((self.correct / self.attempts) * 100)) if self.attempts else 0
        return {
            "correct": self.correct,
            "attempts": self.attempts,
            "percent": percent,
        }

    @Slot(str, int, int, int, str, result="QVariant")
    def postResults(self, classId: str, accuracy: int, total: int, correct: int, mode: str):
        if not classId:
            return {"ok": False}

        class_dir = self.classes_dir / classId
        meta_path = class_dir / "meta.json"
        meta = read_json(meta_path, None)
        if not meta:
            return {"ok": False}

        results_path = class_dir / "results.json"
        results = read_json(results_path, [])
        results.append(
            {
                "accuracy": accuracy,
                "total": total,
                "correct": correct,
                "mode": mode,
                "timestamp": now_iso(),
            }
        )
        write_json(results_path, results)

        best = max([r.get("accuracy", 0) for r in results] + [0])
        meta["best_accuracy"] = best
        write_json(meta_path, meta)

        return {"ok": True, "best_accuracy": best}
