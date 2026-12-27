"""Start the desktop window."""

from __future__ import annotations

import sys

from PySide6.QtCore import qInstallMessageHandler
from PySide6.QtWidgets import QApplication

from netops_labs.desktop.main_window import MainWindow


def qt_message_handler(mode: object, context: object, message: str) -> None:
    """Keep known harmless Qt text-cursor warnings out of the user terminal.

    QTextEdit.setMarkdown() can emit this warning internally when document content
    is replaced rapidly or when Qt restores a cursor position after a shorter
    document is loaded. It is noisy but not actionable for the user. Other Qt
    messages are still printed to stderr.
    """
    text = str(message)
    if text.startswith("QTextCursor::setPosition: Position '1' out of range"):
        return
    print(text, file=sys.stderr)


def main() -> int:
    qInstallMessageHandler(qt_message_handler)
    app = QApplication(sys.argv)
    app.setApplicationName("NetOps Labs")
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
