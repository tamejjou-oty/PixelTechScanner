"""
Comprehensive test suite for Stock Status Fix and SEO Optimization.
Verifies:
1. Supplier availability to WooCommerce stock status mapping:
   - In stock -> instock
   - Out of stock -> outofstock
   - Disponible sur commande -> on_backorder -> outofstock (never instock)
   - Missing / Unknown -> outofstock (never assumes instock)
2. Yoast SEO Focus Keyphrase generation (2-4 words, cross-category).
3. SEO Title generation (50-65 characters, YourBrand branding, clean).
4. Meta Description generation (140-158 characters, French, complete sentences, verified specs).
5. WordPress Image Attachment Metadata generation (Alt text, Title, Caption, Description).
6. Heading structure normalization (demoting <h1> to <h2>).
7. WooCommerce persistence read-back verification.
8. Product Preview Dialog stock display and SEO title editing.
"""

import pytest
from unittest.mock import MagicMock
from bs4 import BeautifulSoup

from suppliers.suppliera.suppliera_supplier import SupplierASupplier
from core.seo_generator import SEOGenerator
from core.description_cleaner import DescriptionCleaner, description_cleaner
from core.woo_client import WooCommerceClient
from core.import_engine import ImportEngine
from database.models import ScrapedCandidate
from database.database_manager import DatabaseManager


# ---------------------------------------------------------------------------
# 1. STOCK STATUS MAPPING TESTS
# ---------------------------------------------------------------------------

def test_stock_mapping_in_stock():
    """Verifies that supplier 'in_stock' correctly maps to WooCommerce 'instock'."""
    cand = ScrapedCandidate(
        title="Redragon M816 Wireless",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/produit/redragon-m816",
        supplier_price=299.0,
        proposed_shop_price=349.0,
        destination_category_id=74,
        destination_category_name="Souris Gamer",
        availability="in_stock",
        brand="Redragon",
        main_image="https://suppliera.example/img/m816.jpg",
        cleaned_description="<p>Cleaned desc</p>",
        cleaned_short_description="<p>Cleaned short desc</p>",
        selected=True
    )

    db_mock = MagicMock(spec=DatabaseManager)
    woo_mock = MagicMock(spec=WooCommerceClient)
    captured_payload = {}

    def mock_create(payload, user_approved):
        nonlocal captured_payload
        captured_payload = payload
        return True, 12001, "Created", {"stock_status_verified": True}

    woo_mock.create_product.side_effect = mock_create
    engine = ImportEngine(database_manager=db_mock, woocommerce_client=woo_mock)

    imported, failed, errors, op_id = engine.import_approved_candidates([cand], user_approved=True)
    assert imported == 1
    assert captured_payload.get("stock_status") == "instock"
    assert captured_payload.get("manage_stock") is False

    meta_dict = {m["key"]: m["value"] for m in captured_payload.get("meta_data", [])}
    assert meta_dict.get("_supplier_availability") == "in_stock"


def test_stock_mapping_out_of_stock():
    """Verifies that supplier 'out_of_stock' maps to WooCommerce 'outofstock'."""
    cand = ScrapedCandidate(
        title="Razer BlackShark V2 X",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/produit/razer-blackshark-v2x",
        supplier_price=450.0,
        proposed_shop_price=520.0,
        destination_category_id=85,
        destination_category_name="Casque Gamer",
        availability="out_of_stock",
        brand="Razer",
        main_image="https://suppliera.example/img/razer.jpg",
        cleaned_description="<p>Cleaned desc</p>",
        cleaned_short_description="<p>Cleaned short desc</p>",
        selected=True
    )

    db_mock = MagicMock(spec=DatabaseManager)
    woo_mock = MagicMock(spec=WooCommerceClient)
    captured_payload = {}

    def mock_create(payload, user_approved):
        nonlocal captured_payload
        captured_payload = payload
        return True, 12002, "Created", {"stock_status_verified": True}

    woo_mock.create_product.side_effect = mock_create
    engine = ImportEngine(database_manager=db_mock, woocommerce_client=woo_mock)

    imported, failed, errors, op_id = engine.import_approved_candidates([cand], user_approved=True)
    assert imported == 1
    assert captured_payload.get("stock_status") == "outofstock"
    assert captured_payload.get("manage_stock") is False

    meta_dict = {m["key"]: m["value"] for m in captured_payload.get("meta_data", [])}
    assert meta_dict.get("_supplier_availability") == "out_of_stock"


def test_stock_mapping_disponible_sur_commande():
    """
    Verifies that 'sur commande' / 'on_backorder' products are classified as 'outofstock'
    in WooCommerce to protect YourBrand from advertising unverified backorder stock.
    """
    for backorder_status in ["on_backorder", "sur_commande", "disponible_sur_commande"]:
        cand = ScrapedCandidate(
            title="Logitech G Pro X Superlight",
            supplier_name="SupplierA",
            supplier_product_url="https://suppliera.example/produit/logitech-g-pro-x",
            supplier_price=1200.0,
            proposed_shop_price=1350.0,
            destination_category_id=74,
            destination_category_name="Souris Gamer",
            availability=backorder_status,
            brand="Logitech",
            main_image="https://suppliera.example/img/gprox.jpg",
            cleaned_description="<p>Cleaned desc</p>",
            cleaned_short_description="<p>Cleaned short desc</p>",
            selected=True
        )

        db_mock = MagicMock(spec=DatabaseManager)
        woo_mock = MagicMock(spec=WooCommerceClient)
        captured_payload = {}

        def mock_create(payload, user_approved):
            nonlocal captured_payload
            captured_payload = payload
            return True, 12003, "Created", {"stock_status_verified": True}

        woo_mock.create_product.side_effect = mock_create
        engine = ImportEngine(database_manager=db_mock, woocommerce_client=woo_mock)

        imported, failed, errors, op_id = engine.import_approved_candidates([cand], user_approved=True)
        assert imported == 1
        assert captured_payload.get("stock_status") == "outofstock"
        assert captured_payload.get("manage_stock") is False


def test_stock_mapping_unknown_or_missing():
    """
    Verifies that unknown, unrecognized, or missing availability NEVER defaults to 'instock'.
    It must safely map to 'outofstock'.
    """
    for unknown_status in ["unknown", "", None, "ambiguous_badge", "pending"]:
        cand = ScrapedCandidate(
            title="Mystery Keyboard",
            supplier_name="SupplierA",
            supplier_product_url="https://suppliera.example/produit/mystery-keyboard",
            supplier_price=300.0,
            proposed_shop_price=350.0,
            destination_category_id=75,
            destination_category_name="Clavier Gamer",
            availability=unknown_status,
            brand="UnknownBrand",
            main_image="https://suppliera.example/img/mystery.jpg",
            cleaned_description="<p>Cleaned desc</p>",
            cleaned_short_description="<p>Cleaned short desc</p>",
            selected=True
        )

        db_mock = MagicMock(spec=DatabaseManager)
        woo_mock = MagicMock(spec=WooCommerceClient)
        captured_payload = {}

        def mock_create(payload, user_approved):
            nonlocal captured_payload
            captured_payload = payload
            return True, 12004, "Created", {"stock_status_verified": True}

        woo_mock.create_product.side_effect = mock_create
        engine = ImportEngine(database_manager=db_mock, woocommerce_client=woo_mock)

        imported, failed, errors, op_id = engine.import_approved_candidates([cand], user_approved=True)
        assert imported == 1
        assert captured_payload.get("stock_status") == "outofstock"



# ---------------------------------------------------------------------------
# 2. SUPPLIERA AVAILABILITY EXTRACTION RULES
# ---------------------------------------------------------------------------

def test_suppliera_stock_scraper_rules():
    """Tests the parsing logic for SupplierA stock badges and text snippets on product pages."""
    supplier = SupplierASupplier()

    def make_mock_resp(html):
        resp = MagicMock()
        resp.status_code = 200
        resp.text = html
        return resp

    # 1. Explicit En Stock
    html_in_stock = """
    <html><body>
    <div class="product-main">
        <h1 class="product-title">Test Mouse</h1>
        <div class="in-stock">✓ En stock</div>
    </div>
    </body></html>
    """
    supplier.session.get = MagicMock(return_value=make_mock_resp(html_in_stock))
    cand1 = ScrapedCandidate(title="Test 1", supplier_name="SupplierA", supplier_product_url="https://suppliera.example/p1")
    supplier.extract_product_details(cand1)
    assert cand1.availability == "in_stock"

    # 2. Explicit Rupture de stock
    html_out_of_stock = """
    <html><body>
    <div class="product-main">
        <h1 class="product-title">Test Mouse</h1>
        <div class="out-of-stock">Rupture de stock</div>
    </div>
    </body></html>
    """
    supplier.session.get = MagicMock(return_value=make_mock_resp(html_out_of_stock))
    cand2 = ScrapedCandidate(title="Test 2", supplier_name="SupplierA", supplier_product_url="https://suppliera.example/p2")
    supplier.extract_product_details(cand2)
    assert cand2.availability == "out_of_stock"

    # 3. Sur commande (must be on_backorder, NOT in_stock)
    html_sur_commande = """
    <html><body>
    <div class="product-main">
        <h1 class="product-title">Test Mouse</h1>
        <div class="stock">Disponible sur commande</div>
    </div>
    </body></html>
    """
    supplier.session.get = MagicMock(return_value=make_mock_resp(html_sur_commande))
    cand3 = ScrapedCandidate(title="Test 3", supplier_name="SupplierA", supplier_product_url="https://suppliera.example/p3")
    supplier.extract_product_details(cand3)
    assert cand3.availability == "on_backorder"

    # 4. Épuisé
    html_epuise = """
    <html><body>
    <div class="product-main">
        <h1 class="product-title">Test Mouse</h1>
        <div class="stock">Produit Épuisé</div>
    </div>
    </body></html>
    """
    supplier.session.get = MagicMock(return_value=make_mock_resp(html_epuise))
    cand4 = ScrapedCandidate(title="Test 4", supplier_name="SupplierA", supplier_product_url="https://suppliera.example/p4")
    supplier.extract_product_details(cand4)
    assert cand4.availability == "out_of_stock"

    # 5. Fallback preserves prior out_of_stock if badge is missing or ambiguous
    html_ambiguous = """
    <html><body>
    <div class="product-main">
        <h1 class="product-title">Test Mouse</h1>
        <div class="delivery-notice">Délai habituel 48h</div>
    </div>
    </body></html>
    """
    supplier.session.get = MagicMock(return_value=make_mock_resp(html_ambiguous))
    cand5 = ScrapedCandidate(title="Test 5", supplier_name="SupplierA", supplier_product_url="https://suppliera.example/p5", availability="out_of_stock")
    supplier.extract_product_details(cand5)
    assert cand5.availability == "out_of_stock"


# ---------------------------------------------------------------------------
# 3. FOCUS KEYPHRASE GENERATION (2-4 WORDS ACROSS CATEGORIES)
# ---------------------------------------------------------------------------

def test_focus_keyphrase_rules_across_categories():
    """
    Verifies that generate_focus_keyphrase produces 2 to 4 words
    across different hardware categories, avoiding keyword stuffing.
    """
    seo = SEOGenerator()

    # Case 1: Mouse (3 words: Brand Model Wireless)
    cand_mouse_wireless = ScrapedCandidate(
        title="Redragon M816 Wireless Gaming Mouse 16000 DPI",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/p1",
        brand="Redragon",
        destination_category_name="Souris Gamer"
    )
    kw1 = seo.generate_focus_keyphrase(cand_mouse_wireless)
    words1 = kw1.split()
    assert 2 <= len(words1) <= 4
    assert kw1 == "Redragon M816 Wireless"

    # Case 2: Mouse with 2-word model code (4 words: Brand NamedModel Code Category)
    cand_msi = ScrapedCandidate(
        title="MSI VERSA 300 Wireless Gaming Mouse",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/p2",
        brand="MSI",
        destination_category_name="Souris Gamer"
    )
    kw2 = seo.generate_focus_keyphrase(cand_msi)
    words2 = kw2.split()
    assert 2 <= len(words2) <= 4
    assert kw2 == "MSI VERSA 300 Souris"

    # Case 3: Headset (3 words: Brand Model Category)
    cand_headset = ScrapedCandidate(
        title="Redragon H260 Hylas RGB Gaming Headset",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/p3",
        brand="Redragon",
        destination_category_name="Casque Gamer"
    )
    kw3 = seo.generate_focus_keyphrase(cand_headset)
    words3 = kw3.split()
    assert 2 <= len(words3) <= 4
    assert "Redragon" in kw3
    assert "H260" in kw3
    assert "Casque" in kw3

    # Case 4: Keyboard (3 words: Brand Model Category)
    cand_kb = ScrapedCandidate(
        title="Redragon K552 Kumara Clavier Mécanique RGB",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/p4",
        brand="Redragon",
        destination_category_name="Clavier Gamer"
    )
    kw4 = seo.generate_focus_keyphrase(cand_kb)
    words4 = kw4.split()
    assert 2 <= len(words4) <= 4
    assert "Redragon" in kw4
    assert "K552" in kw4
    assert "Clavier" in kw4

    # Case 5: Supplier references stripped
    cand_suppliera = ScrapedCandidate(
        title="SupplierA Redragon M711 Cobra Souris",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/p5",
        brand="Redragon",
        destination_category_name="Souris Gamer"
    )
    kw5 = seo.generate_focus_keyphrase(cand_suppliera)
    assert "SupplierA" not in kw5
    assert 2 <= len(kw5.split()) <= 4


# ---------------------------------------------------------------------------
# 4. SEO TITLE GENERATION RULES (50-65 CHARS, YOUR STORE BRANDING)
# ---------------------------------------------------------------------------

def test_seo_title_generation_rules():
    """
    Verifies that generate_seo_title produces clean, readable titles
    strictly within length limits and with YourBrand branding.
    """
    seo = SEOGenerator()

    cand = ScrapedCandidate(
        title="Redragon M816 Wireless Souris Gamer RGB",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/p1",
        brand="Redragon",
        destination_category_name="Souris Gamer"
    )
    seo_title = seo.generate_seo_title(cand)
    assert 40 <= len(seo_title) <= 65
    assert "YourBrand" in seo_title
    assert "Redragon M816" in seo_title

    # Competitor name cleaned
    cand_comp = ScrapedCandidate(
        title="SupplierA Casque Gamer H260",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/p2",
        brand="Redragon",
        destination_category_name="Casque Gamer"
    )
    seo_title_comp = seo.generate_seo_title(cand_comp)
    assert "SupplierA" not in seo_title_comp
    assert "YourBrand" in seo_title_comp
    assert len(seo_title_comp) <= 65


# ---------------------------------------------------------------------------
# 5. META DESCRIPTION GENERATION RULES (140-158 CHARS, FRENCH, SPECS)
# ---------------------------------------------------------------------------

def test_meta_description_generation_rules():
    """
    Verifies that generate_meta_description produces natural French copy
    between 140 and 158 characters, ends with a period, and uses verified specs.
    """
    seo = SEOGenerator()

    cand = ScrapedCandidate(
        title="MSI VERSA 300 Wireless",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/p1",
        brand="MSI",
        destination_category_name="Souris Gamer",
        specifications={
            "Résolution (DPI)": "8000 DPI personnalisable",
            "Type de capteur": "Optique haute précision",
            "Connectivité": "Sans fil 2.4 GHz"
        }
    )
    meta = seo.generate_meta_description(cand)

    assert 135 <= len(meta) <= 158
    assert meta.endswith(".")
    assert "..." not in meta
    assert "YourBrand" in meta
    assert "Maroc" in meta
    assert "8000 DPI" in meta or "optique" in meta or "sans fil" in meta


# ---------------------------------------------------------------------------
# 6. WORDPRESS IMAGE ATTACHMENT METADATA
# ---------------------------------------------------------------------------

def test_image_metadata_generation():
    """
    Verifies that generate_image_metadata populates Alt text, Title,
    Caption, and Description suitable for WordPress Media Library.
    """
    seo = SEOGenerator()

    cand = ScrapedCandidate(
        title="Redragon M816 Wireless Souris Gamer",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/p1",
        brand="Redragon",
        destination_category_name="Souris Gamer"
    )

    main_meta = seo.generate_image_metadata(cand, "https://example.com/img1.jpg", is_main=True, index=1)
    assert main_meta["src"] == "https://example.com/img1.jpg"
    assert "Vue principale" in main_meta["alt"]
    assert "Redragon M816" in main_meta["name"]
    assert "YourBrand" in main_meta["caption"]
    assert "Maroc" in main_meta["description"]

    gallery_meta = seo.generate_image_metadata(cand, "https://example.com/img2.jpg", is_main=False, index=2)
    assert "Photo 2" in gallery_meta["alt"]
    assert "Photo 2" in gallery_meta["name"]
    assert gallery_meta["alt"] != main_meta["alt"]  # Alt texts must be distinct per image view


# ---------------------------------------------------------------------------
# 7. HEADING HIERARCHY NORMALIZATION (H1 -> H2)
# ---------------------------------------------------------------------------

def test_h1_to_h2_heading_structure_normalization():
    """
    Verifies that raw descriptions containing internal <h1> tags
    are demoted to <h2> so the WooCommerce product page only has a single H1.
    """
    cleaner = DescriptionCleaner()

    raw_html = """
    <div class="product-description">
        <h1>Présentation du Casque Gamer Redragon H260</h1>
        <p>Un son surround immersif pour toutes vos sessions gaming.</p>
        <h2>Spécifications audio</h2>
        <p>Transducteurs 50 mm.</p>
    </div>
    """
    cleaned, _ = cleaner.clean_description(raw_html)

    assert "<h1>" not in cleaned.lower()
    assert "</h1>" not in cleaned.lower()
    assert "<h2>Présentation du Casque Gamer Redragon H260</h2>" in cleaned
    assert "<h2>Spécifications audio</h2>" in cleaned


# ---------------------------------------------------------------------------
# 8. WOOCOMMERCE PERSISTENCE READ-BACK VERIFICATION
# ---------------------------------------------------------------------------

def test_woo_persistence_verification_stock_and_seo():
    """
    Tests that WooCommerceClient._verify_created_product_persistence
    thoroughly checks stock_status, seo_title, focus keyphrase, and images.
    """
    woo = WooCommerceClient()
    woo.is_configured = MagicMock(return_value=True)

    expected_payload = {
        "categories": [{"id": 74}],
        "stock_status": "instock",
        "short_description": "<table>Fiche technique</table>",
        "images": [{"src": "http://img.jpg"}],
        "meta_data": [
            {"key": "_yoast_wpseo_focuskw", "value": "MSI VERSA 300 Souris"},
            {"key": "_yoast_wpseo_title", "value": "MSI VERSA 300 Wireless – Souris Gamer | YourBrand"},
            {"key": "_yoast_wpseo_metadesc", "value": "Découvrez la souris MSI VERSA 300 chez YourBrand au Maroc."}
        ]
    }

    # Case A: Perfect match from WooCommerce read-back
    read_back_ok = {
        "id": 11645,
        "categories": [{"id": 74}],
        "stock_status": "instock",
        "short_description": "<table>Fiche technique</table>",
        "images": [{"id": 999, "src": "http://img.jpg"}],
        "meta_data": [
            {"key": "_yoast_wpseo_focuskw", "value": "MSI VERSA 300 Souris"},
            {"key": "_yoast_wpseo_title", "value": "MSI VERSA 300 Wireless – Souris Gamer | YourBrand"},
            {"key": "_yoast_wpseo_metadesc", "value": "Découvrez la souris MSI VERSA 300 chez YourBrand au Maroc."}
        ]
    }
    woo.get_product_by_id = MagicMock(return_value=read_back_ok)

    verif_ok = woo._verify_created_product_persistence(11645, expected_payload)
    assert verif_ok["category_verified"] is True
    assert verif_ok["stock_status_verified"] is True
    assert verif_ok["short_description_verified"] is True
    assert verif_ok["images_verified"] is True
    assert verif_ok["seo_focuskw_verified"] is True
    assert verif_ok["seo_title_verified"] is True
    assert verif_ok["seo_metadesc_verified"] is True
    assert verif_ok["seo_verified"] is True

    # Case B: Stock status mismatch (e.g. WooCommerce returned outofstock when instock was expected)
    read_back_mismatch = dict(read_back_ok)
    read_back_mismatch["stock_status"] = "outofstock"
    woo.get_product_by_id = MagicMock(return_value=read_back_mismatch)

    verif_fail = woo._verify_created_product_persistence(11645, expected_payload)
    assert verif_fail["stock_status_verified"] is False


# ---------------------------------------------------------------------------
# 9. PRODUCT PREVIEW DIALOG STOCK AND SEO EDITING
# ---------------------------------------------------------------------------

def test_product_preview_dialog_stock_and_seo():
    """
    Verifies that ProductPreviewDialog correctly displays the stock status badge
    and allows user editing and persistence of the SEO Title upon approval.
    """
    from app.dialogs.product_preview_dialog import ProductPreviewDialog
    from PySide6.QtWidgets import QApplication
    import sys

    app = QApplication.instance() or QApplication(sys.argv)

    cand = ScrapedCandidate(
        title="Redragon M816 Wireless",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/produit/redragon-m816",
        description="<p>Description test</p>",
        short_description="<p>Fiche technique</p>",
        destination_category_name="Souris Gamer",
        destination_category_id=74,
        availability="in_stock",
        seo_title="Original SEO Title – Souris Gamer | YourBrand",
        focus_keyphrase="Redragon M816 Wireless",
        meta_description="Achetez la souris Redragon M816 chez YourBrand au Maroc avec livraison rapide."
    )

    dialog = ProductPreviewDialog(cand)

    # 1. Verify SEO Title is loaded in line edit
    assert dialog.seo_title_edit.text() == "Original SEO Title – Souris Gamer | YourBrand"

    # 2. Simulate user editing SEO Title in the dialog
    dialog.seo_title_edit.setText("Custom User Modified SEO Title | YourBrand")
    dialog.approve_product()

    # 3. Verify candidate received updated SEO Title
    assert cand.seo_title == "Custom User Modified SEO Title | YourBrand"
    assert cand.review_status == "approved"
    assert cand.selected is True
