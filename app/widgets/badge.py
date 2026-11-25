"""
Status Badge / Pill widget for PixelTech Scanner.
Provides standardized, professional indicators for stock, synchronization, and alerts.
"""

from PySide6.QtWidgets import QLabel, QFrame, QHBoxLayout
from PySide6.QtCore import Qt
from app.styles.theme import (
    COLOR_SUCCESS, COLOR_SUCCESS_BG,
    COLOR_DANGER, COLOR_DANGER_BG,
    COLOR_WARNING, COLOR_WARNING_BG,
    COLOR_PRIMARY, COLOR_BORDER_SUBTLE,
    COLOR_BG_PANEL, COLOR_TEXT_MUTED
)
from app.styles.icons import render_svg_pixmap


class StatusBadge(QFrame):
    """Modern pill badge with optional icon and custom state colors."""

    BADGE_PRESETS = {
        "in_stock": ("In Stock", COLOR_SUCCESS, COLOR_SUCCESS_BG, "check-circle"),
        "instock": ("In Stock", COLOR_SUCCESS, COLOR_SUCCESS_BG, "check-circle"),
        "out_of_stock": ("Out of Stock", COLOR_DANGER, COLOR_DANGER_BG, "x-circle"),
        "outofstock": ("Out of Stock", COLOR_DANGER, COLOR_DANGER_BG, "x-circle"),
        "price_change": ("Price Changed", COLOR_WARNING, COLOR_WARNING_BG, "dollar-sign"),
        "stock_change": ("Stock Changed", COLOR_WARNING, COLOR_WARNING_BG, "alert-circle"),
        "change_detected": ("Change Detected", COLOR_WARNING, COLOR_WARNING_BG, "alert-triangle"),
        "synced": ("In Sync", COLOR_SUCCESS, COLOR_SUCCESS_BG, "check"),
        "pending": ("Pending Review", COLOR_WARNING, COLOR_WARNING_BG, "clock"),
        "approved": ("Approved", COLOR_SUCCESS, COLOR_SUCCESS_BG, "check"),
        "rejected": ("Rejected", COLOR_DANGER, COLOR_DANGER_BG, "x"),
        "connected": ("Connected", COLOR_SUCCESS, COLOR_SUCCESS_BG, "check-circle"),
        "disconnected": ("Disconnected", COLOR_DANGER, COLOR_DANGER_BG, "x-circle"),
        "neutral": ("Unknown", COLOR_TEXT_MUTED, COLOR_BG_PANEL, "info"),
    }

    def __init__(self, text: str = "", state: str = "neutral", parent=None):
        super().__init__(parent)
        self.setObjectName("statusBadge")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 3, 8, 3)
        layout.setSpacing(5)

        self.icon_label = QLabel()
        self.icon_label.setStyleSheet("background: transparent; border: none;")
        layout.addWidget(self.icon_label)

        self.text_label = QLabel(text)
        self.text_label.setStyleSheet("background: transparent; border: none; font-size: 11px; font-weight: 600;")
        layout.addWidget(self.text_label)

        self.set_state(state, text)

    def set_state(self, state: str, custom_text: str = None):
        state_key = state.lower().replace("-", "_").replace(" ", "_")
        preset = self.BADGE_PRESETS.get(state_key, ("Unknown", COLOR_TEXT_MUTED, COLOR_BG_PANEL, "info"))

        label_text = custom_text if custom_text else preset[0]
        text_color = preset[1]
        bg_color = preset[2]
        icon_name = preset[3]

        self.text_label.setText(label_text)
        self.text_label.setStyleSheet(f"color: {text_color}; font-size: 11px; font-weight: 600;")

        pix = render_svg_pixmap(icon_name, color=text_color, size=13, stroke_width=2)
        self.icon_label.setPixmap(pix)

        self.setStyleSheet(f"""
            QFrame#statusBadge {{
                background-color: {bg_color};
                border: 1px solid {text_color}40;
                border-radius: 12px;
            }}
        """)
