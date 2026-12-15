# PIXELTECH SCANNER — Production Windows Desktop Application

**PixelTech Scanner** is a production-grade Windows 11 desktop application developed in Python (PySide6) for managing supplier product imports and continuous price/stock monitoring for **your own** WooCommerce store.

> **Make it yours:** in this project, **YourBrand** stands for your store's brand name, `yourstore.example` for your store's web address, and **SupplierA** / **SupplierB** for the suppliers you buy from. The app copies products from your suppliers into your WooCommerce store under your own brand, then keeps prices and stock in sync. Put your store address and WooCommerce keys in **Settings**, and add your suppliers in `config/suppliers.json` and the `suppliers/` folder.

---

## 1. Executive Summary & Capabilities

- **Supplier Discovery & Scanning**: Automated catalog and category scanning for **SupplierA** (`https://suppliera.example`) and **SupplierB** (`https://supplierb.example`).
- **Critical Stock Ordering Rule Optimization**: High-performance category scanning that stops upon identifying the first positively confirmed *Rupture de stock* product (since target stores list in-stock products first). Strictly rejects stopping on unknown or error states.
- **Two Independent Workflows**: Completely separated **Import Products** and **Update Products** workspaces.
- **Duplicate Protection**: Multi-vector duplicate detection comparing supplier URLs, supplier SKUs, supplier references, WooCommerce SKUs, and normalized product titles.
- **Brand Protection & Description Cleaning**: Safe word-boundary replacement of competitor names (SupplierA, SupplierB) with YourBrand while strictly preserving brand names, model numbers, hardware standards, and HTML structure.
- **Category-Specific Pricing Engine**: Supports Fixed MAD Margin (such as the approved +50 MAD rule for the Souris category) and Percentage Margins, with rule priority based on specificity.
- **WooCommerce REST API Client**: Secure read-only querying and strictly user-approved product creation and price updating. Never executes destructive delete operations.
- **Persistent SQLite Database**: Robust SQLite database storing tracked products, historical verification snapshots, category mappings, review queues, and traceable operational audit logs.
- **Desktop Interface (PySide6)**: Modern, responsive Windows 11 interface with 8 primary workspaces, non-blocking asynchronous task execution, and progress reporting.
- **Automated QA & Testing**: Full test coverage with Pytest across pricing, stock ordering, duplicate detection, description cleaning, WooCommerce API mocking, and end-to-end integration workflows.
- **Packaged Executable**: Standalone Windows executable packaged with PyInstaller located on drive `D:\`.

---

## 2. Mandatory Storage Policy & Environment

All application files, virtual environments, caches, temporary files, browser binaries, and databases reside strictly on drive **`D:\`**:

| Path | Purpose |
|---|---|
| `D:\PixelTechScanner\` | Project Root |
| `D:\PixelTechScanner\.venv\` | Python 3.12.10 64-bit Virtual Environment |
| `D:\PixelTechScanner\database\scanner.db` | Production SQLite Database |
| `D:\PixelTechScanner\backups\` | Atomic Database Backups & Snapshots |
| `D:\PixelTechScanner\exports\` | Exported Reports (CSV & XLSX) |
| `D:\PixelTechScanner\logs\` | Centralized Application Logs |
| `D:\PixelTechScanner\dist\PixelTechScanner\` | Standalone Packaged Executable |
| `D:\Temp` | Windows Temporary Directory (`TEMP` / `TMP`) |
| `D:\PythonCache` | Python Bytecode Cache (`PYTHONPYCACHEPREFIX`) |
| `D:\PythonCache\pip` | Pip Package Cache (`PIP_CACHE_DIR`) |
| `D:\Playwright\browsers\` | Playwright Browser Binaries (`PLAYWRIGHT_BROWSERS_PATH`) |

---

## 3. Technology Stack

- **Programming Language**: Python 3.12.10 (64-bit)
- **GUI Framework**: PySide6 (Qt for Python 6.12)
- **Database Engine**: SQLite 3 (with foreign key enforcement, indexing, and WAL journaling)
- **HTTP Engine**: Requests with Session connection pooling & User-Agent emulation
- **HTML Parsing**: BeautifulSoup4 & LXML
- **Browser Automation**: Playwright Chromium (located at `D:\Playwright\browsers`)
- **Excel Handling**: OpenPyXL (XLSX export and reporting)
- **Testing Framework**: Pytest & pytest-mock
- **Packaging**: PyInstaller (Windows 64-bit executable)

---

## 4. Application Architecture

```
D:\PixelTechScanner\
├── app/
│   ├── main.py                    # Application entry point & Qt initialization
│   ├── main_window.py             # Main window with sidebar navigation & stack
│   ├── pages/
│   │   ├── dashboard_page.py      # Real-time SQLite KPI metrics & recent activity
│   │   ├── import_page.py         # Dedicated Import Products workspace
│   │   ├── update_page.py         # Dedicated Update Products workspace
│   │   ├── tracked_products_page.py # Searchable catalog of tracked items
│   │   ├── category_rules_page.py # Category pricing rules & mapping
│   │   ├── review_queue_page.py   # Centralized resolution queue
│   │   ├── history_reports_page.py# Snapshot logs & CSV/XLSX export
│   │   └── settings_page.py       # API keys, limits, and database backup
│   ├── dialogs/
│   │   ├── product_preview_dialog.py # Full detail preview & approval modal
│   │   └── rule_dialog.py         # Add/Edit pricing rule dialog
│   ├── widgets/
│   │   ├── async_worker.py        # QThread worker for non-blocking operations
│   │   └── stat_card.py           # Dashboard KPI card widget
│   └── styles/
│       └── theme.py               # Modern Windows desktop stylesheet
├── core/
│   ├── base_supplier.py           # Abstract base class for suppliers
│   ├── comparison_engine.py       # Store comparison & candidate preparation
│   ├── description_cleaner.py     # Regex word-boundary supplier name cleaner
│   ├── duplicate_detector.py      # Multi-vector duplicate identification
│   ├── import_engine.py           # Import Products workflow engine
│   ├── logging_manager.py         # Masked credential logger & operation IDs
│   ├── pricing_engine.py          # Fixed MAD & Percentage margin calculations
│   ├── stock_engine.py            # Critical stock ordering early-stop engine
│   ├── update_engine.py           # Update Products monitoring engine
│   ├── validators.py              # Input & URL validation utilities
│   └── woo_client.py              # WooCommerce REST API integration
├── suppliers/
│   ├── __init__.py                # Supplier adapter factory (get_supplier)
│   ├── suppliera/
│   │   └── suppliera_supplier.py   # SupplierA (WooCommerce + Flatsome) adapter
│   └── supplierb/
│       └── supplierb_supplier.py    # SupplierB (PrestaShop) adapter
├── database/
│   ├── database_manager.py        # Schema, migrations, backup/restore & CRUD
│   └── models.py                  # Dataclasses (TrackedProduct, History, etc.)
├── config/
│   ├── settings.json              # Active settings (WooCommerce, paths, limits)
│   ├── suppliers.json             # Supplier endpoints & configurations
│   ├── categories.json            # Category mapping definitions
│   └── pricing_rules.json         # Category-specific pricing rules
├── exports/                       # CSV and XLSX export directory
├── logs/                          # Rotating log files (pixeltech.log)
├── backups/                       # SQLite timestamped database backups
├── tests/                         # Pytest automated test suites
├── requirements.txt               # Strict package dependency specifications
├── PixelTechScanner.spec          # PyInstaller packaging specification
├── README.md                      # Comprehensive user & developer manual
└── start_project.cmd              # Windows launcher script
```

---

## 5. How to Launch the Application

### Option A: Using the Launcher (Recommended)
Double-click:
```cmd
D:\PixelTechScanner\start_project.cmd
```
This automatically configures all environment variables to drive `D:\` and starts the PySide6 desktop interface.

### Option B: Running via Virtual Environment Directly
Open PowerShell or Command Prompt:
```powershell
$env:TEMP="D:\Temp"
$env:TMP="D:\Temp"
$env:PYTHONPYCACHEPREFIX="D:\PythonCache"
$env:PIP_CACHE_DIR="D:\PythonCache\pip"
$env:PLAYWRIGHT_BROWSERS_PATH="D:\Playwright\browsers"

& "D:\PixelTechScanner\.venv\Scripts\python.exe" "D:\PixelTechScanner\app\main.py"
```

### Option C: Running the Packaged Executable
Execute the standalone binary:
```cmd
D:\PixelTechScanner\dist\PixelTechScanner\PixelTechScanner.exe
```

---

## 6. Two Independent Workflows

### Workflow A: IMPORT PRODUCTS
1. **Navigate to "Import Products"** in the sidebar.
2. Select the supplier (**SupplierA** or **SupplierB**).
3. Enter the **Supplier Category URL** (e.g. `https://suppliera.example/product-category/peripheriques/souris/`).
4. Enter the **YourBrand Destination Category URL** (e.g. `https://yourstore.example/product-category/image-son/peripheriques/souris/`).
5. The interface verifies the applicable pricing rule (e.g., `+50.00 MAD Fixed Margin`).
6. Click **"Scan Supplier Category"**:
   - The scanner visits pages with pagination.
   - **Early Stopping**: As soon as a product is positively confirmed as *Rupture de stock*, scanning stops early.
   - Discovered candidates are compared against the destination store.
   - Duplicates are detected and flagged.
7. Select candidates to import (using individual checkboxes or **"Select Verified In-Stock"**).
8. Click **"Preview Selected Details"** to view cleaned descriptions, full specifications, gallery images, and pricing calculation provenance.
9. Click **"Import Approved Products into WooCommerce"**:
   - Requires explicit confirmation.
   - Creates the product in the live WooCommerce store.
   - Records the WooCommerce product ID and supplier reference into `tracked_products` in SQLite.
   - Records an initial verification snapshot in `price_stock_history`.

### Workflow B: UPDATE PRODUCTS
1. **Navigate to "Update Products"** in the sidebar.
2. Select a supplier filter or leave as "All Suppliers".
3. Click **"Load Tracked Products"** to view products already monitored.
4. Click **"Verify Live Prices & Stock"**:
   - The scanner visits the live supplier page for each tracked product.
   - Verifies current supplier price and availability.
   - Calculates the price difference and detects stock status changes.
   - Tracked products with changes are flagged as `Change Detected`.
5. Click **"Select Price / Stock Changes"** to select items needing updates.
6. Click **"Approve & Update Selected Prices in WooCommerce"**:
   - Displays confirmation dialog showing total items to update.
   - Updates the regular price in the live WooCommerce store.
   - Saves a new verification snapshot in SQLite.
   - Updates the product's last verified price in SQLite.

---

## 7. Critical Stock Ordering Rule Optimization

In target supplier categories (such as SupplierA), products are strictly ordered with available products first:
1. `En stock` products appear first.
2. `Rupture de stock` products appear afterwards.

### Implementation Behavior:
- When scanning, upon positively identifying the first confirmed `Rupture de stock` product, category scanning terminates immediately.
- **Fail-Safe Rule**: Scanning **never** stops early because of a network error, HTTP timeout, missing stock label, or ambiguous status. These are classified as `Unknown / Needs Review`.
- **Tracked Products Safety**: Update monitoring **never** applies early stopping to arbitrary tracked product lists unless their sequence is proven to preserve the original supplier category order.

---

## 8. Category & Pricing Rules Engine

Pricing rules are managed under the **Category & Pricing Rules** page.

### Supported Modes:
- **Fixed MAD Margin**: `YourBrand Price = Supplier Price + Fixed Margin`
  - *Example*: Supplier price `239.00 MAD` + Fixed Margin `50.00 MAD` = **`289.00 MAD`**.
- **Percentage Margin**: `YourBrand Price = Supplier Price × (1 + Percentage / 100)`
  - *Example*: Supplier price `200.00 MAD` + `20%` = **`240.00 MAD`**.

### Approved Souris Rule:
- **Supplier**: SupplierA
- **Supplier URL**: `https://suppliera.example/product-category/peripheriques/souris/`
- **YourBrand URL**: `https://yourstore.example/product-category/image-son/peripheriques/souris/`
- **Mode**: Fixed MAD Margin
- **Margin**: **50.00 MAD**
- **Scope**: Strictly applied to the Souris category only.

---

## 9. Description Cleaning & Competitor Removal

The description cleaner scans extracted HTML descriptions before import:
- Uses regex word-boundary matching (`\b(SupplierA|Supplier A|SupplierB|Supplier B)\b`) with case-insensitive matching.
- Replaces competitor store identity with **YourBrand**.
- Replaces domains (e.g. `suppliera.example` -> `yourstore.example`).
- Strictly preserves brand names (MSI, Logitech, Razer), model numbers, technical standards (`2.4 GHz`, `8000 DPI`), and HTML tags.
- Logs all replacements and provides a side-by-side preview in the Product Preview dialog.

---

## 10. Database Maintenance, Backups & Recovery

- SQLite database is located at: `D:\PixelTechScanner\database\scanner.db`.
- **Automatic Online Backup**: Go to **Settings** > Click **"Create Database Backup Snapshot"**. Backups are saved with timestamped filenames into `D:\PixelTechScanner\backups\`.
- **Database Restore**: Click **"Restore Database from Backup"** to restore from any snapshot. Current database state is automatically backed up before restoration.

---

## 11. Automated Testing Suite

All modules have comprehensive unit and integration tests.

To run the complete test suite:
```powershell
& "D:\PixelTechScanner\.venv\Scripts\python.exe" -m pytest "D:\PixelTechScanner\tests" -v
```

### Test Coverage Summary:
- `test_pricing.py`: Fixed margin calculation, percentage margin, rule priority, missing rule handling, price validation, and rounding.
- `test_duplicate_detector.py`: Supplier URL match, WooCommerce SKU match, supplier reference match, normalized title matching, and non-duplicate verification.
- `test_stock_ordering.py`: En stock continuation, Rupture de stock early-stop trigger, rejection of early-stop on unknown/error states, and tracked products safeguards.
- `test_description_cleaner.py`: SupplierA replacement, SupplierB replacement, word-boundary preservation, brand/model preservation, and HTML preservation.
- `test_woo_client.py`: Mocked connection test, read-only category and product querying, user approval guards for product creation and price updates, and error handling.
- `test_workflows.py`: End-to-end import workflow and end-to-end update workflow integration.

---

## 12. Troubleshooting & Support

| Symptom | Cause | Resolution |
|---|---|---|
| WooCommerce Connection Test fails | Invalid Consumer Key/Secret or URL | Verify keys in **Settings**. Keys must start with `ck_` and `cs_`. |
| Product marked "Needs Review" | Missing SKU, reference, or pricing rule | Inspect the item in **Review Queue** to correct or approve manually. |
| Scan stopped after 1 page | All items were in stock or rupture reached | Check the operation stop reason displayed in the status banner. |
| Logs and Errors | All operations logged with operation IDs | Inspect `D:\PixelTechScanner\logs\pixeltech.log`. |
