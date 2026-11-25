"""
Import Engine for PixelTech Scanner.
Dedicated, independent workflow for discovering, comparing, and importing new supplier products
into WooCommerce with user approval and duplicate protection.
"""

import json
from typing import List, Dict, Any, Optional, Tuple, Callable
from datetime import datetime

from database.models import ScrapedCandidate, TrackedProduct, OperationLog, PriceStockHistory, ReviewQueueItem
from database.database_manager import db_manager
from suppliers import get_supplier
from core.comparison_engine import ComparisonEngine
from core.duplicate_detector import DuplicateDetector
from core.description_cleaner import description_cleaner, strip_unwanted_css
from core.pricing_engine import PricingEngine
from core.seo_generator import seo_generator
from core.woo_client import woo_client
from core.logging_manager import logger, generate_operation_id


class ImportEngine:
    """Orchestrates the entire Import Products workflow."""

    def __init__(self, database_manager=None, woocommerce_client=None):
        self.db = database_manager or db_manager
        self.woo = woocommerce_client or woo_client
        self.cleaner = description_cleaner
        self.pricing = PricingEngine(database_manager=self.db)
        self.dup_detector = DuplicateDetector(database_manager=self.db)
        self.comparison = ComparisonEngine(
            duplicate_detector=self.dup_detector,
            pricing_engine_inst=self.pricing,
            description_cleaner_inst=self.cleaner
        )

    def scan_and_compare(
        self,
        supplier_name: str,
        supplier_category_url: str,
        pixatech_category_url: str,
        pixatech_category_id: Optional[int] = None,
        stop_on_rupture: bool = True,
        max_pages: int = 50,
        progress_callback: Optional[Callable[[int, int, str], None]] = None
    ) -> Tuple[List[ScrapedCandidate], Dict[str, Any], str]:
        """
        Step 1 - 4:
        Scans supplier category, reads Pixatech category, compares products,
        and generates candidate list.
        """
        op_id = generate_operation_id("import_scan")
        logger.info(f"[{op_id}] Starting Import Scan for {supplier_name} -> {supplier_category_url}")

        # Record operation start
        self.db.create_operation_log(OperationLog(
            operation_id=op_id,
            operation_type="import_scan",
            supplier_name=supplier_name,
            category_url=supplier_category_url,
            status="in_progress"
        ))

        supplier = get_supplier(supplier_name)
        if not supplier:
            err = f"Unknown supplier adapter: '{supplier_name}'"
            logger.error(f"[{op_id}] {err}")
            self.db.update_operation_log(op_id, 0, 0, 0, "failed", stop_reason=err)
            return [], {"error": err}, op_id

        # 1. Scan Supplier Category
        candidates, scan_meta = supplier.scan_category(
            category_url=supplier_category_url,
            max_pages=max_pages,
            stop_on_rupture=stop_on_rupture,
            progress_callback=progress_callback
        )

        # 2. Resolve Pixatech Destination Category with Certainty
        pixatech_category_name = ""
        if pixatech_category_url and not pixatech_category_id:
            cat_info = self.woo.resolve_category_by_url(pixatech_category_url)
            if cat_info:
                pixatech_category_id = cat_info.get("id")
                pixatech_category_name = cat_info.get("name", "")
                logger.info(f"[{op_id}] Resolved destination category: {cat_info}")
            else:
                logger.warning(f"[{op_id}] Could NOT resolve destination category for '{pixatech_category_url}'")

        existing_pixatech_products = []
        if pixatech_category_id:
            existing_pixatech_products = self.woo.get_products_in_category(pixatech_category_id)

        # 3. Compare with Pixatech products & apply rules
        prepared_candidates = self.comparison.compare_and_prepare_candidates(
            candidates=candidates,
            supplier_category_url=supplier_category_url,
            pixatech_category_url=pixatech_category_url,
            pixatech_category_id=pixatech_category_id,
            existing_pixatech_products=existing_pixatech_products
        )

        for cand in prepared_candidates:
            cand.destination_category_name = pixatech_category_name
            if not pixatech_category_id:
                cand.selected = False
                cand.review_status = "needs_review"
                cand.review_reasons.append("Destination category ID could not be resolved from WooCommerce.")

        # Update Operation Log
        status = "stopped_early" if "out-of-stock" in scan_meta.get("stop_reason", "").lower() else "completed"
        self.db.update_operation_log(
            op_id=op_id,
            items_processed=len(prepared_candidates),
            items_succeeded=len([c for c in prepared_candidates if c.review_status == "ready"]),
            items_failed=len([c for c in prepared_candidates if c.review_status == "needs_review"]),
            status=status,
            stop_reason=scan_meta.get("stop_reason"),
            details=json.dumps(scan_meta)
        )

        return prepared_candidates, scan_meta, op_id

    def extract_candidate_details(self, candidate: ScrapedCandidate) -> ScrapedCandidate:
        """
        Step 5 & 6:
        Extracts full details, images, Fiche Technique (short description),
        cleans descriptions, and generates Yoast Focus Keyphrase and Meta Description.
        """
        supplier = get_supplier(candidate.supplier_name)
        if not supplier:
            return candidate

        detailed = supplier.extract_product_details(candidate)

        # 1. Clean Full Description
        if detailed.description:
            cleaned_html, replacements = self.cleaner.clean_description(detailed.description)
            detailed.cleaned_description = cleaned_html

        # 2. Clean Short Description / Fiche Technique
        if detailed.short_description:
            cleaned_short, short_reps = self.cleaner.clean_description(detailed.short_description)
            detailed.cleaned_short_description = cleaned_short
        else:
            detailed.cleaned_short_description = ""
            if "Missing Fiche Technique section on supplier page" not in detailed.review_reasons:
                detailed.review_status = "needs_review"
                detailed.review_reasons.append("Missing Fiche Technique section on supplier page")

        # 3. Generate and clean Yoast SEO fields
        seo_generator.enrich_candidate_seo(detailed)
        if detailed.focus_keyphrase:
            cleaned_kw, _ = self.cleaner.clean_description(detailed.focus_keyphrase)
            detailed.focus_keyphrase = cleaned_kw
        if detailed.seo_title:
            cleaned_st, _ = self.cleaner.clean_description(detailed.seo_title)
            detailed.seo_title = cleaned_st
        if detailed.meta_description:
            cleaned_md, _ = self.cleaner.clean_description(detailed.meta_description)
            detailed.meta_description = cleaned_md

        # 4. Re-apply pricing
        self.pricing.apply_pricing_to_candidate(
            candidate=detailed,
            supplier_category_url=detailed.destination_category_url,
            pixatech_category_url=detailed.destination_category_url
        )

        return detailed

    def import_approved_candidates(
        self,
        candidates: List[ScrapedCandidate],
        user_approved: bool = False,
        progress_callback: Optional[Callable[[int, int, str], None]] = None
    ) -> Tuple[int, int, List[str], str]:
        """
        Step 8 & 9:
        Imports user-approved candidates into WooCommerce and tracks them in SQLite.
        Strictly requires user_approved=True.
        Assigns verified WooCommerce category and saves Yoast SEO fields.
        """
        op_id = generate_operation_id("woo_import")
        logger.info(f"[{op_id}] Starting approved import for {len(candidates)} candidates (user_approved={user_approved})")

        if not user_approved:
            err = "Import aborted: User approval was not provided."
            logger.warning(f"[{op_id}] {err}")
            return 0, 0, [err], op_id

        self.db.create_operation_log(OperationLog(
            operation_id=op_id,
            operation_type="woo_import",
            status="in_progress"
        ))

        imported_count = 0
        failed_count = 0
        error_logs: List[str] = []

        selected = [c for c in candidates if c.selected]
        total = len(selected)

        for idx, cand in enumerate(selected, 1):
            if progress_callback:
                progress_callback(idx, total, f"Importing: {cand.title[:35]}...")

            # 1. Full extraction if missing
            if not cand.cleaned_description or not cand.cleaned_short_description:
                cand = self.extract_candidate_details(cand)

            # 2. Category Verification (MUST NOT BE EMPTY)
            if not cand.destination_category_id:
                # Try to resolve category from destination_category_url
                if cand.destination_category_url:
                    res_cat = self.woo.resolve_category_by_url(cand.destination_category_url)
                    if res_cat:
                        cand.destination_category_id = res_cat.get("id")
                        cand.destination_category_name = res_cat.get("name")

            if not cand.destination_category_id:
                failed_count += 1
                msg = f"Cannot import '{cand.title}': No verified WooCommerce category ID assigned. Refusing empty category creation."
                error_logs.append(msg)
                logger.error(f"[{op_id}] {msg}")
                continue

            categories_payload = [{"id": cand.destination_category_id}]

            # 3. Stock Status Mapping (Strict Preserved Availability)
            if cand.availability == "in_stock":
                stock_status_to_use = "instock"
            elif cand.availability == "out_of_stock":
                stock_status_to_use = "outofstock"
            elif cand.availability in ["on_backorder", "sur_commande", "disponible_sur_commande"]:
                stock_status_to_use = "outofstock"  # User manually excludes 'sur commande'; never treat as instock
            else:
                # Unknown, unrecognized, or missing: Never automatically assume instock
                stock_status_to_use = "outofstock"

            # 4. Build WooCommerce Payload with Short Description, Stock Status, Images & Yoast Meta
            images_payload = []
            if cand.main_image:
                images_payload.append(seo_generator.generate_image_metadata(
                    cand, cand.main_image, is_main=True, index=1
                ))
            for g_idx, g_img in enumerate(cand.gallery_images[:5], start=2):
                images_payload.append(seo_generator.generate_image_metadata(
                    cand, g_img, is_main=False, index=g_idx
                ))

            sku_to_use = cand.supplier_sku or cand.supplier_reference or f"PIXA-{cand.supplier_name.upper()[:2]}-{int(datetime.now().timestamp())}"

            desc_to_use = strip_unwanted_css(cand.cleaned_description or cand.description or "")
            short_desc_to_use = strip_unwanted_css(cand.cleaned_short_description or cand.short_description or "")

            # Yoast SEO fields
            if not cand.focus_keyphrase or not cand.meta_description or not cand.seo_title:
                seo_generator.enrich_candidate_seo(cand)

            meta_data = [
                {"key": "_supplier_name", "value": cand.supplier_name},
                {"key": "_supplier_url", "value": cand.supplier_product_url},
                {"key": "_supplier_sku", "value": cand.supplier_sku or ""},
                {"key": "_supplier_reference", "value": cand.supplier_reference or ""},
                {"key": "_supplier_price", "value": str(cand.supplier_price or "")},
                {"key": "_supplier_availability", "value": cand.availability or "unknown"},
                {"key": "_pricing_rule_applied", "value": cand.pricing_rule_applied or ""},
                {"key": "_yoast_wpseo_focuskw", "value": cand.focus_keyphrase},
                {"key": "_yoast_wpseo_title", "value": cand.seo_title or ""},
                {"key": "_yoast_wpseo_metadesc", "value": cand.meta_description},
                {"key": "_yoast_wpseo_primary_product_cat", "value": str(cand.destination_category_id)}
            ]

            payload = {
                "name": cand.title,
                "type": "simple",
                "regular_price": f"{cand.proposed_pixatech_price:.2f}" if cand.proposed_pixatech_price else "",
                "description": desc_to_use,
                "short_description": short_desc_to_use,
                "sku": sku_to_use,
                "categories": categories_payload,
                "images": images_payload,
                "manage_stock": False,
                "stock_status": stock_status_to_use,
                "meta_data": meta_data
            }

            # 4. Create product in WooCommerce (with read-back verification)
            success, woo_id, msg, verif_details = self.woo.create_product(payload, user_approved=True)

            if success and woo_id:
                imported_count += 1
                cand.woo_product_id = woo_id
                cand.seo_status = "verified" if verif_details.get("seo_verified") else "needs_review"

                # 5. Save to Tracked Products in SQLite
                now_iso = datetime.now().isoformat()
                tp = TrackedProduct(
                    woo_product_id=woo_id,
                    woo_sku=sku_to_use,
                    title=cand.title,
                    supplier_name=cand.supplier_name,
                    supplier_product_url=cand.supplier_product_url,
                    supplier_sku=cand.supplier_sku,
                    supplier_reference=cand.supplier_reference,
                    supplier_category_url=cand.destination_category_url,
                    pixatech_category_url=cand.destination_category_url,
                    pixatech_category_id=cand.destination_category_id,
                    last_supplier_price=cand.supplier_price,
                    last_pixatech_price=cand.proposed_pixatech_price,
                    last_availability=cand.availability,
                    last_scan_date=now_iso,
                    tracking_status="active",
                    raw_data=json.dumps({
                        "brand": cand.brand,
                        "specs": cand.specifications,
                        "focus_keyphrase": cand.focus_keyphrase,
                        "meta_description": cand.meta_description,
                        "seo_status": cand.seo_status
                    })
                )
                tp_id = self.db.save_tracked_product(tp)

                # Record Initial Snapshot
                self.db.add_price_stock_history(PriceStockHistory(
                    tracked_product_id=tp_id,
                    supplier_price=cand.supplier_price,
                    pixatech_price=cand.proposed_pixatech_price,
                    proposed_pixatech_price=cand.proposed_pixatech_price,
                    availability=cand.availability,
                    verification_timestamp=now_iso,
                    scan_result="imported",
                    price_rule_used=cand.pricing_rule_applied,
                    operation_id=op_id
                ))

            else:
                failed_count += 1
                error_msg = f"Failed to import '{cand.title}': {msg}"
                error_logs.append(error_msg)
                logger.error(f"[{op_id}] {error_msg}")

                # Add to Review Queue
                self.db.add_to_review_queue(ReviewQueueItem(
                    product_title=cand.title,
                    supplier_name=cand.supplier_name,
                    supplier_product_url=cand.supplier_product_url,
                    supplier_sku=cand.supplier_sku,
                    supplier_reference=cand.supplier_reference,
                    supplier_price=cand.supplier_price,
                    reason="import_failed",
                    details=json.dumps({"error": msg, "payload": payload}),
                    operation_id=op_id
                ))

        # Finalize Operation Log
        final_status = "completed" if failed_count == 0 else ("failed" if imported_count == 0 else "completed_with_errors")
        self.db.update_operation_log(
            op_id=op_id,
            items_processed=total,
            items_succeeded=imported_count,
            items_failed=failed_count,
            status=final_status,
            stop_reason=None if failed_count == 0 else f"{failed_count} items failed to import"
        )

        return imported_count, failed_count, error_logs, op_id

    def repair_imported_product(
        self,
        woo_product_id: int,
        destination_category_url: str = "https://pixatech.ma/product-category/image-son/peripheriques/souris/",
        user_approved: bool = False
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """
        Safely repairs an already imported WooCommerce product without creating duplicates:
        1. Reads existing product from WooCommerce.
        2. Re-extracts Fiche Technique from original supplier URL.
        3. Resolves correct destination category ID.
        4. Generates Yoast Focus Keyphrase and Meta Description.
        5. Requires user_approved=True.
        6. Updates short_description, categories, and Yoast meta_data.
        7. Verifies persistence by reading back.
        """
        op_id = generate_operation_id("repair_product")
        logger.info(f"[{op_id}] Starting repair workflow for WooCommerce product #{woo_product_id}...")

        # 1. Fetch current WooCommerce product
        current_prod = self.woo.get_product_by_id(woo_product_id)
        if not current_prod:
            return False, f"Product #{woo_product_id} not found in WooCommerce.", {}

        # 2. Retrieve supplier URL from meta_data or tracked_products
        meta_dict = {m.get("key"): m.get("value") for m in current_prod.get("meta_data", [])}
        supplier_url = meta_dict.get("_supplier_url")

        if not supplier_url:
            tp = self.db.get_tracked_product_by_woo_id(woo_product_id)
            if tp:
                supplier_url = tp.supplier_product_url

        if not supplier_url:
            return False, f"Cannot identify original supplier URL for product #{woo_product_id}.", {}

        supplier_name = meta_dict.get("_supplier_name", "SupplierA")

        # 3. Resolve Category ID first
        cat_info = self.woo.resolve_category_by_url(destination_category_url)
        if not cat_info:
            return False, f"Cannot resolve destination category URL '{destination_category_url}'", {}

        verified_cat_id = cat_info["id"]

        # 4. Create candidate and extract Fiche Technique
        cand = ScrapedCandidate(
            title=current_prod.get("name", ""),
            supplier_name=supplier_name,
            supplier_product_url=supplier_url,
            woo_product_id=woo_product_id,
            destination_category_url=destination_category_url,
            destination_category_id=verified_cat_id,
            destination_category_name=cat_info["name"]
        )
        cand = self.extract_candidate_details(cand)

        # 5. Build payload of fields to update ONLY
        fields_to_update = {
            "short_description": strip_unwanted_css(cand.cleaned_short_description or cand.short_description or ""),
            "categories": [{"id": verified_cat_id}],
            "meta_data": [
                {"key": "_yoast_wpseo_focuskw", "value": cand.focus_keyphrase},
                {"key": "_yoast_wpseo_metadesc", "value": cand.meta_description},
                {"key": "_yoast_wpseo_primary_product_cat", "value": str(verified_cat_id)}
            ]
        }

        # 6. Apply update if approved
        if not user_approved:
            # Return preview data for user confirmation
            preview_data = {
                "woo_product_id": woo_product_id,
                "title": cand.title,
                "supplier_url": supplier_url,
                "short_description": cand.cleaned_short_description,
                "category_id": verified_cat_id,
                "category_name": cat_info["name"],
                "category_hierarchy": cat_info["hierarchy"],
                "focus_keyphrase": cand.focus_keyphrase,
                "meta_description": cand.meta_description,
            }
            return False, "Preview generated. User approval required before updating.", preview_data

        # Execute approved update
        success, msg, verif_details = self.woo.update_product_fields(
            product_id=woo_product_id,
            fields_payload=fields_to_update,
            user_approved=True,
            note=f"Repair operation {op_id}"
        )

        if success:
            # Update SQLite tracked product
            tp = self.db.get_tracked_product_by_woo_id(woo_product_id)
            if tp:
                tp.pixatech_category_id = verified_cat_id
                tp.pixatech_category_url = destination_category_url
                self.db.save_tracked_product(tp)

            self.db.create_operation_log(OperationLog(
                operation_id=op_id,
                operation_type="product_repair",
                supplier_name=supplier_name,
                items_processed=1,
                items_succeeded=1,
                items_failed=0,
                status="completed",
                details=json.dumps(verif_details)
            ))

        return success, msg, verif_details


import_engine = ImportEngine()
