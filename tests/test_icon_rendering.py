"""
Unit test and verification for Lucide SVG Icon rendering engine via PySide6.QtSvg.QSvgRenderer.
Verifies that pure Python vector SVGs render into QPixmap and QIcon without external fonts.
"""

import sys
import pytest
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor
from PySide6.QtCore import QByteArray, QSize
from PySide6.QtSvg import QSvgRenderer

# Minimal sample Lucide SVGs for testing
SAMPLE_SVGS = {
    "dashboard": '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect width="7" height="9" x="3" y="3" rx="1"/><rect width="7" height="5" x="14" y="3" rx="1"/><rect width="7" height="9" x="14" y="12" rx="1"/><rect width="7" height="5" x="3" y="16" rx="1"/></svg>',
    "download": '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" x2="12" y1="15" y2="3"/></svg>',
    "refresh-cw": '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8"/><path d="M21 3v5h-5"/><path d="M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16"/><path d="M8 16H3v5"/></svg>',
    "check-circle": '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><path d="m9 11 3 3L22 4"/></svg>',
}


def render_svg_to_pixmap(svg_template: str, color: str, size: int) -> QPixmap:
    svg_data = svg_template.format(color=color).encode("utf-8")
    renderer = QSvgRenderer(QByteArray(svg_data))
    if not renderer.isValid():
        raise ValueError("Invalid SVG data")
    
    pixmap = QPixmap(size, size)
    pixmap.fill(QColor(0, 0, 0, 0))  # Transparent background
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    return pixmap


def render_svg_to_icon(svg_template: str, color: str, size: int = 24) -> QIcon:
    pixmap = render_svg_to_pixmap(svg_template, color, size)
    return QIcon(pixmap)


def test_svg_renderer_all_samples():
    app = QApplication.instance()
    if app is None:
        app = QApplication([])

    colors = ["#94A3B8", "#3B82F6", "#22C55E", "#EF4444", "#F59E0B"]
    sizes = [16, 20, 24, 32]

    for name, svg in SAMPLE_SVGS.items():
        for color in colors:
            for size in sizes:
                pixmap = render_svg_to_pixmap(svg, color, size)
                assert not pixmap.isNull(), f"Pixmap null for {name} ({color}, {size})"
                assert pixmap.width() == size
                assert pixmap.height() == size

                icon = render_svg_to_icon(svg, color, size)
                assert not icon.isNull(), f"Icon null for {name} ({color}, {size})"
                actual_sizes = icon.availableSizes()
                assert len(actual_sizes) > 0


if __name__ == "__main__":
    test_svg_renderer_all_samples()
    print("SUCCESS: All QSvgRenderer Lucide icon renderings verified cleanly!")
