"""Colors and style sheets of the desktop themes."""

from __future__ import annotations

from typing import Any, List, Tuple

from netops_labs.catalog.browsing import normalize_token

DEFAULT_STYLE_SHEET = """
QMainWindow, QWidget {
    background: #111827;
    color: #e5e7eb;
}
QFrame#Sidebar {
    background: #0b1220;
    border-right: 1px solid #223047;
}
QPushButton {
    background: #24324a;
    border: 1px solid #3b4b68;
    border-radius: 8px;
    padding: 7px 10px;
    color: #e5e7eb;
}
QPushButton:hover { background: #2f4262; }
QPushButton:pressed { background: #1d2a3f; }
QPushButton#PrimaryButton {
    background: #2563eb;
    border: 1px solid #3b82f6;
    color: white;
}
QPushButton#DangerButton {
    background: #7f1d1d;
    border: 1px solid #991b1b;
    color: #fee2e2;
}
QLineEdit, QComboBox, QTextEdit, QPlainTextEdit, QListWidget, QTableWidget {
    background: #172033;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 6px;
    color: #e5e7eb;
    selection-background-color: #2563eb;
}
QComboBox::drop-down { border: 0; width: 24px; }
QComboBox { min-height: 28px; padding-top: 5px; padding-bottom: 5px; }
QComboBox QAbstractItemView { padding: 4px; }
QHeaderView::section {
    background: #1f2937;
    color: #d1d5db;
    padding: 5px;
    border: 0;
    border-right: 1px solid #374151;
}
QTabWidget::pane { border: 1px solid #334155; border-radius: 8px; }
QTabBar::tab {
    background: #172033;
    color: #d1d5db;
    padding: 8px 12px;
    border: 1px solid #334155;
    border-bottom: 0;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
}
QTabBar::tab:selected { background: #263246; color: white; }
QGroupBox {
    border: 1px solid #334155;
    border-radius: 10px;
    margin-top: 12px;
    padding: 12px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 4px;
    color: #93c5fd;
}
QLabel#PageTitle {
    font-size: 20px;
    font-weight: 700;
    color: #f9fafb;
}
QLabel#Muted { color: #9ca3af; }
QProgressBar {
    border: 1px solid #334155;
    border-radius: 7px;
    text-align: center;
    background: #172033;
}
QProgressBar::chunk { background: #2563eb; border-radius: 6px; }
"""

THEME_STYLE_SHEETS = {
    "darkly": DEFAULT_STYLE_SHEET,
    "cyborg": DEFAULT_STYLE_SHEET.replace("#111827", "#06090f")
    .replace("#0b1220", "#05070c")
    .replace("#2563eb", "#00a3cc"),
    "superhero": DEFAULT_STYLE_SHEET.replace("#111827", "#1b2433")
    .replace("#0b1220", "#111827")
    .replace("#2563eb", "#df691a"),
    "solar": DEFAULT_STYLE_SHEET.replace("#111827", "#002b36")
    .replace("#0b1220", "#073642")
    .replace("#172033", "#073642")
    .replace("#2563eb", "#b58900"),
    "vapor": DEFAULT_STYLE_SHEET.replace("#111827", "#190b2f")
    .replace("#0b1220", "#110720")
    .replace("#172033", "#261447")
    .replace("#2563eb", "#7c3aed"),
    "twilight_forest": DEFAULT_STYLE_SHEET.replace("#111827", "#101914")
    .replace("#0b1220", "#0a100d")
    .replace("#172033", "#17261d")
    .replace("#24324a", "#244331")
    .replace("#2563eb", "#4f7942")
    .replace("#93c5fd", "#a7c957"),
    "deep_earth": DEFAULT_STYLE_SHEET.replace("#111827", "#18130f")
    .replace("#0b1220", "#100c09")
    .replace("#172033", "#261c14")
    .replace("#24324a", "#3b2a1d")
    .replace("#2563eb", "#8b5e34")
    .replace("#93c5fd", "#d6b98c"),
    "evergreen": DEFAULT_STYLE_SHEET.replace("#111827", "#0c1a13")
    .replace("#0b1220", "#06100b")
    .replace("#172033", "#10261a")
    .replace("#24324a", "#16402a")
    .replace("#2563eb", "#2f855a")
    .replace("#93c5fd", "#9ae6b4"),
    "minty": DEFAULT_STYLE_SHEET.replace("#111827", "#eef8f3")
    .replace("#0b1220", "#dbeee6")
    .replace("#172033", "#ffffff")
    .replace("#e5e7eb", "#1f2937")
    .replace("#d1d5db", "#374151")
    .replace("#f9fafb", "#111827")
    .replace("#24324a", "#dff3ea")
    .replace("#2563eb", "#20c997")
    .replace("#93c5fd", "#198754"),
    "morph": DEFAULT_STYLE_SHEET.replace("#111827", "#eef1f6")
    .replace("#0b1220", "#dde4ef")
    .replace("#172033", "#ffffff")
    .replace("#e5e7eb", "#1f2937")
    .replace("#d1d5db", "#374151")
    .replace("#f9fafb", "#111827")
    .replace("#24324a", "#e3eaf5")
    .replace("#2563eb", "#5b6ee1")
    .replace("#93c5fd", "#5060c9"),
    "sandstone": DEFAULT_STYLE_SHEET.replace("#111827", "#f3eee7")
    .replace("#0b1220", "#e6dacd")
    .replace("#172033", "#fffaf3")
    .replace("#e5e7eb", "#2f2923")
    .replace("#d1d5db", "#4a4038")
    .replace("#f9fafb", "#1f1a16")
    .replace("#24324a", "#e7d1bb")
    .replace("#2563eb", "#9a6a3a")
    .replace("#93c5fd", "#7b4f26"),
    "mist": DEFAULT_STYLE_SHEET.replace("#111827", "#edf2f4")
    .replace("#0b1220", "#d8e1e8")
    .replace("#172033", "#f8fafc")
    .replace("#e5e7eb", "#1f2937")
    .replace("#d1d5db", "#334155")
    .replace("#f9fafb", "#111827")
    .replace("#24324a", "#dbeafe")
    .replace("#2563eb", "#3b82f6")
    .replace("#93c5fd", "#2563eb"),
    "sage": DEFAULT_STYLE_SHEET.replace("#111827", "#eef2e6")
    .replace("#0b1220", "#dce5d1")
    .replace("#172033", "#fbfdf7")
    .replace("#e5e7eb", "#263127")
    .replace("#d1d5db", "#3f4b3f")
    .replace("#f9fafb", "#182018")
    .replace("#24324a", "#d7e5c7")
    .replace("#2563eb", "#6b8e4e")
    .replace("#93c5fd", "#56733f"),
    "parchment": DEFAULT_STYLE_SHEET.replace("#111827", "#f4ecd8")
    .replace("#0b1220", "#e8dcc2")
    .replace("#172033", "#fff8e8")
    .replace("#e5e7eb", "#2f271c")
    .replace("#d1d5db", "#4f432f")
    .replace("#f9fafb", "#211a12")
    .replace("#24324a", "#ead8ad")
    .replace("#2563eb", "#b7791f")
    .replace("#93c5fd", "#8a5a14"),
    "twilight_parchment": DEFAULT_STYLE_SHEET.replace("#111827", "#14110f")
    .replace("#0b1220", "#0d0b0a")
    .replace("#172033", "#211c18")
    .replace("#24324a", "#3e342c")
    .replace("#2563eb", "#8c6a43")
    .replace("#93c5fd", "#d8c7a0")
    .replace("#e5e7eb", "#e5d9bf")
    .replace("#d1d5db", "#bfae92")
    .replace("#f9fafb", "#f4ead7"),
    "woodland": DEFAULT_STYLE_SHEET.replace("#111827", "#ece7dc")
    .replace("#0b1220", "#d9ceb8")
    .replace("#172033", "#f8f4eb")
    .replace("#e5e7eb", "#2c261f")
    .replace("#d1d5db", "#4a4035")
    .replace("#f9fafb", "#1f1a14")
    .replace("#24324a", "#d9c5a6")
    .replace("#2563eb", "#5f7a3a")
    .replace("#93c5fd", "#4d612f"),
}

THEME_SELECTION_COLORS = {
    "darkly": ("#334155", "#f8fafc"),
    "cyborg": ("#155e75", "#f0fdfa"),
    "superhero": ("#6b4423", "#fff7ed"),
    "solar": ("#765d13", "#fdf6e3"),
    "vapor": ("#5b21b6", "#faf5ff"),
    "twilight_forest": ("#344b37", "#eef4e8"),
    "deep_earth": ("#57412b", "#f5ead8"),
    "evergreen": ("#24543a", "#eef7ec"),
    "minty": ("#c3e8dd", "#12312a"),
    "morph": ("#d4daf0", "#172033"),
    "sandstone": ("#d9bea0", "#2f2923"),
    "mist": ("#d3dde7", "#172033"),
    "sage": ("#d1dec4", "#182018"),
    "parchment": ("#d9c79f", "#211a12"),
    "twilight_parchment": ("#5a4632", "#f4ead7"),
    "woodland": ("#cfc0a5", "#1f1a14"),
}


def theme_selection_styles(theme: str) -> str:
    background, foreground = THEME_SELECTION_COLORS.get(theme, THEME_SELECTION_COLORS["darkly"])
    return f"""
QLineEdit, QComboBox, QTextEdit, QPlainTextEdit, QListWidget, QTableWidget {{
    selection-background-color: {background};
    selection-color: {foreground};
}}
QLineEdit::selection, QTextEdit::selection, QPlainTextEdit::selection {{
    background-color: {background};
    color: {foreground};
}}
QAbstractItemView {{
    selection-background-color: {background};
    selection-color: {foreground};
}}
QListWidget::item:selected, QTableWidget::item:selected, QTreeView::item:selected, QTableView::item:selected {{
    background: {background};
    color: {foreground};
}}
QTableWidget::item:selected:!active, QListWidget::item:selected:!active {{
    background: {background};
    color: {foreground};
}}
QComboBox QAbstractItemView::item:selected {{
    background: {background};
    color: {foreground};
}}
QTabBar::tab:selected {{
    border-bottom: 2px solid {background};
}}
QProgressBar::chunk {{ background: {background}; }}
"""


def theme_role_styles(theme: str) -> str:
    roles = {
        "darkly": {
            "header_bg": "#1f2937",
            "header_fg": "#d1d5db",
            "border": "#334155",
            "title": "#cbd5e1",
            "tab_bg": "#263246",
            "field_border": "#334155",
        },
        "twilight_forest": {
            "header_bg": "#17261d",
            "header_fg": "#dce8d6",
            "border": "#344b37",
            "title": "#c8d6b3",
            "tab_bg": "#203129",
            "field_border": "#344b37",
        },
        "deep_earth": {
            "header_bg": "#261c14",
            "header_fg": "#e3d5c1",
            "border": "#57412b",
            "title": "#c9ae84",
            "tab_bg": "#302419",
            "field_border": "#57412b",
        },
        "evergreen": {
            "header_bg": "#10261a",
            "header_fg": "#dce8d9",
            "border": "#24543a",
            "title": "#a7c8a7",
            "tab_bg": "#1b3527",
            "field_border": "#24543a",
        },
        "twilight_parchment": {
            "header_bg": "#2b241f",
            "header_fg": "#e5d9bf",
            "border": "#4a3b2c",
            "title": "#d8c7a0",
            "tab_bg": "#2b241f",
            "field_border": "#4a3b2c",
        },
        "minty": {
            "header_bg": "#d8f1e8",
            "header_fg": "#12312a",
            "border": "#b5d8cb",
            "title": "#198754",
            "tab_bg": "#e8f7f2",
            "field_border": "#b5d8cb",
        },
        "morph": {
            "header_bg": "#dbe2ee",
            "header_fg": "#172033",
            "border": "#c4cad8",
            "title": "#4b5563",
            "tab_bg": "#e6ebf5",
            "field_border": "#c4cad8",
        },
        "sandstone": {
            "header_bg": "#e6dacd",
            "header_fg": "#2f2923",
            "border": "#cdb79f",
            "title": "#7b4f26",
            "tab_bg": "#f2e7dc",
            "field_border": "#cdb79f",
        },
        "mist": {
            "header_bg": "#dde6ee",
            "header_fg": "#172033",
            "border": "#c3ced8",
            "title": "#506070",
            "tab_bg": "#edf2f6",
            "field_border": "#c3ced8",
        },
        "sage": {
            "header_bg": "#dce5d1",
            "header_fg": "#182018",
            "border": "#bdcdae",
            "title": "#56733f",
            "tab_bg": "#eef2e6",
            "field_border": "#bdcdae",
        },
        "parchment": {
            "header_bg": "#e8dcc2",
            "header_fg": "#211a12",
            "border": "#cdbb95",
            "title": "#8a5a14",
            "tab_bg": "#f4ecd8",
            "field_border": "#cdbb95",
        },
        "woodland": {
            "header_bg": "#d9ceb8",
            "header_fg": "#1f1a14",
            "border": "#bdae91",
            "title": "#4d612f",
            "tab_bg": "#e9e1d2",
            "field_border": "#bdae91",
        },
    }
    r = roles.get(theme, roles.get(normalize_theme_name(theme), roles["darkly"]))
    return f"""
QHeaderView::section {{
    background: {r["header_bg"]};
    color: {r["header_fg"]};
    border: 0;
    border-right: 1px solid {r["border"]};
    border-bottom: 1px solid {r["border"]};
}}
QGroupBox, QTabWidget::pane {{ border: 1px solid {r["border"]}; }}
QGroupBox::title {{ color: {r["title"]}; }}
QTabBar::tab:selected {{ background: {r["tab_bg"]}; color: {r["header_fg"]}; border-color: {r["border"]}; }}
QLineEdit, QComboBox, QTextEdit, QPlainTextEdit, QListWidget, QTableWidget {{ border: 1px solid {r["field_border"]}; }}
"""


def theme_selection_colors(theme: str) -> Tuple[str, str]:
    return THEME_SELECTION_COLORS.get(theme, THEME_SELECTION_COLORS["darkly"])


def theme_names() -> List[str]:
    return list(THEME_STYLE_SHEETS.keys())


def normalize_theme_name(value: Any) -> str:
    token = normalize_token(value).replace("-", "_")
    aliases = {
        "default": "darkly",
        "dark": "darkly",
        "darkly": "darkly",
        "twilight": "twilight_forest",
        "forest": "twilight_forest",
        "earth": "deep_earth",
        "deep-earth": "deep_earth",
        "deep_earth": "deep_earth",
        "evergreen": "evergreen",
        "twilight-parchment": "twilight_parchment",
        "twilight_parchment": "twilight_parchment",
        "dark-academia": "twilight_parchment",
        "dark_academia": "twilight_parchment",
        "light": "mist",
    }
    token = aliases.get(token, token)
    return token if token in THEME_STYLE_SHEETS else "darkly"
