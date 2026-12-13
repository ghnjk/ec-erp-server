# Supplier 模块规约（供应商/SKU/采购）

## 模块概述

Supplier 模块提供供应商管理、SKU 主数据管理、SKU 采购价格、采购订单全流程管理。

- 文件：[ec_erp_api/apis/supplier.py](../../ec_erp_api/apis/supplier.py)
- Blueprint：`supplier_apis`
- url_prefix：`/erp_api/supplier`
- 权限：`PMS_SUPPLIER` (`"supply"`)，管理员放行

## 接口清单（18 个）

> 注：下表登记已有 design 文档的接口。`add_supplier`、`delete_supplier`、`check_sku_in_erp`、`import_sku_manual_fields`、`sync_sku` 暂未单独建立 design 文档。

每个接口的详细字段、示例与 Change-Log 见 [apis/design/supplier/](./apis/design/supplier/)。接口规约与变更管理流程见 [apis/spec.md](./apis/spec.md)。

| 路径 | 函数 | 主要数据表 | Design |
| ---- | ---- | ---------- | ------ |
| `/erp_api/supplier/search_supplier` | `search_supplier` | t_supplier_info | [search_supplier.md](./apis/design/supplier/search_supplier.md) |
| `/erp_api/supplier/search_sku` | `search_sku` | t_sku_info | [search_sku.md](./apis/design/supplier/search_sku.md) |
| `/erp_api/supplier/save_sku` | `save_sku` | t_sku_info | [save_sku.md](./apis/design/supplier/save_sku.md) |
| `/erp_api/supplier/add_sku` | `add_sku` | t_sku_info | [add_sku.md](./apis/design/supplier/add_sku.md) |
| `/erp_api/supplier/delete_sku` | `delete_sku` | t_sku_info | [delete_sku.md](./apis/design/supplier/delete_sku.md) |
| `/erp_api/supplier/sync_all_sku` | `sync_all_sku` | t_sku_info | [sync_all_sku.md](./apis/design/supplier/sync_all_sku.md) |
| `/erp_api/supplier/query_sync_all_sku_task` | `query_sync_all_sku_task` | — | [query_sync_all_sku_task.md](./apis/design/supplier/query_sync_all_sku_task.md) |
| `/erp_api/supplier/stop_sync_all_sku_task` | `stop_sync_all_sku_task` | — | [stop_sync_all_sku_task.md](./apis/design/supplier/stop_sync_all_sku_task.md) |
| `/erp_api/supplier/search_sku_purchase_price` | `search_sku_purchase_price` | t_sku_purchase_price | [search_sku_purchase_price.md](./apis/design/supplier/search_sku_purchase_price.md) |
| `/erp_api/supplier/query_sku_purchase_price` | `query_sku_purchase_price` | t_sku_purchase_price | [query_sku_purchase_price.md](./apis/design/supplier/query_sku_purchase_price.md) |
| `/erp_api/supplier/search_purchase_order` | `search_purchase_order` | t_purchase_order | [search_purchase_order.md](./apis/design/supplier/search_purchase_order.md) |
| `/erp_api/supplier/save_purchase_order` | `save_purchase_order` | t_purchase_order | [save_purchase_order.md](./apis/design/supplier/save_purchase_order.md) |
| `/erp_api/supplier/submit_purchase_order_and_next_step` | `submit_purchase_order_and_next_step` | t_purchase_order | [submit_purchase_order_and_next_step.md](./apis/design/supplier/submit_purchase_order_and_next_step.md) |

## 接口定义

### 1. `search_supplier`

- 参数：`current_page` (int)，`page_size` (int)
- 调用：`backend.search_suppliers(offset, page_size)`
- 返回：`pack_pagination_result(total, list<SupplierDto>)`

### 2. `search_sku`

- 参数：
  - `sku` (string, 可空)
  - `sku_group` (string, 可空)
  - `sku_name` (string, 可空)
  - `inventory_support_days` (int, 默认 0)
  - `sort` (任意，可为列表)
  - `current_page` (int)，`page_size` (int)
- 调用：`backend.search_sku(sku_group, sku_name, sku, offset, page_size, inventory_support_days, sort_types)`
- 返回：`pack_pagination_result(total, list<SkuDto>)`

### 3. `save_sku`

- 参数：
  - `sku` (string, 必填)
  - `sku_group` (string)、`sku_name` (string)、`sku_unit_name` (string)
  - `sku_unit_quantity` (int)、`avg_sell_quantity` (int)、`shipping_stock_quantity` (int)、`inventory_support_days` (int)
  - `sku_pack_length` (int, 可选, 默认 0)、`sku_pack_width` (int, 可选, 默认 0)、`sku_pack_height` (int, 可选, 默认 0)：每个采购单位的打包尺寸（cm）
- 业务：通过 `SkuManager` + `BigSellerClient` 查询 ERP SKU、库存，构造 `SkuDto` 后落库
- 返回：`pack_response(DtoUtil.to_dict(s))`

### 4. `add_sku`

- 参数：`skus` (string, 必填)：多行 SKU 文本
- 业务：批量补充 SKU 主数据；有效同名 SKU 忽略，已逻辑删除的同名 SKU 刷新 ERP 信息并恢复
- 返回：`pack_response({success_count, ignore_count, fail_count, detail})`

### 5. `delete_sku`

- 参数：`sku` (string, 必填)
- 业务：按当前项目和 SKU 逻辑删除，设置 `Fis_delete = 1`
- 错误码：`1003` 参数为空，`1004` SKU 不存在或已删除
- 返回：`pack_response({})`

### 6. `sync_all_sku`

- 参数：无
- 业务：异步启动独立 worker 进程，逐个同步当前项目所有 SKU 的库存/销量/ERP 信息；状态写入 `cookies/sync_all_sku_task_<project_id>.json`
- 返回：`pack_response({task})`
- 错误码：`1004` 任务已在进行中

### 6.1 `query_sync_all_sku_task`

- 参数：无
- 业务：读取状态 JSON；若状态为运行中但进程已退出，自动降级为 `interrupted`
- 返回：`pack_response({task})`

### 6.2 `stop_sync_all_sku_task`

- 参数：无
- 业务：校验 PID 且命令行包含 `sync_all_sku_worker.py` 后，SIGTERM（5s 后 SIGKILL）进程组；进程不存在时只更新 JSON
- 返回：`pack_response({task})`

## SKU 逻辑删除要求

### Requirement: SKU 删除与查询隔离

`delete_sku` SHALL 仅在当前项目内将有效 SKU 的 `Fis_delete` 设置为 1；`search_sku` SHALL 在分页总数和结果列表中排除所有已逻辑删除记录。存量数据中 `Fis_delete IS NULL` SHALL 与 `0` 同等视为未删除。

#### Scenario: 删除后查询不可见
- **WHEN** 用户成功删除当前项目中的 SKU 后调用 `search_sku`
- **THEN** 该 SKU SHALL 不出现在结果列表或分页总数中。

### Requirement: 批量添加可恢复已删除 SKU

`add_sku` SHALL 忽略有效同名记录，但 SHALL 对已逻辑删除的同名记录重新同步卖家平台信息并写入 `Fis_delete = 0`。

#### Scenario: 重新添加已删除 SKU
- **WHEN** 已逻辑删除的 SKU 在卖家平台仍存在且被提交到 `add_sku`
- **THEN** 该记录 SHALL 恢复为有效状态并计入成功数量。

## SKU 打包体积字段要求

### Requirement: `save_sku` 必须支持读写打包体积字段

`/erp_api/supplier/save_sku` 请求体 SHALL 接受 `sku_pack_length`、`sku_pack_width`、`sku_pack_height` 3 个可选整型参数，分别表示每个采购单位的打包长、宽、高（单位：cm）。

约束：
- 服务端 SHALL 使用 `request_util.get_int_param("<field>", 0)` 读取，未传或传 `null` 时默认为 0。
- 构造 `SkuDto` 时 SHALL 将 3 个字段透传到 ORM。
- 响应 `data`（`DtoUtil.to_dict(SkuDto)`）SHALL 包含 3 个字段的当前值。

#### Scenario: 旧客户端不传体积字段
- **WHEN** 调用方不传 `sku_pack_length`、`sku_pack_width`、`sku_pack_height`
- **THEN** 接口 SHALL 保持成功响应
- **AND** 首次创建时数据库体积字段 SHALL 写入 0；已有记录覆盖式保存时，调用方应传完整字段以避免被默认值清零。

#### Scenario: 客户端传完整体积字段
- **WHEN** 请求体包含 `"sku_pack_length": 30, "sku_pack_width": 20, "sku_pack_height": 15`
- **THEN** 落库后 `Fsku_pack_length=30`、`Fsku_pack_width=20`、`Fsku_pack_height=15`
- **AND** 响应 JSON 中对应字段 SHALL 等于 30、20、15。

### Requirement: `search_sku` 响应必须包含打包体积字段

`/erp_api/supplier/search_sku` 返回的 `data.list[*]` SHALL 包含 `sku_pack_length`、`sku_pack_width`、`sku_pack_height` 3 个字段。

#### Scenario: 分页查询返回体积字段
- **WHEN** 调用 `/erp_api/supplier/search_sku` 任意查询条件
- **THEN** 响应中每个 SKU 对象 SHALL 包含 3 个体积字段
- **AND** 未填写的 SKU 体积字段值 SHALL 为 0。

### Requirement: `add_sku` 默认体积字段为 0

`/erp_api/supplier/add_sku` 在批量初始化 SKU 时 SHALL 写入体积字段默认值 0，且不新增请求参数。

#### Scenario: 批量添加后体积字段为 0
- **WHEN** 通过 `/erp_api/supplier/add_sku` 添加新 SKU
- **THEN** 数据库中该 SKU 行的 3 个体积字段 SHALL 为 0
- **AND** 调用 `search_sku` 返回值的 3 个体积字段 SHALL 为 0。

### Requirement: `sync_all_sku` 不得覆盖打包体积字段

`/erp_api/supplier/sync_all_sku` SHALL NOT 修改 `Fsku_pack_length`、`Fsku_pack_width`、`Fsku_pack_height`。

#### Scenario: 同步前后体积保持
- **GIVEN** 数据库中某 SKU 的体积为 30、20、15
- **WHEN** 通过 `/erp_api/supplier/sync_all_sku` 启动同步任务并等待其成功结束
- **THEN** 同步完成后该 SKU 的体积 SHALL 仍为 30、20、15。

### Requirement: SKU 相关接口文档必须同步更新

受影响的 design 文档与业务文档 SHALL 同步更新体积字段说明：`openspec/specs/apis/design/supplier/save_sku.md`、`search_sku.md`、`add_sku.md`、`sync_all_sku.md`，以及 `docs/erp_api/supplier/save_sku.md`、`search_sku.md`。

### 7. `search_sku_purchase_price`

- 可选筛选参数：`supplier_name`、`sku_group`、`sku_name`、`sku`
- 分页参数：`current_page` (int)，`page_size` (int)
- 匹配规则：供应商名称、商品名称、商品 SKU 包含匹配，SKU 分组精确匹配
- 调用：`backend.search_sku_purchase_price(supplier_name, sku_group, sku_name, sku, offset, page_size)`
- 返回：`pack_pagination_result(total, list<SkuPurchasePriceDto>)`

### 8. `query_sku_purchase_price`

- 参数：`supplier_id` (int)，`sku` (string)
- 业务：查询特定供应商的特定 SKU 单价（无记录则单价 0）
- 返回：`pack_response({unit_price})`

### 9. `search_purchase_order`

- 参数：
  - `order_type` (int, **必填**, 取值 1 或 2)
  - `current_page`、`page_size`
- 业务：分页查询采购单，按 `order_type` 过滤
- 错误码：`1003` 参数非法

### 10. `save_purchase_order`

- 参数：见下方 **采购单 Body 结构**
- 业务：保存采购单（草稿态或当前步骤），不切换状态
- 返回：`pack_response({})`

### 11. `submit_purchase_order_and_next_step`

- 参数：见下方 **采购单 Body 结构**
- 业务：在保存基础上推进 `purchase_step` 状态机：
  - `order_type==1`（境内进货）走 `_submit_purchase_order_type1`
  - `order_type==2`（境外线下）走 `_submit_purchase_order_type2`，可能触发 `sync_stock_to_erp`（入库）/`sync_stock_out_to_erp`（出库）
- 错误码：`1003`（参数）/`1004`（状态非法）/`1008`（业务异常）

## 采购单 Body 结构（save / submit 共用）

由 `build_purchase_order_from_req()` 解析：

| 字段 | 类型 | 必填 | 说明 |
| ---- | ---- | ---- | ---- |
| `order_type` | int | 是 | 1=境内进货采购单；2=境外线下采购单 |
| `purchase_order_id` | int | 修改时必填 | 不存在时新建（DB autoincrement） |
| `supplier_id` | int | `order_type==1` 必填 | type=2 时固定为 10000000（线下销售） |
| `purchase_step` | string | 是 | 状态见下文 |
| `pay_amount` | int | 否 | 已付金额（**单位：分**），默认 0 |
| `pay_state` | int | 否 | 支付状态，默认 0 |
| `purchase_date` | string | 否 | 采购日期（YYYY-MM-DD） |
| `expect_arrive_warehouse_date` | string | 否 | 预计到仓日期 |
| `maritime_port` | string | 否 | 海运港口 |
| `shipping_company` | string | 否 | 物流商 |
| `shipping_fee` | string | 否 | 物流费 |
| `arrive_warehouse_date` | string | 否 | 实际到仓日期 |
| `remark` | string | 否 | 备注 |
| `purchase_skus` | array | 否 | 列表项 `{sku, unit_price, quantity}` |
| `store_skus` | array | 否 | 列表项 `{sku, unit_price, quantity, check_in_quantity}` |

数量字段 `quantity` 在保存时若非空会被 `int(...)` 转换。

## 采购单状态机（`purchase_step`）

```
草稿 → 供应商捡货中 → 待发货 → 海运中 → 已入库 → 完成
```

每次状态推进由 `submit_purchase_order_and_next_step` 触发：

```mermaid
flowchart LR
    Draft[草稿]
    SupplierPicking[供应商捡货中]
    WaitShip[待发货]
    Shipping[海运中]
    Stored[已入库]
    Done[完成]

    Draft --> SupplierPicking
    SupplierPicking --> WaitShip
    WaitShip --> Shipping
    Shipping --> Stored
    Stored --> Done
```

## 错误码

| 错误码 | 含义 |
| ------ | ---- |
| 1003 | 参数错误 |
| 1004 | 状态机校验失败（如不能跳过中间步骤） |
| 1008 | 业务执行失败（DB 异常、第三方异常等） |

## 与 BigSeller 的交互

- `save_sku`、`add_sku` 通过 `big_seller_util.build_big_seller_client()` 获取 `BigSellerClient` 单例（300s 缓存，超时重新登录）
- `sync_all_sku` 由独立 worker 进程执行，通过 `seller_util.build_seller_client()` 按 `use_up_seller` 自动选择 BigSeller/UpSeller
- `submit_purchase_order_and_next_step` 在 `order_type==2` 状态推进到入库时调用 `add_stock_to_erp`、出库时调用 BigSeller 库存出库

## 注意事项

- **金额单位**：`unit_price` 在 `t_sku_purchase_price` 与 `t_purchase_order.sku_amount/pay_amount` 中均为 **整数（分）**
- 保存采购单时不严格校验 SKU 是否存在 / 数量为正，业务校验在 `submit` 时进行
- `purchase_skus` 与 `store_skus` 的差异：前者为采购单中的 SKU 计划，后者为实际入库 SKU（可能因供应商替换而不同）
