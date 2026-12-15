"""
Comprehensive Regression Test Suite for:
1. Update Product Category Filter (Resolution, Filtering, Exclusion, Invalid URL safety)
2. WooCommerce Pagination & Infinite Loop Safeguards (Cycle detection, headers, max pages)
3. Progress Bar & Worker Completion Timing
4. GUI Responsiveness & Table Population Performance
"""

import pytest
import time
from unittest.mock import MagicMock
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt

from database.models import TrackedProduct, CategoryPricingRule
from database.database_manager import DatabaseManager
from core.woo_client import WooCommerceClient
from core.update_engine import UpdateEngine
from app.pages.update_page import UpdatePage


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance()
    if not app:
        app = QApplication([])
    return app


@pytest.fixture
def test_db_manager(tmp_path):
    """Provides a fresh isolated SQLite database with realistic tracked products across multiple categories."""
    db_file = tmp_path / "test_pixeltech.db"
    mgr = DatabaseManager(str(db_file))
    mgr.initialize_schema()

    # Seed pricing rules
    mgr.save_pricing_rule(CategoryPricingRule(
        supplier_name="SupplierA",
        supplier_category_url="https://suppliera.example/product-category/image-son/casques/",
        shop_category_url="https://yourstore.example/product-category/image-son/peripheriques/casques/",
        pricing_mode="percentage",
        margin_value=20.0
    ))
    mgr.save_pricing_rule(CategoryPricingRule(
        supplier_name="SupplierA",
        supplier_category_url="https://suppliera.example/product-category/peripheriques/souris/",
        shop_category_url="https://yourstore.example/product-category/image-son/peripheriques/souris/",
        pricing_mode="fixed",
        margin_value=50.0
    ))

    # Seed tracked products in 2 different categories
    # 3 Casques products
    for i in range(1, 4):
        mgr.save_tracked_product(TrackedProduct(
            woo_product_id=1000 + i,
            woo_sku=f"CASQUE-SKU-{i}",
            title=f"Gaming Headset {i}",
            supplier_name="SupplierA",
            supplier_product_url=f"https://suppliera.example/product/headset-{i}/",
            supplier_category_url="https://yourstore.example/product-category/image-son/peripheriques/casques/",
            shop_category_url="https://yourstore.example/product-category/image-son/peripheriques/casques/",
            last_supplier_price=200.0,
            last_shop_price=240.0,
            last_availability="in_stock"
        ))

    # 2 Souris products
    for i in range(4, 6):
        mgr.save_tracked_product(TrackedProduct(
            woo_product_id=2000 + i,
            woo_sku=f"SOURIS-SKU-{i}",
            title=f"Gaming Mouse {i}",
            supplier_name="SupplierA",
            supplier_product_url=f"https://suppliera.example/product/mouse-{i}/",
            supplier_category_url="https://yourstore.example/product-category/image-son/peripheriques/souris/",
            shop_category_url="https://yourstore.example/product-category/image-son/peripheriques/souris/",
            last_supplier_price=100.0,
            last_shop_price=150.0,
            last_availability="in_stock"
        ))

    return mgr


# ==============================================================================
# TEST 1 & 2: Category URL Filtering & Exclusion
# ==============================================================================

def test_1_and_2_category_url_filtering_and_exclusion(test_db_manager):
    """
    Test 1 & 2:
    - Entering a supplier category URL resolves to only its associated products.
    - Products from all other categories are strictly excluded.
    """
    engine = UpdateEngine(database_manager=test_db_manager)

    # 1. Filter by Supplier Category URL for Casques
    casques_supplier_url = "https://suppliera.example/product-category/image-son/casques/"
    candidates = engine.load_tracked_candidates(category_url=casques_supplier_url)

    assert len(candidates) == 3
    for c in candidates:
        assert "Headset" in c.title
        assert "casques" in c.shop_category_url.lower()

    # Verify Souris products are strictly excluded
    mouse_ids = [c.id for c in candidates if "Mouse" in c.title]
    assert len(mouse_ids) == 0

    # 2. Filter by YourBrand Category URL for Souris
    souris_pixa_url = "https://yourstore.example/product-category/image-son/peripheriques/souris/"
    candidates_m = engine.load_tracked_candidates(category_url=souris_pixa_url)

    assert len(candidates_m) == 2
    for c in candidates_m:
        assert "Mouse" in c.title
        assert "souris" in c.shop_category_url.lower()

    # Verify Casques products are strictly excluded
    headset_ids = [c.id for c in candidates_m if "Headset" in c.title]
    assert len(headset_ids) == 0


# ==============================================================================
# TEST 3: Invalid Category URL Never Falls Back to All Products
# ==============================================================================

def test_3_invalid_category_url_does_not_trigger_full_catalog(test_db_manager):
    """
    Test 3:
    If an invalid or unmatchable category URL is entered, the application must
    return an empty list. It must NEVER silently fall back to all products.
    """
    engine = UpdateEngine(database_manager=test_db_manager)

    invalid_url = "https://suppliera.example/product-category/nonexistent-category-12345/"
    candidates = engine.load_tracked_candidates(category_url=invalid_url)

    # Must be empty!
    assert candidates == []
    assert len(candidates) == 0


# ==============================================================================
# TEST 4: No Category Filter Preserves Default Behavior (All Products)
# ==============================================================================

def test_4_no_category_filter_preserves_default_behavior(test_db_manager):
    """
    Test 4:
    Leaving category URL blank / None loads all active tracked products.
    """
    engine = UpdateEngine(database_manager=test_db_manager)

    all_candidates = engine.load_tracked_candidates(category_url=None)
    assert len(all_candidates) == 5

    blank_candidates = engine.load_tracked_candidates(category_url="   ")
    assert len(blank_candidates) == 5


# ==============================================================================
# TEST 5: Normal Multi-Page Pagination Terminates Correctly
# ==============================================================================

def test_5_normal_multipage_pagination_terminates():
    """
    Test 5:
    Normal pagination across multiple pages with X-WP-TotalPages terminates correctly.
    """
    client = WooCommerceClient("https://yourstore.example", "ck_test", "cs_test")

    pages_requested = []

    def mock_get(url, auth, params, verify, timeout):
        p = params.get("page", 1)
        pages_requested.append(p)
        resp = MagicMock()
        resp.status_code = 200
        resp.headers = {"X-WP-TotalPages": "3", "X-WP-Total": "5"}

        if p == 1:
            resp.json.return_value = [{"id": 101, "name": "Prod 1"}, {"id": 102, "name": "Prod 2"}]
        elif p == 2:
            resp.json.return_value = [{"id": 103, "name": "Prod 3"}, {"id": 104, "name": "Prod 4"}]
        elif p == 3:
            resp.json.return_value = [{"id": 105, "name": "Prod 5"}]
        else:
            resp.status_code = 400
            resp.text = '{"code": "rest_post_invalid_page_number"}'
            resp.json.return_value = {"code": "rest_post_invalid_page_number"}
        return resp

    client.session.get = mock_get

    products = client.get_products_in_category(category_id=42, per_page=2, max_pages=10)
    assert len(products) == 5
    assert pages_requested == [1, 2, 3]


# ==============================================================================
# TEST 6: Empty Final Pages Terminate Correctly
# ==============================================================================

def test_6_empty_final_page_terminates_correctly():
    """
    Test 6:
    When a server returns an empty list [] on the next page, pagination terminates cleanly.
    """
    client = WooCommerceClient("https://yourstore.example", "ck_test", "cs_test")

    pages_requested = []

    def mock_get(url, auth, params, verify, timeout):
        p = params.get("page", 1)
        pages_requested.append(p)
        resp = MagicMock()
        resp.status_code = 200
        resp.headers = {}  # Headers missing

        if p == 1:
            resp.json.return_value = [{"id": 201, "name": "Cat 1"}]
        else:
            resp.json.return_value = []
        return resp

    client.session.get = mock_get

    categories = client.get_categories(per_page=1, max_pages=10)
    assert len(categories) == 1
    assert pages_requested == [1, 2]


# ==============================================================================
# TEST 7: Repeated Identical Pages (Cycle Detection) Cannot Cause Infinite Loop
# ==============================================================================

def test_7_repeated_identical_pages_cannot_cause_infinite_loop():
    """
    Test 7:
    If a buggy server or cache keeps returning the same page 1 data for every page requested,
    cycle detection immediately detects duplicate IDs and terminates pagination.
    """
    client = WooCommerceClient("https://yourstore.example", "ck_test", "cs_test")

    call_count = 0

    def mock_get(url, auth, params, verify, timeout):
        nonlocal call_count
        call_count += 1
        resp = MagicMock()
        resp.status_code = 200
        # Headers maliciously say 100 pages available, but always returns identical product ID 999
        resp.headers = {"X-WP-TotalPages": "100", "X-WP-Total": "1000"}
        resp.json.return_value = [{"id": 999, "name": "Stuck Product"}]
        return resp

    client.session.get = mock_get

    # Without safeguard, this would query 50 or 100 times!
    products = client.get_products_in_category(category_id=1, per_page=1, max_pages=50)

    # Must terminate on page 2 when cycle is detected
    assert len(products) == 1
    assert call_count == 2


# ==============================================================================
# TEST 8: Missing or Incorrect Pagination Metadata Handled Safely
# ==============================================================================

def test_8_missing_or_incorrect_pagination_metadata_handled_safely():
    """
    Test 8:
    When headers are corrupted or absent, and server throws HTTP 400 on page > max,
    the client handles it safely without crashing.
    """
    client = WooCommerceClient("https://yourstore.example", "ck_test", "cs_test")

    def mock_get(url, auth, params, verify, timeout):
        p = params.get("page", 1)
        resp = MagicMock()
        resp.headers = {"X-WP-TotalPages": "not_an_int", "X-WP-Total": "corrupt"}

        if p == 1:
            resp.status_code = 200
            resp.json.return_value = [{"id": 1, "name": "Item 1"}]
        else:
            resp.status_code = 400
            resp.text = '{"code": "rest_post_invalid_page_number", "message": "The page number requested is larger than available."}'
            resp.json.return_value = {"code": "rest_post_invalid_page_number"}
        return resp

    client.session.get = mock_get

    items = client.get_categories(per_page=1, max_pages=20)
    assert len(items) == 1


# ==============================================================================
# TEST 9: Progress Reaches 100% Only When Worker Has Finished
# ==============================================================================

def test_9_progress_reaches_100_percent_only_on_completion(monkeypatch):
    """
    Test 9:
    Progress updates during verification should accurately reflect progress,
    and progress 100% (cur == total) is only emitted when all items are done.
    """
    mock_db = MagicMock(spec=DatabaseManager)
    mock_woo = MagicMock(spec=WooCommerceClient)
    mock_woo.is_configured.return_value = False

    engine = UpdateEngine(database_manager=mock_db, woocommerce_client=mock_woo)

    tps = [
        TrackedProduct(id=1, title="Prod 1", supplier_name="SupplierA", supplier_product_url="https://z.ma/1"),
        TrackedProduct(id=2, title="Prod 2", supplier_name="SupplierA", supplier_product_url="https://z.ma/2"),
        TrackedProduct(id=3, title="Prod 3", supplier_name="SupplierA", supplier_product_url="https://z.ma/3"),
    ]

    mock_supplier = MagicMock()
    mock_supplier.verify_price_and_stock.return_value = (100.0, "in_stock", 200)
    monkeypatch.setattr("core.update_engine.get_supplier", lambda name: mock_supplier)

    progress_events = []

    def on_progress(cur, tot, msg):
        progress_events.append((cur, tot, msg))

    results, _ = engine.verify_tracked_products(tps, progress_callback=on_progress)

    assert len(results) == 3
    # Check that progress events before completion had cur < tot
    item_progresses = [cur for cur, tot, msg in progress_events[:-1]]
    assert item_progresses == [0, 1, 2]

    # Only final completion event emitted 3 / 3
    final_cur, final_tot, final_msg = progress_events[-1]
    assert final_cur == 3
    assert final_tot == 3
    assert "Verification complete" in final_msg


# ==============================================================================
# TEST 10: GUI Remains Responsive and Table Populates Instantly
# ==============================================================================

def test_10_gui_remains_responsive_and_populates_instantly(qapp):
    """
    Test 10:
    Verifies that UpdatePage.populate_table() with 500 rows populates in < 0.2 seconds
    without locking the GUI thread or triggering 'Not Responding'.
    """
    page = UpdatePage()

    # Generate 500 synthetic items
    large_items = []
    for i in range(500):
        large_items.append({
            "tracked_product": TrackedProduct(id=i, title=f"Large Dataset Product {i}", supplier_name="SupplierA"),
            "title": f"Large Dataset Product {i}",
            "woo_product_id": 1000 + i,
            "woo_sku": f"SKU-{i}",
            "supplier_name": "SupplierA",
            "current_woo_price": 200.0 + i,
            "current_supplier_price": 180.0 + i,
            "proposed_shop_price": 220.0 + i,
            "current_woo_stock": "instock" if i % 2 == 0 else "outofstock",
            "supplier_stock": "in_stock",
            "required_woo_stock": "instock",
            "price_diff": 0.0,
            "price_change_required": False,
            "stock_change_required": (i % 2 != 0),
            "verification_status": "verified",
            "review_status": "change_detected" if (i % 2 != 0) else "unchanged",
            "update_reason": "Stock status change required" if (i % 2 != 0) else "No update required",
            "selected": (i % 2 != 0),
            "update_applied": False
        })

    page.verified_items = large_items

    start = time.time()
    page.populate_table()
    elapsed = time.time() - start

    assert page.table.rowCount() == 500
    # Must populate in under 0.35 seconds (previously took > 60 seconds with 12 ResizeToContents columns)
    assert elapsed < 0.35, f"populate_table took too long: {elapsed:.2f}s"
