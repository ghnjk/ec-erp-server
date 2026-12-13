# 自动同步任务规约

## 模块概述

`auto_sync_tools/` 目录存放定时执行的自动化同步脚本，配合 crontab 完成 SKU、订单、店铺统计、库存等数据的同步与缓存维护。

目录：[auto_sync_tools/](../../auto_sync_tools/)

## 脚本清单（7 个）

| 脚本 | 主要用途 | 同步目标 | 多 project |
| ---- | -------- | -------- | ---------- |
| `auto_preload_order.py` | 预拉取新订单与待打印订单详情到本地 JSON 缓存 | 本地 JSON 缓存 | 否 |
| `auto_return_refund_order_to_warehouse.py` | 退货自动入库 | BigSeller | 否 |
| `sync_all_sku.py` | 通过统一 SellerClient（BigSeller / UpSeller）刷新本地 SKU 主数据缓存 | 本地 JSON | 否 |
| `sync_order_to_es.py` | 同步 SKU 销售估算到 ES + MySQL | ES + MySQL（philipine 写死） | 否 |
| `sync_shop_statics_to_es.py` | 同步店铺销售统计到 ES + 本地 JSON | ES + 本地 JSON | 否 |
| `sync_sku_inventory.py` | 通过统一 SellerClient（BigSeller / UpSeller）同步 SKU 库存到 MySQL | MySQL | 通过 `sync_tool_project_id` 切换 |
| `sync_all_sku_worker.py` | Web 端“同步所有库存”异步任务进程，逐 SKU 同步并写状态 JSON | MySQL + 状态 JSON | 通过 `--project-id` 传入 |

## 各脚本规约

### 1. `auto_preload_order.py`

- 入口：`auto_preload_order()` → 顺序调用 `auto_preload_new_order()` 与 `auto_preload_wait_print_order()`，各自 try/except 隔离
- 流程：
  1. 读取配置 `big_seller_warehouse_id`
  2. `build_big_seller_client()` + `login`
  3. 新订单：最近 24 小时 `search_new_order` 分页，过滤 `marketPlaceState == "To Process(New)"`，将订单 ID 加入待缓存列表
  4. 待打印：`search_wait_print_order_by_warehouse_id` 分页
  5. `_cache_order_details_if_not_exist`：本地缓存不存在时 `get_order_detail`，校验 `allocated == allocating` 后写入 `{cookies_dir}/order_cache/{order_id}.json`
- 当前代码中"标待打印"步骤被注释，仅做缓存预热
- Logger：`set_file_logger("../logs/preload_order.log", logger=logging.getLogger("preload_order"))`（**专用 logger**，非 `async_task.log`）

### 2. `auto_return_refund_order_to_warehouse.py`

- 入口：`__main__` → `disable_urlib_warning()` → `auto_return_refund_order_to_warehouse()`
- 流程：
  1. 读取 `big_seller_warehouse_id`
  2. `build_big_seller_client()`（依赖已有 cookie）
  3. 遍历过去 15 天，每天：
     - `query_not_op_refund_order_tracking_no_list(refund_date)`
     - 对每个运单 `query_refund_order_info_by_tracking_no(tracking_no, warehouse_id)`
     - 补充 `historyOrder`、`origin_num` 字段
     - `return_refund_order_to_warehouse(refund_order, warehouse_id)`
     - `time.sleep(0.3)` 节流
- 同步目标：BigSeller 退单入库
- 日志：仅 `print` 到 stdout（建议生产环境重定向到日志文件）

### 3. `sync_all_sku.py`

- 入口：`sync_all_sku()`
- 流程：
  ```python
  build_seller_client().refresh_local_sku_cache()
  ```
- ERP 路由：由 `application.json:use_up_seller` 决定，`seller_util.build_seller_client()` 统一选 `BigSellerAdapter` / `UpSellerAdapter`
- 同步目标：
  - BigSeller 路径 → `cookies/all_sku.json` + `cookies/all_variant_sku_mapping.json`
  - UpSeller 路径 → `cookies/all_up_seller_sku.json`
- 日志：无专用 logger（依赖 INVOKER）

### 4. `sync_order_to_es.py`

- 入口：`main()` → `for i in range(1, 3)` 处理"昨天与前天"两个日期
- 每日处理：`sync_sku_orders_to_es(date_str, sku_manager)`
- 流程：
  1. `build_big_seller_client()`（无显式 login）
  2. `client.load_sku_estimate_by_date(date, date)` 拉取销售估算
  3. 每条记录 `enrich_sku_info`：`SkuGroupMatcher.get_product_label` + `ShopManager.get_shop_platform / get_shop_owner`
  4. ES `index("ec_analysis_sku", id=docId, body=...)`
  5. 通过 `sku_manager` 解析组合 SKU；若分组为 `UNKNOWN` 则触发一次 `sku_manager.load_and_update_all_sku(client)` 再处理
  6. 调用 `SkuSaleEstimate.add_sku_sale(...)` 累加，最终 `store()` 写入 MySQL `t_sku_sale_estimate`
- 同步目标：
  - **ES** index：`ec_analysis_sku`
  - **MySQL**：`build_backend("philipine")` （**project_id 写死**，需注意）
- 日志：`print` + urllib3 静默

### 5. `sync_shop_statics_to_es.py`

- 入口：`sync_shop_statics_to_es()`
- 流程：
  1. `build_big_seller_client()`
  2. `shop_manager.load_an_update_sm(client)` 更新本地店铺 JSON
  3. 遍历最近 3 天：
     - `client.query_shop_sell_static(begin_date, end_date)`
     - `enrich_shop_static_info`（分组、负责人、平台）
     - ES `index("ec_shop_sell_static", body=...)`
- 同步目标：ES `ec_shop_sell_static` + 本地 `shop_group.json`
- 日志：`print`

### 6. `sync_sku_inventory.py`

- 入口：`sync_sku_inventory()`
- 共享逻辑：单条 SKU 同步已抽取到 [ec_erp_api/business/sku_inventory_sync.py](../../ec_erp_api/business/sku_inventory_sync.py)，本脚本与 `sync_all_sku_worker.py` 共用
- 流程：
  1. `build_backend(config.get("sync_tool_project_id", "philipine"))` 获取后端
  2. `build_seller_client()` 获取统一 `SellerClient`（自动选 BigSeller / UpSeller）
  3. 调用 `seller.load_sku_avg_daily_sales(today-17天, today-3天)`；UpSeller 返回 14 天本地统计，BigSeller 返回 `None`
  4. `load_all_shipping_sku_info(backend)` 加载在途 SKU
  5. `backend.search_sku(...)` 批量
  6. 每条 SKU：
     - `seller.query_sku_detail(sku)` → `SkuDetail.inventory_in_warehouse / erp_sku_id / title / image_url`
     - `seller.query_sku_inventory_detail(sku)` → `InventoryDetail.avg_daily_sales / title / image_url`
     - 字段映射回 `t_sku_info`：`inventory / erp_sku_id / erp_sku_name / erp_sku_image_url`
     - UpSeller 本地统计成功时按 `round(avg_map.get(sku, 0) * 1.1, 2)` 刷新，未出现 SKU 视为真实零销量
     - BigSeller 仍在 `avg_daily_sales > 0` 时按 `round(avg * 1.1, 2)` 刷新；为 0 则保留 DB 已有值
     - `inventory_support_days = int(inventory / avg_sell_quantity)`（avg 有效）或 `inventory / 0.01`（零销兜底）
  7. `backend.store_sku(sku_dto)` 落库
  8. 单条异常 `print` 后 `continue`，不中断整体任务
  9. `time.sleep(0.3)` 节流
- 同步目标：MySQL `t_sku_info`
- 多 project：通过 `sync_tool_project_id` 切换，单次仍处理一个 project
- UpSeller 销量缓存：`{cookies_dir}/up_seller_sales/YYYY-MM-DD.json` 按日保存原始变种销量；排除最近 3 天并取此前 14 天计算均量
- UpSeller 兜底：任一天抓取失败时本轮不使用本地统计，继续同步库存并保留 DB 历史 `avg_sell_quantity`
- 体积字段：脚本不修改 `Fsku_pack_length / Fsku_pack_width / Fsku_pack_height`（与 `add-sku-pack-volume` 约束一致，复用 ORM 实例自动保留）
- 日志：`print`

### 7. `sync_all_sku_worker.py`

- 入口：`main()`；参数 `--project-id`、`--status-file`
- 启动方：`/erp_api/supplier/sync_all_sku` 通过 `subprocess.Popen(..., start_new_session=True)` 启动
- 流程：
  1. 注册 SIGTERM/SIGINT，置 `stop_requested`
  2. 写 `running` 状态并记录 `pid`
  3. `build_backend(project_id)` 查询 SKU，`build_seller_client()` 登录 ERP
  4. 调用 `sku_inventory_sync` 的共享函数加载销量缓存/海运库存，逐 SKU 同步
  5. 每个 SKU 后原子更新 `cookies/sync_all_sku_task_<project>.json`（成功/失败/待同步/进度/当前 SKU）
  6. 正常结束写 `success`；收到停止信号写 `stopped`；异常写 `failed`
- 状态文件：[ec_erp_api/business/sync_sku_task.py](../../ec_erp_api/business/sync_sku_task.py) 负责读写与进程校验
- 日志：stdout/stderr 由启动方重定向到 `logs/sync_all_sku_task_<project>.log`

## 部署与定时任务

推荐 crontab 配置（按业务节奏调整）：

```
# SKU 主数据同步：每天早上 8:00
0 8 * * * cd /path/to/ec-erp-server/auto_sync_tools && python sync_all_sku.py >> std.log 2>&1

# SKU 库存同步：每天 8:30
30 8 * * * cd /path/to/ec-erp-server/auto_sync_tools && python sync_sku_inventory.py >> std.log 2>&1

# 订单销售估算同步：每天凌晨 2:00
0 2 * * * cd /path/to/ec-erp-server/auto_sync_tools && python sync_order_to_es.py >> std.log 2>&1

# 店铺统计：每天凌晨 2:30
30 2 * * * cd /path/to/ec-erp-server/auto_sync_tools && python sync_shop_statics_to_es.py >> std.log 2>&1

# 退单入库：每小时
0 * * * * cd /path/to/ec-erp-server/auto_sync_tools && python auto_return_refund_order_to_warehouse.py >> std.log 2>&1

# 订单预热：每 5 分钟
*/5 * * * * cd /path/to/ec-erp-server/auto_sync_tools && python auto_preload_order.py >> std.log 2>&1
```

## 日志规范（建议）

- 定时任务标准输出统一重定向：`>> std.log 2>&1`
- 推荐迁移到统一 `set_file_logger("logs/async_task.log", logger=logging.getLogger("ASYNC_TASK"))`，与 Web 服务保持一致
- 当前 `auto_preload_order.py` 已使用专用 `preload_order.log`，其它脚本仅 `print`，存在差异

## 异常处理

- 单条 SKU/订单异常应捕获并继续处理下一个，不中断整体任务
- 任务级异常应进入 try/except 并记录详细堆栈
- 退单入库等关键链路应在失败时触发告警（当前未实现，需补充）

## 常见问题

| 问题 | 处理 |
| ---- | ---- |
| BigSeller 登录失效 | `build_big_seller_client()` 自动重新登录（cookie 过期） |
| UpSeller cookie 失效 | `build_seller_client()` 单例命中后会触发 UpSeller selenium 登录；首次需在测试机执行 `tools/up_seller_selenium_cookie.py` 预热 cookie，再让 crontab 接管 |
| ES 写入失败 | 当前 `print` 异常并继续，不会重试 |
| MySQL 锁冲突 | 适当 `sleep` + 重试 |
| 验证码识别消耗过快 | 检查是否频繁重新登录、cookie 持久化是否生效 |

## 注意事项

- `sync_order_to_es.py` 中 MySQL 后端 project_id 写死为 `philipine`，**多 project 部署时需要重构**为读取 `sync_tool_project_id`
- 所有脚本默认从项目根 `conf/application.json` 读取配置，运行时需保证 cwd 正确（脚本里 `set_file_logger` 路径是 `../logs/...`）
- ES 必填配置：`es_hosts`, `es_user`, `es_passwd`
