"""
Dedicated verification test suite for Update Product fixes:
1. Case A: Supplier Out of Stock, WooCommerce In Stock -> synchronizes to outofstock.
2. Case B: Supplier In Stock, WooCommerce Out of Stock -> synchronizes to instock.
3. Case C: Supplier In Stock, WooCommerce On Backorder -> synchronizes to instock.
4. Supplier In Stock + WooCommerce In Stock -> no update required.
5. Price change required, stock status unchanged.
6. Stock status change required, price unchanged.
7. Both price and stock status changes required.
8. Product requiring no update (unchanged).
9. Product with unavailable supplier data (error / needs_review).
10. Failed WooCommerce update handling.
11. Review table formatting and red-highlighting classification.
"""

import pytest
from unittest.mock import MagicMock
from database.models import TrackedProduct
from database.database_manager import DatabaseManager
from core.woo_client import WooCommerceClient
from core.update_engine import UpdateEngine, map_supplier_to_woo_stock, format_stock_display


@pytest.fixture
def mock_db():
    db = MagicMock(spec=DatabaseManager)
    return db


def test_map_supplier_to_woo_stock():
    """Verifies supplier availability string mapping to WooCommerce stock_status."""
    # Explicit In Stock
    assert map_supplier_to_woo_stock("in_stock") == "instock"
    assert map_supplier_to_woo_stock("Disponible") == "instock"
    assert map_supplier_to_woo_stock("En stock") == "instock"
    # Explicit Out of Stock
    assert map_supplier_to_woo_stock("out_of_stock") == "outofstock"
    assert map_supplier_to_woo_stock("Rupture de stock") == "outofstock"
    assert map_supplier_to_woo_stock("épuisé") == "outofstock"
    # Explicit Backorder (excluded from in-stock)
    assert map_supplier_to_woo_stock("on_backorder") == "outofstock"
    assert map_supplier_to_woo_stock("sur_commande") == "outofstock"
    assert map_supplier_to_woo_stock("disponible sur commande") == "outofstock"
    # Unknown / Missing / Unverified must return None (DO NOT assume outofstock!)
    assert map_supplier_to_woo_stock("unknown") is None
    assert map_supplier_to_woo_stock("") is None
    assert map_supplier_to_woo_stock(None) is None


def test_format_stock_display():
    """Verifies human-readable stock formatting for UI review table."""
    assert format_stock_display("instock") == "In stock"
    assert format_stock_display("outofstock") == "Out of stock"
    assert format_stock_display("onbackorder") == "On backorder"
    assert format_stock_display("unknown") == "Unknown"
    assert format_stock_display("") == "-"


def test_case_a_supplier_outofstock_woo_instock(mock_db, monkeypatch):
    """
    Case A:
    Supplier: SupplierA (Rupture de stock / out_of_stock)
    WooCommerce: In stock (instock)
    Result: Must detect stock status change required, propose 'outofstock', and apply update.
    """
    mock_woo = MagicMock(spec=WooCommerceClient)
    mock_woo.is_configured.return_value = True
    # WooCommerce currently has instock
    mock_woo.get_products_batch.return_value = {
        1001: {"id": 1001, "regular_price": "300.00", "stock_status": "instock", "sku": "SKU-A"}
    }
    captured_payload = {}

    def mock_update_price_stock(product_id, new_price, stock_status, user_approved, note):
        nonlocal captured_payload
        captured_payload = {
            "product_id": product_id,
            "new_price": new_price,
            "stock_status": stock_status
        }
        return True, "Updated successfully", {"id": product_id, "stock_status": stock_status, "regular_price": "300.00"}

    mock_woo.update_product_price_and_stock.side_effect = mock_update_price_stock

    engine = UpdateEngine(database_manager=mock_db, woocommerce_client=mock_woo)

    tp = TrackedProduct(
        id=1,
        woo_product_id=1001,
        woo_sku="SKU-A",
        title="Gaming Headset Case A",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/headset-a",
        last_supplier_price=250.0,
        last_pixatech_price=300.0,
        last_availability="in_stock"
    )

    mock_supplier = MagicMock()
    mock_supplier.verify_price_and_stock.return_value = (250.0, "out_of_stock", 200)

    monkeypatch.setattr("core.update_engine.get_supplier", lambda name: mock_supplier)

    # 1. Verification
    results, op_id = engine.verify_tracked_products([tp])
    assert len(results) == 1
    res = results[0]

    assert res["current_woo_stock"] == "instock"
    assert res["supplier_stock"] == "out_of_stock"
    assert res["required_woo_stock"] == "outofstock"
    assert res["stock_change_required"] is True
    assert res["review_status"] == "change_detected"
    assert res["update_reason"] == "Stock status change required"
    assert res["selected"] is True

    # 2. Application
    updated, failed, errors, _ = engine.apply_approved_updates([res], user_approved=True)
    assert updated == 1
    assert failed == 0
    assert captured_payload["product_id"] == 1001
    assert captured_payload["stock_status"] == "outofstock"


def test_case_b_supplier_instock_woo_outofstock(mock_db, monkeypatch):
    """
    Case B:
    Supplier: SupplierA (In stock / in_stock)
    WooCommerce: Out of stock (outofstock)
    Result: Must detect stock status change required, propose 'instock', and apply update.
    """
    mock_woo = MagicMock(spec=WooCommerceClient)
    mock_woo.is_configured.return_value = True
    # WooCommerce currently has outofstock
    mock_woo.get_products_batch.return_value = {
        1002: {"id": 1002, "regular_price": "349.00", "stock_status": "outofstock", "sku": "SKU-B"}
    }
    captured_payload = {}

    def mock_update_price_stock(product_id, new_price, stock_status, user_approved, note):
        nonlocal captured_payload
        captured_payload = {
            "product_id": product_id,
            "new_price": new_price,
            "stock_status": stock_status
        }
        return True, "Updated successfully", {"id": product_id, "stock_status": stock_status, "regular_price": "349.00"}

    mock_woo.update_product_price_and_stock.side_effect = mock_update_price_stock

    engine = UpdateEngine(database_manager=mock_db, woocommerce_client=mock_woo)

    tp = TrackedProduct(
        id=2,
        woo_product_id=1002,
        woo_sku="SKU-B",
        title="Gaming Mouse Case B",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/mouse-b",
        last_supplier_price=299.0,
        last_pixatech_price=349.0,
        last_availability="out_of_stock"
    )

    mock_supplier = MagicMock()
    mock_supplier.verify_price_and_stock.return_value = (299.0, "in_stock", 200)

    monkeypatch.setattr("core.update_engine.get_supplier", lambda name: mock_supplier)

    # 1. Verification
    results, op_id = engine.verify_tracked_products([tp])
    assert len(results) == 1
    res = results[0]

    assert res["current_woo_stock"] == "outofstock"
    assert res["supplier_stock"] == "in_stock"
    assert res["required_woo_stock"] == "instock"
    assert res["stock_change_required"] is True
    assert res["review_status"] == "change_detected"
    assert res["update_reason"] == "Stock status change required"
    assert res["selected"] is True

    # 2. Application
    updated, failed, errors, _ = engine.apply_approved_updates([res], user_approved=True)
    assert updated == 1
    assert failed == 0
    assert captured_payload["product_id"] == 1002
    assert captured_payload["stock_status"] == "instock"


def test_case_c_supplier_instock_woo_onbackorder(mock_db, monkeypatch):
    """
    Case C:
    Supplier: SupplierA (In stock / in_stock)
    WooCommerce: On backorder (onbackorder)
    Result: Must detect stock status change required, propose 'instock', and apply update.
    """
    mock_woo = MagicMock(spec=WooCommerceClient)
    mock_woo.is_configured.return_value = True
    # WooCommerce currently has onbackorder
    mock_woo.get_products_batch.return_value = {
        1003: {"id": 1003, "regular_price": "450.00", "stock_status": "onbackorder", "sku": "SKU-C"}
    }
    captured_payload = {}

    def mock_update_price_stock(product_id, new_price, stock_status, user_approved, note):
        nonlocal captured_payload
        captured_payload = {
            "product_id": product_id,
            "new_price": new_price,
            "stock_status": stock_status
        }
        return True, "Updated successfully", {"id": product_id, "stock_status": stock_status, "regular_price": "450.00"}

    mock_woo.update_product_price_and_stock.side_effect = mock_update_price_stock

    engine = UpdateEngine(database_manager=mock_db, woocommerce_client=mock_woo)

    tp = TrackedProduct(
        id=3,
        woo_product_id=1003,
        woo_sku="SKU-C",
        title="Keyboard Case C",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/kb-c",
        last_supplier_price=399.0,
        last_pixatech_price=450.0,
        last_availability="on_backorder"
    )

    mock_supplier = MagicMock()
    mock_supplier.verify_price_and_stock.return_value = (399.0, "in_stock", 200)

    monkeypatch.setattr("core.update_engine.get_supplier", lambda name: mock_supplier)

    # 1. Verification
    results, op_id = engine.verify_tracked_products([tp])
    assert len(results) == 1
    res = results[0]

    assert res["current_woo_stock"] == "onbackorder"
    assert res["supplier_stock"] == "in_stock"
    assert res["required_woo_stock"] == "instock"
    assert res["stock_change_required"] is True
    assert res["review_status"] == "change_detected"
    assert res["update_reason"] == "Stock status change required"
    assert res["selected"] is True

    # 2. Application
    updated, failed, errors, _ = engine.apply_approved_updates([res], user_approved=True)
    assert updated == 1
    assert failed == 0
    assert captured_payload["product_id"] == 1003
    assert captured_payload["stock_status"] == "instock"


def test_both_price_and_stock_change_required(mock_db, monkeypatch):
    """
    Scenario: Supplier price increased (200 -> 250) AND stock went out of stock.
    Result: Must detect both changes, reason must indicate both, and both are sent in update.
    """
    mock_woo = MagicMock(spec=WooCommerceClient)
    mock_woo.is_configured.return_value = True
    mock_woo.get_products_batch.return_value = {
        1004: {"id": 1004, "regular_price": "250.00", "stock_status": "instock", "sku": "SKU-D"}
    }
    captured_payload = {}

    def mock_update(product_id, new_price, stock_status, user_approved, note):
        nonlocal captured_payload
        captured_payload = {
            "product_id": product_id,
            "new_price": new_price,
            "stock_status": stock_status
        }
        return True, "Updated successfully", {"id": product_id, "stock_status": stock_status, "regular_price": str(new_price)}

    mock_woo.update_product_price_and_stock.side_effect = mock_update

    engine = UpdateEngine(database_manager=mock_db, woocommerce_client=mock_woo)

    tp = TrackedProduct(
        id=4,
        woo_product_id=1004,
        woo_sku="SKU-D",
        title="Mouse Case Both",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/mouse-both",
        supplier_category_url="https://suppliera.example/product-category/peripheriques/souris/",
        pixatech_category_url="https://pixatech.ma/product-category/image-son/peripheriques/souris/",
        last_supplier_price=200.0,
        last_pixatech_price=250.0,
        last_availability="in_stock"
    )

    mock_supplier = MagicMock()
    # Supplier increased price to 250 and went out of stock
    mock_supplier.verify_price_and_stock.return_value = (250.0, "out_of_stock", 200)

    monkeypatch.setattr("core.update_engine.get_supplier", lambda name: mock_supplier)

    results, _ = engine.verify_tracked_products([tp])
    res = results[0]

    assert res["price_change_required"] is True
    assert res["stock_change_required"] is True
    assert res["update_reason"] == "Price and stock status change required"
    assert res["review_status"] == "change_detected"
    assert res["selected"] is True

    updated, failed, _, _ = engine.apply_approved_updates([res], user_approved=True)
    assert updated == 1
    assert captured_payload["new_price"] == 300.0  # 250 + 50 MAD
    assert captured_payload["stock_status"] == "outofstock"


def test_no_update_required(mock_db, monkeypatch):
    """
    Scenario: Supplier price and stock are identical to WooCommerce.
    Result: review_status == 'unchanged', update_reason == 'No update required', selected == False.
    """
    mock_woo = MagicMock(spec=WooCommerceClient)
    mock_woo.is_configured.return_value = True
    mock_woo.get_products_batch.return_value = {
        1005: {"id": 1005, "regular_price": "289.00", "stock_status": "instock", "sku": "SKU-E"}
    }

    engine = UpdateEngine(database_manager=mock_db, woocommerce_client=mock_woo)

    tp = TrackedProduct(
        id=5,
        woo_product_id=1005,
        woo_sku="SKU-E",
        title="Mouse Case Unchanged",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/mouse-unchanged",
        last_supplier_price=239.0,
        last_pixatech_price=289.0,
        last_availability="in_stock"
    )

    mock_supplier = MagicMock()
    mock_supplier.verify_price_and_stock.return_value = (239.0, "in_stock", 200)

    monkeypatch.setattr("core.update_engine.get_supplier", lambda name: mock_supplier)

    results, _ = engine.verify_tracked_products([tp])
    res = results[0]

    assert res["price_change_required"] is False
    assert res["stock_change_required"] is False
    assert res["review_status"] == "unchanged"
    assert res["update_reason"] == "No update required"
    assert res["selected"] is False


def test_supplier_data_unavailable(mock_db, monkeypatch):
    """
    Scenario: Supplier product page returns 404 or extraction failure.
    Result: verification_status == 'unverified', review_status == 'needs_review', update_reason == 'Supplier data unavailable'.
    """
    mock_woo = MagicMock(spec=WooCommerceClient)
    mock_woo.is_configured.return_value = True
    mock_woo.get_products_batch.return_value = {}

    engine = UpdateEngine(database_manager=mock_db, woocommerce_client=mock_woo)

    tp = TrackedProduct(
        id=6,
        woo_product_id=1006,
        woo_sku="SKU-F",
        title="Mouse Case 404",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/mouse-404",
        last_supplier_price=239.0,
        last_pixatech_price=289.0,
        last_availability="in_stock"
    )

    mock_supplier = MagicMock()
    mock_supplier.verify_price_and_stock.return_value = (None, "unknown", 404)

    monkeypatch.setattr("core.update_engine.get_supplier", lambda name: mock_supplier)

    results, _ = engine.verify_tracked_products([tp])
    res = results[0]

    assert res["verification_status"] == "unverified"
    assert res["review_status"] == "needs_review"
    assert res["update_reason"] == "Supplier data unavailable"
    assert res["selected"] is False


def test_failed_woocommerce_update_handling(mock_db):
    """
    Scenario: WooCommerce returns HTTP 500 or network error.
    Result: apply_approved_updates returns failed_count=1, captures error message, does not crash.
    """
    mock_woo = MagicMock(spec=WooCommerceClient)
    mock_woo.is_configured.return_value = True
    mock_woo.update_product_price_and_stock.return_value = (False, "HTTP 500: Internal Server Error", {})

    engine = UpdateEngine(database_manager=mock_db, woocommerce_client=mock_woo)

    tp = TrackedProduct(
        id=7,
        woo_product_id=1007,
        title="Product Fail",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/prod-fail"
    )

    item = {
        "tracked_product": tp,
        "title": tp.title,
        "woo_product_id": 1007,
        "proposed_pixatech_price": 299.0,
        "price_change_required": True,
        "required_woo_stock": "instock",
        "selected": True
    }

    updated, failed, errors, op_id = engine.apply_approved_updates([item], user_approved=True)
    assert updated == 0
    assert failed == 1
    assert len(errors) == 1
    assert "HTTP 500" in errors[0]
    assert item["error_message"] == "HTTP 500: Internal Server Error"


def test_update_page_table_13_columns_and_red_highlighting():
    """
    Verifies that UpdatePage initializes all 13 columns and sets red text/background
    for products requiring updates.
    """
    from app.pages.update_page import UpdatePage
    from PySide6.QtWidgets import QApplication
    from PySide6.QtCore import Qt
    import sys

    app = QApplication.instance() or QApplication(sys.argv)

    page = UpdatePage()
    assert page.table.columnCount() == 13

    # Inject mock verification items
    tp_change = TrackedProduct(id=1, woo_product_id=2001, woo_sku="SKU-CHG", title="Product Requiring Change")
    tp_same = TrackedProduct(id=2, woo_product_id=2002, woo_sku="SKU-OK", title="Product Unchanged")

    page.verified_items = [
        {
            "tracked_product": tp_change,
            "title": tp_change.title,
            "woo_product_id": 2001,
            "woo_sku": "SKU-CHG",
            "supplier_name": "SupplierA",
            "current_woo_price": 200.0,
            "current_supplier_price": 200.0,
            "proposed_pixatech_price": 250.0,
            "current_woo_stock": "instock",
            "supplier_stock": "out_of_stock",
            "required_woo_stock": "outofstock",
            "price_diff": 0.0,
            "price_change_required": True,
            "stock_change_required": True,
            "verification_status": "verified",
            "review_status": "change_detected",
            "update_reason": "Price and stock status change required",
            "selected": True,
            "update_applied": False
        },
        {
            "tracked_product": tp_same,
            "title": tp_same.title,
            "woo_product_id": 2002,
            "woo_sku": "SKU-OK",
            "supplier_name": "SupplierA",
            "current_woo_price": 250.0,
            "current_supplier_price": 200.0,
            "proposed_pixatech_price": 250.0,
            "current_woo_stock": "instock",
            "supplier_stock": "in_stock",
            "required_woo_stock": "instock",
            "price_diff": 0.0,
            "price_change_required": False,
            "stock_change_required": False,
            "verification_status": "verified",
            "review_status": "unchanged",
            "update_reason": "No update required",
            "selected": False,
            "update_applied": False
        }
    ]

    page.populate_table()

    # Row 0: Change Detected -> Must be highlighted in RED
    row0_title = page.table.item(0, 1)
    assert row0_title.text() == "Product Requiring Change"
    assert row0_title.foreground().color().name().lower() == "#dc2626"  # Red
    assert row0_title.font().bold() is True
    # Reason
    row0_reason = page.table.item(0, 12)
    assert row0_reason.text() == "Price and stock status change required"
    assert row0_reason.foreground().color().name().lower() == "#dc2626"
    # Checkbox should be checked
    assert page.table.item(0, 0).checkState() == Qt.Checked

    # Row 1: Unchanged -> Must NOT be highlighted in RED
    row1_title = page.table.item(1, 1)
    assert row1_title.text() == "Product Unchanged"
    assert row1_title.foreground().color().name().lower() != "#dc2626"
    assert row1_title.font().bold() is False
    row1_reason = page.table.item(1, 12)
    assert row1_reason.text() == "No update required"
    # Checkbox should be unchecked
    assert page.table.item(1, 0).checkState() == Qt.Unchecked


def test_unknown_supplier_stock_does_not_modify_woo_stock(mock_db, monkeypatch):
    """
    Critical Safety Test:
    When supplier page returns unknown availability (or request error),
    the application MUST NOT mark WooCommerce product as Out of Stock!
    Existing WooCommerce stock status (e.g. In Stock) must be strictly preserved.
    """
    mock_woo = MagicMock(spec=WooCommerceClient)
    mock_woo.is_configured.return_value = True
    # Product is currently In Stock in WooCommerce
    mock_woo.get_products_batch.return_value = {
        3001: {"id": 3001, "regular_price": "299.00", "stock_status": "instock", "sku": "SKU-UNK"}
    }
    captured_payloads = []

    def mock_update(product_id, new_price, stock_status, user_approved, note):
        captured_payloads.append({
            "product_id": product_id,
            "new_price": new_price,
            "stock_status": stock_status
        })
        return True, "Updated successfully", {"id": product_id, "stock_status": "instock"}

    mock_woo.update_product_price_and_stock.side_effect = mock_update

    engine = UpdateEngine(database_manager=mock_db, woocommerce_client=mock_woo)

    tp = TrackedProduct(
        id=10,
        woo_product_id=3001,
        woo_sku="SKU-UNK",
        title="Product with Unknown Stock",
        supplier_name="SupplierA",
        supplier_product_url="https://suppliera.example/unknown-stock",
        last_supplier_price=200.0,
        last_pixatech_price=299.0,
        last_availability="in_stock"
    )

    # Supplier returns price 200.0, but stock is 'unknown'
    mock_supplier = MagicMock()
    mock_supplier.verify_price_and_stock.return_value = (200.0, "unknown", 200)
    monkeypatch.setattr("core.update_engine.get_supplier", lambda name: mock_supplier)

    results, _ = engine.verify_tracked_products([tp])
    res = results[0]

    # 1. Must be flagged as unverified / needs_review with reason 'Supplier data unavailable'
    assert res["verification_status"] == "unverified"
    assert res["review_status"] == "needs_review"
    assert res["update_reason"] == "Supplier data unavailable"
    # 2. Must NOT propose outofstock!
    assert res["required_woo_stock"] is None
    # 3. Must NOT mark stock change required!
    assert res["stock_change_required"] is False
    # 4. Must NOT be auto-selected for update
    assert res["selected"] is False

    # 5. If user manually forces price update only, stock_status must NOT be sent or changed
    res["selected"] = True
    engine.apply_approved_updates([res], user_approved=True)

    assert len(captured_payloads) == 1
    # stock_status sent to update_product_price_and_stock MUST be None
    assert captured_payloads[0]["stock_status"] is None


def test_preserve_manage_stock_setting(monkeypatch):
    """
    Critical Inventory Setting Test:
    Verifies that update_product_price_and_stock() does NOT silently disable
    manage_stock by injecting 'manage_stock: false' into the WooCommerce update payload.
    Existing manage_stock settings (True or False) must be preserved.
    """
    client = WooCommerceClient("https://pixatech.ma", "ck_test", "cs_test")
    captured_json = None

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "id": 4001,
        "regular_price": "299.00",
        "stock_status": "instock",
        "manage_stock": True  # Store has manage_stock enabled on this product
    }

    def mock_put(url, auth, json, verify, timeout):
        nonlocal captured_json
        captured_json = json
        return mock_resp

    monkeypatch.setattr(client.session, "put", mock_put)

    # 1. Update price and stock without specifying manage_stock (default)
    success, msg, data = client.update_product_price_and_stock(
        product_id=4001,
        new_price=299.0,
        stock_status="instock",
        user_approved=True
    )

    assert success is True
    # 'manage_stock' must NOT be in the payload!
    assert "manage_stock" not in captured_json
    assert captured_json["regular_price"] == "299.00"
    assert captured_json["stock_status"] == "instock"

    # 2. If manage_stock is explicitly provided, only then should it be in payload
    client.update_product_price_and_stock(
        product_id=4001,
        stock_status="outofstock",
        manage_stock=True,
        user_approved=True
    )
    assert "manage_stock" in captured_json
    assert captured_json["manage_stock"] is True

