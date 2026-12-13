# 异步启动同步所有 SKU

## 接口信息

- **接口路径**: `/erp_api/supplier/sync_all_sku`
- **请求方法**: POST
- **接口描述**: 异步启动当前项目所有 SKU 的库存/销量/ERP 信息同步，立即返回任务状态
- **权限要求**: 需要 `PMS_SUPPLIER` 权限
- **Handler**: [ec_erp_api/apis/supplier.py](../../../../../ec_erp_api/apis/supplier.py) `sync_all_sku`

## 请求参数

无

## 响应参数

| 参数名 | 类型 | 说明 |
|--------|------|------|
| data.task | object | 当前任务状态 |
| data.task.status | string | `idle/starting/running/stopping/success/failed/stopped/interrupted` |
| data.task.pid | int | worker 进程 PID |
| data.task.process_name | string | 固定 `sync_all_sku_worker.py` |
| data.task.total | int | 本次待同步 SKU 数 |
| data.task.success_count | int | 成功数 |
| data.task.fail_count | int | 失败数 |
| data.task.pending_count | int | 待同步数 |
| data.task.progress | int | 进度百分比（按 SKU 数） |
| data.task.current_sku | string | 当前处理 SKU |
| data.task.message | string | 状态描述/最近失败原因 |

## 错误码

| 错误码 | 说明 |
|--------|------|
| 1008 | 权限不足 |
| 1004 | 已有同步任务在执行中 |

## 请求示例

```json
{ "body": {} }
```

## 响应示例

```json
{
  "data": {
    "task": {
      "project_id": "philipine",
      "status": "starting",
      "pid": 12345,
      "process_name": "sync_all_sku_worker.py",
      "start_time": "2026-12-13 10:00:00",
      "end_time": "",
      "total": 0,
      "success_count": 0,
      "fail_count": 0,
      "pending_count": 0,
      "progress": 0,
      "current_sku": "",
      "message": "同步任务启动中"
    }
  },
  "result": 0,
  "resultMsg": "success",
  "traceId": 1780000000000
}
```

## 业务逻辑说明

1. 权限校验。
2. 读取 `<cookies_dir>/sync_all_sku_task_<project_id>.json` 并执行进程自愈；若已有有效 worker 进程，返回 `1004`。
3. 通过 `subprocess.Popen` 启动独立进程组：
   - `auto_sync_tools/sync_all_sku_worker.py --project-id <project> --status-file <json>`
   - 标准输出/错误追加到 `logs/sync_all_sku_task_<project>.log`
4. 写入 `starting` 状态（含 `pid`）后立即返回。
5. worker 内部复用 [ec_erp_api/business/sku_inventory_sync.py](../../../../../ec_erp_api/business/sku_inventory_sync.py)：
   - 加载 UpSeller 销量缓存（失败则回退 BigSeller `avgDailySales`）与海运库存 map
   - 逐 SKU 更新 `inventory / erp_sku_* / avg_sell_quantity / inventory_support_days / shipping_stock_quantity`
   - 每个 SKU 后原子写一次状态 JSON，并 `sleep(0.3)` 限速
6. 前端通过 [query_sync_all_sku_task.md](./query_sync_all_sku_task.md) 轮询。

## 关联

- 状态/进程管理：[ec_erp_api/business/sync_sku_task.py](../../../../../ec_erp_api/business/sync_sku_task.py)
- worker：[auto_sync_tools/sync_all_sku_worker.py](../../../../../auto_sync_tools/sync_all_sku_worker.py)
- 共享同步逻辑：[ec_erp_api/business/sku_inventory_sync.py](../../../../../ec_erp_api/business/sku_inventory_sync.py)
- 数据表：[t_sku_info](../../../data-model/design/t_sku_info.md)
- 模块 spec：[supplier_module_spec.md](../../../supplier_module_spec.md)
- 业务文档：[docs/erp_api/supplier/sync_all_sku.md](../../../../../docs/erp_api/supplier/sync_all_sku.md)

## 计算规则

- 平均日销量：UpSeller 区间缓存 `× 1.1`；无缓存时 `BigSeller.avgDailySales × 1.1`
- 库存支撑天数：`库存 / 平均日销量`（avg ≤ 0.01 时按 0.01 兜底）
- 进度：`int((success_count + fail_count) * 100 / total)`
- 待同步：`max(total - success_count - fail_count, 0)`

## 注意事项

- 启动接口不再等待同步完成，超时问题由异步 + 轮询解决。
- 同一项目同时只允许一个任务。
- 不修改 `sku_pack_*` 人工字段。
- 进程崩溃时查询接口自动降级为 `interrupted`，按钮恢复可用。

## Change-Log

### 2026-12-13 - 改为独立后台进程 + JSON 状态 + 前端轮询

**变更类型**：接口行为变更（同步 → 异步），不兼容变更

**变更原因**：全量 SKU 同步耗时长，原同步接口经常超时。

**变更内容**：
- `sync_all_sku` 改为启动独立 worker 进程并立即返回 `{task}`。
- 新增 `query_sync_all_sku_task` / `stop_sync_all_sku_task`。
- 状态写入 `cookies/sync_all_sku_task_<project_id>.json`，停止时校验进程名后 SIGTERM/SIGKILL。
- 前端 `supply/skuList` 按钮改为进度展示 + 停止按钮，页面打开自动恢复进度。

**前端影响**：`erp_static/src/apis/supplierApis.ts`、`src/pages/supply/skuList.vue` 同步调整；mock 增加 3 个接口。

**回滚方式**：恢复 handler 为同步循环实现，前端恢复按钮与旧返回结构。

**关联代码改动**：
- [ec_erp_api/apis/supplier.py](../../../../../ec_erp_api/apis/supplier.py)
- [ec_erp_api/business/sync_sku_task.py](../../../../../ec_erp_api/business/sync_sku_task.py)
- [ec_erp_api/business/sku_inventory_sync.py](../../../../../ec_erp_api/business/sku_inventory_sync.py)
- [auto_sync_tools/sync_all_sku_worker.py](../../../../../auto_sync_tools/sync_all_sku_worker.py)

### 2026-04-30 - 显式声明不覆盖打包体积字段

**变更类型**：行为约定 + 注释强化（无功能变化）

**变更原因**：配合 `t_sku_info` 新增打包体积字段，避免同步任务把人工录入的体积清零。详见 OpenSpec change `add-sku-pack-volume`。

**变更内容**：
- 明确仅显式覆盖 `inventory / erp_sku_* / avg_sell_quantity / inventory_support_days`
- 文档与同步任务保持一致约束

**前端影响**：无。

**回滚方式**：注释删除即可。

**关联代码改动**：
- handler：[ec_erp_api/apis/supplier.py](../../../../../ec_erp_api/apis/supplier.py) `sync_all_sku`
- 同步任务：[auto_sync_tools/sync_sku_inventory.py](../../../../../auto_sync_tools/sync_sku_inventory.py)

### 初始版本 - 同步所有 SKU 接口

**变更类型**：新增接口

**变更原因**：手动触发当前项目的 SKU 全量同步。

**关联代码改动**：
- handler：[ec_erp_api/apis/supplier.py](../../../../../ec_erp_api/apis/supplier.py) `sync_all_sku`
- 第三方：BigSellerClient
