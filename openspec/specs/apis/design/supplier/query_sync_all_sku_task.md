# 查询同步所有 SKU 任务状态

## 接口信息

- **接口路径**: `/erp_api/supplier/query_sync_all_sku_task`
- **请求方法**: POST
- **接口描述**: 查询当前项目“同步所有库存”后台任务的状态、进度与计数
- **权限要求**: 需要 `PMS_SUPPLIER` 权限
- **Handler**: [ec_erp_api/apis/supplier.py](../../../../../ec_erp_api/apis/supplier.py) `query_sync_all_sku_task`

## 请求参数

无

## 响应参数

| 参数名 | 类型 | 说明 |
|--------|------|------|
| data.task | object | 任务状态，字段同 `sync_all_sku` |
| data.task.status | string | `idle/starting/running/stopping/success/failed/stopped/interrupted` |
| data.task.progress | int | 进度百分比 |
| data.task.total | int | SKU 总数 |
| data.task.success_count | int | 成功数 |
| data.task.fail_count | int | 失败数 |
| data.task.pending_count | int | 待同步数 |
| data.task.pid | int | worker PID |
| data.task.process_name | string | worker 脚本名 |
| data.task.start_time / end_time | string | 开始/结束时间 |
| data.task.current_sku | string | 当前处理 SKU |
| data.task.message | string | 状态描述 |

## 错误码

| 错误码 | 说明 |
|--------|------|
| 1008 | 权限不足 |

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
      "status": "running",
      "pid": 12345,
      "process_name": "sync_all_sku_worker.py",
      "start_time": "2026-12-13 10:00:00",
      "end_time": "",
      "total": 1200,
      "success_count": 500,
      "fail_count": 4,
      "pending_count": 696,
      "progress": 42,
      "current_sku": "SKU-DEMO-501",
      "message": ""
    }
  },
  "result": 0,
  "resultMsg": "success",
  "traceId": 1780000000001
}
```

## 业务逻辑说明

1. 权限校验。
2. 读取 `<cookies_dir>/sync_all_sku_task_<project_id>.json`；缺失/损坏返回 `idle`。
3. 进程自愈：状态为 `starting/running/stopping` 但 PID 无效时，改写为 `interrupted`（原 `stopping` 则为 `stopped`）。
4. 返回任务状态。

## 关联

- 状态管理：[ec_erp_api/business/sync_sku_task.py](../../../../../ec_erp_api/business/sync_sku_task.py)
- 启动接口：[sync_all_sku.md](./sync_all_sku.md)
- 停止接口：[stop_sync_all_sku_task.md](./stop_sync_all_sku_task.md)
- 业务文档：[docs/erp_api/supplier/query_sync_all_sku_task.md](../../../../../docs/erp_api/supplier/query_sync_all_sku_task.md)

## 注意事项

- 前端运行中每 2 秒轮询一次。
- 失败数计入进度，保证任务可到 100%。

## Change-Log

### 2026-12-13 - 新增查询接口

**变更类型**：新增接口

**变更原因**：同步改为异步后，前端需要轮询任务进度。

**变更内容**：返回状态 JSON 内容，并支持进程崩溃自愈。

**前端影响**：`supplierApis.ts` 新增 `querySyncAllSkuTask`；`skuList.vue` 轮询。

**回滚方式**：删除该路由与前端调用。

**关联代码改动**：
- [ec_erp_api/apis/supplier.py](../../../../../ec_erp_api/apis/supplier.py) `query_sync_all_sku_task`
- [ec_erp_api/business/sync_sku_task.py](../../../../../ec_erp_api/business/sync_sku_task.py) `get_task_status`
