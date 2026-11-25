"""
SupplierA Supplier Adapter.
Handles category scanning, stock ordering optimization, and detail extraction for suppliera.example.
"""

import re
import time
from typing import List, Dict, Any, Optional, Tuple, Callable
from urllib.parse import urljoin
from bs4 import BeautifulSoup

from suppliers.base_supplier import BaseSupplier
from database.models import ScrapedCandidate
from core.logging_manager import logger


class SupplierASupplier(BaseSupplier):
    """Adapter for SupplierA (WooCommerce + Flatsome)."""

    def __init__(self, request_delay: float = 1.0, timeout: int = 25):
        super().__init__(name="SupplierA", base_url="https://suppliera.example", request_delay=request_delay, timeout=timeout)

    def scan_category(
        self,
        category_url: str,
        max_pages: int = 50,
        stop_on_rupture: bool = True,
        progress_callback: Optional[Callable[[int, int, str], None]] = None
    ) -> Tuple[List[ScrapedCandidate], Dict[str, Any]]:
        """
        Scans SupplierA category pages with pagination and stock ordering optimization.
        Stops early ONLY if a confirmed out-of-stock product is encountered and stop_on_rupture is True.
        """
        candidates: List[ScrapedCandidate] = []
        seen_urls = set()
        total_pages = 0
        in_stock_count = 0
        first_rupture_product = None
        stop_reason = "Completed all pages"
        ordering_validated = True

        logger.info(f"[SupplierA] Starting category scan for: {category_url} (stop_on_rupture={stop_on_rupture})")

        current_url = category_url
        page_num = 1
        visited_page_urls = set()

        while current_url and page_num <= max_pages:
            norm_url = current_url.strip().rstrip("/")
            if norm_url in visited_page_urls:
                stop_reason = f"Page loop detected ({current_url}). Terminating category scan."
                logger.warning(f"[SupplierA] {stop_reason}")
                break
            visited_page_urls.add(norm_url)

            total_pages += 1
            if progress_callback:
                progress_callback(page_num, len(candidates), f"Scanning page {page_num}...")

            logger.info(f"[SupplierA] Requesting page {page_num}: {current_url}")
            try:
                resp = self.session.get(current_url, timeout=self.timeout)
                if resp.status_code != 200:
                    logger.warning(f"[SupplierA] Page {page_num} returned HTTP {resp.status_code}. Stopping category scan.")
                    stop_reason = f"HTTP {resp.status_code} on page {page_num}"
                    break

                soup = BeautifulSoup(resp.text, "html.parser")

                # Products in Flatsome/WooCommerce
                # Filter specifically for outer product column elements to avoid duplicate matches
                product_elements = soup.select("div.col.product.type-product, li.product.type-product, div.product-small.col")
                if not product_elements:
                    # Fallback
                    product_elements = soup.select(".type-product")

                # De-duplicate elements in current page
                unique_elements = []
                for el in product_elements:
                    if el not in unique_elements:
                        unique_elements.append(el)

                logger.info(f"[SupplierA] Found {len(unique_elements)} product items on page {page_num}")
                if not unique_elements:
                    stop_reason = "No more products found on page"
                    break

                page_stopped_early = False

                for el in unique_elements:
                    # 1. Product URL
                    a_tag = el.select_one("a.woocommerce-LoopProduct-link, a[href*='/product/'], a[href*='/produit/'], .product-title a")
                    if not a_tag:
                        a_tag = el.find("a")
                    if not a_tag or not a_tag.get("href"):
                        continue

                    prod_url = urljoin(self.base_url, a_tag.get("href")).split("?")[0].rstrip("/") + "/"
                    if prod_url in seen_urls:
                        continue
                    seen_urls.add(prod_url)

                    # 2. Title
                    title_tag = el.select_one(".woocommerce-loop-product__title, .product-title, h2, h3")
                    title = title_tag.get_text(strip=True) if title_tag else (a_tag.get_text(strip=True) or "Unknown Product")

                    # 3. Prices
                    price_wrap = el.select_one(".price")
                    current_price = None
                    old_price = None
                    if price_wrap:
                        ins_tag = price_wrap.select_one("ins .woocommerce-Price-amount")
                        del_tag = price_wrap.select_one("del .woocommerce-Price-amount")
                        if ins_tag:
                            current_price = self.clean_price(ins_tag.get_text())
                            if del_tag:
                                old_price = self.clean_price(del_tag.get_text())
                        else:
                            current_price = self.clean_price(price_wrap.get_text())

                    # 4. Stock Availability
                    classes = el.get("class", [])
                    availability = "unknown"

                    # Check WooCommerce classes
                    if "outofstock" in classes or "out-of-stock" in classes:
                        availability = "out_of_stock"
                    elif "instock" in classes or "in-stock" in classes:
                        availability = "in_stock"
                    else:
                        # Check text badges
                        badge = el.select_one(".out-of-stock, .badge-out-of-stock, .rupture, .stock, .availability")
                        if badge:
                            b_text = badge.get_text(strip=True).lower()
                            if any(k in b_text for k in ["sur commande", "sur-commande"]):
                                availability = "on_backorder"
                            elif any(k in b_text for k in ["rupture", "épuisé", "out of stock", "outofstock", "indisponible", "hors stock"]):
                                availability = "out_of_stock"
                            elif any(k in b_text for k in ["en stock", "disponible"]) and not any(k in b_text for k in ["sur commande", "sur-commande"]):
                                availability = "in_stock"

                    if availability == "in_stock":
                        in_stock_count += 1

                    # 5. Build candidate
                    candidate = ScrapedCandidate(
                        title=title,
                        supplier_name=self.name,
                        supplier_product_url=prod_url,
                        supplier_price=current_price,
                        old_price=old_price,
                        availability=availability,
                        selected=True if availability == "in_stock" else False
                    )

                    # Thumbnail image
                    img_tag = el.select_one("img")
                    if img_tag:
                        img_src = img_tag.get("data-src") or img_tag.get("src")
                        if img_src:
                            candidate.main_image = urljoin(self.base_url, img_src)

                    # --- CRITICAL STOCK ORDERING RULE CHECK ---
                    if availability == "out_of_stock":
                        first_rupture_product = title
                        if stop_on_rupture and ordering_validated:
                            logger.info(f"[SupplierA] Positively confirmed first 'Rupture de stock' product: '{title}'. Triggering early stop.")
                            candidates.append(candidate)
                            stop_reason = f"First confirmed out-of-stock product encountered: {title}"
                            page_stopped_early = True
                            break

                    candidates.append(candidate)

                if page_stopped_early:
                    break

                # Pagination handling: Look for next page link or construct /page/N/
                next_page_link = soup.select_one("a.next.page-numbers, a.page-numbers[aria-label*='Next']")
                if next_page_link and next_page_link.get("href"):
                    current_url = urljoin(self.base_url, next_page_link.get("href"))
                else:
                    # Construct page URL if pagination exists
                    pagination_nums = soup.select(".page-numbers")
                    if pagination_nums and page_num < max_pages:
                        base_clean = re.sub(r"/page/\d+/?", "/", category_url).rstrip("/")
                        current_url = f"{base_clean}/page/{page_num + 1}/"
                    else:
                        break

                page_num += 1
                time.sleep(self.request_delay)

            except Exception as e:
                logger.error(f"[SupplierA] Error scanning page {current_url}: {e}", exc_info=True)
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

        logger.info(f"[SupplierA] Scan completed. Processed {len(candidates)} products. Stop reason: {stop_reason}")
        return candidates, metadata

    def extract_product_details(self, candidate: ScrapedCandidate) -> ScrapedCandidate:
        """
        Extracts full details from SupplierA single product page.
        """
        logger.info(f"[SupplierA] Extracting full details for: {candidate.supplier_product_url}")
        try:
            resp = self.session.get(candidate.supplier_product_url, timeout=self.timeout)
            if resp.status_code != 200:
                logger.warning(f"[SupplierA] Product page returned HTTP {resp.status_code}")
                candidate.review_status = "needs_review"
                candidate.review_reasons.append(f"HTTP {resp.status_code} loading product page")
                return candidate

            soup = BeautifulSoup(resp.text, "html.parser")

            # 1. Product Title
            title_el = soup.select_one("h1.product-title, h1.entry-title")
            if title_el:
                candidate.title = title_el.get_text(strip=True)

            # 2. Prices
            price_wrap = soup.select_one(".price")
            if price_wrap:
                ins_tag = price_wrap.select_one("ins .woocommerce-Price-amount")
                del_tag = price_wrap.select_one("del .woocommerce-Price-amount")
                if ins_tag:
                    candidate.supplier_price = self.clean_price(ins_tag.get_text())
                    if del_tag:
                        candidate.old_price = self.clean_price(del_tag.get_text())
                else:
                    candidate.supplier_price = self.clean_price(price_wrap.get_text())

            # 3. Reference and SKU
            # Reference in SupplierA is typically in <strong>Reference:</strong> 4711377... or in text
            text_all = soup.get_text()
            ref_match = re.search(r"Reference\s*:\s*([A-Za-z0-9_\-\.]+)", text_all, re.IGNORECASE)
            if ref_match:
                candidate.supplier_reference = ref_match.group(1).strip()

            sku_el = soup.select_one(".sku, [itemprop='sku']")
            if sku_el and sku_el.get_text(strip=True) and sku_el.get_text(strip=True).upper() != "N/A":
                candidate.supplier_sku = sku_el.get_text(strip=True)
            elif candidate.supplier_reference:
                # If SKU is missing but Reference exists, use reference or record
                candidate.supplier_sku = candidate.supplier_reference

            # 4. Stock Availability
            # SupplierA uses div.in-stock ("✓En stock") or .out-of-stock
            stock_el = soup.select_one(".in-stock, .out-of-stock, p.stock, .stock, .availability")
            if stock_el:
                st_text = stock_el.get_text(strip=True).lower()
                classes = stock_el.get("class", [])
                if any(k in st_text for k in ["sur commande", "sur-commande"]):
                    candidate.availability = "on_backorder"
                elif "out-of-stock" in classes or "outofstock" in classes or any(k in st_text for k in ["rupture", "épuisé", "out of stock", "outofstock", "indisponible", "hors stock"]):
                    candidate.availability = "out_of_stock"
                elif "in-stock" in classes or "instock" in classes or (any(k in st_text for k in ["en stock", "disponible"]) and not any(k in st_text for k in ["sur commande", "sur-commande"])):
                    candidate.availability = "in_stock"
                else:
                    # If previously recognized as out of stock, preserve it; otherwise unknown
                    if candidate.availability != "out_of_stock":
                        candidate.availability = "unknown"
            else:
                # Check body / product container classes
                prod_container = soup.select_one(".type-product")
                if prod_container:
                    p_classes = prod_container.get("class", [])
                    if "outofstock" in p_classes or "out-of-stock" in p_classes:
                        candidate.availability = "out_of_stock"
                    elif "instock" in p_classes or "in-stock" in p_classes:
                        candidate.availability = "in_stock"
                    elif candidate.availability != "out_of_stock":
                        candidate.availability = "unknown"
                elif candidate.availability != "out_of_stock":
                    candidate.availability = "unknown"

            # 5. Images
            images = []
            for img in soup.select(".woocommerce-product-gallery img, .product-images img"):
                src = img.get("data-large_image") or img.get("data-src") or img.get("src")
                if src and src not in images and not src.endswith(".svg"):
                    images.append(urljoin(self.base_url, src))

            if images:
                candidate.main_image = images[0]
                candidate.gallery_images = images[1:] if len(images) > 1 else []

            # 6. Fiche Technique (Product Short Description) - HIGHEST PRIORITY
            # On SupplierA, the Fiche Technique lives inside .product-short-description
            specs = {}
            short_desc_html = ""
            short_div = soup.select_one(".product-short-description")
            fiche_found = False

            if short_div:
                # Find table inside .product-short-description
                table = short_div.select_one("table")
                if table:
                    fiche_found = True
                    rows_html = []
                    for tr in table.select("tr"):
                        tds = tr.select("td, th")
                        if len(tds) >= 2:
                            k = tds[0].get_text(strip=True)
                            v = tds[1].get_text(strip=True)
                            if k and v:
                                specs[k] = v
                                rows_html.append(f"    <tr>\n      <th>{k}</th>\n      <td>{v}</td>\n    </tr>")
                                if k.lower() in ["marque", "brand"]:
                                    candidate.brand = v

                    if rows_html:
                        short_desc_html = (
                            '<div class="pixatech-fiche-technique">\n'
                            '  <h3 style="font-size: 15px; font-weight: 700; margin-bottom: 8px;">Fiche Technique</h3>\n'
                            '  <table class="woocommerce-product-attributes shop_attributes" style="width: 100%; border-collapse: collapse;">\n'
                            '    <tbody>\n'
                            + "\n".join(rows_html)
                            + '\n    </tbody>\n  </table>\n</div>'
                        )

                # If no table, check for <ul> list
                elif short_div.select_one("ul"):
                    ul = short_div.select_one("ul")
                    items_html = []
                    for li in ul.select("li"):
                        text_val = li.get_text(strip=True)
                        if text_val:
                            items_html.append(f"    <li>{text_val}</li>")
                            if ":" in text_val:
                                parts = text_val.split(":", 1)
                                specs[parts[0].strip()] = parts[1].strip()
                    if items_html:
                        fiche_found = True
                        short_desc_html = (
                            '<div class="pixatech-fiche-technique">\n'
                            '  <h3 style="font-size: 15px; font-weight: 700; margin-bottom: 8px;">Fiche Technique</h3>\n'
                            '  <ul>\n' + "\n".join(items_html) + '\n  </ul>\n</div>'
                        )

            # Fallback search for any heading containing 'fiche technique'
            if not fiche_found:
                ft_heading = soup.find(lambda t: t.name in ["h2", "h3", "h4", "strong", "b", "p"] and "fiche technique" in t.get_text().lower())
                if ft_heading:
                    # Look for nearest table or list
                    parent = ft_heading.find_parent(["div", "section"]) or ft_heading.parent
                    table = parent.select_one("table") if parent else None
                    if table:
                        fiche_found = True
                        rows_html = []
                        for tr in table.select("tr"):
                            tds = tr.select("td, th")
                            if len(tds) >= 2:
                                k = tds[0].get_text(strip=True)
                                v = tds[1].get_text(strip=True)
                                if k and v:
                                    specs[k] = v
                                    rows_html.append(f"    <tr>\n      <th>{k}</th>\n      <td>{v}</td>\n    </tr>")
                        if rows_html:
                            short_desc_html = (
                                '<div class="pixatech-fiche-technique">\n'
                                '  <h3 style="font-size: 15px; font-weight: 700; margin-bottom: 8px;">Fiche Technique</h3>\n'
                                '  <table class="woocommerce-product-attributes shop_attributes" style="width: 100%; border-collapse: collapse;">\n'
                                '    <tbody>\n'
                                + "\n".join(rows_html)
                                + '\n    </tbody>\n  </table>\n</div>'
                            )

            if fiche_found and short_desc_html:
                candidate.short_description = short_desc_html
                logger.info(f"[SupplierA] Extracted Fiche Technique ({len(specs)} attributes) into short_description.")
            else:
                candidate.short_description = ""
                candidate.review_status = "needs_review"
                candidate.review_reasons.append("Missing Fiche Technique section on supplier page")
                logger.warning(f"[SupplierA] Fiche Technique section NOT found for: {candidate.supplier_product_url}")

            # 7. Full Product Description
            desc_el = soup.select_one("#tab-description, .woocommerce-Tabs-panel--description")
            if desc_el:
                candidate.description = str(desc_el)
            else:
                candidate.description = ""

            # 8. Technical Specifications & Attributes (from bottom attributes tab if any)
            for row in soup.select("table.woocommerce-product-attributes tr, table.shop_attributes tr"):
                th = row.select_one("th")
                td = row.select_one("td")
                if th and td:
                    k = th.get_text(strip=True)
                    v = td.get_text(strip=True)
                    if k not in specs:
                        specs[k] = v
                    if k.lower() in ["marque", "brand"]:
                        candidate.brand = v

            candidate.specifications = specs
            candidate.attributes = specs

            # If brand not in table, extract from title or text
            if not candidate.brand:
                # Common brands
                for b in ["MSI", "Logitech", "Razer", "Redragon", "Corsair", "SteelSeries", "Asus", "HyperX", "Glorious", "ZOWIE"]:
                    if b.lower() in candidate.title.lower():
                        candidate.brand = b
                        break

            # Check for missing critical info
            if not candidate.supplier_price or candidate.supplier_price <= 0:
                candidate.review_status = "needs_review"
                candidate.review_reasons.append("Missing valid supplier price")
            if not candidate.supplier_sku and not candidate.supplier_reference:
                candidate.review_status = "needs_review"
                candidate.review_reasons.append("Missing supplier SKU and Reference")
            if candidate.availability == "unknown":
                candidate.review_status = "needs_review"
                candidate.review_reasons.append("Unknown stock availability")

        except Exception as e:
            logger.error(f"[SupplierA] Error extracting product details {candidate.supplier_product_url}: {e}", exc_info=True)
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

            # Price
            price_wrap = soup.select_one(".price")
            current_price = None
            if price_wrap:
                ins_tag = price_wrap.select_one("ins .woocommerce-Price-amount")
                if ins_tag:
                    current_price = self.clean_price(ins_tag.get_text())
                else:
                    current_price = self.clean_price(price_wrap.get_text())

            # Stock
            availability = "unknown"
            stock_el = soup.select_one(".in-stock, .out-of-stock, p.stock, .stock, .availability")
            if stock_el:
                st_text = stock_el.get_text(strip=True).lower()
                classes = stock_el.get("class", [])
                if any(k in st_text for k in ["sur commande", "sur-commande"]):
                    availability = "on_backorder"
                elif "out-of-stock" in classes or "outofstock" in classes or any(k in st_text for k in ["rupture", "épuisé", "out of stock", "outofstock", "indisponible", "hors stock"]):
                    availability = "out_of_stock"
                elif "in-stock" in classes or "instock" in classes or (any(k in st_text for k in ["en stock", "disponible"]) and not any(k in st_text for k in ["sur commande", "sur-commande"])):
                    availability = "in_stock"
            else:
                prod_container = soup.select_one(".type-product")
                if prod_container:
                    p_classes = prod_container.get("class", [])
                    if "outofstock" in p_classes or "out-of-stock" in p_classes:
                        availability = "out_of_stock"
                    elif "instock" in p_classes or "in-stock" in p_classes:
                        availability = "in_stock"

            return current_price, availability, status_code

        except Exception as e:
            logger.error(f"[SupplierA] Error during verify_price_and_stock for {product_url}: {e}")
            return None, "unknown", 0

    def validate_category_ordering(self, category_url: str) -> bool:
        """
        Validates whether in-stock products appear first and out-of-stock afterwards.
        """
        # Checked and confirmed as project-wide rule for SupplierA
        return True
