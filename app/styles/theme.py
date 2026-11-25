"""
Modern, clean stylesheet for PixelTech Scanner Windows desktop application.
"""

MAIN_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #F8FAFC;
    color: #1E293B;
    font-family: "Segoe UI", -apple-system, BlinkMacSystemFont, "Helvetica Neue", sans-serif;
    font-size: 13px;
}

/* Sidebar Navigation */
QFrame#sidebarFrame {
    background-color: #0F172A;
    border-right: 1px solid #1E293B;
    min-width: 230px;
    max-width: 230px;
}

QLabel#brandTitle {
    color: #38BDF8;
    font-size: 16px;
    font-weight: 800;
    letter-spacing: 0.5px;
    padding: 10px 0 2px 0;
}

QLabel#brandSubtitle {
    color: #94A3B8;
    font-size: 11px;
    margin-bottom: 12px;
}

QPushButton.navBtn {
    background-color: transparent;
    color: #94A3B8;
    text-align: left;
    padding: 10px 16px;
    border: none;
    border-radius: 6px;
    font-size: 13px;
    font-weight: 500;
}

QPushButton.navBtn:hover {
    background-color: #1E293B;
    color: #F8FAFC;
}

QPushButton.navBtn:checked {
    background-color: #2563EB;
    color: #FFFFFF;
    font-weight: 600;
}

/* Page Headers */
QLabel.pageHeaderTitle {
    font-size: 20px;
    font-weight: 700;
    color: #0F172A;
}

QLabel.pageHeaderSubtitle {
    font-size: 12px;
    color: #64748B;
    margin-bottom: 8px;
}

/* Card Containers */
QFrame.contentCard {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 8px;
    padding: 16px;
}

/* Buttons */
QPushButton.primaryBtn {
    background-color: #2563EB;
    color: #FFFFFF;
    border: none;
    border-radius: 6px;
    padding: 8px 16px;
    font-weight: 600;
}

QPushButton.primaryBtn:hover {
    background-color: #1D4ED8;
}

QPushButton.primaryBtn:disabled {
    background-color: #94A3B8;
}

QPushButton.successBtn {
    background-color: #059669;
    color: #FFFFFF;
    border: none;
    border-radius: 6px;
    padding: 8px 16px;
    font-weight: 600;
}

QPushButton.successBtn:hover {
    background-color: #047857;
}

QPushButton.secondaryBtn {
    background-color: #F1F5F9;
    color: #334155;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 8px 14px;
    font-weight: 500;
}

QPushButton.secondaryBtn:hover {
    background-color: #E2E8F0;
}

QPushButton.dangerBtn {
    background-color: #DC2626;
    color: #FFFFFF;
    border: none;
    border-radius: 6px;
    padding: 8px 14px;
    font-weight: 600;
}

QPushButton.dangerBtn:hover {
    background-color: #B91C1C;
}

/* Form inputs */
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {
    background-color: #FFFFFF;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 6px 10px;
    color: #0F172A;
    font-size: 13px;
}

QLineEdit:focus, QComboBox:focus {
    border: 1px solid #2563EB;
}

/* Tables */
QTableWidget {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 6px;
    gridline-color: #F1F5F9;
    selection-background-color: #EFF6FF;
    selection-color: #1E3A8A;
}

QHeaderView::section {
    background-color: #F8FAFC;
    color: #475569;
    padding: 8px 10px;
    border: none;
    border-bottom: 1px solid #E2E8F0;
    font-weight: 600;
    font-size: 12px;
}

/* Progress bar */
QProgressBar {
    border: 1px solid #E2E8F0;
    border-radius: 4px;
    text-align: center;
    background-color: #F1F5F9;
    height: 18px;
    font-size: 11px;
    font-weight: 600;
}

QProgressBar::chunk {
    background-color: #2563EB;
    border-radius: 3px;
}

/* Status Bar */
QStatusBar {
    background-color: #FFFFFF;
    border-top: 1px solid #E2E8F0;
    color: #64748B;
    font-size: 12px;
}
"""
