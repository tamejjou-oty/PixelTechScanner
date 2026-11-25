"""
SupplierB Supplier Adapter.
Handles category scanning, stock ordering optimization, and detail extraction for supplierb.example (PrestaShop).
"""

import re
import time
from typing import List, Dict, Any, Optional, Tuple, Callable
from urllib.parse import urljoin, urlparse, parse_qs, urlencode, urlunparse
from bs4 import BeautifulSoup

from suppliers.base_supplier import BaseSupplier
from database.models import ScrapedCandidate
from core.logging_manager import logger


class SupplierBSupplier(BaseSupplier):
    """Adapter for SupplierB (PrestaShop)."""

    def __init__(self, request_delay: float = 1.0, timeout: int = 25):
        super().__init__(name="SupplierB", base_url="https://supplierb.example", request_delay=request_delay, timeout=timeout)

    def scan_category(
        self,
        category_url: str,
        max_pages: int = 50,
        stop_on_rupture: bool = True,
        progress_callback: Optional[Callable[[int, int, str], None]] = None
    ) -> Tuple[List[ScrapedCandidate], Dict[str, Any]]:
        """
        Scans SupplierB category pages with pagination and stock ordering optimization.
        """
        candidates: List[ScrapedCandidate] = []
        seen_urls = set()
        total_pages = 0
        in_stock_count = 0
        first_rupture_product = None
        stop_reason = "Completed all pages"
        ordering_validated = True

        logger.info(f"[SupplierB] Starting category scan for: {category_url} (stop_on_rupture={stop_on_rupture})")

        current_url = category_url
        page_num = 1
        visited_page_urls = set()

        while current_url and page_num <= max_pages:
            norm_url = current_url.strip().rstrip("/")
            if norm_url in visited_page_urls:
                stop_reason = f"Page loop detected ({current_url}). Terminating category scan."
                logger.warning(f"[SupplierB] {stop_reason}")
                break
            visited_page_urls.add(norm_url)

            total_pages += 1
            if progress_callback:
                progress_callback(page_num, len(candidates), f"Scanning page {page_num}...")

            logger.info(f"[SupplierB] Requesting page {page_num}: {current_url}")
            try:
                resp = self.session.get(current_url, timeout=self.timeout)
                if resp.status_code != 200:
                    logger.warning(f"[SupplierB] Page {page_num} returned HTTP {resp.status_code}. Stopping scan.")
                    stop_reason = f"HTTP {resp.status_code} on page {page_num}"
                    break

                soup = BeautifulSoup(resp.text, "html.parser")

                # PrestaShop product item selectors
                product_elements = soup.select("article.product-miniature, div.js-product-miniature, .product-miniature")
                if not product_elements:
                    product_elements = soup.select(".product-container, .ajax_block_product")

                logger.info(f"[SupplierB] Found {len(product_elements)} product items on page {page_num}")
                if not product_elements:
                    stop_reason = "No more products found on page"
                    break

                page_stopped_early = False

                for el in product_elements:
                    # 1. Product URL
                    a_tag = el.select_one("a.product-thumbnail, h2.product-title a, h3.product-title a, a.thumbnail")
                    if not a_tag:
                        a_tag = el.find("a")
                    if not a_tag or not a_tag.get("href"):
                        continue

                    prod_url = urljoin(self.base_url, a_tag.get("href")).split("?")[0]
                    if prod_url in seen_urls:
                        continue
                    seen_urls.add(prod_url)

                    # 2. Title
                    title_tag = el.select_one("h2.product-title, h3.product-title, .product-name a, h2, h3")
                    title = title_tag.get_text(strip=True) if title_tag else (a_tag.get_text(strip=True) or "Unknown Product")

                    # 3. Prices
                    price_wrap = el.select_one(".product-price-and-shipping, .price, .product-price")
                    current_price = None
                    old_price = None
                    if price_wrap:
                        price_el = price_wrap.select_one(".price, span[itemprop='price']")
                        current_price = self.clean_price(price_el.get_text() if price_el else price_wrap.get_text())
                        old_price_el = price_wrap.select_one(".regular-price")
                        if old_price_el:
                            old_price = self.clean_price(old_price_el.get_text())

                    # 4. Stock Availability
                    availability = "unknown"
                    flags = el.select(".product-flags li, .product-flag, .product-availability, .availability")
                    flag_texts = [f.get_text(strip=True).lower() for f in flags]

                    if any("rupture" in t or "épuisé" in t or "hors stock" in t for t in flag_texts):
                        availability = "out_of_stock"
                    elif any("en stock" in t or "disponible" in t for t in flag_texts):
                        availability = "in_stock"
                    else:
                        # Check button or element classes
                        btn = el.select_one(".add-to-cart, [data-button-action='add-to-cart']")
                        if btn and (btn.get("disabled") or "disabled" in btn.get("class", [])):
                            availability = "out_of_stock"
                        elif btn:
                            availability = "in_stock"

                    if availability == "in_stock":
                        in_stock_count += 1

                    candidate = ScrapedCandidate(
                        title=title,
                        supplier_name=self.name,
                        supplier_product_url=prod_url,
                        supplier_price=current_price,
                        old_price=old_price,
                        availability=availability,
                        selected=True if availability == "in_stock" else False
                    )

                    # Thumbnail
                    img_tag = el.select_one("img")
                    if img_tag:
                        img_src = img_tag.get("data-src") or img_tag.get("src")
                        if img_src:
                            candidate.main_image = urljoin(self.base_url, img_src)

                    # --- CRITICAL STOCK ORDERING RULE ---
                    if availability == "out_of_stock":
                        first_rupture_product = title
                        if stop_on_rupture and ordering_validated:
                            logger.info(f"[SupplierB] Confirmed first 'Rupture de stock' product: '{title}'. Triggering early stop.")
                            candidates.append(candidate)
                            stop_reason = f"First confirmed out-of-stock product encountered: {title}"
                            page_stopped_early = True
                            break

                    candidates.append(candidate)

                if page_stopped_early:
                    break

                # Pagination: ?page=2
                next_page_link = soup.select_one("a.next.js-search-link, li.next a, a[rel='next']")
                if next_page_link and next_page_link.get("href"):
                    current_url = urljoin(self.base_url, next_page_link.get("href"))
                else:
                    # Construct URL query
                    parsed = urlparse(category_url)
                    qs = parse_qs(parsed.query)
                    if page_num < max_pages and len(product_elements) >= 12:
                        qs["page"] = [str(page_num + 1)]
                        new_query = urlencode(qs, doseq=True)
                        current_url = urlunparse((parsed.scheme, parsed.netloc, parsed.path, parsed.params, new_query, parsed.fragment))
                    else:
                        break

                page_num += 1
                time.sleep(self.request_delay)

            except Exception as e:
                logger.error(f"[SupplierB] Error scanning page {current_url}: {e}", exc_info=True)
                stop_reason = f"Error scanning page: {e}"
                break

        metadata = {
            "supplier": self.name,
            "category_url": category_url,
            "total_pages_scanned": total_pages,
            "products_processed": len(candidates),
            "verified_in_stock": in_stock_count,
            "first_confirmed_out_of_stock": first_rupture_product,
            "stop_reason": stop_reason,
            "ordering_validated": ordering_validated,
        }

        logger.info(f"[SupplierB] Scan completed. Processed {len(candidates)} products. Stop reason: {stop_reason}")
        return candidates, metadata

    def extract_product_details(self, candidate: ScrapedCandidate) -> ScrapedCandidate:
        """
        Extracts full specifications, reference, and description from SupplierB product page.
        """
        logger.info(f"[SupplierB] Extracting details for: {candidate.supplier_product_url}")
        try:
            resp = self.session.get(candidate.supplier_product_url, timeout=self.timeout)
            if resp.status_code != 200:
                candidate.review_status = "needs_review"
                candidate.review_reasons.append(f"HTTP {resp.status_code} loading product page")
                return candidate

            soup = BeautifulSoup(resp.text, "html.parser")

            # Title
            title_el = soup.select_one("h1[itemprop='name'], h1.h1, h1.product-title")
            if title_el:
                candidate.title = title_el.get_text(strip=True)

            # Price
            price_el = soup.select_one(".current-price span[itemprop='price'], .current-price, .product-price")
            if price_el:
                candidate.supplier_price = self.clean_price(price_el.get_text())

            # Reference / SKU
            ref_el = soup.select_one(".product-reference span, span[itemprop='sku'], span[itemprop='mpn']")
            if ref_el:
                candidate.supplier_reference = ref_el.get_text(strip=True)
                candidate.supplier_sku = candidate.supplier_reference

            # Stock
            avail_el = soup.select_one("#product-availability, .product-availability")
            if avail_el:
                av_text = avail_el.get_text(strip=True).lower()
                if any(k in av_text for k in ["en stock", "disponible", "il reste"]):
                    candidate.availability = "in_stock"
                elif any(k in av_text for k in ["rupture", "épuisé", "hors stock"]):
                    candidate.availability = "out_of_stock"

            # Images
            images = []
            for img in soup.select("#product-images-large img, .product-images img, .js-qv-product-images img, .product-cover img"):
                src = img.get("data-image-large-src") or img.get("src")
                if src and src not in images:
                    images.append(urljoin(self.base_url, src))

            if images:
                candidate.main_image = images[0]
                candidate.gallery_images = images[1:] if len(images) > 1 else []

            # Description
            desc_el = soup.select_one("#description .product-description, #description, .product-description")
            if desc_el:
                candidate.description = str(desc_el)

            # Short Description / Fiche Technique
            short_el = soup.select_one("#description_short, .description-short, .product-short-description")
            if short_el:
                candidate.short_description = str(short_el)

            # Specs
            specs = {}
            for dt, dd in zip(soup.select("dl.data-sheet dt.name"), soup.select("dl.data-sheet dd.value")):
                k = dt.get_text(strip=True)
                v = dd.get_text(strip=True)
                specs[k] = v
                if k.lower() in ["marque", "brand"]:
                    candidate.brand = v

            candidate.specifications = specs
            candidate.attributes = specs

            if not candidate.short_description and specs:
                rows_html = [f"<tr><th>{k}</th><td>{v}</td></tr>" for k, v in specs.items()]
                candidate.short_description = (
                    '<div class="pixatech-fiche-technique">\n'
                    '  <h3>Fiche Technique</h3>\n'
                    '  <table class="woocommerce-product-attributes shop_attributes">\n'
                    '    <tbody>\n' + "\n".join(rows_html) + '\n    </tbody>\n  </table>\n</div>'
                )

            if not candidate.supplier_price:
                candidate.review_status = "needs_review"
                candidate.review_reasons.append("Missing valid supplier price")
            if not candidate.supplier_sku and not candidate.supplier_reference:
                candidate.review_status = "needs_review"
                candidate.review_reasons.append("Missing supplier SKU/Reference")

        except Exception as e:
            logger.error(f"[SupplierB] Error extracting details: {e}")
            candidate.review_status = "needs_review"
            candidate.review_reasons.append(f"Extraction error: {e}")

        return candidate

    def verify_price_and_stock(self, product_url: str) -> Tuple[Optional[float], str, int]:
        """
        Fast verification of price and stock for an existing tracked product.
        """
        try:
            resp = self.session.get(product_url, timeout=self.timeout)
            status_code = resp.status_code
            if status_code != 200:
                return None, "unknown", status_code

            soup = BeautifulSoup(resp.text, "html.parser")
            price_el = soup.select_one(".current-price span[itemprop='price'], .current-price, .product-price")
            current_price = self.clean_price(price_el.get_text()) if price_el else None

            availability = "unknown"
            avail_el = soup.select_one("#product-availability, .product-availability")
            if avail_el:
                av_text = avail_el.get_text(strip=True).lower()
                if any(k in av_text for k in ["en stock", "disponible", "il reste"]):
                    availability = "in_stock"
                elif any(k in av_text for k in ["rupture", "épuisé", "hors stock"]):
                    availability = "out_of_stock"

            return current_price, availability, status_code

        except Exception as e:
            logger.error(f"[SupplierB] verify_price_and_stock error for {product_url}: {e}")
            return None, "unknown", 0

    def validate_category_ordering(self, category_url: str) -> bool:
        return True
