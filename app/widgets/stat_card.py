"""
Reusable KPI Stat Card widget for the Dashboard.
"""

from PySide6.QtWidgets import QFrame, QVBoxLayout, QLabel, QHBoxLayout
from PySide6.QtCore import Qt


class StatCard(QFrame):
    """Modern card displaying a single KPI metric."""

    def __init__(self, title: str, value: str = "0", subtitle: str = "", accent_color: str = "#2563EB", parent=None):
        super().__init__(parent)
        self.setObjectName("statCard")
        self.accent_color = accent_color

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(4)

        # Header row with title & optional accent pill
        header_layout = QHBoxLayout()
        self.title_label = QLabel(title.upper())
        self.title_label.setObjectName("statCardTitle")
        header_layout.addWidget(self.title_label)
        header_layout.addStretch()
        layout.addLayout(header_layout)

        # Main Value
        self.value_label = QLabel(value)
        self.value_label.setObjectName("statCardValue")
        self.value_label.setStyleSheet(f"color: {accent_color}; font-size: 26px; font-weight: 700;")
        layout.addWidget(self.value_label)

        # Subtitle
        self.subtitle_label = QLabel(subtitle)
        self.subtitle_label.setObjectName("statCardSubtitle")
        layout.addWidget(self.subtitle_label)

        self.setStyleSheet(f"""
            QFrame#statCard {{
                background-color: #FFFFFF;
                border: 1px solid #E2E8F0;
                border-radius: 8px;
                border-left: 4px solid {accent_color};
            }}
            QLabel#statCardTitle {{
                color: #64748B;
                font-size: 11px;
                font-weight: 600;
                letter-spacing: 0.5px;
            }}
            QLabel#statCardSubtitle {{
                color: #94A3B8;
                font-size: 11px;
            }}
        """)

    def set_value(self, value: str):
        self.value_label.setText(str(value))

    def set_subtitle(self, text: str):
        self.subtitle_label.setText(str(text))
