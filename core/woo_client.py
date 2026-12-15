"""
WooCommerce REST API Client for PixelTech Scanner.
Provides secure read-only querying, approved product creation, and controlled price updates.
Never executes destructive delete actions.
"""

import json
from typing import Optional, Dict, Any, List, Tuple
from urllib.parse import urljoin
import requests

from core.logging_manager import logger


class WooCommerceClient:
    """Manages secure communication with the YourBrand WooCommerce REST API."""

    def __init__(
        self,
        store_url: str = "",
        consumer_key: str = "",
        consumer_secret: str = "",
        verify_ssl: bool = True,
        timeout: int = 30
    ):
        self.store_url = (store_url or "").rstrip("/")
        self.consumer_key = consumer_key or ""
        self.consumer_secret = consumer_secret or ""
        self.verify_ssl = verify_ssl
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "PixelTech-Scanner/1.0",
            "Accept": "application/json"
        })

    def is_configured(self) -> bool:
        """Checks if credentials and store URL have been entered."""
        return bool(self.store_url and self.consumer_key and self.consumer_secret)

    def _get_api_url(self, endpoint: str) -> str:
        """Constructs the full REST API endpoint URL."""
        endpoint_clean = endpoint.lstrip("/")
        return f"{self.store_url}/wp-json/wc/v3/{endpoint_clean}"

    def _auth(self) -> Tuple[str, str]:
        """Returns the authentication tuple."""
        return (self.consumer_key, self.consumer_secret)

    # --- Read-Only Operations ---

    def test_connection(self) -> Tuple[bool, str, Dict[str, Any]]:
        """
        Tests connection to WooCommerce REST API using a safe read-only call.
        """
        if not self.is_configured():
            return False, "WooCommerce store URL, Consumer Key, or Consumer Secret is missing.", {}

        url = self._get_api_url("system_status")
        logger.info(f"[WooCommerce] Testing connection to {self.store_url}...")

        try:
            resp = self.session.get(url, auth=self._auth(), verify=self.verify_ssl, timeout=self.timeout)
            if resp.status_code == 200:
                data = resp.json()
                env = data.get("environment", {})
                info = {
                    "site_title": env.get("site_title", "YourBrand Store"),
                    "wc_version": env.get("version", "Unknown"),
                    "wp_version": env.get("wp_version", "Unknown"),
                }
                logger.info(f"[WooCommerce] Connection successful. Version: {info['wc_version']}")
                return True, f"Connection successful (WooCommerce v{info['wc_version']})", info

            # Fallback to reading categories endpoint if system_status is restricted by permissions
            cat_url = self._get_api_url("products/categories?per_page=1")
            cat_resp = self.session.get(cat_url, auth=self._auth(), verify=self.verify_ssl, timeout=self.timeout)
            if cat_resp.status_code == 200:
                logger.info("[WooCommerce] Connection successful via categories check.")
                return True, "Connection successful (Read-only access verified).", {"status": "ok"}

            err_msg = f"HTTP {resp.status_code}: {resp.text[:200]}"
            logger.error(f"[WooCommerce] Connection failed: {err_msg}")
            return False, err_msg, {}

        except requests.exceptions.RequestException as e:
            logger.error(f"[WooCommerce] Connection request error: {e}")
            return False, f"Network/Connection error: {e}", {}

    def get_categories(
        self,
        parent: Optional[int] = None,
        per_page: int = 100,
        max_pages: int = 50
    ) -> List[Dict[str, Any]]:
        """
        Retrieves product categories with hierarchy and strict pagination safeguards.
        Prevents infinite loops by validating headers, checking page cycles, and enforcing max_pages.
        """
        if not self.is_configured():
            return []

        categories: List[Dict[str, Any]] = []
        seen_ids = set()
        page = 1
        expected_total: Optional[int] = None
        expected_total_pages: Optional[int] = None
        termination_reason = "max_pages_reached"

        while page <= max_pages:
            params: Dict[str, Any] = {"per_page": per_page, "page": page, "orderby": "name", "order": "asc"}
            if parent is not None:
                params["parent"] = parent

            url = self._get_api_url("products/categories")
            try:
                resp = self.session.get(url, auth=self._auth(), params=params, verify=self.verify_ssl, timeout=self.timeout)

                # Extract pagination metadata from WooCommerce headers
                if expected_total is None and "X-WP-Total" in resp.headers:
                    try:
                        expected_total = int(resp.headers["X-WP-Total"])
                    except (ValueError, TypeError):
                        pass
                if expected_total_pages is None and "X-WP-TotalPages" in resp.headers:
                    try:
                        expected_total_pages = int(resp.headers["X-WP-TotalPages"])
                    except (ValueError, TypeError):
                        pass

                if resp.status_code == 400:
                    # WordPress returns HTTP 400 rest_post_invalid_page_number when page > total pages
                    termination_reason = f"Page {page} exceeds available pages (HTTP 400 rest_post_invalid_page_number)"
                    logger.info(f"[WooCommerce] get_categories: {termination_reason}")
                    break
                elif resp.status_code != 200:
                    termination_reason = f"HTTP {resp.status_code} on page {page}"
                    logger.warning(f"[WooCommerce] get_categories failed on page {page}: {termination_reason}")
                    break

                batch = resp.json()
                if not batch or not isinstance(batch, list):
                    termination_reason = f"Empty or non-list response on page {page}"
                    logger.info(f"[WooCommerce] get_categories: {termination_reason}")
                    break

                # Cycle detection: check if batch items have already been processed
                new_items = []
                for cat in batch:
                    cid = cat.get("id")
                    if cid and cid not in seen_ids:
                        seen_ids.add(cid)
                        new_items.append(cat)

                logger.info(
                    f"[WooCommerce] get_categories [Page {page}]: "
                    f"Returned {len(batch)} items, {len(new_items)} new unique categories "
                    f"(Total unique so far: {len(seen_ids)}, Expected total: {expected_total or 'unknown'})"
                )

                if not new_items:
                    termination_reason = f"Duplicate/identical page detected at page {page}. Terminating to prevent infinite loop."
                    logger.warning(f"[WooCommerce] get_categories: {termination_reason}")
                    break

                categories.extend(new_items)

                # Check termination conditions
                if expected_total_pages is not None and page >= expected_total_pages:
                    termination_reason = f"Reached last page {page}/{expected_total_pages} (X-WP-TotalPages)"
                    break
                if expected_total is not None and len(seen_ids) >= expected_total:
                    termination_reason = f"Collected all {expected_total} expected categories (X-WP-Total)"
                    break
                if len(batch) < per_page:
                    termination_reason = f"Partial page on page {page} ({len(batch)} < {per_page})"
                    break

                page += 1

            except Exception as e:
                termination_reason = f"Exception on page {page}: {e}"
                logger.error(f"[WooCommerce] Exception during get_categories: {e}")
                break

        logger.info(f"[WooCommerce] get_categories completed. Processed {len(categories)} categories. Termination reason: {termination_reason}")
        return categories

    def resolve_category_by_url(self, category_url: str) -> Optional[Dict[str, Any]]:
        """
        Resolves a YourBrand category URL (e.g. /product-category/image-son/peripheriques/souris/)
        to its verified WooCommerce category ID and hierarchy.
        
        Returns:
            Dict containing {'id': int, 'name': str, 'slug': str, 'hierarchy': str} or None.
        """
        if not category_url or not self.is_configured():
            return None

        from urllib.parse import urlparse
        parsed = urlparse(category_url.strip())
        path_segments = [s.strip() for s in parsed.path.strip("/").split("/") if s.strip()]
        
        # Remove 'product-category' prefix if present
        if path_segments and path_segments[0] == "product-category":
            path_segments = path_segments[1:]

        if not path_segments:
            return None

        leaf_slug = path_segments[-1]
        parent_slugs = path_segments[:-1]

        logger.info(f"[WooCommerce] Resolving category URL '{category_url}' (Leaf slug: '{leaf_slug}', Parents: {parent_slugs})...")

        # Fetch all categories from WooCommerce store
        all_categories = self.get_categories(per_page=100)
        if not all_categories:
            logger.warning("[WooCommerce] Failed to fetch categories from store or category list is empty.")
            return None

        cat_by_id = {c["id"]: c for c in all_categories}
        matching_leaf_cats = [c for c in all_categories if c["slug"].lower() == leaf_slug.lower()]

        if not matching_leaf_cats:
            logger.warning(f"[WooCommerce] No category found with slug '{leaf_slug}'.")
            return None

        # Helper to construct parent slug chain
        def get_parent_chain(cat):
            chain = []
            curr_parent_id = cat.get("parent", 0)
            while curr_parent_id and curr_parent_id in cat_by_id:
                p_cat = cat_by_id[curr_parent_id]
                chain.append(p_cat["slug"].lower())
                curr_parent_id = p_cat.get("parent", 0)
            return list(reversed(chain))

        # Helper to construct hierarchy display string
        def get_hierarchy_names(cat):
            names = [cat["name"]]
            curr_parent_id = cat.get("parent", 0)
            while curr_parent_id and curr_parent_id in cat_by_id:
                p_cat = cat_by_id[curr_parent_id]
                names.append(p_cat["name"])
                curr_parent_id = p_cat.get("parent", 0)
            return " > ".join(reversed(names))

        # Check for exact hierarchy match
        for cat in matching_leaf_cats:
            cat_parents = get_parent_chain(cat)
            # If parent slugs were specified in URL, check match
            if parent_slugs:
                if cat_parents == [p.lower() for p in parent_slugs]:
                    result = {
                        "id": cat["id"],
                        "name": cat["name"],
                        "slug": cat["slug"],
                        "hierarchy": get_hierarchy_names(cat)
                    }
                    logger.info(f"[WooCommerce] Category resolved with certainty: {result}")
                    return result
            else:
                # Leaf slug without parent prefix
                result = {
                    "id": cat["id"],
                    "name": cat["name"],
                    "slug": cat["slug"],
                    "hierarchy": get_hierarchy_names(cat)
                }
                logger.info(f"[WooCommerce] Category resolved: {result}")
                return result

        # Fallback if parent match wasn't 100% identical but only 1 candidate exists
        if len(matching_leaf_cats) == 1:
            cat = matching_leaf_cats[0]
            result = {
                "id": cat["id"],
                "name": cat["name"],
                "slug": cat["slug"],
                "hierarchy": get_hierarchy_names(cat)
            }
            logger.info(f"[WooCommerce] Single matching category resolved: {result}")
            return result

        logger.warning(f"[WooCommerce] Ambiguous category resolution for '{category_url}'. Found {len(matching_leaf_cats)} candidates.")
        return None

    def get_category_by_slug_or_url(self, slug_or_url: str) -> Optional[Dict[str, Any]]:
        """Finds a WooCommerce category matching a given slug or category URL."""
        res = self.resolve_category_by_url(slug_or_url)
        if res:
            return res
        slug = slug_or_url.strip().rstrip("/").split("/")[-1]
        url = self._get_api_url("products/categories")
        try:
            resp = self.session.get(url, auth=self._auth(), params={"slug": slug}, verify=self.verify_ssl, timeout=self.timeout)
            if resp.status_code == 200:
                data = resp.json()
                if data and isinstance(data, list):
                    return data[0]
        except Exception as e:
            logger.error(f"[WooCommerce] Error retrieving category for slug '{slug}': {e}")
        return None

    def get_products_in_category(
        self,
        category_id: int,
        max_products: int = 500,
        per_page: int = 100,
        max_pages: int = 50
    ) -> List[Dict[str, Any]]:
        """
        Reads existing products in a given WooCommerce destination category.
        Includes robust pagination safeguards:
        - Detects repeated page contents / cycle detection.
        - Stops immediately when all expected products have been processed.
        - Enforces max_pages and handles empty/partial pages safely.
        - Detailed logging of each request with page number, returned count, unique count, expected total, and termination reason.
        """
        if not self.is_configured():
            return []

        products: List[Dict[str, Any]] = []
        seen_ids = set()
        page = 1
        expected_total: Optional[int] = None
        expected_total_pages: Optional[int] = None
        termination_reason = "max_pages_reached"

        while page <= max_pages and len(products) < max_products:
            url = self._get_api_url("products")
            params = {
                "category": category_id,
                "per_page": per_page,
                "page": page,
                "status": "publish"
            }
            try:
                resp = self.session.get(url, auth=self._auth(), params=params, verify=self.verify_ssl, timeout=self.timeout)

                # Read WordPress pagination headers
                if expected_total is None and "X-WP-Total" in resp.headers:
                    try:
                        expected_total = int(resp.headers["X-WP-Total"])
                    except (ValueError, TypeError):
                        pass
                if expected_total_pages is None and "X-WP-TotalPages" in resp.headers:
                    try:
                        expected_total_pages = int(resp.headers["X-WP-TotalPages"])
                    except (ValueError, TypeError):
                        pass

                if resp.status_code == 400:
                    termination_reason = f"Page {page} exceeds available pages (HTTP 400 rest_post_invalid_page_number)"
                    logger.info(f"[WooCommerce] get_products_in_category: {termination_reason}")
                    break
                elif resp.status_code != 200:
                    termination_reason = f"HTTP {resp.status_code} on page {page}"
                    logger.warning(f"[WooCommerce] get_products_in_category returned HTTP {resp.status_code}")
                    break

                batch = resp.json()
                if not batch or not isinstance(batch, list):
                    termination_reason = f"Empty or non-list response on page {page}"
                    logger.info(f"[WooCommerce] get_products_in_category: {termination_reason}")
                    break

                # Cycle detection: check if all IDs in batch were already seen
                new_products = []
                for p in batch:
                    pid = p.get("id")
                    if pid and pid not in seen_ids:
                        seen_ids.add(pid)
                        new_products.append(p)

                logger.info(
                    f"[WooCommerce] get_products_in_category #{category_id} [Page {page}]: "
                    f"Returned {len(batch)} items, {len(new_products)} new unique products "
                    f"(Total unique so far: {len(seen_ids)}, Expected total: {expected_total or 'unknown'})"
                )

                if not new_products:
                    termination_reason = f"Duplicate/identical page detected at page {page}. Terminating pagination to avoid infinite loop."
                    logger.warning(f"[WooCommerce] get_products_in_category: {termination_reason}")
                    break

                products.extend(new_products)

                if expected_total_pages is not None and page >= expected_total_pages:
                    termination_reason = f"Reached last page {page}/{expected_total_pages} (X-WP-TotalPages)"
                    break
                if expected_total is not None and len(seen_ids) >= expected_total:
                    termination_reason = f"Collected all {expected_total} expected products (X-WP-Total)"
                    break
                if len(products) >= max_products:
                    termination_reason = f"Reached max_products limit ({len(products)} >= {max_products})"
                    break
                if len(batch) < per_page:
                    termination_reason = f"Partial page on page {page} ({len(batch)} < {per_page})"
                    break

                page += 1

            except Exception as e:
                termination_reason = f"Exception on page {page}: {e}"
                logger.error(f"[WooCommerce] Error fetching products for category {category_id}: {e}")
                break

        logger.info(
            f"[WooCommerce] Retrieved {len(products)} products from category ID {category_id}. "
            f"Termination reason: {termination_reason}"
        )
        return products

    def get_product_by_id(self, product_id: int) -> Optional[Dict[str, Any]]:
        """Retrieves single product details by WooCommerce product ID."""
        if not self.is_configured():
            return None
        url = self._get_api_url(f"products/{product_id}")
        try:
            resp = self.session.get(url, auth=self._auth(), verify=self.verify_ssl, timeout=self.timeout)
            if resp.status_code == 200:
                return resp.json()
        except Exception as e:
            logger.error(f"[WooCommerce] Error fetching product ID {product_id}: {e}")
        return None

    def get_products_batch(self, product_ids: List[int]) -> Dict[int, Dict[str, Any]]:
        """
        Retrieves multiple products from WooCommerce by ID in batches of 100 using ?include=...
        Returns a dictionary mapping product_id -> product data dict.
        Deduplicates product_ids and logs batch progress safely.
        """
        if not self.is_configured() or not product_ids:
            return {}

        results: Dict[int, Dict[str, Any]] = {}
        # Deduplicate while preserving order
        valid_ids = list(dict.fromkeys([pid for pid in product_ids if pid and pid > 0]))
        chunk_size = 100
        total_chunks = (len(valid_ids) + chunk_size - 1) // chunk_size if valid_ids else 0

        for chunk_idx, i in enumerate(range(0, len(valid_ids), chunk_size), 1):
            chunk = valid_ids[i:i + chunk_size]
            url = self._get_api_url("products")
            params = {
                "include": ",".join(map(str, chunk)),
                "per_page": len(chunk)
            }
            try:
                resp = self.session.get(url, auth=self._auth(), params=params, verify=self.verify_ssl, timeout=self.timeout)
                if resp.status_code == 200:
                    batch = resp.json()
                    if isinstance(batch, list):
                        for p in batch:
                            pid = p.get("id")
                            if pid:
                                results[pid] = p
                        logger.info(
                            f"[WooCommerce] Batch chunk {chunk_idx}/{total_chunks}: "
                            f"Requested {len(chunk)} IDs, returned {len(batch)} products. Total unique: {len(results)}/{len(valid_ids)}"
                        )
                else:
                    logger.warning(f"[WooCommerce] Batch fetch returned HTTP {resp.status_code} for chunk {chunk_idx}/{total_chunks}")
            except Exception as e:
                logger.error(f"[WooCommerce] Error batch fetching products chunk {chunk_idx}: {e}")

        logger.info(f"[WooCommerce] Batch retrieval complete: {len(results)} of {len(valid_ids)} requested products retrieved.")
        return results

    # --- Approved Write Operations (Strictly Require User Approval) ---

    def create_product(
        self,
        product_payload: Dict[str, Any],
        user_approved: bool = False
    ) -> Tuple[bool, Optional[int], str, Dict[str, Any]]:
        """
        Creates a new product in WooCommerce and verifies category & Yoast SEO persistence.
        Requires user_approved=True. Never creates silently.
        
        Returns:
            Tuple of (success, product_id, message, verification_details)
        """
        if not user_approved:
            return False, None, "Operation blocked: Explicit user approval is required to create products in WooCommerce.", {}

        if not self.is_configured():
            return False, None, "WooCommerce credentials not configured.", {}

        # Validate that categories is NOT empty
        assigned_cats = product_payload.get("categories", [])
        if not assigned_cats or not assigned_cats[0].get("id"):
            return False, None, "Operation blocked: Product category is missing or empty. Cannot create uncategorized product.", {}

        # Sanitize descriptions of any unwanted CSS blocks or Qt wrappers
        from core.description_cleaner import strip_unwanted_css
        if "description" in product_payload and product_payload["description"]:
            product_payload["description"] = strip_unwanted_css(product_payload["description"])
        if "short_description" in product_payload and product_payload["short_description"]:
            product_payload["short_description"] = strip_unwanted_css(product_payload["short_description"])

        url = self._get_api_url("products")
        logger.info(f"[WooCommerce] Creating approved product: '{product_payload.get('name')}' with Category ID: {assigned_cats}...")

        try:
            resp = self.session.post(
                url,
                auth=self._auth(),
                json=product_payload,
                verify=self.verify_ssl,
                timeout=self.timeout
            )
            if resp.status_code in [200, 201]:
                created_data = resp.json()
                new_id = created_data.get("id")
                logger.info(f"[WooCommerce] Product successfully created with ID #{new_id}")

                # READ-BACK VERIFICATION: Verify category and Yoast SEO persistence
                verif_details = self._verify_created_product_persistence(new_id, product_payload)
                msg = f"Product created (ID #{new_id}). Category verified: {verif_details.get('category_verified')}. SEO verified: {verif_details.get('seo_verified')}."
                return True, new_id, msg, verif_details

            err = f"HTTP {resp.status_code}: {resp.text}"
            logger.error(f"[WooCommerce] Product creation failed: {err}")
            return False, None, err, {}

        except Exception as e:
            logger.error(f"[WooCommerce] Exception during product creation: {e}", exc_info=True)
            return False, None, f"Network/API Error: {e}", {}

    def update_product_fields(
        self,
        product_id: int,
        fields_payload: Dict[str, Any],
        user_approved: bool = False,
        note: str = ""
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """
        Safely updates specific fields (e.g. short_description, categories, meta_data) on an existing product.
        Requires user_approved=True. Never overwrites unspecified fields.
        """
        if not user_approved:
            return False, "Operation blocked: Explicit user approval is required to update product.", {}

        if not self.is_configured():
            return False, "WooCommerce credentials not configured.", {}

        if not product_id or product_id <= 0:
            return False, f"Invalid product ID: {product_id}", {}

        # Sanitize descriptions of any unwanted CSS blocks or Qt wrappers
        from core.description_cleaner import strip_unwanted_css
        if "description" in fields_payload and fields_payload["description"]:
            fields_payload["description"] = strip_unwanted_css(fields_payload["description"])
        if "short_description" in fields_payload and fields_payload["short_description"]:
            fields_payload["short_description"] = strip_unwanted_css(fields_payload["short_description"])

        url = self._get_api_url(f"products/{product_id}")
        logger.info(f"[WooCommerce] Updating product #{product_id} fields: {list(fields_payload.keys())} (Note: {note})...")

        try:
            resp = self.session.put(
                url,
                auth=self._auth(),
                json=fields_payload,
                verify=self.verify_ssl,
                timeout=self.timeout
            )
            if resp.status_code == 200:
                updated_data = resp.json()
                logger.info(f"[WooCommerce] Product #{product_id} updated successfully.")
                verif_details = self._verify_created_product_persistence(product_id, fields_payload)
                msg = f"Product #{product_id} updated successfully. Category verified: {verif_details.get('category_verified')}. SEO verified: {verif_details.get('seo_verified')}."
                return True, msg, verif_details

            err = f"HTTP {resp.status_code}: {resp.text}"
            logger.error(f"[WooCommerce] Product update failed: {err}")
            return False, err, {}

        except Exception as e:
            logger.error(f"[WooCommerce] Exception during product update #{product_id}: {e}", exc_info=True)
            return False, f"Network/API Error: {e}", {}

    def _verify_created_product_persistence(self, product_id: int, expected_payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Reads back the product from WooCommerce to verify that category and Yoast SEO metadata actually persisted.
        """
        verif = {
            "category_verified": False,
            "stock_status_verified": False,
            "seo_focuskw_verified": False,
            "seo_title_verified": False,
            "seo_metadesc_verified": False,
            "seo_verified": False,
            "short_description_verified": False,
            "images_verified": False,
            "read_back_product": None
        }
        product = self.get_product_by_id(product_id)
        if not product:
            logger.warning(f"[WooCommerce] Could not read back product #{product_id} for persistence verification.")
            return verif

        verif["read_back_product"] = product

        # 1. Verify Category
        expected_cats = [c.get("id") for c in expected_payload.get("categories", []) if c.get("id")]
        actual_cats = [c.get("id") for c in product.get("categories", [])]
        if expected_cats:
            verif["category_verified"] = all(ec in actual_cats for ec in expected_cats)
        else:
            verif["category_verified"] = len(actual_cats) > 0

        # 2. Verify Stock Status
        if "stock_status" in expected_payload:
            verif["stock_status_verified"] = (product.get("stock_status") == expected_payload["stock_status"])
        else:
            verif["stock_status_verified"] = True

        # 3. Verify Short Description
        if expected_payload.get("short_description"):
            verif["short_description_verified"] = bool(product.get("short_description", "").strip())

        # 4. Verify Images
        if expected_payload.get("images"):
            verif["images_verified"] = len(product.get("images", [])) > 0

        # 5. Verify Yoast Meta
        meta_dict = {m.get("key"): m.get("value") for m in product.get("meta_data", [])}
        expected_meta = {m.get("key"): m.get("value") for m in expected_payload.get("meta_data", [])}

        if "_yoast_wpseo_focuskw" in expected_meta:
            verif["seo_focuskw_verified"] = (meta_dict.get("_yoast_wpseo_focuskw") == expected_meta["_yoast_wpseo_focuskw"])
        if "_yoast_wpseo_title" in expected_meta and expected_meta["_yoast_wpseo_title"]:
            verif["seo_title_verified"] = (meta_dict.get("_yoast_wpseo_title") == expected_meta["_yoast_wpseo_title"])
        else:
            verif["seo_title_verified"] = True
        if "_yoast_wpseo_metadesc" in expected_meta:
            verif["seo_metadesc_verified"] = (meta_dict.get("_yoast_wpseo_metadesc") == expected_meta["_yoast_wpseo_metadesc"])

        verif["seo_verified"] = verif["seo_focuskw_verified"] and verif["seo_metadesc_verified"]

        logger.info(f"[WooCommerce] Persistence verification for #{product_id}: Category={verif['category_verified']}, Stock={verif['stock_status_verified']}, FocusKW={verif['seo_focuskw_verified']}, MetaDesc={verif['seo_metadesc_verified']}, ShortDesc={verif['short_description_verified']}")
        return verif

    def update_product_price_and_stock(
        self,
        product_id: int,
        new_price: Optional[float] = None,
        stock_status: Optional[str] = None,
        manage_stock: Optional[bool] = None,
        user_approved: bool = False,
        note: str = ""
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """
        Updates regular price and/or stock status for a verified WooCommerce product.
        Strictly requires user_approved=True. Never updates silently.
        Preserves existing manage_stock setting unless explicitly specified.
        Verifies that WooCommerce actually persisted the updated stock status and price.
        """
        if not user_approved:
            return False, "Operation blocked: Explicit user approval is required to update product.", {}

        if not self.is_configured():
            return False, "WooCommerce credentials not configured.", {}

        if not product_id or product_id <= 0:
            return False, f"Invalid product ID: {product_id}", {}

        payload: Dict[str, Any] = {}
        if new_price is not None and new_price > 0:
            payload["regular_price"] = f"{new_price:.2f}"

        if stock_status:
            clean_stock = stock_status.strip().lower()
            if clean_stock in ["instock", "in_stock", "disponible"]:
                clean_stock = "instock"
            elif clean_stock in ["outofstock", "out_of_stock", "rupture", "épuisé"]:
                clean_stock = "outofstock"
            elif clean_stock in ["onbackorder", "on_backorder"]:
                clean_stock = "onbackorder"
            else:
                clean_stock = "outofstock"
            payload["stock_status"] = clean_stock

        if manage_stock is not None:
            payload["manage_stock"] = manage_stock

        if not payload:
            return False, "No valid price or stock status provided to update.", {}

        url = self._get_api_url(f"products/{product_id}")
        logger.info(f"[WooCommerce] Updating product #{product_id} payload: {payload} (Note: {note})...")

        try:
            resp = self.session.put(
                url,
                auth=self._auth(),
                json=payload,
                verify=self.verify_ssl,
                timeout=self.timeout
            )
            if resp.status_code == 200:
                resp_data = resp.json()
                logger.info(f"[WooCommerce] Product #{product_id} updated successfully: {payload}")

                # Read-back persistence verification
                stock_verified = True
                price_verified = True
                if "stock_status" in payload:
                    actual_stock = resp_data.get("stock_status")
                    expected_stock = payload["stock_status"]
                    stock_verified = (actual_stock == expected_stock)
                    if not stock_verified:
                        logger.warning(f"[WooCommerce] Stock status persistence mismatch for #{product_id}: expected '{expected_stock}', got '{actual_stock}'")

                if "regular_price" in payload:
                    actual_price = float(resp_data.get("regular_price") or 0.0)
                    expected_price = float(payload["regular_price"])
                    price_verified = (abs(actual_price - expected_price) < 0.01)
                    if not price_verified:
                        logger.warning(f"[WooCommerce] Price persistence mismatch for #{product_id}: expected '{expected_price}', got '{actual_price}'")

                if stock_verified and price_verified:
                    msg = f"Product #{product_id} successfully updated (price={payload.get('regular_price')}, stock={payload.get('stock_status')})."
                    return True, msg, resp_data
                else:
                    msg = f"Update succeeded with HTTP 200 but persistence verification failed (stock_verified={stock_verified}, price_verified={price_verified})."
                    return False, msg, resp_data

            err = f"HTTP {resp.status_code}: {resp.text}"
            logger.error(f"[WooCommerce] Price/stock update failed for #{product_id}: {err}")
            return False, err, {}

        except Exception as e:
            logger.error(f"[WooCommerce] Error updating price/stock for #{product_id}: {e}", exc_info=True)
            return False, f"Network/API Error: {e}", {}

    def update_product_price(
        self,
        product_id: int,
        new_price: float,
        user_approved: bool = False,
        note: str = ""
    ) -> Tuple[bool, str]:
        """
        Updates regular price for a verified product.
        Requires user_approved=True. Never updates price silently.
        """
        success, msg, _ = self.update_product_price_and_stock(
            product_id=product_id,
            new_price=new_price,
            stock_status=None,
            user_approved=user_approved,
            note=note
        )
        if success:
            return True, f"Price successfully updated to {new_price:.2f} MAD"
        return False, msg


from core.path_manager import paths


def load_client_from_settings(client: WooCommerceClient, config_path: str = None):
    """Loads WooCommerce configuration from settings.json if present."""
    import os
    if not config_path:
        config_path = str(paths.config_dir / "settings.json")
    if os.path.exists(config_path):
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                wc = data.get("woocommerce", {})
                client.store_url = (wc.get("store_url") or "").rstrip("/")
                client.consumer_key = wc.get("consumer_key") or ""
                client.consumer_secret = wc.get("consumer_secret") or ""
                client.verify_ssl = wc.get("verify_ssl", True)
                client.timeout = wc.get("timeout", 30)
                logger.debug(f"[WooCommerce] Loaded configuration from {config_path}")
        except Exception as e:
            logger.error(f"[WooCommerce] Could not load settings from {config_path}: {e}")


# Global instance
woo_client = WooCommerceClient()
load_client_from_settings(woo_client)
