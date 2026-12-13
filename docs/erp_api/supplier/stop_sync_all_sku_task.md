# 停止同步所有SKU任务

## 接口信息

- **接口路径**: `/erp_api/supplier/stop_sync_all_sku_task`
- **请求方法**: POST
- **接口描述**: 停止当前项目正在执行的“同步所有库存”后台任务
- **权限要求**: 需要 `PMS_SUPPLIER` 权限

## 请求参数

无需请求参数。

## 响应参数

返回停止后的任务状态 `data.task`，字段同 `query_sync_all_sku_task`，`status` 通常为 `stopped`。

## 错误码

| 错误码 | 说明 |
|--------|------|
| 1008 | 权限不足 |

## 请求示例

```json
{
  "timestamp": 1780000000002,
  "body": {}
}
```

## 响应示例

```json
{
  "data": {
    "task": {
      "project_id": "philipine",
      "status": "stopped",
      "pid": 12345,
      "process_name": "sync_all_sku_worker.py",
      "start_time": "2026-12-13 10:00:00",
      "end_time": "2026-12-13 10:05:00",
      "total": 1200,
      "success_count": 500,
      "fail_count": 4,
      "pending_count": 696,
      "progress": 42,
      "current_sku": "",
      "message": "同步任务已停止"
    }
  },
  "result": 0,
  "resultMsg": "success",
  "traceId": 1780000000002
}
```

## 业务逻辑说明

1. 校验 `PMS_SUPPLIER` 权限。
2. 读取状态 JSON，执行进程自愈（同查询接口）。
3. 若 PID 不存在或进程已退出：**不杀进程**，仅更新 JSON 状态（`stopped` / `interrupted`）。
4. 若进程存在但命令行不含 `sync_all_sku_worker.py`：判定为 PID 复用，**不杀进程**，状态标记异常并返回。
5. 若进程存在且命令行匹配：
   - 状态先写 `stopping`；
   - 向进程组发送 `SIGTERM`，最多等待 5 秒；
   - 仍存活则发送 `SIGKILL` 强制结束；
   - 优先采用 worker 自行写入的最终计数与状态，否则补写 `stopped` 与 `end_time`。
6. 返回最终任务状态。

## 注意事项

- 前端“停止同步”按钮需二次确认（`t-popconfirm`）。
- 停止后已完成同步的 SKU 数据保留，不会被回滚。
- 使用进程组信号，可连带清理 worker 启动的 ERP 登录/浏览器子进程。
