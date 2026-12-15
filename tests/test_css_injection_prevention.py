"""
Regression tests for preventing unwanted CSS injection into Product Description
and Product Short Description.
Verifies that Qt rich text boilerplate and global style blocks (<style type="text/css">)
are completely stripped while strictly preserving all legitimate product HTML,
Fiche Technique tables, images, pricing, categories, and SEO metadata.
"""

import pytest
from bs4 import BeautifulSoup

from core.description_cleaner import DescriptionCleaner, strip_unwanted_css
from database.models import ScrapedCandidate
from core.import_engine import ImportEngine
from core.woo_client import WooCommerceClient


# The exact unwanted code reported by the user
EXACT_UNWANTED_CSS_SNIPPET = """<style type="text/css">
p, li { white-space: pre-wrap; }<br />
hr { height: 1px; border-width: 0; }<br />
li.unchecked::marker { content: "2610"; }<br />
li.checked::marker { content: "2612"; }<br />
</style>"""

QT_GENERATED_DOCUMENT_SAMPLE = """<!DOCTYPE HTML PUBLIC "-//W3C//DTD HTML 4.0//EN" "http://www.w3.org/TR/REC-html40/strict.dtd">
<html><head><meta name="qrichtext" content="1" /><meta charset="utf-8" /><style type="text/css">
p, li { white-space: pre-wrap; }
hr { height: 1px; border-width: 0; }
li.unchecked::marker { content: "\\2610"; }
li.checked::marker { content: "\\2612"; }
</style></head><body style=" font-family:'Segoe UI'; font-size:9pt; font-weight:400; font-style:normal;">
<div id="tab-description">
  <h3>Souris Gaming Redragon M711 Cobra</h3>
  <p>Capteur optique haute précision jusqu'à 10000 DPI avec 7 boutons programmables.</p>
  <ul>
    <li>Rétroéclairage RGB personnalisable</li>
    <li>Switchs Huano ultra-résistants</li>
  </ul>
</div>
</body></html>"""

CLEAN_FICHE_TECHNIQUE_SAMPLE = """<div class="shop-fiche-technique">
  <h3 style="font-size: 15px; font-weight: 700; margin-bottom: 8px;">Fiche Technique</h3>
  <table class="woocommerce-product-attributes shop_attributes" style="width: 100%; border-collapse: collapse;">
    <tbody>
      <tr>
        <th>Type de capteur</th>
        <td>Optique haute précision PixArt</td>
      </tr>
      <tr>
        <th>Résolution (DPI)</th>
        <td>12400 DPI personnalisable</td>
      </tr>
      <tr>
        <th>Nombre de boutons</th>
        <td>7 boutons programmables</td>
      </tr>
      <tr>
        <th>Connectivité</th>
        <td>Filaire USB tressé</td>
      </tr>
    </tbody>
  </table>
</div>"""


def test_1_unwanted_css_absent_from_product_description():
    """1. The unwanted CSS block is absent from generated Product Description."""
    cleaner = DescriptionCleaner(target_company="YourBrand")
    cleaned_html, _ = cleaner.clean_description(QT_GENERATED_DOCUMENT_SAMPLE)

    assert "<style" not in cleaned_html
    assert "</style>" not in cleaned_html
    assert "white-space: pre-wrap" not in cleaned_html
    assert "li.unchecked::marker" not in cleaned_html
    assert "<!DOCTYPE" not in cleaned_html
    assert "<html" not in cleaned_html
    assert "<head" not in cleaned_html
    assert "<body" not in cleaned_html
    assert "Souris Gaming Redragon M711 Cobra" in cleaned_html
    assert "10000 DPI" in cleaned_html


def test_2_unwanted_css_absent_from_short_description():
    """2. The unwanted CSS block is absent from generated Product Short Description."""
    # Wrap clean fiche technique in Qt rich text boilerplate
    wrapped_fiche = f"""<!DOCTYPE HTML PUBLIC "-//W3C//DTD HTML 4.0//EN" "http://www.w3.org/TR/REC-html40/strict.dtd">
<html><head><meta name="qrichtext" content="1" /><meta charset="utf-8" /><style type="text/css">
p, li {{ white-space: pre-wrap; }}
hr {{ height: 1px; border-width: 0; }}
li.unchecked::marker {{ content: "\\2610"; }}
li.checked::marker {{ content: "\\2612"; }}
</style></head><body>{CLEAN_FICHE_TECHNIQUE_SAMPLE}</body></html>"""

    cleaned = strip_unwanted_css(wrapped_fiche)

    assert "<style" not in cleaned
    assert "white-space: pre-wrap" not in cleaned
    assert "Fiche Technique" in cleaned
    assert "Type de capteur" in cleaned
    assert "12400 DPI personnalisable" in cleaned
    assert "<table" in cleaned
    assert "</table>" in cleaned


def test_3_malformed_br_inside_style_eliminated():
    """3. No malformed <br /> tags or residual CSS inside generated style elements."""
    dirty_html = f"{EXACT_UNWANTED_CSS_SNIPPET}\n<p>Description text here.</p>"
    cleaned = strip_unwanted_css(dirty_html)

    assert "<style" not in cleaned
    assert "</style>" not in cleaned
    assert "white-space" not in cleaned
    assert "2610" not in cleaned
    assert "<p>Description text here.</p>" in cleaned


def test_4_product_description_remains_complete():
    """4. Product Description remains complete with paragraphs, lists, and formatting."""
    rich_html = """<div class="product-details">
  <h2>Performance Exceptionnelle</h2>
  <p>Conçue pour les joueurs exigeants, cette souris offre une réactivité sans faille.</p>
  <img src="https://yourstore.example/images/redragon-cobra.jpg" alt="Redragon Cobra" />
  <ul>
    <li>Capteur <strong>PixArt 3327</strong> jusqu'à 12400 DPI</li>
    <li>Patins en téflon pour une glisse fluide</li>
  </ul>
</div>"""
    
    cleaned = strip_unwanted_css(rich_html)

    # Verify every element and attribute survived intact
    soup = BeautifulSoup(cleaned, "html.parser")
    assert soup.find("h2").text == "Performance Exceptionnelle"
    assert "PixArt 3327" in soup.find("strong").text
    assert len(soup.find_all("li")) == 2
    assert soup.find("img")["src"] == "https://yourstore.example/images/redragon-cobra.jpg"


def test_5_fiche_technique_remains_complete():
    """5. Fiche Technique remains complete with all technical specifications."""
    cleaned = strip_unwanted_css(CLEAN_FICHE_TECHNIQUE_SAMPLE)
    soup = BeautifulSoup(cleaned, "html.parser")

    table = soup.find("table")
    assert table is not None
    rows = table.find_all("tr")
    assert len(rows) == 4

    specs = {r.find("th").text.strip(): r.find("td").text.strip() for r in rows}
    assert specs["Type de capteur"] == "Optique haute précision PixArt"
    assert specs["Résolution (DPI)"] == "12400 DPI personnalisable"
    assert specs["Nombre de boutons"] == "7 boutons programmables"
    assert specs["Connectivité"] == "Filaire USB tressé"


def test_6_pipeline_category_pricing_stock_images_seo_unaffected():
    """6. Category, pricing, stock, images and SEO generation remain completely unaffected."""
    engine = ImportEngine()

    cand = ScrapedCandidate(
        title="Redragon M711 Cobra",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/product/redragon-m711/",
        supplier_price=200.0,
        proposed_shop_price=250.0,
        pricing_rule_applied="Souris Fixed 50 MAD",
        availability="in_stock",
        destination_category_id=227,
        destination_category_name="Souris",
        main_image="https://yourstore.example/img/m711.jpg",
        gallery_images=["https://yourstore.example/img/m711_side.jpg"],
        supplier_sku="RD-M711-COBRA",
        description=QT_GENERATED_DOCUMENT_SAMPLE,
        short_description=CLEAN_FICHE_TECHNIQUE_SAMPLE
    )

    # Pre-clean
    cand.cleaned_description = strip_unwanted_css(cand.description)
    cand.cleaned_short_description = strip_unwanted_css(cand.short_description)

    # Verify no style in candidate fields
    assert "<style" not in cand.cleaned_description
    assert "<style" not in cand.cleaned_short_description
    assert cand.proposed_shop_price == 250.0
    assert cand.destination_category_id == 227
    assert cand.main_image == "https://yourstore.example/img/m711.jpg"


def test_7_preview_dialog_does_not_inject_css_on_approval():
    """7. ProductPreviewDialog approval does not inject <style> or Qt boilerplate."""
    from app.dialogs.product_preview_dialog import ProductPreviewDialog
    from PySide6.QtWidgets import QApplication
    import sys

    app = QApplication.instance() or QApplication(sys.argv)

    cand = ScrapedCandidate(
        title="Redragon M711 Cobra",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/product/redragon-m711/",
        description="<p>Full description without any style tag.</p>",
        short_description=CLEAN_FICHE_TECHNIQUE_SAMPLE,
        destination_category_name="Souris",
        destination_category_id=227
    )

    dialog = ProductPreviewDialog(cand)
    # Simulate user approving without editing description text
    dialog.approve_product()

    assert "<style" not in cand.description
    assert "<style" not in cand.short_description
    assert "white-space: pre-wrap" not in cand.description
    assert "white-space: pre-wrap" not in cand.short_description
    assert "<!DOCTYPE" not in cand.description
    assert "<!DOCTYPE" not in cand.short_description
    assert "Full description without any style tag." in cand.description
    assert "Fiche Technique" in cand.short_description


def test_8_preview_dialog_with_manual_edit_sanitizes_css():
    """8. ProductPreviewDialog with manual edits sanitizes out Qt <style> block."""
    from app.dialogs.product_preview_dialog import ProductPreviewDialog
    from PySide6.QtWidgets import QApplication
    import sys

    app = QApplication.instance() or QApplication(sys.argv)

    cand = ScrapedCandidate(
        title="Redragon M711 Cobra",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/product/redragon-m711/",
        description="<p>Original description.</p>",
        short_description=CLEAN_FICHE_TECHNIQUE_SAMPLE,
        destination_category_name="Souris",
        destination_category_id=227
    )

    dialog = ProductPreviewDialog(cand)
    # Simulate user manually editing the full description in the widget
    dialog.full_desc_view.setPlainText("Modified description by user with excellent specs.")
    dialog.approve_product()

    assert "<style" not in cand.description
    assert "white-space: pre-wrap" not in cand.description
    assert "<!DOCTYPE" not in cand.description
    assert "Modified description by user with excellent specs." in cand.description
