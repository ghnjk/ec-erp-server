# 异步启动同步所有SKU库存

## 接口信息

- **接口路径**: `/erp_api/supplier/sync_all_sku`
- **请求方法**: POST
- **接口描述**: 启动“同步所有库存”后台任务。接口立即返回，实际同步由独立后台进程执行，进度通过 `/erp_api/supplier/query_sync_all_sku_task` 轮询获取
- **权限要求**: 需要 `PMS_SUPPLIER` 权限

## 请求参数

无需请求参数（请求体 `body` 传空对象即可）。

## 响应参数

| 参数名 | 类型 | 说明 |
|--------|------|------|
| result | int | 响应码，0 表示成功 |
| resultMsg | string | 响应消息 |
| traceId | long | 追踪ID |
| data.task | object | 当前同步任务状态 |
| ∟ project_id | string | 项目/国家 ID |
| ∟ status | string | 任务状态：`starting` / `running` / `stopping` / `success` / `failed` / `stopped` / `interrupted` / `idle` |
| ∟ pid | int | 后台 worker 进程 PID |
| ∟ process_name | string | worker 脚本名，固定 `sync_all_sku_worker.py` |
| ∟ start_time | string | 开始时间，格式 `YYYY-MM-DD HH:MM:SS` |
| ∟ end_time | string | 结束时间，未结束为空 |
| ∟ total | int | 本次待同步 SKU 总数 |
| ∟ success_count | int | 已成功数 |
| ∟ fail_count | int | 已失败数 |
| ∟ pending_count | int | 待同步数（total - success - fail） |
| ∟ progress | int | 进度百分比（0-100，按 SKU 数计算） |
| ∟ current_sku | string | 当前正在处理的 SKU |
| ∟ message | string | 状态描述或最近一次失败原因 |

## 错误码

| 错误码 | 说明 |
|--------|------|
| 1008 | 权限不足 |
| 1004 | 已有同步任务在执行中 |

## 请求示例

```json
{
  "timestamp": 1780000000000,
  "body": {}
}
```

## 响应示例

### 成功响应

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

### 任务已在进行中

```json
{
  "result": 1004,
  "resultMsg": "同步任务已在进行中，请等待任务结束或先停止任务",
  "traceId": 1780000000000
}
```

## 业务逻辑说明

1. 校验 `PMS_SUPPLIER` 权限。
2. 读取 `<cookies_dir>/sync_all_sku_task_<project_id>.json`，若状态为运行中且 PID 有效，则返回 `1004`。
3. 使用当前 Python 解释器启动独立进程：`auto_sync_tools/sync_all_sku_worker.py --project-id <project> --status-file <json>`。
   - 新进程组启动（`start_new_session=True`），便于停止时连带清理子进程。
   - worker 标准输出/错误追加到 `logs/sync_all_sku_task_<project>.log`。
4. 立即写入 `starting` 状态（含 PID）并返回，不阻塞请求。
5. worker 依次同步库存、ERP 信息、日均销量、库存支撑天数、海运中数量，并逐个 SKU 原子更新状态文件。

## 注意事项

- 本接口只负责“启动”，同步结果需轮询 `query_sync_all_sku_task`。
- 每个 SKU 之间仍保留 0.3 秒间隔，避免触发 ERP 风控。
- 同一个项目同时只允许一个同步任务；如需中止请调用 `stop_sync_all_sku_task`。
- 不修改 `sku_pack_length / sku_pack_width / sku_pack_height` 等人工维护字段。
