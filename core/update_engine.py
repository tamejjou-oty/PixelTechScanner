"""
Update Engine for PixelTech Scanner.
Dedicated, independent workflow for monitoring existing tracked products, verifying
supplier prices and stock, calculating diffs, and applying user-approved price and stock updates.
Never imports new products or deletes products.
"""

import json
from typing import List, Dict, Any, Optional, Tuple, Callable
from datetime import datetime

from database.models import TrackedProduct, PriceStockHistory, OperationLog, ReviewQueueItem
from database.database_manager import db_manager
from suppliers import get_supplier
from core.pricing_engine import pricing_engine
from core.woo_client import woo_client
from core.logging_manager import logger, generate_operation_id


def map_supplier_to_woo_stock(availability: Optional[str]) -> Optional[str]:
    """
    Maps supplier availability status to WooCommerce stock_status.
    - Explicit In stock / Disponible -> 'instock'
    - Explicit Rupture de stock / Out of stock -> 'outofstock'
    - Explicit Disponible sur commande / on_backorder -> 'outofstock' (excluded from in_stock)
    - Unknown / missing / None / unverified -> None
      (Never assume outofstock; do NOT modify WooCommerce stock when supplier status is unknown)
    """
    if not availability:
        return None
    avail = availability.lower().strip()
    if any(k in avail for k in ["sur commande", "sur-commande", "sur_commande", "on_backorder", "onbackorder"]):
        return "outofstock"
    elif any(k in avail for k in ["out_of_stock", "outofstock", "rupture", "épuisé", "indisponible", "hors stock"]):
        return "outofstock"
    elif any(k in avail for k in ["in_stock", "instock", "en stock", "disponible"]):
        return "instock"
    else:
        # Unknown, ambiguous, or unparseable: return None so WooCommerce stock is NOT modified
        return None


def format_stock_display(status: Optional[str]) -> str:
    """Formats stock status for clean display in UI tables."""
    s = (status or "").lower().strip()
    if not s:
        return "-"
    elif s in ["instock", "in_stock", "en stock", "disponible"]:
        return "In stock"
    elif s in ["outofstock", "out_of_stock", "rupture", "épuisé"]:
        return "Out of stock"
    elif s in ["onbackorder", "on_backorder", "sur commande", "disponible sur commande"]:
        return "On backorder"
    elif s == "unknown":
        return "Unknown"
    return s.title()


class UpdateEngine:
    """Orchestrates the entire Update Products monitoring and verification workflow."""

    def __init__(self, database_manager=None, woocommerce_client=None):
        self.db = database_manager or db_manager
        self.woo = woocommerce_client or woo_client
        self.pricing = pricing_engine

    def resolve_category_urls(
        self,
        category_input: str,
        supplier_name: Optional[str] = None
    ) -> List[str]:
        """
        Resolves a category filter input (supplier category URL, Pixatech category URL,
        subpath, or slug) to a list of matching category URLs.
        Uses existing pricing_rules mappings and tracked_products metadata.
        Returns a list of matching URLs, or an empty list if unmatched.
        """
        if not category_input or not category_input.strip():
            return []

        clean_input = category_input.strip().lower().rstrip("/")
        slug = clean_input.split("/")[-1] if clean_input else ""
        matched_urls = set()

        # 1. Check pricing rules mappings (e.g. SupplierA supplier URL -> Pixatech URL)
        try:
            rules = self.db.list_pricing_rules()
            for r in rules:
                if supplier_name and r.supplier_name and r.supplier_name.lower() != supplier_name.lower():
                    continue
                s_url = (r.supplier_category_url or "").strip().lower().rstrip("/")
                p_url = (r.pixatech_category_url or "").strip().lower().rstrip("/")

                is_match = False
                if clean_input in (s_url, p_url):
                    is_match = True
                elif slug and len(slug) >= 3 and (s_url.split("/")[-1] == slug or p_url.split("/")[-1] == slug):
                    is_match = True
                elif len(clean_input) > 8 and (clean_input in s_url or clean_input in p_url):
                    is_match = True

                if is_match:
                    if r.supplier_category_url:
                        matched_urls.add(r.supplier_category_url)
                        matched_urls.add(r.supplier_category_url.rstrip("/") + "/")
                        matched_urls.add(r.supplier_category_url.rstrip("/"))
                    if r.pixatech_category_url:
                        matched_urls.add(r.pixatech_category_url)
                        matched_urls.add(r.pixatech_category_url.rstrip("/") + "/")
                        matched_urls.add(r.pixatech_category_url.rstrip("/"))
        except Exception as e:
            logger.warning(f"[UpdateEngine] Error checking pricing rules for category resolution: {e}")

        # 2. Check tracked_products distinct categories
        try:
            with self.db.get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT DISTINCT supplier_category_url, pixatech_category_url FROM tracked_products")
                for row in cursor.fetchall():
                    s_cat = row["supplier_category_url"] or ""
                    p_cat = row["pixatech_category_url"] or ""
                    s_norm = s_cat.strip().lower().rstrip("/")
                    p_norm = p_cat.strip().lower().rstrip("/")

                    is_match = False
                    if clean_input in (s_norm, p_norm):
                        is_match = True
                    elif slug and len(slug) >= 3 and (s_norm.split("/")[-1] == slug or p_norm.split("/")[-1] == slug):
                        is_match = True
                    elif len(clean_input) > 8 and (clean_input in s_norm or clean_input in p_norm):
                        is_match = True

                    if is_match:
                        if s_cat:
                            matched_urls.add(s_cat)
                            matched_urls.add(s_cat.rstrip("/") + "/")
                            matched_urls.add(s_cat.rstrip("/"))
                        if p_cat:
                            matched_urls.add(p_cat)
                            matched_urls.add(p_cat.rstrip("/") + "/")
                            matched_urls.add(p_cat.rstrip("/"))
        except Exception as e:
            logger.warning(f"[UpdateEngine] Error checking tracked_products for category resolution: {e}")

        # If clean_input is an absolute URL itself, include it and its slash variants
        if clean_input.startswith("http://") or clean_input.startswith("https://"):
            matched_urls.add(category_input.strip())
            matched_urls.add(category_input.strip().rstrip("/") + "/")
            matched_urls.add(category_input.strip().rstrip("/"))

        return list(matched_urls)

    def load_tracked_candidates(
        self,
        supplier_name: Optional[str] = None,
        category_url: Optional[str] = None
    ) -> List[TrackedProduct]:
        """
        Loads tracked products from SQLite matching the supplier and category.
        If category_url is specified:
        - Resolves the category URL using pricing rules and tracked products.
        - Returns ONLY products belonging to the matched category.
        - If category_url is invalid or cannot be matched, returns an empty list.
          NEVER silently falls back to all products!
        - If category_url is None or empty, returns all active products.
        """
        if category_url and category_url.strip():
            matched_urls = self.resolve_category_urls(category_url.strip(), supplier_name=supplier_name)
            if not matched_urls:
                logger.warning(f"[UpdateEngine] Category filter '{category_url}' could not be matched. Returning 0 candidates.")
                return []
            candidates = self.db.list_tracked_products(
                supplier_name=supplier_name,
                category_urls=matched_urls,
                status="active"
            )
            logger.info(f"[UpdateEngine] Filtered tracked candidates by '{category_url}': found {len(candidates)} products.")
            return candidates
        else:
            candidates = self.db.list_tracked_products(
                supplier_name=supplier_name,
                category_url=None,
                status="active"
            )
            logger.info(f"[UpdateEngine] Loaded all tracked candidates (no category filter): {len(candidates)} products.")
            return candidates

    def verify_tracked_products(
        self,
        tracked_products: List[TrackedProduct],
        progress_callback: Optional[Callable[[int, int, str], None]] = None
    ) -> Tuple[List[Dict[str, Any]], str]:
        """
        Visits the supplier product pages for each tracked product,
        retrieves live WooCommerce status, verifies current supplier price and stock,
        and calculates price/stock differences.
        """
        op_id = generate_operation_id("update_scan")
        logger.info(f"[{op_id}] Starting verification of {len(tracked_products)} tracked products...")

        self.db.create_operation_log(OperationLog(
            operation_id=op_id,
            operation_type="update_scan",
            status="in_progress"
        ))

        total = len(tracked_products)
        if total == 0:
            logger.info(f"[{op_id}] No products to verify.")
            self.db.update_operation_log(
                op_id=op_id,
                items_processed=0,
                items_succeeded=0,
                items_failed=0,
                status="completed"
            )
            return [], op_id

        # 1. Fetch live WooCommerce data in batches if configured
        woo_products_map: Dict[int, Dict[str, Any]] = {}
        if self.woo.is_configured() and hasattr(self.woo, "get_products_batch"):
            woo_ids = [tp.woo_product_id for tp in tracked_products if tp.woo_product_id]
            if woo_ids:
                try:
                    batch_res = self.woo.get_products_batch(woo_ids)
                    if isinstance(batch_res, dict):
                        woo_products_map = batch_res
                except Exception as e:
                    logger.warning(f"[{op_id}] Could not fetch batch WooCommerce data: {e}")

        update_results: List[Dict[str, Any]] = []

        for idx, tp in enumerate(tracked_products, 1):
            if progress_callback:
                progress_callback(idx - 1, total, f"Verifying ({idx}/{total}): {tp.title[:35]}...")

            # Current WooCommerce state (Live from store if available, else SQLite fallback)
            woo_data = woo_products_map.get(tp.woo_product_id) if tp.woo_product_id else None
            if woo_data:
                current_woo_price = float(woo_data.get("regular_price") or woo_data.get("price") or 0.0)
                current_woo_stock = woo_data.get("stock_status", "unknown")
                woo_sku = woo_data.get("sku") or tp.woo_sku or ""
            else:
                current_woo_price = tp.last_pixatech_price or 0.0
                current_woo_stock = map_supplier_to_woo_stock(tp.last_availability)
                woo_sku = tp.woo_sku or ""

            supplier = get_supplier(tp.supplier_name)
            if not supplier:
                logger.warning(f"[{op_id}] Unknown supplier '{tp.supplier_name}' for tracked ID #{tp.id}")
                update_results.append({
                    "tracked_product": tp,
                    "title": tp.title,
                    "woo_product_id": tp.woo_product_id,
                    "woo_sku": woo_sku,
                    "supplier_name": tp.supplier_name,
                    "current_woo_price": current_woo_price,
                    "previous_pixatech_price": tp.last_pixatech_price or current_woo_price,
                    "current_supplier_price": None,
                    "previous_supplier_price": tp.last_supplier_price,
                    "proposed_pixatech_price": None,
                    "current_woo_stock": current_woo_stock,
                    "supplier_stock": "unknown",
                    "required_woo_stock": None,
                    "previous_availability": tp.last_availability,
                    "price_diff": 0.0,
                    "price_change_required": False,
                    "stock_change_required": False,
                    "stock_changed": False,
                    "verification_status": "error",
                    "review_status": "needs_review",
                    "update_reason": "Supplier data unavailable",
                    "selected": False,
                    "price_rule_desc": None,
                    "http_status": 0,
                    "error_message": f"Supplier adapter '{tp.supplier_name}' not found.",
                    "update_applied": False
                })
                continue

            # Visit supplier product page
            curr_sup_price, curr_avail, status_code = supplier.verify_price_and_stock(tp.supplier_product_url)
            required_woo_stock = map_supplier_to_woo_stock(curr_avail)

            # Determine Verification Status & Diffs
            if status_code != 200 or curr_sup_price is None or curr_avail == "unknown":
                verif_status = "unverified"
                review_status = "needs_review"
                proposed_price = None
                price_diff = 0.0
                price_change_required = False
                stock_change_required = False
                required_woo_stock = None
                rule_desc = None
                update_reason = "Supplier data unavailable"
                err_msg = f"HTTP {status_code}" if status_code != 200 else "Supplier page missing price or stock"
            else:
                verif_status = "verified"
                err_msg = ""
                # Calculate proposed price via pricing engine
                proposed_price, rule_desc, _ = self.pricing.calculate_price(
                    supplier_price=curr_sup_price,
                    supplier_name=tp.supplier_name,
                    supplier_category_url=tp.supplier_category_url,
                    pixatech_category_url=tp.pixatech_category_url
                )

                # 1. Price diff calculations (supplier price diff and woo price diff)
                old_sup_price = tp.last_supplier_price or 0.0
                price_diff = round(curr_sup_price - old_sup_price, 2) if old_sup_price > 0 else 0.0

                woo_price_diff = 0.0
                if proposed_price is not None and proposed_price > 0 and current_woo_price > 0:
                    woo_price_diff = round(proposed_price - current_woo_price, 2)

                price_change_required = (abs(price_diff) > 0.01) or (abs(woo_price_diff) > 0.01)

                # 2. Stock status change calculation:
                # Does current WooCommerce stock status differ from required supplier-derived stock?
                # Only check if required_woo_stock is explicitly verified (never assume out of stock on unknown)
                if required_woo_stock is not None:
                    stock_change_required = (current_woo_stock != required_woo_stock)
                else:
                    stock_change_required = False

                # 3. Categorize update reason and review status
                if price_change_required and stock_change_required:
                    review_status = "change_detected"
                    update_reason = "Price and stock status change required"
                elif price_change_required:
                    review_status = "change_detected"
                    update_reason = "Price change required"
                elif stock_change_required:
                    review_status = "change_detected"
                    update_reason = "Stock status change required"
                else:
                    review_status = "unchanged"
                    update_reason = "No update required"

            item_result = {
                "tracked_product": tp,
                "title": tp.title,
                "woo_product_id": tp.woo_product_id,
                "woo_sku": woo_sku,
                "supplier_name": tp.supplier_name,
                "current_woo_price": current_woo_price,
                "previous_pixatech_price": tp.last_pixatech_price or current_woo_price,
                "current_supplier_price": curr_sup_price,
                "previous_supplier_price": tp.last_supplier_price,
                "proposed_pixatech_price": proposed_price,
                "current_woo_stock": current_woo_stock,
                "supplier_stock": curr_avail,
                "required_woo_stock": required_woo_stock,
                "previous_availability": tp.last_availability,
                "price_diff": price_diff,
                "price_change_required": price_change_required,
                "stock_change_required": stock_change_required,
                "stock_changed": stock_change_required,
                "verification_status": verif_status,
                "review_status": review_status,
                "update_reason": update_reason,
                "selected": True if (review_status == "change_detected") else False,
                "price_rule_desc": rule_desc,
                "http_status": status_code,
                "error_message": err_msg,
                "update_applied": False
            }

            update_results.append(item_result)

        # Update operation log
        self.db.update_operation_log(
            op_id=op_id,
            items_processed=total,
            items_succeeded=len([r for r in update_results if r["verification_status"] == "verified"]),
            items_failed=len([r for r in update_results if r["verification_status"] != "verified"]),
            status="completed"
        )

        logger.info(f"[{op_id}] Finished verification of {len(update_results)} products.")
        if progress_callback:
            progress_callback(total, total, f"Verification complete. Processed {total} products.")
        return update_results, op_id

    def apply_approved_updates(
        self,
        approved_items: List[Dict[str, Any]],
        user_approved: bool = False,
        progress_callback: Optional[Callable[[int, int, str], None]] = None
    ) -> Tuple[int, int, List[str], str]:
        """
        Sends approved price and/or stock updates to WooCommerce and records snapshots in SQLite.
        Strictly requires user_approved=True.
        Supports:
        - Price change only
        - Stock status change only
        - Both price and stock status change
        """
        op_id = generate_operation_id("woo_update")
        logger.info(f"[{op_id}] Applying updates for {len(approved_items)} items (user_approved={user_approved})")

        if not user_approved:
            err = "Update operation aborted: User approval was not provided."
            logger.warning(f"[{op_id}] {err}")
            return 0, 0, [err], op_id

        self.db.create_operation_log(OperationLog(
            operation_id=op_id,
            operation_type="woo_update",
            status="in_progress"
        ))

        updated_count = 0
        failed_count = 0
        error_logs: List[str] = []

        total = len(approved_items)
        now_iso = datetime.now().isoformat()

        for idx, item in enumerate(approved_items, 1):
            tp: TrackedProduct = item["tracked_product"]
            woo_id = item.get("woo_product_id") or tp.woo_product_id

            if progress_callback:
                progress_callback(idx, total, f"Updating WooCommerce #{woo_id}: {item['title'][:35]}...")

            if not woo_id:
                failed_count += 1
                msg = f"Cannot update product '{item['title']}': Missing WooCommerce Product ID."
                error_logs.append(msg)
                item["error_message"] = msg
                continue

            # Determine price to update:
            # Send proposed price if price change is required or proposed price exists
            price_to_send = None
            if item.get("price_change_required") and item.get("proposed_pixatech_price"):
                price_to_send = item["proposed_pixatech_price"]
            elif item.get("proposed_pixatech_price") and item.get("proposed_pixatech_price") > 0:
                price_to_send = item["proposed_pixatech_price"]

            # Required WooCommerce stock status (strictly mapped: instock or outofstock)
            stock_to_send = item.get("required_woo_stock") or map_supplier_to_woo_stock(item.get("supplier_stock"))

            # Send update to WooCommerce via update_product_price_and_stock
            if hasattr(self.woo, "update_product_price_and_stock"):
                res = self.woo.update_product_price_and_stock(
                    product_id=woo_id,
                    new_price=price_to_send,
                    stock_status=stock_to_send,
                    user_approved=True,
                    note=f"Update operation {op_id}"
                )
                if isinstance(res, tuple):
                    if len(res) >= 3:
                        success, msg, resp_data = res[0], res[1], res[2]
                    elif len(res) == 2:
                        success, msg = res[0], res[1]
                        resp_data = {}
                    else:
                        success = bool(res[0])
                        msg = ""
                        resp_data = {}
                else:
                    success = bool(res)
                    msg = ""
                    resp_data = {}
            else:
                # Fallback for standard price updater
                res = self.woo.update_product_price(
                    product_id=woo_id,
                    new_price=price_to_send or 0.0,
                    user_approved=True,
                    note=f"Update operation {op_id}"
                )
                if isinstance(res, tuple) and len(res) >= 2:
                    success, msg = res[0], res[1]
                else:
                    success = bool(res)
                    msg = ""
                resp_data = {}

            if success:
                updated_count += 1
                # Update SQLite Tracked Product
                if item.get("current_supplier_price") is not None:
                    tp.last_supplier_price = item["current_supplier_price"]
                if price_to_send is not None:
                    tp.last_pixatech_price = price_to_send
                if item.get("supplier_stock"):
                    tp.last_availability = item["supplier_stock"]
                tp.last_scan_date = now_iso
                self.db.save_tracked_product(tp)

                # Record Snapshot History
                self.db.add_price_stock_history(PriceStockHistory(
                    tracked_product_id=tp.id,
                    supplier_price=item.get("current_supplier_price"),
                    pixatech_price=price_to_send or item.get("current_woo_price"),
                    proposed_pixatech_price=item.get("proposed_pixatech_price"),
                    availability=item.get("supplier_stock"),
                    verification_timestamp=now_iso,
                    supplier_page_status=item.get("http_status", 200),
                    scan_result="updated",
                    price_rule_used=item.get("price_rule_desc"),
                    operation_id=op_id
                ))

                # Update live item state so UI updates immediately
                item["update_applied"] = True
                item["current_woo_stock"] = stock_to_send
                if price_to_send is not None:
                    item["current_woo_price"] = price_to_send
                item["price_change_required"] = False
                item["stock_change_required"] = False
                item["review_status"] = "unchanged"
                item["update_reason"] = "Updated successfully"
                item["selected"] = False

            else:
                failed_count += 1
                error_logs.append(f"Failed to update #{woo_id}: {msg}")
                logger.error(f"[{op_id}] Failed updating #{woo_id}: {msg}")
                item["error_message"] = msg

        self.db.update_operation_log(
            op_id=op_id,
            items_processed=total,
            items_succeeded=updated_count,
            items_failed=failed_count,
            status="completed" if failed_count == 0 else "completed_with_errors"
        )

        return updated_count, failed_count, error_logs, op_id


update_engine = UpdateEngine()
