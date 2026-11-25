"""
SQLite Database Manager for PixelTech Scanner.
Provides schema creation, indexing, migrations, backup/restore, and thread-safe CRUD methods.
"""

import os
import json
import sqlite3
import shutil
from datetime import datetime
from typing import Optional, List, Dict, Any, Tuple

from core.logging_manager import logger
from database.models import (
    TrackedProduct,
    PriceStockHistory,
    CategoryPricingRule,
    ReviewQueueItem,
    OperationLog,
)
from core.path_manager import paths

DEFAULT_DB_PATH = str(paths.db_path)
BACKUPS_DIR = str(paths.backups_dir)


class DatabaseManager:
    """Manages SQLite database connections, schema migrations, and queries."""

    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        self.db_path = db_path
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        os.makedirs(BACKUPS_DIR, exist_ok=True)
        self.initialize_schema()

    def get_connection(self) -> sqlite3.Connection:
        """Returns a sqlite3 connection configured with foreign keys and dict-like row factory."""
        conn = sqlite3.connect(self.db_path, timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def initialize_schema(self) -> None:
        """Creates tables and indexes if they do not exist."""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # 1. Tracked Products Table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS tracked_products (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                woo_product_id INTEGER,
                woo_sku TEXT,
                title TEXT NOT NULL,
                supplier_name TEXT NOT NULL,
                supplier_product_url TEXT NOT NULL UNIQUE,
                supplier_sku TEXT,
                supplier_reference TEXT,
                supplier_category_url TEXT,
                pixatech_category_url TEXT,
                pixatech_category_id INTEGER,
                pricing_rule_id INTEGER,
                last_supplier_price REAL,
                last_pixatech_price REAL,
                last_availability TEXT DEFAULT 'unknown',
                last_scan_date TEXT,
                tracking_status TEXT DEFAULT 'active',
                raw_data TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """)

            cursor.execute("CREATE INDEX IF NOT EXISTS idx_tp_woo_product_id ON tracked_products(woo_product_id);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_tp_woo_sku ON tracked_products(woo_sku);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_tp_supplier_sku ON tracked_products(supplier_sku);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_tp_supplier_ref ON tracked_products(supplier_reference);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_tp_supplier_url ON tracked_products(supplier_product_url);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_tp_tracking_status ON tracked_products(tracking_status);")

            # 2. Price and Stock History Table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS price_stock_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tracked_product_id INTEGER NOT NULL,
                supplier_price REAL,
                pixatech_price REAL,
                proposed_pixatech_price REAL,
                availability TEXT,
                verification_timestamp TEXT NOT NULL,
                supplier_page_status INTEGER DEFAULT 200,
                scan_result TEXT DEFAULT 'success',
                price_rule_used TEXT,
                operation_id TEXT,
                FOREIGN KEY (tracked_product_id) REFERENCES tracked_products(id) ON DELETE CASCADE
            );
            """)

            cursor.execute("CREATE INDEX IF NOT EXISTS idx_psh_tracked_id ON price_stock_history(tracked_product_id);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_psh_timestamp ON price_stock_history(verification_timestamp);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_psh_operation_id ON price_stock_history(operation_id);")

            # 3. Category & Pricing Rules Table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS category_pricing_rules (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                supplier_name TEXT NOT NULL,
                supplier_category_url TEXT NOT NULL,
                pixatech_category_url TEXT NOT NULL,
                pixatech_category_id INTEGER,
                pricing_mode TEXT NOT NULL, -- 'fixed' or 'percentage'
                margin_value REAL NOT NULL,
                stock_ordering_validated INTEGER DEFAULT 1,
                is_active INTEGER DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(supplier_name, supplier_category_url, pixatech_category_url)
            );
            """)

            # 4. Review Queue Table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS review_queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_title TEXT NOT NULL,
                supplier_name TEXT NOT NULL,
                supplier_product_url TEXT,
                supplier_sku TEXT,
                supplier_reference TEXT,
                supplier_price REAL,
                reason TEXT NOT NULL,
                details TEXT,
                status TEXT DEFAULT 'pending', -- 'pending', 'approved', 'rejected', 'resolved'
                created_at TEXT NOT NULL,
                resolved_at TEXT,
                operation_id TEXT
            );
            """)

            cursor.execute("CREATE INDEX IF NOT EXISTS idx_rq_status ON review_queue(status);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_rq_supplier_url ON review_queue(supplier_product_url);")

            # 5. Operation Logs Table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS operation_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                operation_id TEXT NOT NULL UNIQUE,
                operation_type TEXT NOT NULL,
                supplier_name TEXT,
                category_url TEXT,
                items_processed INTEGER DEFAULT 0,
                items_succeeded INTEGER DEFAULT 0,
                items_failed INTEGER DEFAULT 0,
                status TEXT NOT NULL, -- 'in_progress', 'completed', 'failed', 'stopped_early'
                stop_reason TEXT,
                details TEXT,
                created_at TEXT NOT NULL,
                completed_at TEXT
            );
            """)

            cursor.execute("CREATE INDEX IF NOT EXISTS idx_op_id ON operation_logs(operation_id);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_op_created_at ON operation_logs(created_at);")

            # Seed default Souris rule if table is empty
            cursor.execute("SELECT COUNT(*) FROM category_pricing_rules")
            if cursor.fetchone()[0] == 0:
                now_str = datetime.now().isoformat()
                cursor.execute("""
                INSERT INTO category_pricing_rules (
                    supplier_name, supplier_category_url, pixatech_category_url,
                    pricing_mode, margin_value, stock_ordering_validated, is_active,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    "SupplierA",
                    "https://suppliera.example/product-category/peripheriques/souris/",
                    "https://pixatech.ma/product-category/image-son/peripheriques/souris/",
                    "fixed",
                    50.0,
                    1,
                    1,
                    now_str,
                    now_str
                ))

            conn.commit()

    # --- Backup & Recovery ---

    def backup_database(self, custom_path: Optional[str] = None) -> str:
        """Creates a timestamped snapshot of the SQLite database."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        target_dir = os.path.dirname(custom_path) if custom_path else BACKUPS_DIR
        os.makedirs(target_dir, exist_ok=True)
        backup_file = custom_path or os.path.join(target_dir, f"scanner_backup_{timestamp}.db")

        # Use SQLite backup API for online atomic backup
        with self.get_connection() as src_conn:
            dest_conn = sqlite3.connect(backup_file)
            src_conn.backup(dest_conn)
            dest_conn.close()

        logger.info(f"Database backup created successfully at: {backup_file}")
        return backup_file

    def restore_database(self, backup_file: str) -> bool:
        """Restores the database from a backup file."""
        if not os.path.exists(backup_file):
            logger.error(f"Cannot restore: Backup file not found: {backup_file}")
            return False

        # First back up current state
        self.backup_database()

        # Copy over
        shutil.copy2(backup_file, self.db_path)
        logger.info(f"Database successfully restored from {backup_file}")
        return True

    # --- Tracked Products CRUD ---

    def save_tracked_product(self, product: TrackedProduct) -> int:
        """Inserts or updates a tracked product based on supplier_product_url."""
        now = datetime.now().isoformat()
        with self.get_connection() as conn:
            cursor = conn.cursor()
            if product.id:
                cursor.execute("""
                UPDATE tracked_products SET
                    woo_product_id = ?, woo_sku = ?, title = ?, supplier_name = ?,
                    supplier_sku = ?, supplier_reference = ?, supplier_category_url = ?,
                    pixatech_category_url = ?, pixatech_category_id = ?, pricing_rule_id = ?,
                    last_supplier_price = ?, last_pixatech_price = ?, last_availability = ?,
                    last_scan_date = ?, tracking_status = ?, raw_data = ?, updated_at = ?
                WHERE id = ?
                """, (
                    product.woo_product_id, product.woo_sku, product.title, product.supplier_name,
                    product.supplier_sku, product.supplier_reference, product.supplier_category_url,
                    product.pixatech_category_url, product.pixatech_category_id, product.pricing_rule_id,
                    product.last_supplier_price, product.last_pixatech_price, product.last_availability,
                    product.last_scan_date or now, product.tracking_status, product.raw_data, now,
                    product.id
                ))
                record_id = product.id
            else:
                cursor.execute("""
                INSERT INTO tracked_products (
                    woo_product_id, woo_sku, title, supplier_name, supplier_product_url,
                    supplier_sku, supplier_reference, supplier_category_url,
                    pixatech_category_url, pixatech_category_id, pricing_rule_id,
                    last_supplier_price, last_pixatech_price, last_availability,
                    last_scan_date, tracking_status, raw_data, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(supplier_product_url) DO UPDATE SET
                    woo_product_id = excluded.woo_product_id,
                    woo_sku = COALESCE(excluded.woo_sku, tracked_products.woo_sku),
                    title = excluded.title,
                    supplier_sku = COALESCE(excluded.supplier_sku, tracked_products.supplier_sku),
                    supplier_reference = COALESCE(excluded.supplier_reference, tracked_products.supplier_reference),
                    last_supplier_price = excluded.last_supplier_price,
                    last_pixatech_price = COALESCE(excluded.last_pixatech_price, tracked_products.last_pixatech_price),
                    last_availability = excluded.last_availability,
                    last_scan_date = excluded.last_scan_date,
                    updated_at = excluded.updated_at
                """, (
                    product.woo_product_id, product.woo_sku, product.title, product.supplier_name,
                    product.supplier_product_url, product.supplier_sku, product.supplier_reference,
                    product.supplier_category_url, product.pixatech_category_url, product.pixatech_category_id,
                    product.pricing_rule_id, product.last_supplier_price, product.last_pixatech_price,
                    product.last_availability, product.last_scan_date or now, product.tracking_status,
                    product.raw_data, now, now
                ))
                record_id = cursor.lastrowid
            conn.commit()
            return record_id

    def get_tracked_product_by_url(self, url: str) -> Optional[TrackedProduct]:
        """Retrieves a tracked product by supplier URL."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM tracked_products WHERE supplier_product_url = ?", (url.strip(),))
            row = cursor.fetchone()
            return self._row_to_tracked_product(row) if row else None

    def get_tracked_product_by_sku(self, sku: str) -> Optional[TrackedProduct]:
        """Retrieves a tracked product by WooCommerce SKU or supplier SKU."""
        if not sku:
            return None
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM tracked_products WHERE woo_sku = ? OR supplier_sku = ? OR supplier_reference = ?", (sku.strip(), sku.strip(), sku.strip()))
            row = cursor.fetchone()
            return self._row_to_tracked_product(row) if row else None

    def get_tracked_product_by_woo_id(self, woo_id: int) -> Optional[TrackedProduct]:
        """Retrieves a tracked product by WooCommerce product ID."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM tracked_products WHERE woo_product_id = ?", (woo_id,))
            row = cursor.fetchone()
            return self._row_to_tracked_product(row) if row else None

    def list_tracked_products(
        self,
        supplier_name: Optional[str] = None,
        category_url: Optional[str] = None,
        category_urls: Optional[List[str]] = None,
        status: str = "active"
    ) -> List[TrackedProduct]:
        """Lists tracked products with optional filtering."""
        query = "SELECT * FROM tracked_products WHERE 1=1"
        params: List[Any] = []
        if supplier_name:
            query += " AND supplier_name = ?"
            params.append(supplier_name)
        if category_urls:
            unique_urls = list(dict.fromkeys([u for u in category_urls if u]))
            if unique_urls:
                placeholders = ",".join("?" for _ in unique_urls)
                query += f" AND (supplier_category_url IN ({placeholders}) OR pixatech_category_url IN ({placeholders}))"
                params.extend(unique_urls)
                params.extend(unique_urls)
            else:
                query += " AND 1=0"
        elif category_url:
            query += " AND (supplier_category_url = ? OR pixatech_category_url = ?)"
            params.extend([category_url, category_url])
        if status and status != "all":
            query += " AND tracking_status = ?"
            params.append(status)
        query += " ORDER BY id DESC"

        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(query, params)
            return [self._row_to_tracked_product(r) for r in cursor.fetchall()]

    # --- Price and Stock History ---

    def add_price_stock_history(self, history: PriceStockHistory) -> int:
        """Inserts a historical snapshot for a product verification."""
        now = datetime.now().isoformat()
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            INSERT INTO price_stock_history (
                tracked_product_id, supplier_price, pixatech_price,
                proposed_pixatech_price, availability, verification_timestamp,
                supplier_page_status, scan_result, price_rule_used, operation_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                history.tracked_product_id, history.supplier_price, history.pixatech_price,
                history.proposed_pixatech_price, history.availability,
                history.verification_timestamp or now, history.supplier_page_status,
                history.scan_result, history.price_rule_used, history.operation_id
            ))
            conn.commit()
            return cursor.lastrowid

    def get_history_for_product(self, tracked_product_id: int, limit: int = 50) -> List[Dict[str, Any]]:
        """Returns snapshot history records for a tracked product."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            SELECT * FROM price_stock_history
            WHERE tracked_product_id = ?
            ORDER BY verification_timestamp DESC
            LIMIT ?
            """, (tracked_product_id, limit))
            return [dict(r) for r in cursor.fetchall()]

    # --- Category Pricing Rules ---

    def save_pricing_rule(self, rule: CategoryPricingRule) -> int:
        """Saves or updates a pricing rule."""
        now = datetime.now().isoformat()
        with self.get_connection() as conn:
            cursor = conn.cursor()
            if rule.id:
                cursor.execute("""
                UPDATE category_pricing_rules SET
                    supplier_name = ?, supplier_category_url = ?, pixatech_category_url = ?,
                    pixatech_category_id = ?, pricing_mode = ?, margin_value = ?,
                    stock_ordering_validated = ?, is_active = ?, updated_at = ?
                WHERE id = ?
                """, (
                    rule.supplier_name, rule.supplier_category_url, rule.pixatech_category_url,
                    rule.pixatech_category_id, rule.pricing_mode, rule.margin_value,
                    1 if rule.stock_ordering_validated else 0,
                    1 if rule.is_active else 0,
                    now, rule.id
                ))
                rule_id = rule.id
            else:
                cursor.execute("""
                INSERT INTO category_pricing_rules (
                    supplier_name, supplier_category_url, pixatech_category_url,
                    pixatech_category_id, pricing_mode, margin_value,
                    stock_ordering_validated, is_active, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(supplier_name, supplier_category_url, pixatech_category_url) DO UPDATE SET
                    pixatech_category_id = COALESCE(excluded.pixatech_category_id, category_pricing_rules.pixatech_category_id),
                    pricing_mode = excluded.pricing_mode,
                    margin_value = excluded.margin_value,
                    stock_ordering_validated = excluded.stock_ordering_validated,
                    is_active = excluded.is_active,
                    updated_at = excluded.updated_at
                """, (
                    rule.supplier_name, rule.supplier_category_url, rule.pixatech_category_url,
                    rule.pixatech_category_id, rule.pricing_mode, rule.margin_value,
                    1 if rule.stock_ordering_validated else 0,
                    1 if rule.is_active else 0,
                    now, now
                ))
                rule_id = cursor.lastrowid
            conn.commit()
            return rule_id

    def list_pricing_rules(self) -> List[CategoryPricingRule]:
        """Lists all active and inactive category pricing rules."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM category_pricing_rules ORDER BY id ASC")
            rules = []
            for r in cursor.fetchall():
                rules.append(CategoryPricingRule(
                    id=r["id"],
                    supplier_name=r["supplier_name"],
                    supplier_category_url=r["supplier_category_url"],
                    pixatech_category_url=r["pixatech_category_url"],
                    pixatech_category_id=r["pixatech_category_id"],
                    pricing_mode=r["pricing_mode"],
                    margin_value=r["margin_value"],
                    stock_ordering_validated=bool(r["stock_ordering_validated"]),
                    is_active=bool(r["is_active"]),
                    created_at=r["created_at"],
                    updated_at=r["updated_at"]
                ))
            return rules

    def find_matching_rule(self, supplier_name: str, supplier_category_url: Optional[str] = None, pixatech_category_url: Optional[str] = None) -> Optional[CategoryPricingRule]:
        """Finds the most specific active pricing rule."""
        rules = self.list_pricing_rules()
        active_rules = [r for r in rules if r.is_active and r.supplier_name.lower() == supplier_name.lower()]

        # Try exact match on both URLs
        if supplier_category_url and pixatech_category_url:
            for r in active_rules:
                if r.supplier_category_url.rstrip("/") == supplier_category_url.rstrip("/") and \
                   r.pixatech_category_url.rstrip("/") == pixatech_category_url.rstrip("/"):
                    return r

        # Try match on supplier category URL
        if supplier_category_url:
            for r in active_rules:
                if r.supplier_category_url.rstrip("/") == supplier_category_url.rstrip("/"):
                    return r

        # Try match on Pixatech category URL
        if pixatech_category_url:
            for r in active_rules:
                if r.pixatech_category_url.rstrip("/") == pixatech_category_url.rstrip("/"):
                    return r

        return None

    # --- Review Queue CRUD ---

    def add_to_review_queue(self, item: ReviewQueueItem) -> int:
        """Adds a candidate to the review queue."""
        now = datetime.now().isoformat()
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            INSERT INTO review_queue (
                product_title, supplier_name, supplier_product_url,
                supplier_sku, supplier_reference, supplier_price,
                reason, details, status, created_at, operation_id
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                item.product_title, item.supplier_name, item.supplier_product_url,
                item.supplier_sku, item.supplier_reference, item.supplier_price,
                item.reason, item.details, item.status or "pending", now, item.operation_id
            ))
            conn.commit()
            return cursor.lastrowid

    def list_review_queue(self, status: str = "pending") -> List[ReviewQueueItem]:
        """Lists items in review queue by status."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            if status and status != "all":
                cursor.execute("SELECT * FROM review_queue WHERE status = ? ORDER BY id DESC", (status,))
            else:
                cursor.execute("SELECT * FROM review_queue ORDER BY id DESC")
            items = []
            for r in cursor.fetchall():
                items.append(ReviewQueueItem(
                    id=r["id"],
                    product_title=r["product_title"],
                    supplier_name=r["supplier_name"],
                    supplier_product_url=r["supplier_product_url"],
                    supplier_sku=r["supplier_sku"],
                    supplier_reference=r["supplier_reference"],
                    supplier_price=r["supplier_price"],
                    reason=r["reason"],
                    details=r["details"],
                    status=r["status"],
                    created_at=r["created_at"],
                    resolved_at=r["resolved_at"],
                    operation_id=r["operation_id"]
                ))
            return items

    def resolve_review_item(self, item_id: int, new_status: str = "resolved") -> bool:
        """Updates the status of a review queue item."""
        now = datetime.now().isoformat()
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE review_queue SET status = ?, resolved_at = ? WHERE id = ?", (new_status, now, item_id))
            conn.commit()
            return cursor.rowcount > 0

    # --- Operation Logs ---

    def create_operation_log(self, op: OperationLog) -> int:
        """Records the start of a background or user operation."""
        now = datetime.now().isoformat()
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            INSERT INTO operation_logs (
                operation_id, operation_type, supplier_name, category_url,
                items_processed, items_succeeded, items_failed, status,
                stop_reason, details, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                op.operation_id, op.operation_type, op.supplier_name, op.category_url,
                op.items_processed, op.items_succeeded, op.items_failed, op.status,
                op.stop_reason, op.details, now
            ))
            conn.commit()
            return cursor.lastrowid

    def update_operation_log(self, op_id: str, items_processed: int, items_succeeded: int, items_failed: int, status: str, stop_reason: Optional[str] = None, details: Optional[str] = None) -> None:
        """Updates an operation log upon completion or early stop."""
        now = datetime.now().isoformat()
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
            UPDATE operation_logs SET
                items_processed = ?, items_succeeded = ?, items_failed = ?,
                status = ?, stop_reason = ?, details = COALESCE(?, details),
                completed_at = ?
            WHERE operation_id = ?
            """, (items_processed, items_succeeded, items_failed, status, stop_reason, details, now, op_id))
            conn.commit()

    def list_recent_operations(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Lists recent operations."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM operation_logs ORDER BY id DESC LIMIT ?", (limit,))
            return [dict(r) for r in cursor.fetchall()]

    # --- Real Dashboard Statistics ---

    def get_dashboard_statistics(self) -> Dict[str, Any]:
        """Calculates real dashboard statistics directly from SQLite tables."""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # Total tracked
            cursor.execute("SELECT COUNT(*) FROM tracked_products")
            total_tracked = cursor.fetchone()[0]

            # Total imported (products with woo_product_id > 0)
            cursor.execute("SELECT COUNT(*) FROM tracked_products WHERE woo_product_id IS NOT NULL AND woo_product_id > 0")
            total_imported = cursor.fetchone()[0]

            # In stock
            cursor.execute("SELECT COUNT(*) FROM tracked_products WHERE last_availability = 'in_stock'")
            in_stock = cursor.fetchone()[0]

            # Out of stock
            cursor.execute("SELECT COUNT(*) FROM tracked_products WHERE last_availability = 'out_of_stock'")
            out_of_stock = cursor.fetchone()[0]

            # Products requiring review (pending items in review_queue)
            cursor.execute("SELECT COUNT(*) FROM review_queue WHERE status = 'pending'")
            pending_review = cursor.fetchone()[0]

            # Products with price changes in recent history
            cursor.execute("""
            SELECT COUNT(DISTINCT tracked_product_id) FROM price_stock_history
            WHERE scan_result = 'price_changed'
            """)
            price_changes = cursor.fetchone()[0]

            # Last successful scan
            cursor.execute("""
            SELECT created_at FROM operation_logs
            WHERE operation_type IN ('import_scan', 'update_scan') AND status IN ('completed', 'stopped_early')
            ORDER BY id DESC LIMIT 1
            """)
            last_scan_row = cursor.fetchone()
            last_scan = last_scan_row[0] if last_scan_row else "Never"

            # Last import operation
            cursor.execute("""
            SELECT created_at FROM operation_logs
            WHERE operation_type = 'woo_import' AND status = 'completed'
            ORDER BY id DESC LIMIT 1
            """)
            last_import_row = cursor.fetchone()
            last_import = last_import_row[0] if last_import_row else "Never"

            # Last update operation
            cursor.execute("""
            SELECT created_at FROM operation_logs
            WHERE operation_type = 'woo_update' AND status = 'completed'
            ORDER BY id DESC LIMIT 1
            """)
            last_update_row = cursor.fetchone()
            last_update = last_update_row[0] if last_update_row else "Never"

            # Recent errors count (operations failed or history error)
            cursor.execute("SELECT COUNT(*) FROM operation_logs WHERE status = 'failed'")
            recent_errors_count = cursor.fetchone()[0]

            return {
                "total_tracked": total_tracked,
                "total_imported": total_imported,
                "in_stock": in_stock,
                "out_of_stock": out_of_stock,
                "pending_review": pending_review,
                "price_changes": price_changes,
                "last_scan": last_scan,
                "last_import": last_import,
                "last_update": last_update,
                "recent_errors": recent_errors_count,
            }

    @staticmethod
    def _row_to_tracked_product(row: sqlite3.Row) -> TrackedProduct:
        return TrackedProduct(
            id=row["id"],
            woo_product_id=row["woo_product_id"],
            woo_sku=row["woo_sku"],
            title=row["title"],
            supplier_name=row["supplier_name"],
            supplier_product_url=row["supplier_product_url"],
            supplier_sku=row["supplier_sku"],
            supplier_reference=row["supplier_reference"],
            supplier_category_url=row["supplier_category_url"],
            pixatech_category_url=row["pixatech_category_url"],
            pixatech_category_id=row["pixatech_category_id"],
            pricing_rule_id=row["pricing_rule_id"],
            last_supplier_price=row["last_supplier_price"],
            last_pixatech_price=row["last_pixatech_price"],
            last_availability=row["last_availability"],
            last_scan_date=row["last_scan_date"],
            tracking_status=row["tracking_status"],
            raw_data=row["raw_data"],
            created_at=row["created_at"],
            updated_at=row["updated_at"]
        )


# Global instance
db_manager = DatabaseManager()
