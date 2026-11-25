"""
Suppliers Page for PixelTech Scanner.
Provides live status, latency diagnostics, and configuration checks for SupplierA and SupplierB.
"""

import time
import requests
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QGridLayout, QProgressBar
)
from PySide6.QtCore import Qt
from app.styles.theme import (
    COLOR_BG_CARD, COLOR_BORDER, COLOR_TEXT_PRIMARY,
    COLOR_TEXT_MUTED, COLOR_PRIMARY, COLOR_SUCCESS, COLOR_DANGER
)
from app.styles.icons import get_icon, render_svg_pixmap
from app.widgets.badge import StatusBadge
from app.widgets.async_worker import WorkerThread
from core.logging_manager import logger


class SupplierCard(QFrame):
    """Card displaying a single supplier's live health, endpoint, and diagnostic actions."""

    def __init__(self, name: str, base_url: str, icon_name: str = "truck", parent=None):
        super().__init__(parent)
        self.setObjectName("supplierCard")
        self.name = name
        self.base_url = base_url
        self.worker = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        # Header: Icon, Name, Status Badge
        header = QHBoxLayout()
        icon_lbl = QLabel()
        icon_lbl.setPixmap(render_svg_pixmap(icon_name, color=COLOR_PRIMARY, size=24, stroke_width=2))
        header.addWidget(icon_lbl)

        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title = QLabel(name)
        title.setStyleSheet(f"font-size: 16px; font-weight: 700; color: {COLOR_TEXT_PRIMARY};")
        url_lbl = QLabel(base_url)
        url_lbl.setStyleSheet(f"font-size: 11px; color: {COLOR_TEXT_MUTED};")
        title_box.addWidget(title)
        title_box.addWidget(url_lbl)
        header.addLayout(title_box)

        header.addStretch()

        self.status_badge = StatusBadge(text="Not Tested", state="neutral")
        header.addWidget(self.status_badge)
        layout.addLayout(header)

        # Metrics / Diagnostics grid
        grid = QGridLayout()
        grid.setSpacing(8)

        grid.addWidget(self._make_label("Endpoint:"), 0, 0)
        self.endpoint_val = self._make_val(base_url)
        grid.addWidget(self.endpoint_val, 0, 1)

        grid.addWidget(self._make_label("HTTP Latency:"), 1, 0)
        self.latency_val = self._make_val("—")
        grid.addWidget(self.latency_val, 1, 1)

        grid.addWidget(self._make_label("Stock Ordering Optimization:"), 2, 0)
        self.stock_val = self._make_val("Supported (Automatic)")
        grid.addWidget(self.stock_val, 2, 1)

        grid.addWidget(self._make_label("Fiche Technique Extraction:"), 3, 0)
        self.ft_val = self._make_val("Supported")
        grid.addWidget(self.ft_val, 3, 1)

        layout.addLayout(grid)

        # Action row
        action_row = QHBoxLayout()
        action_row.addStretch()

        self.test_btn = QPushButton("Test Connection")
        self.test_btn.setIcon(get_icon("activity", color=COLOR_TEXT_PRIMARY, size=14))
        self.test_btn.setProperty("class", "secondaryBtn")
        self.test_btn.clicked.connect(self.run_test)
        action_row.addWidget(self.test_btn)

        layout.addLayout(action_row)

        self.setStyleSheet(f"""
            QFrame#supplierCard {{
                background-color: {COLOR_BG_CARD};
                border: 1px solid {COLOR_BORDER};
                border-radius: 10px;
            }}
        """)

    def _make_label(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setStyleSheet(f"color: {COLOR_TEXT_MUTED}; font-size: 12px; font-weight: 500;")
        return lbl

    def _make_val(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setStyleSheet(f"color: {COLOR_TEXT_PRIMARY}; font-size: 12px; font-weight: 600;")
        return lbl

    def run_test(self):
        self.test_btn.setEnabled(False)
        self.status_badge.set_state("pending", "Testing...")

        def _test():
            t0 = time.time()
            resp = requests.get(
                self.base_url,
                timeout=15,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
            )
            elapsed = int((time.time() - t0) * 1000)
            return resp.status_code, elapsed

        self.worker = WorkerThread(_test)
        self.worker.result_ready.connect(self._on_success)
        self.worker.error_occurred.connect(self._on_error)
        self.worker.finished.connect(lambda: self.test_btn.setEnabled(True))
        self.worker.start()

    def _on_success(self, res):
        code, ms = res
        if code in (200, 301, 302):
            self.status_badge.set_state("connected", f"Online ({code})")
            self.latency_val.setText(f"{ms} ms")
        else:
            self.status_badge.set_state("disconnected", f"HTTP {code}")
            self.latency_val.setText(f"{ms} ms")

    def _on_error(self, err_msg):
        self.status_badge.set_state("disconnected", "Offline")
        self.latency_val.setText("Error / Timeout")
        logger.warning(f"Supplier test failed for {self.name}: {err_msg}")


class SupplierPage(QWidget):
    """Suppliers and Source Platforms Management Page."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(18)

        # Header
        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title = QLabel("Suppliers & Source Platforms")
        title.setProperty("class", "pageHeaderTitle")
        subtitle = QLabel("Monitor supplier website availability, live network latency, and integration capabilities.")
        subtitle.setProperty("class", "pageHeaderSubtitle")
        title_box.addWidget(title)
        title_box.addWidget(subtitle)
        header.addLayout(title_box)

        header.addStretch()

        self.test_all_btn = QPushButton(" Test All Suppliers")
        self.test_all_btn.setIcon(get_icon("activity", color="#FFFFFF", size=14))
        self.test_all_btn.setProperty("class", "primaryBtn")
        self.test_all_btn.clicked.connect(self.test_all)
        header.addWidget(self.test_all_btn)

        layout.addLayout(header)

        # Supplier Cards (SupplierA & SupplierB)
        cards_layout = QHBoxLayout()
        cards_layout.setSpacing(16)

        self.card_suppliera = SupplierCard(
            name="SupplierA",
            base_url="https://suppliera.example",
            icon_name="suppliers"
        )
        cards_layout.addWidget(self.card_suppliera)

        self.card_supplierb = SupplierCard(
            name="SupplierB",
            base_url="https://supplierb.example",
            icon_name="hard-drive"
        )
        cards_layout.addWidget(self.card_supplierb)

        layout.addLayout(cards_layout)

        # Scraper Engine Specs Card
        engine_card = QFrame()
        engine_card.setProperty("class", "contentCard")
        ec_layout = QVBoxLayout(engine_card)
        ec_layout.setContentsMargins(20, 18, 20, 18)
        ec_layout.setSpacing(10)

        ec_title = QLabel("Scraper Engine Configuration & Safety Guarantees")
        ec_title.setStyleSheet(f"font-size: 14px; font-weight: 700; color: {COLOR_TEXT_PRIMARY};")
        ec_layout.addWidget(ec_title)

        ec_desc = QLabel(
            "• Anti-blocking delays: 1.0s polite spacing between HTTP requests.\n"
            "• Stock ordering optimization: stops automatically at confirmed 'Rupture de stock' to avoid pointless requests.\n"
            "• Robust HTML parsing: handles dynamic product cards, breadcrumbs, specifications tables, and gallery images.\n"
            "• Multi-attempt retry: 3 retries with exponential backoff on transient network timeouts."
        )
        ec_desc.setStyleSheet(f"color: {COLOR_TEXT_MUTED}; font-size: 12px; line-height: 1.5;")
        ec_layout.addWidget(ec_desc)

        layout.addWidget(engine_card)
        layout.addStretch()

    def test_all(self):
        self.card_suppliera.run_test()
        self.card_supplierb.run_test()
