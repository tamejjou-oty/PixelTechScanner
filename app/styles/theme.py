"""
PixelTech Scanner Design System & Master Dark Theme.
Enterprise-grade dark palette (#0B0F19, #0F172A, #182233, #3B82F6).
"""

# Color Palette Constants
COLOR_BG_DEEP = "#0B0F19"
COLOR_BG_PANEL = "#0F172A"
COLOR_BG_CARD = "#182233"
COLOR_BG_ELEVATED = "#111827"
COLOR_BG_HOVER = "#1E293B"

COLOR_BORDER = "#1E293B"
COLOR_BORDER_SUBTLE = "#293548"

COLOR_PRIMARY = "#3B82F6"
COLOR_PRIMARY_HOVER = "#60A5FA"
COLOR_PRIMARY_ACTIVE = "#2563EB"

COLOR_SUCCESS = "#22C55E"
COLOR_SUCCESS_HOVER = "#16A34A"
COLOR_SUCCESS_BG = "#064E3B"

COLOR_WARNING = "#F59E0B"
COLOR_WARNING_HOVER = "#D97706"
COLOR_WARNING_BG = "#78350F"

COLOR_DANGER = "#EF4444"
COLOR_DANGER_HOVER = "#DC2626"
COLOR_DANGER_BG = "#7F1D1D"

COLOR_CYAN = "#38BDF8"
COLOR_PURPLE = "#A855F7"

COLOR_TEXT_PRIMARY = "#F8FAFC"
COLOR_TEXT_MUTED = "#94A3B8"
COLOR_TEXT_SUBDUED = "#64748B"

MAIN_STYLESHEET = f"""
/* Global Reset & Typography */
QMainWindow, QWidget {{
    background-color: {COLOR_BG_DEEP};
    color: {COLOR_TEXT_PRIMARY};
    font-family: "Segoe UI", -apple-system, BlinkMacSystemFont, "Inter", "Helvetica Neue", sans-serif;
    font-size: 13px;
}}

/* Sidebar Frame */
QFrame#sidebarFrame {{
    background-color: {COLOR_BG_PANEL};
    border-right: 1px solid {COLOR_BORDER};
}}

/* Top Navigation Bar */
QFrame#topBarFrame {{
    background-color: {COLOR_BG_PANEL};
    border-bottom: 1px solid {COLOR_BORDER};
}}

QLabel#brandTitle {{
    color: {COLOR_CYAN};
    font-size: 15px;
    font-weight: 800;
    letter-spacing: 0.8px;
}}

QLabel#brandSubtitle {{
    color: {COLOR_TEXT_MUTED};
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 0.5px;
}}

/* Sidebar Navigation Buttons */
QPushButton.navBtn {{
    background-color: transparent;
    color: {COLOR_TEXT_MUTED};
    text-align: left;
    padding: 10px 14px;
    border: none;
    border-radius: 8px;
    font-size: 13px;
    font-weight: 500;
}}

QPushButton.navBtn:hover {{
    background-color: {COLOR_BG_HOVER};
    color: {COLOR_TEXT_PRIMARY};
}}

QPushButton.navBtn:checked {{
    background-color: {COLOR_PRIMARY};
    color: #FFFFFF;
    font-weight: 600;
}}

/* Collapsed Navigation Button (Icon Only) */
QPushButton.navBtnCollapsed {{
    background-color: transparent;
    color: {COLOR_TEXT_MUTED};
    text-align: center;
    padding: 10px 0px;
    border: none;
    border-radius: 8px;
}}

QPushButton.navBtnCollapsed:hover {{
    background-color: {COLOR_BG_HOVER};
    color: {COLOR_TEXT_PRIMARY};
}}

QPushButton.navBtnCollapsed:checked {{
    background-color: {COLOR_PRIMARY};
    color: #FFFFFF;
}}

/* Page Headers */
QLabel.pageHeaderTitle {{
    font-size: 20px;
    font-weight: 700;
    color: {COLOR_TEXT_PRIMARY};
}}

QLabel.pageHeaderSubtitle {{
    font-size: 12px;
    color: {COLOR_TEXT_MUTED};
}}

/* Card Containers */
QFrame.contentCard, QFrame#contentCard {{
    background-color: {COLOR_BG_CARD};
    border: 1px solid {COLOR_BORDER};
    border-radius: 10px;
    padding: 16px;
}}

/* Buttons */
QPushButton.primaryBtn {{
    background-color: {COLOR_PRIMARY};
    color: #FFFFFF;
    border: 1px solid {COLOR_PRIMARY};
    border-radius: 6px;
    padding: 8px 16px;
    font-weight: 600;
}}

QPushButton.primaryBtn:hover {{
    background-color: {COLOR_PRIMARY_HOVER};
    border-color: {COLOR_PRIMARY_HOVER};
}}

QPushButton.primaryBtn:pressed {{
    background-color: {COLOR_PRIMARY_ACTIVE};
}}

QPushButton.primaryBtn:disabled {{
    background-color: {COLOR_BG_HOVER};
    border-color: {COLOR_BORDER};
    color: {COLOR_TEXT_SUBDUED};
}}

QPushButton.successBtn {{
    background-color: {COLOR_SUCCESS};
    color: #FFFFFF;
    border: none;
    border-radius: 6px;
    padding: 8px 16px;
    font-weight: 600;
}}

QPushButton.successBtn:hover {{
    background-color: {COLOR_SUCCESS_HOVER};
}}

QPushButton.successBtn:disabled {{
    background-color: {COLOR_BG_HOVER};
    color: {COLOR_TEXT_SUBDUED};
}}

QPushButton.secondaryBtn {{
    background-color: {COLOR_BG_HOVER};
    color: {COLOR_TEXT_PRIMARY};
    border: 1px solid {COLOR_BORDER_SUBTLE};
    border-radius: 6px;
    padding: 8px 14px;
    font-weight: 500;
}}

QPushButton.secondaryBtn:hover {{
    background-color: {COLOR_BORDER_SUBTLE};
}}

QPushButton.secondaryBtn:disabled {{
    background-color: {COLOR_BG_PANEL};
    border-color: {COLOR_BORDER};
    color: {COLOR_TEXT_SUBDUED};
}}

QPushButton.dangerBtn {{
    background-color: {COLOR_DANGER};
    color: #FFFFFF;
    border: none;
    border-radius: 6px;
    padding: 8px 14px;
    font-weight: 600;
}}

QPushButton.dangerBtn:hover {{
    background-color: {COLOR_DANGER_HOVER};
}}

/* Form Inputs */
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QTextEdit, QPlainTextEdit {{
    background-color: {COLOR_BG_PANEL};
    border: 1px solid {COLOR_BORDER_SUBTLE};
    border-radius: 6px;
    padding: 7px 12px;
    color: {COLOR_TEXT_PRIMARY};
    font-size: 13px;
}}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QTextEdit:focus, QPlainTextEdit:focus {{
    border: 1px solid {COLOR_PRIMARY};
}}

QLineEdit:disabled, QComboBox:disabled {{
    background-color: {COLOR_BG_DEEP};
    color: {COLOR_TEXT_SUBDUED};
    border-color: {COLOR_BORDER};
}}

QComboBox::drop-down {{
    border: none;
    padding-right: 8px;
}}

QComboBox QAbstractItemView {{
    background-color: {COLOR_BG_ELEVATED};
    border: 1px solid {COLOR_BORDER};
    selection-background-color: {COLOR_BG_HOVER};
    selection-color: {COLOR_TEXT_PRIMARY};
    color: {COLOR_TEXT_PRIMARY};
    padding: 4px;
}}

/* Tables */
QTableWidget, QTableView {{
    background-color: {COLOR_BG_ELEVATED};
    alternate-background-color: {COLOR_BG_PANEL};
    border: 1px solid {COLOR_BORDER};
    border-radius: 8px;
    gridline-color: {COLOR_BORDER};
    selection-background-color: #1E3A8A;
    selection-color: #FFFFFF;
    color: {COLOR_TEXT_PRIMARY};
}}

QHeaderView::section {{
    background-color: {COLOR_BG_PANEL};
    color: {COLOR_TEXT_MUTED};
    padding: 8px 10px;
    border: none;
    border-bottom: 1px solid {COLOR_BORDER};
    font-weight: 600;
    font-size: 12px;
}}

QTableCornerButton::section {{
    background-color: {COLOR_BG_PANEL};
    border: none;
}}

/* Progress Bar */
QProgressBar {{
    border: 1px solid {COLOR_BORDER};
    border-radius: 6px;
    text-align: center;
    background-color: {COLOR_BG_PANEL};
    color: {COLOR_TEXT_PRIMARY};
    height: 20px;
    font-size: 11px;
    font-weight: 600;
}}

QProgressBar::chunk {{
    background-color: {COLOR_PRIMARY};
    border-radius: 5px;
}}

/* Scrollbars */
QScrollBar:vertical {{
    background: {COLOR_BG_DEEP};
    width: 8px;
    margin: 0px;
    border-radius: 4px;
}}

QScrollBar::handle:vertical {{
    background: {COLOR_BORDER_SUBTLE};
    min-height: 24px;
    border-radius: 4px;
}}

QScrollBar::handle:vertical:hover {{
    background: {COLOR_TEXT_SUBDUED};
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}

QScrollBar:horizontal {{
    background: {COLOR_BG_DEEP};
    height: 8px;
    margin: 0px;
    border-radius: 4px;
}}

QScrollBar::handle:horizontal {{
    background: {COLOR_BORDER_SUBTLE};
    min-width: 24px;
    border-radius: 4px;
}}

QScrollBar::handle:horizontal:hover {{
    background: {COLOR_TEXT_SUBDUED};
}}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0px;
}}

/* Tabs */
QTabWidget::pane {{
    border: 1px solid {COLOR_BORDER};
    border-radius: 8px;
    background-color: {COLOR_BG_CARD};
}}

QTabBar::tab {{
    background-color: {COLOR_BG_PANEL};
    color: {COLOR_TEXT_MUTED};
    padding: 8px 18px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    margin-right: 2px;
    font-weight: 500;
}}

QTabBar::tab:selected {{
    background-color: {COLOR_BG_CARD};
    color: {COLOR_TEXT_PRIMARY};
    border-bottom: 2px solid {COLOR_PRIMARY};
    font-weight: 600;
}}

/* Checkboxes and Radios */
QCheckBox, QRadioButton {{
    color: {COLOR_TEXT_PRIMARY};
    spacing: 8px;
}}

QCheckBox::indicator, QRadioButton::indicator {{
    width: 16px;
    height: 16px;
    border: 1px solid {COLOR_BORDER_SUBTLE};
    border-radius: 4px;
    background-color: {COLOR_BG_PANEL};
}}

QCheckBox::indicator:checked {{
    background-color: {COLOR_PRIMARY};
    border-color: {COLOR_PRIMARY};
}}

/* Tooltips */
QToolTip {{
    background-color: {COLOR_BG_ELEVATED};
    color: {COLOR_TEXT_PRIMARY};
    border: 1px solid {COLOR_BORDER_SUBTLE};
    border-radius: 6px;
    padding: 6px 10px;
    font-size: 12px;
}}

/* Status Bar */
QStatusBar {{
    background-color: {COLOR_BG_PANEL};
    border-top: 1px solid {COLOR_BORDER};
    color: {COLOR_TEXT_MUTED};
    font-size: 12px;
    padding: 4px 8px;
}}
"""
