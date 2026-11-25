"""
Enterprise KPI Stat Card Widget for PixelTech Scanner Dashboard.
Modern card surface with Lucide vector icons and high-contrast typography.
"""

from PySide6.QtWidgets import QFrame, QVBoxLayout, QLabel, QHBoxLayout
from PySide6.QtCore import Qt
from app.styles.theme import (
    COLOR_BG_CARD, COLOR_BORDER, COLOR_TEXT_PRIMARY,
    COLOR_TEXT_MUTED, COLOR_PRIMARY, COLOR_BORDER_SUBTLE
)
from app.styles.icons import render_svg_pixmap


class StatCard(QFrame):
    """Modern dark KPI metric card displaying title, value, subtitle and vector icon."""

    def __init__(
        self,
        title: str,
        value: str = "0",
        subtitle: str = "",
        accent_color: str = COLOR_PRIMARY,
        icon_name: str = "activity",
        parent=None
    ):
        super().__init__(parent)
        self.setObjectName("statCard")
        self.accent_color = accent_color
        self.icon_name = icon_name

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(6)

        # Header row: Title + Lucide vector icon
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(0, 0, 0, 0)

        self.title_label = QLabel(title.upper())
        self.title_label.setObjectName("statCardTitle")
        self.title_label.setStyleSheet(f"""
            color: {COLOR_TEXT_MUTED};
            font-size: 11px;
            font-weight: 700;
            letter-spacing: 0.8px;
        """)
        header_layout.addWidget(self.title_label)
        header_layout.addStretch()

        self.icon_label = QLabel()
        self.icon_label.setStyleSheet("background: transparent; border: none;")
        self.update_icon(icon_name, accent_color)
        header_layout.addWidget(self.icon_label)

        layout.addLayout(header_layout)

        # Main Value Display
        self.value_label = QLabel(str(value))
        self.value_label.setObjectName("statCardValue")
        self.value_label.setStyleSheet(f"""
            color: {COLOR_TEXT_PRIMARY};
            font-size: 28px;
            font-weight: 800;
            letter-spacing: -0.5px;
        """)
        layout.addWidget(self.value_label)

        # Subtitle
        self.subtitle_label = QLabel(subtitle)
        self.subtitle_label.setObjectName("statCardSubtitle")
        self.subtitle_label.setStyleSheet(f"""
            color: {COLOR_TEXT_MUTED};
            font-size: 11px;
        """)
        layout.addWidget(self.subtitle_label)

        self.setStyleSheet(f"""
            QFrame#statCard {{
                background-color: {COLOR_BG_CARD};
                border: 1px solid {COLOR_BORDER};
                border-radius: 10px;
                border-left: 4px solid {accent_color};
            }}
        """)

    def update_icon(self, icon_name: str, color: str = None):
        c = color or self.accent_color
        pix = render_svg_pixmap(icon_name, color=c, size=20, stroke_width=2)
        self.icon_label.setPixmap(pix)

    def set_value(self, value: str):
        self.value_label.setText(str(value))

    def set_subtitle(self, text: str):
        self.subtitle_label.setText(str(text))
