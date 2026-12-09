DARK = """
* { font-family: 'Segoe UI'; font-size: 10pt; }
QMainWindow, QWidget#page, QDialog { background: #12141a; color: #e6e8ee; }
QWidget { color: #e6e8ee; }
QFrame#sidebar { background: #0c0d11; border-right: 1px solid #23262f; }
QPushButton#nav { text-align: left; padding: 12px 18px; border: none; border-radius: 8px; background: transparent; color: #aab; }
QPushButton#nav:checked { background: #2a3350; color: #fff; }
QPushButton#nav:hover { background: #1c2030; }
QPushButton { background: #2f6df6; color: white; border: none; border-radius: 6px; padding: 7px 14px; }
QPushButton:hover { background: #4a82ff; }
QPushButton:disabled { background: #333845; color: #777; }
QPushButton#secondary { background: #2a2e3a; }
QPushButton#danger { background: #c0392b; }
QFrame#card { background: #1a1d26; border: 1px solid #262a36; border-radius: 10px; }
QLabel#big { font-size: 26pt; font-weight: 600; }
QLabel#h1 { font-size: 16pt; font-weight: 600; }
QLabel#muted { color: #8b90a0; }
QLabel#banner { background: #b8860b; color: white; padding: 10px; border-radius: 6px; font-weight: 600; }
QLabel#bannerBad { background: #c0392b; color: white; padding: 10px; border-radius: 6px; font-weight: 600; }
QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox, QTableWidget, QListWidget {
  background: #0f1117; border: 1px solid #2b2f3b; border-radius: 6px; padding: 4px; selection-background-color: #2f6df6; }
QHeaderView::section { background: #1a1d26; padding: 6px; border: none; }
QProgressBar { background: #0f1117; border: 1px solid #2b2f3b; border-radius: 8px; text-align: center; height: 22px; }
QProgressBar::chunk { background: #2fbf71; border-radius: 7px; }
QTabWidget::pane { border: 1px solid #262a36; }
QTabBar::tab { background: #1a1d26; padding: 8px 16px; } QTabBar::tab:selected { background: #2a3350; }
"""

LIGHT = """
* { font-family: 'Segoe UI'; font-size: 10pt; }
QMainWindow, QWidget#page, QDialog { background: #f4f5f8; color: #1b1d24; }
QWidget { color: #1b1d24; }
QFrame#sidebar { background: #ffffff; border-right: 1px solid #dcdfe6; }
QPushButton#nav { text-align: left; padding: 12px 18px; border: none; border-radius: 8px; background: transparent; color: #555; }
QPushButton#nav:checked { background: #dfe7ff; color: #111; }
QPushButton#nav:hover { background: #eef1fa; }
QPushButton { background: #2f6df6; color: white; border: none; border-radius: 6px; padding: 7px 14px; }
QPushButton:hover { background: #4a82ff; }
QPushButton:disabled { background: #ccd; color: #889; }
QPushButton#secondary { background: #8892a6; }
QPushButton#danger { background: #c0392b; }
QFrame#card { background: #ffffff; border: 1px solid #dcdfe6; border-radius: 10px; }
QLabel#big { font-size: 26pt; font-weight: 600; }
QLabel#h1 { font-size: 16pt; font-weight: 600; }
QLabel#muted { color: #666b7a; }
QLabel#banner { background: #e0a100; color: white; padding: 10px; border-radius: 6px; font-weight: 600; }
QLabel#bannerBad { background: #c0392b; color: white; padding: 10px; border-radius: 6px; font-weight: 600; }
QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox, QTableWidget, QListWidget {
  background: #fff; border: 1px solid #ccd0da; border-radius: 6px; padding: 4px; selection-background-color: #2f6df6; }
QHeaderView::section { background: #eef0f6; padding: 6px; border: none; }
QProgressBar { background: #fff; border: 1px solid #ccd0da; border-radius: 8px; text-align: center; height: 22px; }
QProgressBar::chunk { background: #2fbf71; border-radius: 7px; }
"""


def stylesheet(name: str) -> str:
    return LIGHT if name == "light" else DARK
