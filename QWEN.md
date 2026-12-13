# QWEN.md — ec-erp-server

## 1. Project Overview

`ec-erp-server` is an **e-commerce ERP backend service** (电商 ERP 后台服务) plus its admin frontend.
It manages suppliers, SKUs, purchase orders, sale orders, warehouse order printing, and picking notes.

- **Backend**: Python 3 + Flask, exposed as JSON RPC-style `POST /erp_api/*` endpoints.
- **Primary storage**: MySQL via SQLAlchemy 1.4.51 ORM (PyMySQL driver).
- **Analytics**: Elasticsearch 7.14.2 (order / shop statistics sync).
- **Third-party integrations**: BigSeller (`ec/bigseller/big_seller_client.py`), UpSeller
  (`ec/bigseller/up_seller_client.py`), and 云码 (ydm) image-captcha recognition (`ec/verifycode/ydm_verify.py`).
- **Frontend**: `erp_static/` — a TDesign Vue Next Starter based admin SPA (Vue 3 + TypeScript + Vite).
- **Multi-project (multi-country) deployment**: one database per country (`ec_erp_db_<country>`), with
  `Fproject_id` used to isolate data inside shared tables.

Supported project IDs (`erp_static/src/constants/project.ts`):
`philipine`, `malaysia`, `indonesia` (旧 ERP), `indonesiaWssh` (泗水仓), `indonesiaWyjd` (雅加达仓),
`thailand`, `brazil`.

> `openspec/specs/config.yaml` is the machine-readable index of the project's specs (modules, routes,
> tables, error codes, constraints). Treat it as a map, not as a substitute for reading code.

## 2. Repository Layout

```
ec_erp_app.py                  # Flask app entry: create_app(), blueprint registration, logging
restart.sh                     # kill process on listen_port, then nohup python ec_erp_app.py

ec_erp_api/
  app_config.py                # loads conf/application.json (cached singleton)
  apis/                        # Flask blueprints (HTTP layer only)
    system.py                  # /erp_api/system   login / user info / ERP status
    supplier.py                # /erp_api/supplier suppliers, SKUs, purchase orders
    warehouse.py               # /erp_api/warehouse order printing, picking notes
    sale.py                    # /erp_api/sale      sale prices, sale orders
  business/                    # multi-step business logic (order_printing.py, label_page_adapter.py)
  common/                      # cross-cutting helpers (see §4)
  models/mysql_backend.py      # DTOs (SQLAlchemy models) + MysqlBackend CRUD object

ec/                            # third-party platform adapters / clients
  bigseller/big_seller_client.py, up_seller_client.py
  shop_manager.py, sku_manager.py, sku_group_matcher.py
  big_seller_adapter.py, up_seller_adapter.py, upseller_sku_manager.py
  verifycode/ydm_verify.py

auto_sync_tools/               # cron-driven sync scripts (inventory, orders->ES, shop stats, refunds)
tools/                         # one-off ops/import scripts + UpSeller cookie tooling (Node jsdom)
conf/                          # application.json (git-ignored), application_template.json,
                               # es_template.json, release_conf/ (per-country, git-ignored)
docs/                          # ec_erp_db.sql, *_alt_*.sql migrations, erp_api/ docs, sample_response/
openspec/                      # spec-driven workflow: specs/ + changes/ (see §9)
erp_static/                    # Vue 3 admin frontend (see §6)
static/ data/pdf/              # runtime static assets and generated PDFs
logs/                          # acc.log, error.log, async_task.log, invoker.log, sql.log
```

## 3. Build, Run & Test

### Backend

```bash
# install deps (conda env ec_erp_env is used in prod)
pip install -r requirement.txt

# prepare config (git-ignored)
cp conf/application_template.json conf/application.json   # then fill db/es/secret/cookies

python ec_erp_app.py        # run in foreground
./restart.sh                # restart in background (reads listen_port from conf/application.json)
```

- Default port in the template is `15002`; host/port/secret come from `conf/application.json`.
- The Flask app serves API under `/erp_api/*` and static files from `./static`.
- Logs are written to `logs/` (5 rotating loggers, 100 MB × 20 backups).

### Frontend (`erp_static/`)

```bash
cd erp_static
npm install

npm run dev          # dev server on :8000, proxies ^/erp_api/.* -> http://localhost:15002
npm run dev:mock     # same, but serves APIs from mock/ via vite-plugin-mock
npm run build        # vue-tsc --noEmit && vite build (release mode)
npm run lint         # eslint, max-warnings 0
npm run stylelint    # stylelint
```

### Database

```bash
python tools/init_db.py                                  # init schema from code
mysql -u root < docs/ec_erp_db.sql                        # or from SQL dump

python tools/add_user.py <project_id> <username> <password>
python tools/import_sku.py
python tools/import_supplier_info.py
python tools/import_picking_note.py
```

### Scheduled sync (crontab)

```bash
# inventory sync daily at 08:30
30 8 * * * cd /data/ec-erp-server/auto_sync_tools && python3 sync_sku_inventory.py 2>&1 1>>std.log

# DB backup (see auto_sync_tools/daily_backup_db.sh)
cd /data/ec-erp-server && /bin/bash auto_sync_tools/daily_backup_db.sh >> logs/daily_backup_db.log 2>&1
```

Scripts in `auto_sync_tools/`: `auto_preload_order.py`, `auto_return_refund_order_to_warehouse.py`,
`sync_all_sku.py`, `sync_order_to_es.py`, `sync_shop_statics_to_es.py`, `sync_sku_inventory.py`,
`report_upseller_sku_sale_by_date.py`, `daily_backup_db.sh`.

### UpSeller cookie login tool (`tools/`, needs Node >= 18)

```bash
cd tools && npm install
python tools/up_seller_cookie.py --email '<mail>' --password '<pwd>' --ydm-token '<token>' [--force]
```

Env vars: `UPSELLER_EMAIL`, `UPSELLER_PASSWORD`, `UPSELLER_YDM_TOKEN`, `UPSELLER_COOKIE_FILE`,
`UPSELLER_EMAIL_CODE`, `UPSELLER_NODE_BIN`.

## 4. Backend Architecture & Request Flow

Request lifecycle for every API:

1. `@api_post_request()` wraps the handler (`ec_erp_api/common/api_core.py`).
2. Handler reads params with `request_util.get_*_param(...)` — **params live under `request.json["body"]`**.
3. Handler obtains the DB backend via `request_context.get_backend()` (per-`project_id`, cached 30 min)
   and calls `MysqlBackend` CRUD methods.
4. Handler returns `response_util.pack_*` dicts; the decorator logs request/response to `ACC` and
   serializes with `jsonify`. Any exception becomes `result: "1001"`.

### Request / response envelope

Requests **must** include a top-level `timestamp` (used as `traceId`) and a `body` object:

```json
{ "timestamp": 1709991728857, "body": { "sku": "ABC-1" } }
```

Responses:

```json
{ "result": 0, "resultMsg": "success", "traceId": 1709991728857, "data": {} }
```

Error codes: `0` success, `1001` system error / not logged in, `1002` auth failed,
`1003` invalid param, `1004` state-machine/business validation, `1008` permission denied
(also used for some business failures in `sale.py`).

### Common modules (`ec_erp_api/common/`)

| Module | Responsibility |
|---|---|
| `api_core.py` | `api_post_request()` decorator, `set_file_logger()` |
| `request_util.py` | typed param getters from `request.json["body"]`, `check_params`, trace id |
| `response_util.py` | `pack_response` / `pack_json_response` / `pack_simple_response` / `pack_error_*` / `pack_pagination_result` |
| `request_context.py` | `get_backend()`, `get_current_user()`, `get_current_project_id()`, `validate_user_permission()` |
| `codec_util.py` | `calc_sha256()` password hashing, base64 helpers |
| `singleton.py` | `CachedSingletonInstanceHolder` (TTL cache) |
| `big_seller_util.py` | `build_backend(project_id)`, `build_shop_manager()`, `build_sku_manager()` |
| `rate_limiter.py`, `seller_util.py`, `sku_sale_estimate.py` | supporting utilities |

### Auth & permissions

- Session-based: login sets `session["user_name"]` and `session["project_id"]`.
- CLI/scripts do **not** use Flask session — they call `build_backend(project_id)` directly.
- Permission names: `PMS_SUPPLIER = "supply"`, `PMS_WAREHOUSE = "warehouse"`, `PMS_SALE = "sale"`.
  `request_context.validate_user_permission(...)` returns `True` for admins.
- Passwords are stored as SHA-256 (`codec_util.calc_sha256`); never log plaintext secrets.

## 5. Data Model & Conventions

DTOs live in `ec_erp_api/models/mysql_backend.py` (all inherit the shared `DtoBase`), and
`DtoUtil.to_dict/from_dict/copy` convert between DTOs and dicts.

Core tables: `t_project_info`, `t_user_info`, `t_supplier_info`, `t_sku_info`,
`t_sku_purchase_price`, `t_purchase_order`, `t_sku_sale_estimate`, `t_sku_picking_note`,
`t_order_print_task`, `t_sku_sale_price`, `t_sale_order`.

Rules:

- Table names `t_` + snake_case; column names `F` + snake_case; DTOs use business names
  (`SupplierDto`, `SkuDto`, `PurchaseOrder`, `SkuSalePrice`, `SaleOrder`, …).
- Every DTO defines a `columns` list used by `DtoUtil`.
- Every business table has `Fproject_id`; all queries/writes must pass `project_id` explicitly.
- **No foreign keys** — relations are validated in application code.
- Deletes are logical (`Fis_delete = 1`), except picking-note / print-task tables.
- Standard audit fields: `Fversion`, `Fmodify_user`, `Fcreate_time`, `Fmodify_time`.
- **Money**: stored as integer cents by default. Exceptions (stored as Float yuan):
  `t_sku_sale_price.Funit_price`, `t_sale_order.Ftotal_amount`.
- Charset `utf8`; columns carry Chinese `comment=` metadata.

### Schema change procedure

When changing DB structure, keep all of these in sync:

1. `ec_erp_api/models/mysql_backend.py` (DTO + `columns`)
2. `docs/ec_erp_db.sql` (`CREATE TABLE`)
3. `openspec/specs/data-model/design/t_<name>.md` (field table + **Change-Log** entry)
4. A migration script `docs/<table>_table_alt_<YYYYMMDD>_<desc>.sql`
5. Any affected module spec(s)

## 6. Frontend Conventions (`erp_static/`)

- **Stack**: Vue 3.2, TypeScript 4.8, Vite 2, Pinia (+ persisted state), Vue Router 4,
  TDesign Vue Next 0.24.9, Less, ECharts, axios, xlsx.
- Business pages: `src/pages/{dashboard,supply,warehouse,sales,system,user}`.
- **API calls must be encapsulated in `src/apis/*.ts`** (e.g. `supplierApis.ts`, `warehouseApis.ts`,
  `saleApis.ts`). Pages/components must not hand-build `/erp_api/*` URLs.
- Dev server proxies `^/erp_api/.*` to `http://localhost:15002`.
- Mock mode (`npm run dev:mock`): mock entry is `mock/index.ts`; module registrations live in
  `mock/api/<module>.ts` (`apiList`); response JSON files live under `mock/api/data/` and their paths
  mirror the real URL, e.g. `/erp_api/system/get_login_user_info` →
  `mock/api/data/erp_api/system/get_login_user_info.json`. Only a few mock data files are tracked in
  git (see `.gitignore`).
- `PROJECT_OPTIONS` / `getProjectLabel()` in `src/constants/project.ts` define the country list.
- ⚠️ This project was forked from the TDesign starter, so unrelated upstream demo modules
  (`cmdb`, `workbench`, `aop_server`, `alarm_forward`, `cc_usage_analyze`, …) still exist in both
  `src/apis/` and `mock/`. Do not assume every file is ERP business code — check before editing.

## 7. Coding Standards (Python)

- File header (UTF-8, coding line on line 2):

  ```python
  #!/usr/bin/env python3
  # -*- coding:utf-8 _*-
  """
  @file: filename
  @author: jkguo
  @create: YYYY/MM/DD
  """
  ```

- Import order: stdlib → third-party → local, blank line between groups.
- Naming: `PascalCase` classes, `snake_case` functions, `UPPER_SNAKE_CASE` constants,
  `_prefix` private methods.
- Every `/erp_api/*` route uses `@api_post_request()`; params via `request_util`; responses via
  `response_util`; backend via `request_context.get_backend()`.
- Validate permission at the top of mutating endpoints:
  `if not request_context.validate_user_permission(request_context.PMS_X): return pack_error_json_response(...)`.

### Loggers

| Logger | File | Purpose |
|---|---|---|
| `ACC` | `logs/acc.log` | API request/response |
| `ERROR` | `logs/error.log` | exceptions |
| `ASYNC_TASK` | `logs/async_task.log` | async business jobs |
| `INVOKER` | `logs/invoker.log` | third-party calls |
| `sqlalchemy.engine` | `logs/sql.log` | SQL |

## 8. Adding Features — Checklists

### New API endpoint

- [ ] Implement in `ec_erp_api/apis/<module>.py` with `@api_post_request()` and permission check.
- [ ] Add/extend `MysqlBackend` methods in `models/mysql_backend.py`.
- [ ] Add design doc `openspec/specs/apis/design/<module>/<action>.md` (with Change-Log) and update
      `openspec/specs/<module>_module_spec.md`.
- [ ] Update user-facing doc `docs/erp_api/<module>/<action>.md` and `docs/erp_api/README.md`.
- [ ] Update `openspec/specs/config.yaml` (`apis.routes`, `apis.total_count`).
- [ ] If used by the frontend: add a wrapper in `erp_static/src/apis/` and register a mock in
      `erp_static/mock/api/<module>.ts` + `mock/api/data/...` so `npm run dev:mock` works.

### New table

- [ ] DTO class in `mysql_backend.py` + `columns` list.
- [ ] Required fields: `Fproject_id`, `Fcreate_time`, `Fmodify_time` (plus `Fis_delete`, `Fversion`,
      `Fmodify_user` where applicable).
- [ ] `MysqlBackend` CRUD methods.
- [ ] `docs/ec_erp_db.sql` `CREATE TABLE`, indexes, Chinese column comments.
- [ ] Data-model spec + design doc + `Change-Log`.

### Third-party integration

- [ ] Client class under `ec/`; persist login state/cookies; add retries.
- [ ] Log calls with the `INVOKER` logger.
- [ ] Never hard-code credentials — read from `conf/application.json`.

### Async / cron task

- [ ] Script under `auto_sync_tools/`; obtain DB via `build_backend(project_id)`.
- [ ] Wrap in try/except so a single failure does not abort the run.
- [ ] Add crontab entry and redirect output (`2>&1 1>>std.log`).

## 9. OpenSpec Workflow (`openspec/`)

This repo uses a spec-driven workflow. `openspec/specs/` holds the living specs; `openspec/changes/`
holds in-progress proposals (`add-delete-sku/`) and archived changes (`changes/archive/`).

Cursor/agent commands (see `.cursor/commands/`): `/opsx:propose`, `/opsx:apply`, `/opsx:archive`,
`/opsx:explore`. They drive the `openspec` CLI:

```bash
openspec new change "<kebab-case-name>"
openspec status --change "<name>" --json
openspec instructions <artifact-id> --change "<name>" --json
```

A change produces `proposal.md` (what/why), `design.md` (how), and `tasks.md` (steps). Read dependency
artifacts before writing each one, and do not copy `context`/`rules` blocks into the output files.

Spec change-accounting is mandatory: API/DB changes must update the corresponding `specs/` files and
append a **Change-Log** entry to the affected `design/*.md`.

## 10. Security & Git Hygiene

- `conf/application.json`, `conf/release_conf/`, `cookies/`, `.ftp/`, `.idea/`, `data/` are git-ignored —
  **never commit secrets, cookies, DB dumps, or generated PDFs**.
- Do not log passwords, tokens, `session_secret_key`, or `ydm_token`.
- `tools/node_modules/` and `tools/package-lock.json` are ignored.
- Commit messages follow Conventional Commits (frontend has commitizen/commitlint).
- Files under `data/` and `logs/` are runtime artifacts; don't add them to version control.

## 11. Gotchas

- `request_util.get_trace_id()` reads `request.json["timestamp"]`; a request without `timestamp`
  will raise inside `pack_*` — always send it.
- `result` in responses is an **int** (`0`), while the decorator's exception branch emits `"1001"`
  as a **string**. Handle both when consuming.
- Warehouse route `/get_wait_print_order_ship_provider_list` is handled by a function named
  `get_order_statics` (historical mismatch) — trust the route, not the function name.
- `sale` module URL prefix is `/erp_api/sale` (singular). Some older docs say `/sales`.
- `erp_static` contains leftover TDesign starter demo code; only `supply`, `warehouse`, `sales`,
  `system`, `user`, `dashboard` are ERP business areas.
- ES is used for analytics/sync only; MySQL is the source of truth.
- PDF generation uses the Chinese font `WeChatSansStd-Regular.ttf`; generated files go to `data/pdf/`.
- Session-based auth means backend and frontend must share cookies; token login is available via
  `/erp_api/system/login_user_with_token` (base64 of `user_name=...&password=...`).
