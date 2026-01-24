import sys
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtWidgets import QApplication, QMainWindow
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWebEngineCore import QWebEngineSettings

from bridge import Bridge


def resource_path(rel_path: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / rel_path


def main():
    app = QApplication(sys.argv)

    window = QMainWindow()
    window.setWindowTitle("NameGameQuiz")
    window.resize(1200, 800)

    view = QWebEngineView(window)
    window.setCentralWidget(view)

    settings = view.settings()
    settings.setAttribute(QWebEngineSettings.LocalContentCanAccessFileUrls, True)
    settings.setAttribute(QWebEngineSettings.LocalContentCanAccessRemoteUrls, False)

    channel = QWebChannel()
    backend = Bridge()
    channel.registerObject("backend", backend)
    view.page().setWebChannel(channel)

    index_path = resource_path("web/index.html")
    view.load(QUrl.fromLocalFile(str(index_path)))

    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
