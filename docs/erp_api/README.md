# EC-ERP API 接口文档

本文档包含EC-ERP系统的所有API接口说明。

## 接口规范

### 通用说明

- **接口前缀**: `/erp_api/`
- **请求方法**: POST
- **Content-Type**: application/json
- **认证方式**: Session（需要先登录）

### 响应格式

所有接口统一返回格式：

```json
{
  "result": 0,
  "resultMsg": "success",
  "traceId": 1709991728857,
  "data": {}
}
```

- `result`: 响应码，0表示成功，其他表示失败
- `resultMsg`: 响应消息
- `traceId`: 追踪ID，用于问题排查
- `data`: 响应数据（具体结构见各接口文档）

### 通用错误码

| 错误码 | 说明 |
|--------|------|
| 0 | 成功 |
| 1001 | 系统异常/用户未登录 |
| 1002 | 用户认证失败 |
| 1003 | 参数错误 |
| 1004 | 业务逻辑错误 |
| 1008 | 权限不足 |

## 接口列表

### System 模块（系统管理）

用户登录和认证相关接口。

| 接口名称 | 接口路径 | 说明 |
|---------|---------|------|
| [通过Token登录](./system/login_user_with_token.md) | `/erp_api/system/login_user_with_token` | 通过Base64编码的token进行登录 |
| [用户登录](./system/login_user.md) | `/erp_api/system/login_user` | 用户名密码登录 |
| [获取登录用户信息](./system/get_login_user_info.md) | `/erp_api/system/get_login_user_info` | 获取当前登录用户信息 |
| [获取后端ERP登录状态](./system/get_backend_erp_status.md) | `/erp_api/system/get_backend_erp_status` | 获取后端 seller ERP 类型、邮箱、仓库ID和登录态 |
| [UpSeller人工登录](./system/up_seller_manual_login.md) | `/erp_api/system/up_seller_manual_login` | 触发 UpSeller 协议登录（支持邮箱二次校验），返回日志与登录状态 |

### Supplier 模块（供应商管理）

供应商、SKU、采购单等管理接口。

#### 供应商管理

| 接口名称 | 接口路径 | 说明 |
|---------|---------|------|
| [搜索供应商](./supplier/search_supplier.md) | `/erp_api/supplier/search_supplier` | 分页查询供应商列表 |

#### SKU管理

| 接口名称 | 接口路径 | 说明 |
|---------|---------|------|
| [搜索SKU](./supplier/search_sku.md) | `/erp_api/supplier/search_sku` | 搜索SKU商品列表，支持多条件和排序 |
| [保存SKU](./supplier/save_sku.md) | `/erp_api/supplier/save_sku` | 保存或更新SKU信息 |
| [批量添加SKU](./supplier/add_sku.md) | `/erp_api/supplier/add_sku` | 批量添加SKU，自动同步BigSeller数据 |
| [删除SKU](./supplier/delete_sku.md) | `/erp_api/supplier/delete_sku` | 按SKU逻辑删除商品主数据 |
| [检查SKU是否在ERP](./supplier/check_sku_in_erp.md) | `/erp_api/supplier/check_sku_in_erp` | 查询当前国 ERP 是否有该 SKU，不写数据库 |
| [导入SKU可编辑字段](./supplier/import_sku_manual_fields.md) | `/erp_api/supplier/import_sku_manual_fields` | 只写入可编辑字段；ERP 没有的新 SKU 不插入 |
| [同步单个SKU](./supplier/sync_sku.md) | `/erp_api/supplier/sync_sku` | 从当前国 ERP 同步单个已存在 SKU |
| [同步所有SKU](./supplier/sync_all_sku.md) | `/erp_api/supplier/sync_all_sku` | 异步启动所有SKU库存同步任务 |
| [查询同步所有SKU任务](./supplier/query_sync_all_sku_task.md) | `/erp_api/supplier/query_sync_all_sku_task` | 查询同步任务进度与成功/失败/待同步数量 |
| [停止同步所有SKU任务](./supplier/stop_sync_all_sku_task.md) | `/erp_api/supplier/stop_sync_all_sku_task` | 停止正在执行的同步任务 |

#### 采购价格管理

| 接口名称 | 接口路径 | 说明 |
|---------|---------|------|
| [搜索SKU采购价格](./supplier/search_sku_purchase_price.md) | `/erp_api/supplier/search_sku_purchase_price` | 分页查询SKU采购价格 |
| [查询SKU采购价格](./supplier/query_sku_purchase_price.md) | `/erp_api/supplier/query_sku_purchase_price` | 查询指定供应商的SKU采购价格 |

#### 采购单管理

| 接口名称 | 接口路径 | 说明 |
|---------|---------|------|
| [搜索采购单](./supplier/search_purchase_order.md) | `/erp_api/supplier/search_purchase_order` | 分页查询采购单列表 |
| [保存采购单](./supplier/save_purchase_order.md) | `/erp_api/supplier/save_purchase_order` | 保存采购单草稿 |
| [提交采购单并进入下一步](./supplier/submit_purchase_order_and_next_step.md) | `/erp_api/supplier/submit_purchase_order_and_next_step` | 提交采购单并流转状态 |

### Warehouse 模块（仓库管理）

订单打印、拣货备注等仓库操作接口。

#### 订单查询

| 接口名称 | 接口路径 | 说明 |
|---------|---------|------|
| [获取待打印订单的物流商列表](./warehouse/get_wait_print_order_ship_provider_list.md) | `/erp_api/warehouse/get_wait_print_order_ship_provider_list` | 获取物流商列表及订单数量 |
| [搜索待打印订单](./warehouse/search_wait_print_order.md) | `/erp_api/warehouse/search_wait_print_order` | 根据物流商查询待打印订单 |

#### 拣货备注管理

| 接口名称 | 接口路径 | 说明 |
|---------|---------|------|
| [搜索SKU拣货备注](./warehouse/search_manual_mark_sku_picking_note.md) | `/erp_api/warehouse/search_manual_mark_sku_picking_note` | 查询SKU拣货备注配置 |
| [提交SKU拣货备注](./warehouse/submit_manual_mark_sku_picking_note.md) | `/erp_api/warehouse/submit_manual_mark_sku_picking_note` | 批量提交SKU拣货备注 |

#### 打印任务管理

| 接口名称 | 接口路径 | 说明 |
|---------|---------|------|
| [预提交打印订单](./warehouse/pre_submit_print_order.md) | `/erp_api/warehouse/pre_submit_print_order` | 预处理订单，检查拣货备注 |
| [启动打印订单任务](./warehouse/start_run_print_order_task.md) | `/erp_api/warehouse/start_run_print_order_task` | 启动异步打印任务 |
| [查询打印订单任务](./warehouse/query_print_order_task.md) | `/erp_api/warehouse/query_print_order_task` | 查询打印任务状态和结果 |

### Sales 模块（销售管理）

SKU销售价格、销售订单管理接口。

#### SKU销售价格管理

| 接口名称 | 接口路径 | 说明 |
|---------|---------|------|
| [保存SKU销售价格](./sales/save_sku_sale_price.md) | `/erp_api/sale/save_sku_sale_price` | 保存或更新SKU销售价格 |
| [搜索SKU销售价格](./sales/search_sku_sale_price.md) | `/erp_api/sale/search_sku_sale_price` | 查询SKU销售价格列表 |

#### 销售订单管理

| 接口名称 | 接口路径 | 说明 |
|---------|---------|------|
| [创建销售订单](./sales/create_sale_order.md) | `/erp_api/sale/create_sale_order` | 创建新的销售订单 |
| [更新销售订单](./sales/update_sale_order.md) | `/erp_api/sale/update_sale_order` | 更新现有销售订单 |
| [删除销售订单](./sales/delete_sale_order.md) | `/erp_api/sale/delete_sale_order` | 删除销售订单 |
| [确认提交销售订单](./sales/submit_sale_order.md) | `/erp_api/sale/submit_sale_order` | 确认提交订单（待同步→已同步） |
| [搜索销售订单](./sales/search_sale_order.md) | `/erp_api/sale/search_sale_order` | 搜索销售订单列表 |

## 业务流程

### 采购流程

```
草稿 → 供应商捡货中 → 待发货 → 海运中 → 已入库 → 完成
```

1. **草稿**: 创建采购单，选择SKU和数量
2. **供应商捡货中**: 提交采购单，等待供应商确认
3. **待发货**: 确认采购清单和价格
4. **海运中**: 供应商发货，填写物流信息
5. **已入库**: 货物到达，点货入库
6. **完成**: 同步到ERP系统

### 打印流程

```
选择订单 → 预处理 → [补充拣货备注] → 启动打印 → 查询进度 → 下载PDF
```

1. **选择订单**: 通过 `get_wait_print_order_ship_provider_list` 和 `search_wait_print_order` 选择要打印的订单
2. **预处理**: 调用 `pre_submit_print_order` 检查SKU拣货备注
3. **补充备注**（如果需要）: 通过 `submit_manual_mark_sku_picking_note` 补充缺失的拣货备注
4. **启动打印**: 调用 `start_run_print_order_task` 启动异步任务
5. **查询进度**: 轮询 `query_print_order_task` 查看任务进度
6. **下载PDF**: 任务完成后，从返回的URL下载PDF文件

## 权限说明

系统中有以下权限角色：

- **PMS_SUPPLIER**: 供应商管理权限
  - 可以管理供应商、SKU、采购单
  
- **PMS_WAREHOUSE**: 仓库管理权限
  - 可以查询订单、配置拣货备注、打印订单

- **PMS_SALE**: 销售管理权限
  - 可以管理销售价格、销售订单

用户可以拥有多个角色，每个角色对应一个项目（国家/地区）。

## 数据隔离

系统支持多项目部署，通过 `project_id` 区分不同国家/地区：
- malaysia: 马来西亚
- philipine: 菲律宾
- india: 印度
- thailand: 泰国

所有接口会自动根据当前登录用户的项目ID过滤数据。

## 第三方集成

系统集成了以下第三方服务，通过 `use_up_seller` 配置项在 BigSeller / UpSeller 之间切换。
切换在 `ec_erp_api/common/seller_util.build_seller_client()` 工厂内完成，supplier 模块通过统一的
`ec.seller_client.SellerClient` 抽象接口对接，业务代码不感知底层差异。

### BigSeller ERP（默认）
- 适用：印度、马来西亚、菲律宾、泰国
- SKU管理和库存同步
- 订单查询和打印
- 物流信息管理

配置项：
- `use_up_seller`: false
- `big_seller_mail`: BigSeller账号
- `big_seller_encoded_passwd`: 加密后的密码
- `big_seller_warehouse_id`: 仓库ID
- `big_seller_shelf_id` / `big_seller_shelf_name`: 货架信息

### UpSeller ERP（巴西项目）
- 适用：巴西（`use_up_seller=true`）
- 通过 `tools/up_seller_selenium_cookie.py` 人工登录后保存 cookies；首次实际登录走 selenium 模式
- 与 BigSeller 主要差异：
  - SKU 详情字段 `warehouseVOS`（注意大写）替代 `warehouseVoList`
  - 库存接口 `/api/warehouse-sku/list` 不返回 `avgDailySales`，`avg_daily_sales` 由 adapter 默认置 0
  - 入/出库走独立端点 `/api/warehouse-inout-list/add-in` 与 `/add-out`，无 shelf 概念
  - 订单打印走同一套仓库接口。待打单对应 `orderState=in_process` 且 `labelStatus=success`，物流方式按渠道 `authIdStr` 汇总；面单下载为 `POST /api/print-label` 后轮询 `/api/check-process`，标记已打印为 `POST /api/order/mark-print`（`markType=2`）

配置项：
- `use_up_seller`: true
- `up_seller.mail`: UpSeller 登录邮箱
- `up_seller.password`: UpSeller 明文密码
- `up_seller.warehouse_id`: UpSeller 仓库 ID
- `up_seller.chromedriver_path`: ChromeDriver 路径（selenium 登录用）

### 接入新 Seller 平台
1. 实现 `ec/seller_client.SellerClient` Protocol 的所有方法
2. 在 `ec_erp_api/common/seller_util.py` 工厂内增加分支
3. supplier.py 等业务代码无需改动

## 开发指南

### 添加新接口

1. 在 `ec_erp_api/apis/` 下对应模块文件中添加路由
2. 使用 `@api_post_request()` 装饰器
3. 通过 `request_util` 获取参数
4. 通过 `request_context.get_backend()` 访问数据库
5. 使用 `response_util` 返回响应
6. 在本目录下创建接口文档

### 接口文档模板

```markdown
# 接口名称

## 接口信息
- **接口路径**: `/erp_api/模块/接口名`
- **请求方法**: POST
- **接口描述**: 接口功能说明
- **权限要求**: 需要的权限

## 请求参数
## 响应参数
## 错误码
## 请求示例
## 响应示例
## 业务逻辑说明
## 注意事项
```

## 更新日志

- 2024-10-07: 新增Sales模块，包含7个销售管理接口（SKU销售价格管理、销售订单管理）
- 2024-10: 生成初始API文档，包含20个接口

