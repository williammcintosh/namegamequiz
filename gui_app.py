import json
import os
import random
import sys
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QFont, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
    QComboBox,
)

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


def normalize_name(s: str) -> str:
    return " ".join((s or "").strip().lower().split())


def display_name(student: dict) -> str:
    first = student.get("first_name", "")
    last = student.get("last_name", "")
    return f"{first} {last}".strip()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)

        self.class_dir = None
        self.photos_dir = None
        self.students = []
        self.quiz_order = []
        self.current_index = 0
        self.correct = 0
        self.attempts = 0
        self.revealed = False

        central = QWidget()
        self.setCentralWidget(central)

        layout = QVBoxLayout(central)
        layout.setSpacing(12)

        top_row = QHBoxLayout()
        layout.addLayout(top_row)

        header = QLabel(APP_NAME)
        header_font = QFont()
        header_font.setPointSize(20)
        header_font.setBold(True)
        header.setFont(header_font)
        header.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        top_row.addWidget(header, 1)

        self.score_label = QLabel("Score 0/0 (0%)")
        score_font = QFont()
        score_font.setPointSize(12)
        score_font.setBold(True)
        self.score_label.setFont(score_font)
        self.score_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        top_row.addWidget(self.score_label)

        button_row = QHBoxLayout()
        layout.addLayout(button_row)

        self.load_button = QPushButton("Load Class")
        self.load_button.setMinimumHeight(48)
        self.load_button.clicked.connect(self.load_class_clicked)
        button_row.addWidget(self.load_button)

        self.start_button = QPushButton("Start Quiz")
        self.start_button.setMinimumHeight(48)
        self.start_button.setEnabled(False)
        self.start_button.clicked.connect(self.start_quiz_clicked)
        button_row.addWidget(self.start_button)

        settings_row = QHBoxLayout()
        layout.addLayout(settings_row)

        settings_label = QLabel("Mode:")
        settings_row.addWidget(settings_label)

        self.mode_combo = QComboBox()
        self.mode_combo.addItem("Type the name")
        self.mode_combo.addItem("Multiple choice (4 options)")
        self.mode_combo.currentIndexChanged.connect(self.mode_changed)
        settings_row.addWidget(self.mode_combo)
        settings_row.addStretch(1)

        self.quiz_container = QWidget()
        quiz_layout = QVBoxLayout(self.quiz_container)
        quiz_layout.setSpacing(10)

        self.photo_label = QLabel()
        self.photo_label.setAlignment(Qt.AlignCenter)
        self.photo_label.setMinimumHeight(240)
        quiz_layout.addWidget(self.photo_label)

        self.input_container = QWidget()
        input_layout = QVBoxLayout(self.input_container)
        input_layout.setSpacing(8)

        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Type student name")
        self.name_input.returnPressed.connect(self.check_answer)
        input_layout.addWidget(self.name_input)

        self.choice_container = QWidget()
        choice_layout = QHBoxLayout(self.choice_container)
        choice_layout.setSpacing(8)
        self.choice_buttons = []
        for i in range(4):
            btn = QPushButton(f"Option {i + 1}")
            btn.setMinimumHeight(52)
            btn.clicked.connect(lambda _=False, idx=i: self.choice_selected(idx))
            self.choice_buttons.append(btn)
            choice_layout.addWidget(btn)
        input_layout.addWidget(self.choice_container)

        quiz_layout.addWidget(self.input_container)

        self.status_label = QLabel("")
        status_font = QFont()
        status_font.setPointSize(16)
        status_font.setBold(True)
        self.status_label.setFont(status_font)
        self.status_label.setAlignment(Qt.AlignCenter)
        quiz_layout.addWidget(self.status_label)

        action_row = QHBoxLayout()
        quiz_layout.addLayout(action_row)

        self.check_button = QPushButton("Check")
        self.check_button.setMinimumHeight(40)
        self.check_button.clicked.connect(self.check_answer)
        action_row.addWidget(self.check_button)

        self.reveal_button = QPushButton("Reveal")
        self.reveal_button.setMinimumHeight(40)
        self.reveal_button.clicked.connect(self.reveal_answer)
        action_row.addWidget(self.reveal_button)

        self.next_button = QPushButton("Next")
        self.next_button.setMinimumHeight(40)
        self.next_button.setEnabled(False)
        self.next_button.clicked.connect(self.next_student)
        action_row.addWidget(self.next_button)

        layout.addWidget(self.quiz_container)

        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setMinimumHeight(140)
        layout.addWidget(self.log)

        self.set_mode_ui()
        self.disable_quiz_ui()
        self.resize(820, 760)

    def log_message(self, message: str):
        self.log.append(message)

    def set_mode_ui(self):
        is_multiple = self.mode_combo.currentIndex() == 1
        self.name_input.setVisible(not is_multiple)
        self.choice_container.setVisible(is_multiple)
        self.check_button.setEnabled(not is_multiple)

    def mode_changed(self):
        self.set_mode_ui()
        self.reset_attempt_state()
        if self.quiz_order:
            self.populate_choices()

    def disable_quiz_ui(self):
        self.name_input.setEnabled(False)
        for b in self.choice_buttons:
            b.setEnabled(False)
        self.check_button.setEnabled(False)
        self.reveal_button.setEnabled(False)
        self.next_button.setEnabled(False)

    def enable_quiz_ui(self):
        is_multiple = self.mode_combo.currentIndex() == 1
        self.name_input.setEnabled(not is_multiple)
        for b in self.choice_buttons:
            b.setEnabled(is_multiple)
        self.check_button.setEnabled(not is_multiple)
        self.reveal_button.setEnabled(True)
        self.next_button.setEnabled(False)

    def update_score(self):
        percent = int(round((self.correct / self.attempts) * 100)) if self.attempts else 0
        self.score_label.setText(f"Score {self.correct}/{self.attempts} ({percent}%)")

    def load_class_clicked(self):
        pdf_path, _ = QFileDialog.getOpenFileName(
            self, "Select Class PDF", "", "PDF Files (*.pdf)"
        )
        if not pdf_path:
            return

        self.log_message(f"Loading PDF: {pdf_path}")
        pdf = Path(pdf_path)
        if not pdf.exists():
            self.log_message("Error: file not found.")
            return

        class_name = pdf.stem
        parts = {}
        try:
            parts = extract_class_info(pdf)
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
        except Exception as e:
            self.log_message(f"Class info parse failed: {e}")

        class_id = class_id_for_name(class_name) or safe(class_name) or "class"
        app_dir = get_app_data_dir()
        runs_dir = app_dir / "runs"
        class_dir = runs_dir / "classes" / class_id
        class_dir.mkdir(parents=True, exist_ok=True)
        self.class_dir = class_dir

        input_pdf = class_dir / "input.pdf"
        try:
            input_pdf.write_bytes(pdf.read_bytes())
        except Exception as e:
            self.log_message(f"Error copying PDF: {e}")
            return

        photos_dir = class_dir / "photos"
        data_dir = class_dir / "data"
        photos_dir.mkdir(parents=True, exist_ok=True)
        data_dir.mkdir(parents=True, exist_ok=True)
        self.photos_dir = photos_dir

        try:
            result = core.load_class(str(pdf), out_dir=photos_dir)
        except Exception as e:
            self.log_message(f"Error extracting students: {e}")
            return

        students = result.get("students", [])
        errors = result.get("errors", [])

        (data_dir / "students.json").write_text(
            json.dumps(students, indent=2), encoding="utf-8"
        )
        meta = {
            "class_name": class_name,
            "class_id": class_id,
            "created_at": now_iso(),
            "updated_at": now_iso(),
            "student_count": len(students),
        }
        (class_dir / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

        self.students = students
        if not students:
            self.log_message("No students extracted.")
            self.start_button.setEnabled(False)
            return

        self.start_button.setEnabled(True)
        self.log_message(f"Loaded {len(students)} students.")
        if errors:
            self.log_message(f"Warnings: {len(errors)} tiles failed to parse.")

    def start_quiz_clicked(self):
        if not self.students:
            return
        self.quiz_order = list(self.students)
        random.shuffle(self.quiz_order)
        self.current_index = 0
        self.correct = 0
        self.attempts = 0
        self.update_score()
        self.enable_quiz_ui()
        self.show_current_student()

    def reset_attempt_state(self):
        self.revealed = False
        self.status_label.setText("")
        self.name_input.setText("")
        self.next_button.setEnabled(False)
        for b in self.choice_buttons:
            b.setEnabled(True)

    def next_student(self):
        self.current_index += 1
        self.show_current_student()

    def show_current_student(self):
        if self.current_index >= len(self.quiz_order):
            self.status_label.setText("Quiz finished.")
            self.photo_label.clear()
            self.disable_quiz_ui()
            return

        self.reset_attempt_state()
        student = self.quiz_order[self.current_index]

        photo_file = student.get("photo_file")
        if photo_file and self.photos_dir:
            photo_path = self.photos_dir / photo_file
            if photo_path.exists():
                pixmap = QPixmap(str(photo_path))
                if not pixmap.isNull():
                    scaled = pixmap.scaled(
                        QSize(320, 320), Qt.KeepAspectRatio, Qt.SmoothTransformation
                    )
                    self.photo_label.setPixmap(scaled)
                else:
                    self.photo_label.clear()
            else:
                self.photo_label.clear()
        else:
            self.photo_label.clear()

        if self.mode_combo.currentIndex() == 1:
            self.populate_choices()

    def populate_choices(self):
        if not self.quiz_order:
            return
        current = self.quiz_order[self.current_index]
        correct_name = display_name(current)

        other_names = [display_name(s) for s in self.students if s is not current]
        random.shuffle(other_names)
        choices = [correct_name] + other_names[:3]
        random.shuffle(choices)

        for btn, name in zip(self.choice_buttons, choices):
            btn.setText(name or "Unknown")
            btn.setEnabled(True)

    def check_answer(self):
        if not self.quiz_order:
            return
        if self.mode_combo.currentIndex() == 1:
            return

        student = self.quiz_order[self.current_index]
        correct_name = display_name(student)
        guess = normalize_name(self.name_input.text())
        correct_norm = normalize_name(correct_name)

        self.attempts += 1
        if guess and guess == correct_norm:
            self.correct += 1
            self.status_label.setText("Correct")
        else:
            self.status_label.setText("Incorrect")

        self.update_score()
        self.next_button.setEnabled(True)

    def reveal_answer(self):
        if not self.quiz_order:
            return
        student = self.quiz_order[self.current_index]
        correct_name = display_name(student) or "Unknown"
        self.status_label.setText(f"Answer: {correct_name}")
        self.revealed = True
        self.next_button.setEnabled(True)

    def choice_selected(self, idx: int):
        if self.mode_combo.currentIndex() != 1:
            return
        if not self.quiz_order:
            return

        student = self.quiz_order[self.current_index]
        correct_name = display_name(student)
        chosen = self.choice_buttons[idx].text()

        self.attempts += 1
        if normalize_name(chosen) == normalize_name(correct_name):
            self.correct += 1
            self.status_label.setText("Correct")
        else:
            self.status_label.setText("Incorrect")

        self.update_score()
        for b in self.choice_buttons:
            b.setEnabled(False)
        self.next_button.setEnabled(True)


def main():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
