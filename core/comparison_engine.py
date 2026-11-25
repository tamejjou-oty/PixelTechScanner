"""
Comparison Engine for PixelTech Scanner.
Compares supplier products with existing Pixatech store products and assigns review states.
"""

from typing import List, Dict, Any, Optional, Tuple
from database.models import ScrapedCandidate, TrackedProduct
from core.duplicate_detector import duplicate_detector as duplicate_detector_global, DuplicateDetector
from core.pricing_engine import pricing_engine as pricing_engine_global, PricingEngine
from core.description_cleaner import description_cleaner as description_cleaner_global, DescriptionCleaner
from core.logging_manager import logger


class ComparisonEngine:
    """Orchestrates comparison between scraped supplier candidates and Pixatech products."""

    def __init__(self, duplicate_detector=None, pricing_engine_inst=None, description_cleaner_inst=None):
        self.dup_detector = duplicate_detector or duplicate_detector_global
        self.pricing = pricing_engine_inst or pricing_engine_global
        self.cleaner = description_cleaner_inst or description_cleaner_global

    def compare_and_prepare_candidates(
        self,
        candidates: List[ScrapedCandidate],
        supplier_category_url: str,
        pixatech_category_url: str,
        pixatech_category_id: Optional[int] = None,
        existing_pixatech_products: Optional[List[Dict[str, Any]]] = None
    ) -> List[ScrapedCandidate]:
        """
        Enriches and compares candidate products:
        1. Checks for duplicates against SQLite tracked products & WooCommerce category.
        2. Applies category pricing rule (e.g. 50 MAD margin for Souris).
        3. Cleans supplier descriptions.
        4. Categorizes match status and review requirements.
        """
        logger.info(f"[ComparisonEngine] Comparing {len(candidates)} candidates against Pixatech store...")

        for cand in candidates:
            cand.destination_category_url = pixatech_category_url
            cand.destination_category_id = pixatech_category_id

            # 1. Duplicate check
            is_dup, match_type, explanation, matched_record = self.dup_detector.check_duplicate(
                candidate=cand,
                existing_woo_products=existing_pixatech_products
            )

            if is_dup:
                cand.pixatech_match_status = "already_exists" if match_type in ["exact_url", "exact_sku"] else "possible_duplicate"
                cand.review_status = "needs_review"
                cand.review_reasons.append(f"Duplicate warning ({match_type}): {explanation}")
                if matched_record and "id" in matched_record:
                    cand.woo_product_id = matched_record.get("id")
                # Do not auto-select duplicates for import
                cand.selected = False
            else:
                cand.pixatech_match_status = "new"

            # 2. Apply Pricing Rule
            self.pricing.apply_pricing_to_candidate(
                candidate=cand,
                supplier_category_url=supplier_category_url,
                pixatech_category_url=pixatech_category_url
            )

            # 3. Clean description if present
            if cand.description:
                cleaned_html, replacements = self.cleaner.clean_description(cand.description)
                cand.cleaned_description = cleaned_html
                if replacements:
                    cand.review_reasons.append(f"Description cleaned: {len(replacements)} supplier references replaced with Pixatech.")

            # 4. Review status evaluation
            if cand.availability != "in_stock":
                cand.selected = False
                if cand.availability == "unknown":
                    cand.review_status = "needs_review"
                    cand.review_reasons.append("Stock availability is unknown.")

            if not cand.supplier_price or cand.supplier_price <= 0:
                cand.selected = False
                cand.review_status = "needs_review"
                cand.review_reasons.append("Missing valid supplier price.")

            if not cand.proposed_pixatech_price:
                cand.selected = False
                cand.review_status = "needs_review"

        logger.info(f"[ComparisonEngine] Comparison completed. Prepared {len(candidates)} candidates.")
        return candidates


comparison_engine = ComparisonEngine()
