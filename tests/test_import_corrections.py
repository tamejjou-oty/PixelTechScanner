"""
Comprehensive test suite verifying all 14 import workflow corrections.
Covers Fiche Technique extraction, short description vs full description separation,
category resolution & assignment, Yoast SEO generation & verification,
and existing product repair.
"""

import pytest
from unittest.mock import MagicMock
from bs4 import BeautifulSoup

from suppliers.suppliera.suppliera_supplier import SupplierASupplier
from core.seo_generator import SEOGenerator
from core.description_cleaner import DescriptionCleaner
from core.woo_client import WooCommerceClient
from core.import_engine import ImportEngine
from database.models import ScrapedCandidate, TrackedProduct
from database.database_manager import DatabaseManager


# Sample real SupplierA MSI HTML snippet containing Fiche Technique
SAMPLE_SUPPLIERA_HTML = """
<div class="product-main">
  <h1 class="product-title">MSI VERSA 300 Wireless</h1>
  <div class="price"><ins><span class="woocommerce-Price-amount">239,00&nbsp;MAD</span></ins></div>
  <div class="product-short-description">
    <hr/>
    <p><span style="color: #000080;"><strong>Fiche technique</strong></span></p>
    <table>
      <tbody>
        <tr><td>Type de capteur</td><td>Optique haute précision</td></tr>
        <tr><td>Résolution (DPI)</td><td>8000 DPI personnalisable</td></tr>
        <tr><td>Nombre de boutons</td><td>6 boutons programmables</td></tr>
        <tr><td>Temps de réponse</td><td>1 ms (ultra-rapide)</td></tr>
        <tr><td>Connectivité</td><td>Sans fil 2.4 GHz ultra-stable</td></tr>
        <tr><td>Rétro-éclairage</td><td>Oui, RGB ajustable</td></tr>
        <tr><td>Garantie officielle</td><td>12 Mois</td></tr>
      </tbody>
    </table>
    <p><span>État du Produit : Neuf</span></p>
  </div>
</div>
<div id="tab-description">
  <h3>MSI VERSA 300 Wireless : une souris gaming légère et précise</h3>
  <p>Achetez la souris gamer sur suppliera.example avec livraison rapide.</p>
</div>
"""

SAMPLE_HTML_NO_FICHE = """
<div class="product-main">
  <h1 class="product-title">Simple Generic Mouse</h1>
  <div class="price"><ins><span class="woocommerce-Price-amount">99,00&nbsp;MAD</span></ins></div>
</div>
<div id="tab-description">
  <p>Only long description here.</p>
</div>
"""


def test_1_fiche_technique_extraction_from_html(monkeypatch):
    """1. Fiche Technique extraction from SupplierA product HTML."""
    supplier = SupplierASupplier()
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.text = SAMPLE_SUPPLIERA_HTML
    monkeypatch.setattr(supplier.session, "get", lambda *args, **kwargs: mock_resp)

    cand = ScrapedCandidate(
        title="MSI VERSA 300 Wireless",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/product/msi-versa-300-wireless/"
    )
    detailed = supplier.extract_product_details(cand)

    assert "Fiche Technique" in detailed.short_description
    assert "8000 DPI personnalisable" in detailed.short_description
    assert detailed.specifications.get("Résolution (DPI)") == "8000 DPI personnalisable"
    assert detailed.specifications.get("Nombre de boutons") == "6 boutons programmables"


def test_2_short_description_population(monkeypatch):
    """2. Short description is populated with clean HTML table."""
    supplier = SupplierASupplier()
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.text = SAMPLE_SUPPLIERA_HTML
    monkeypatch.setattr(supplier.session, "get", lambda *args, **kwargs: mock_resp)

    cand = ScrapedCandidate(
        title="MSI VERSA 300 Wireless",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/product/msi-versa-300-wireless/"
    )
    detailed = supplier.extract_product_details(cand)

    soup = BeautifulSoup(detailed.short_description, "html.parser")
    table = soup.select_one("table")
    assert table is not None
    rows = table.select("tr")
    assert len(rows) == 7


def test_3_separation_between_full_and_short_description(monkeypatch):
    """3. Both full description and short description remain completely separate."""
    supplier = SupplierASupplier()
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.text = SAMPLE_SUPPLIERA_HTML
    monkeypatch.setattr(supplier.session, "get", lambda *args, **kwargs: mock_resp)

    cand = ScrapedCandidate(
        title="MSI VERSA 300 Wireless",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/product/msi-versa-300-wireless/"
    )
    detailed = supplier.extract_product_details(cand)

    assert detailed.short_description != detailed.description
    assert "Fiche Technique" in detailed.short_description
    assert "MSI VERSA 300 Wireless : une souris gaming" in detailed.description
    assert "Fiche Technique" not in detailed.description


def test_4_missing_fiche_technique_handling(monkeypatch):
    """4. If Fiche Technique is missing, do not fabricate one, mark Needs Review."""
    supplier = SupplierASupplier()
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.text = SAMPLE_HTML_NO_FICHE
    monkeypatch.setattr(supplier.session, "get", lambda *args, **kwargs: mock_resp)

    cand = ScrapedCandidate(
        title="Simple Generic Mouse",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/product/simple-generic-mouse/"
    )
    detailed = supplier.extract_product_details(cand)

    assert detailed.short_description == ""
    assert detailed.review_status == "needs_review"
    assert any("Missing Fiche Technique" in r for r in detailed.review_reasons)


def test_5_correct_category_url_resolution(monkeypatch):
    """5. Category URL resolution resolves leaf slug and parent hierarchy."""
    client = WooCommerceClient("https://yourstore.example", "ck_test", "cs_test")
    all_cats = [
        {"id": 222, "name": "Image & Son", "slug": "image-son", "parent": 0},
        {"id": 223, "name": "Périphériques", "slug": "peripheriques", "parent": 222},
        {"id": 227, "name": "Souris", "slug": "souris", "parent": 223},
        {"id": 999, "name": "Souris Autre", "slug": "souris-autre", "parent": 0}
    ]
    monkeypatch.setattr(client, "get_categories", lambda per_page=100: all_cats)

    url = "https://yourstore.example/product-category/image-son/peripheriques/souris/"
    resolved = client.resolve_category_by_url(url)
    assert resolved is not None
    assert resolved["id"] == 227
    assert resolved["name"] == "Souris"
    assert "Image & Son > Périphériques > Souris" in resolved["hierarchy"]


def test_6_correct_woocommerce_category_id_assignment(monkeypatch):
    """6. Product creation sends verified category ID."""
    client = WooCommerceClient("https://yourstore.example", "ck_test", "cs_test")
    posted_json = {}

    def mock_post(url, json=None, **kwargs):
        nonlocal posted_json
        posted_json = json
        resp = MagicMock()
        resp.status_code = 201
        resp.json.return_value = {
            "id": 555,
            "name": json["name"],
            "categories": json["categories"],
            "meta_data": json["meta_data"]
        }
        return resp

    monkeypatch.setattr(client.session, "post", mock_post)
    monkeypatch.setattr(client, "get_product_by_id", lambda pid: {
        "id": pid,
        "categories": [{"id": 227}],
        "meta_data": [{"key": "_yoast_wpseo_focuskw", "value": "KW"}, {"key": "_yoast_wpseo_metadesc", "value": "MD"}]
    })

    payload = {
        "name": "Test Mouse",
        "categories": [{"id": 227}],
        "meta_data": [{"key": "_yoast_wpseo_focuskw", "value": "KW"}, {"key": "_yoast_wpseo_metadesc", "value": "MD"}]
    }
    success, pid, msg, verif = client.create_product(payload, user_approved=True)
    assert success is True
    assert posted_json["categories"] == [{"id": 227}]
    assert verif["category_verified"] is True


def test_7_prevention_of_empty_category_assignment():
    """7. Product creation must reject empty categories array."""
    client = WooCommerceClient("https://yourstore.example", "ck_test", "cs_test")
    payload = {
        "name": "Test Mouse Without Category",
        "categories": []
    }
    success, pid, msg, _ = client.create_product(payload, user_approved=True)
    assert success is False
    assert "missing or empty" in msg


def test_8_focus_keyphrase_generation():
    """8. Focus keyphrase generates brand + model + product type without supplier names."""
    seo = SEOGenerator()
    cand = ScrapedCandidate(
        title="MSI VERSA 300 Wireless",
        brand="MSI",
        destination_category_name="Souris",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/product/msi-versa-300/"
    )
    kw = seo.generate_focus_keyphrase(cand)
    assert "MSI" in kw
    assert "VERSA 300" in kw
    assert "Souris" in kw
    assert "SupplierA" not in kw


def test_9_meta_description_generation():
    """9. Meta description generates natural French within search result length."""
    seo = SEOGenerator()
    cand = ScrapedCandidate(
        title="MSI VERSA 300 Wireless",
        brand="MSI",
        specifications={
            "Résolution (DPI)": "8000 DPI personnalisable",
            "Type de capteur": "Optique haute précision",
            "Connectivité": "Sans fil 2.4 GHz"
        },
        destination_category_name="Souris",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/product/msi-versa-300/"
    )
    meta = seo.generate_meta_description(cand)
    assert "MSI VERSA 300 Wireless" in meta
    assert "YourBrand" in meta
    assert "SupplierA" not in meta
    assert 120 <= len(meta) <= 160


def test_10_supplier_name_cleaning_in_seo_fields():
    """10. Supplier names in SEO fields are replaced with YourBrand."""
    cleaner = DescriptionCleaner(target_company="YourBrand")
    seo = SEOGenerator(cleaner=cleaner)
    cand = ScrapedCandidate(
        title="SupplierA Edition Mouse",
        brand="SupplierA",
        destination_category_name="Souris",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/product/test/"
    )
    kw = seo.generate_focus_keyphrase(cand)
    meta = seo.generate_meta_description(cand)
    assert "SupplierA" not in kw
    assert "SupplierA" not in meta


def test_11_preservation_of_brand_and_model_numbers():
    """11. Brand names and model numbers are not broken."""
    cleaner = DescriptionCleaner(target_company="YourBrand")
    text = "Souris gamer MSI VERSA 300 Wireless avec capteur PixArt PAW3104DB et boutons Kailh 30M."
    cleaned, reps = cleaner.clean_description(text)
    assert "MSI VERSA 300 Wireless" in cleaned
    assert "PixArt PAW3104DB" in cleaned
    assert "Kailh" in cleaned


def test_12_yoast_metadata_write_and_readback_verification(monkeypatch):
    """12. Yoast metadata write and read-back verification."""
    client = WooCommerceClient("https://yourstore.example", "ck_test", "cs_test")
    meta_in_store = [
        {"key": "_yoast_wpseo_focuskw", "value": "MSI VERSA 300 Souris"},
        {"key": "_yoast_wpseo_metadesc", "value": "Achetez la souris MSI VERSA 300 chez YourBrand au Maroc."}
    ]

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "id": 11644,
        "name": "MSI VERSA 300",
        "categories": [{"id": 227}],
        "short_description": "<table>Fiche</table>",
        "meta_data": meta_in_store
    }
    monkeypatch.setattr(client.session, "put", lambda *args, **kwargs: mock_resp)
    monkeypatch.setattr(client, "get_product_by_id", lambda pid: mock_resp.json())

    fields = {
        "short_description": "<table>Fiche</table>",
        "categories": [{"id": 227}],
        "meta_data": meta_in_store
    }
    success, msg, verif = client.update_product_fields(11644, fields, user_approved=True)
    assert success is True
    assert verif["seo_verified"] is True
    assert verif["seo_focuskw_verified"] is True
    assert verif["seo_metadesc_verified"] is True


def test_13_updating_existing_msi_product_without_creating_duplicate(monkeypatch):
    """13. Updating existing product modifies existing ID and does NOT create a new product."""
    mock_woo = MagicMock()
    mock_woo.is_configured.return_value = True
    mock_woo.get_product_by_id.return_value = {
        "id": 11644,
        "name": "MSI VERSA 300 Wireless",
        "regular_price": "289.00",
        "images": [{"src": "https://img.jpg"}],
        "meta_data": [{"key": "_supplier_url", "value": "https://suppliera.example/product/msi-versa-300-wireless/"}]
    }
    mock_woo.resolve_category_by_url.return_value = {"id": 227, "name": "Souris", "hierarchy": "Image & Son > Souris"}
    mock_woo.update_product_fields.return_value = (True, "Updated", {"category_verified": True, "seo_verified": True, "short_description_verified": True})

    db = DatabaseManager(r"D:\PixelTechScanner\backups\test_repair.db")
    engine = ImportEngine(database_manager=db, woocommerce_client=mock_woo)

    # Mock supplier extraction
    mock_supplier = MagicMock()
    def fake_extract(c):
        c.short_description = "<table><tr><th>Capteur</th><td>8000 DPI</td></tr></table>"
        c.specifications = {"DPI": "8000 DPI"}
        c.brand = "MSI"
        return c
    mock_supplier.extract_product_details.side_effect = fake_extract
    monkeypatch.setattr("core.import_engine.get_supplier", lambda name: mock_supplier)

    success, msg, verif = engine.repair_imported_product(woo_product_id=11644, user_approved=True)
    assert success is True
    # Verify create_product was NEVER called
    mock_woo.create_product.assert_not_called()
    # Verify update_product_fields was called on ID 11644
    mock_woo.update_product_fields.assert_called_once()
    called_id = mock_woo.update_product_fields.call_args[1]["product_id"]
    assert called_id == 11644


def test_14_preserving_existing_price_and_images_during_correction(monkeypatch):
    """14. Preserves price and images untouched during product correction."""
    mock_woo = MagicMock()
    mock_woo.is_configured.return_value = True
    mock_woo.get_product_by_id.return_value = {
        "id": 11644,
        "name": "MSI VERSA 300 Wireless",
        "regular_price": "289.00",
        "images": [{"src": "https://yourstore.example/img1.webp"}],
        "description": "<p>Existing full description</p>",
        "meta_data": [{"key": "_supplier_url", "value": "https://suppliera.example/product/msi-versa-300-wireless/"}]
    }
    mock_woo.resolve_category_by_url.return_value = {"id": 227, "name": "Souris", "hierarchy": "Image & Son > Souris"}

    updated_payload = {}
    def mock_update(product_id, fields_payload, user_approved=False, note=""):
        nonlocal updated_payload
        updated_payload = fields_payload
        return True, "Updated", {"category_verified": True, "seo_verified": True}

    mock_woo.update_product_fields.side_effect = mock_update

    db = DatabaseManager(r"D:\PixelTechScanner\backups\test_repair.db")
    engine = ImportEngine(database_manager=db, woocommerce_client=mock_woo)

    mock_supplier = MagicMock()
    mock_supplier.extract_product_details.side_effect = lambda c: c
    monkeypatch.setattr("core.import_engine.get_supplier", lambda name: mock_supplier)

    engine.repair_imported_product(woo_product_id=11644, user_approved=True)

    # Check payload sent to WooCommerce
    assert "regular_price" not in updated_payload
    assert "images" not in updated_payload
    assert "description" not in updated_payload
    assert "short_description" in updated_payload
    assert "categories" in updated_payload
    assert "meta_data" in updated_payload
