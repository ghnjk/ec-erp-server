# 查询同步所有SKU任务状态

## 接口信息

- **接口路径**: `/erp_api/supplier/query_sync_all_sku_task`
- **请求方法**: POST
- **接口描述**: 查询当前项目“同步所有库存”后台任务的进程信息、状态、进度与成功/失败/待同步数量
- **权限要求**: 需要 `PMS_SUPPLIER` 权限

## 请求参数

无需请求参数。

## 响应参数

| 参数名 | 类型 | 说明 |
|--------|------|------|
| data.task | object | 任务状态对象，字段同 `sync_all_sku` |
| ∟ status | string | `idle` / `starting` / `running` / `stopping` / `success` / `failed` / `stopped` / `interrupted` |
| ∟ progress | int | 进度百分比，`int((success_count + fail_count) * 100 / total)` |
| ∟ total | int | 待同步 SKU 总数 |
| ∟ success_count | int | 成功数 |
| ∟ fail_count | int | 失败数 |
| ∟ pending_count | int | 待同步数 |
| ∟ pid | int | worker 进程 PID |
| ∟ process_name | string | worker 脚本名 |
| ∟ start_time / end_time | string | 开始/结束时间 |
| ∟ current_sku | string | 当前处理中的 SKU |
| ∟ message | string | 状态描述或最近一次失败原因 |

## 错误码

| 错误码 | 说明 |
|--------|------|
| 1008 | 权限不足 |

## 请求示例

```json
{
  "timestamp": 1780000000001,
  "body": {}
}
```

## 响应示例

### 同步中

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

### 尚未执行过任务

```json
{
  "data": {
    "task": {
      "project_id": "philipine",
      "status": "idle",
      "pid": 0,
      "process_name": "sync_all_sku_worker.py",
      "start_time": "",
      "end_time": "",
      "total": 0,
      "success_count": 0,
      "fail_count": 0,
      "pending_count": 0,
      "progress": 0,
      "current_sku": "",
      "message": ""
    }
  },
  "result": 0,
  "resultMsg": "success",
  "traceId": 1780000000001
}
```

## 业务逻辑说明

1. 校验 `PMS_SUPPLIER` 权限。
2. 读取 `<cookies_dir>/sync_all_sku_task_<project_id>.json`；文件不存在或损坏时返回 `idle` 默认状态。
3. **进程自愈**：若 JSON 状态为 `starting/running/stopping`，但 PID 已不存在（或命令行不含 `sync_all_sku_worker.py`），则自动改写为：
   - 原状态为 `stopping` → `stopped`
   - 其他 → `interrupted`（提示“任务进程已退出，同步任务已中断”）
4. 返回任务状态；前端据此决定按钮显示“同步所有库存”还是进度与“停止同步”。

## 注意事项

- 前端在页面打开时调用一次；处于运行中时按固定间隔（2 秒）轮询。
- `progress` 按已处理 SKU 数计算，因此失败数也计入进度，保证任务能到达 100%。
- `pending_count` 由 `total - success_count - fail_count` 实时计算，最小为 0。
