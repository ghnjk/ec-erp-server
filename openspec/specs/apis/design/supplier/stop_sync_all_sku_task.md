# 停止同步所有 SKU 任务

## 接口信息

- **接口路径**: `/erp_api/supplier/stop_sync_all_sku_task`
- **请求方法**: POST
- **接口描述**: 停止当前项目正在执行的“同步所有库存”后台任务
- **权限要求**: 需要 `PMS_SUPPLIER` 权限
- **Handler**: [ec_erp_api/apis/supplier.py](../../../../../ec_erp_api/apis/supplier.py) `stop_sync_all_sku_task`

## 请求参数

无

## 响应参数

| 参数名 | 类型 | 说明 |
|--------|------|------|
| data.task | object | 停止后的任务状态，字段同 `sync_all_sku`，通常 `status=stopped` |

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

1. 权限校验并读取状态 JSON。
2. PID 不存在/进程已退出：不杀进程，仅更新 JSON。
3. 进程命令行不含 `sync_all_sku_worker.py`：不杀进程（防 PID 复用误杀），状态标记异常。
4. 命令行匹配：
   - 写 `stopping`；
   - `SIGTERM` 进程组，最多等待 5 秒；
   - 仍存活则 `SIGKILL`；
   - 优先采用 worker 写入的最终状态/计数，否则补写 `stopped`。
5. 返回最终状态。

## 关联

- 状态/进程管理：[ec_erp_api/business/sync_sku_task.py](../../../../../ec_erp_api/business/sync_sku_task.py) `stop_sync_task`
- 启动接口：[sync_all_sku.md](./sync_all_sku.md)
- 查询接口：[query_sync_all_sku_task.md](./query_sync_all_sku_task.md)
- 业务文档：[docs/erp_api/supplier/stop_sync_all_sku_task.md](../../../../../docs/erp_api/supplier/stop_sync_all_sku_task.md)

## 注意事项

- 使用进程组信号，可连带清理 worker 启动的 ERP 登录/浏览器子进程。
- 已同步的 SKU 数据不回滚。

## Change-Log

### 2026-12-13 - 新增停止接口

**变更类型**：新增接口

**变更原因**：异步任务需要支持用户主动中止。

**变更内容**：校验 PID + 命令行后 SIGTERM/SIGKILL，更新状态 JSON。

**前端影响**：`supplierApis.ts` 新增 `stopSyncAllSkuTask`；`skuList.vue` 增加二次确认的“停止同步”按钮。

**回滚方式**：删除该路由与前端调用。

**关联代码改动**：
- [ec_erp_api/apis/supplier.py](../../../../../ec_erp_api/apis/supplier.py) `stop_sync_all_sku_task`
- [ec_erp_api/business/sync_sku_task.py](../../../../../ec_erp_api/business/sync_sku_task.py) `stop_sync_task`
