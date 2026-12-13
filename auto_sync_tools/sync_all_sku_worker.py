#!/usr/bin/env python3
# -*- coding:utf-8 _*-
"""
@file: sync_all_sku_worker
@author: jkguo
@create: 2026/12/13

“同步所有库存”后台进程：由 /erp_api/supplier/sync_all_sku 启动。
逐个 SKU 同步库存/销量/海运库存，并把进度原子写入状态 JSON，供前端轮询。
收到 SIGTERM/SIGINT 时在当前 SKU 处理完后停止，并写入 stopped 状态。
"""
import argparse
import os
import signal
import sys
import time
import traceback

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from ec_erp_api.common.big_seller_util import build_backend  # noqa: E402
from ec_erp_api.common.seller_util import build_seller_client  # noqa: E402
from ec_erp_api.business.sku_inventory_sync import (  # noqa: E402
    load_sku_avg_daily_sales,
    load_all_shipping_sku_info,
    sync_sku_inventory_item,
)
from ec_erp_api.business.sync_sku_task import (  # noqa: E402
    WORKER_MARKER,
    build_idle_status,
    get_status_file_path,
    now_str,
    read_status_file,
    refresh_task_counts,
    write_status_file,
)


def _parse_args():
    parser = argparse.ArgumentParser(description="同步所有 SKU 库存后台进程")
    parser.add_argument("--project-id", required=True, help="项目/国家 ID")
    parser.add_argument("--status-file", default="", help="状态 JSON 文件路径")
    return parser.parse_args()


def _write_status(status_path: str, status: dict):
    refresh_task_counts(status)
    write_status_file(status_path, status)


def run(project_id: str, status_path: str) -> int:
    stop_requested = {"value": False}

    def _handle_signal(signum, frame):
        stop_requested["value"] = True

    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)

    status = read_status_file(status_path, project_id)
    if status.get("status") not in ("starting", "running"):
        status = build_idle_status(project_id)
    status.update({
        "project_id": project_id,
        "status": "running",
        "pid": os.getpid(),
        "process_name": WORKER_MARKER,
        "start_time": status.get("start_time") or now_str(),
        "end_time": "",
        "current_sku": "",
        "success_count": 0,
        "fail_count": 0,
        "total": 0,
        "message": "正在登录 ERP...",
    })
    _write_status(status_path, status)

    try:
        backend = build_backend(project_id)
        _, sku_list = backend.search_sku(
            sku_group=None, sku_name=None, sku=None, offset=0, limit=10000)
        status["total"] = len(sku_list)
        status["message"] = "正在加载销量与海运库存数据..."
        _write_status(status_path, status)

        seller = build_seller_client()
        avg_daily_sales_map = load_sku_avg_daily_sales(seller)
        shipping_sku_map = load_all_shipping_sku_info(backend)

        status["message"] = ""
        _write_status(status_path, status)

        for sku_info in sku_list:
            if stop_requested["value"]:
                break
            status["current_sku"] = sku_info.sku
            try:
                sync_sku_inventory_item(
                    backend, seller, sku_info, avg_daily_sales_map, shipping_sku_map)
                status["success_count"] = int(status.get("success_count", 0)) + 1
            except Exception as e:
                status["fail_count"] = int(status.get("fail_count", 0)) + 1
                status["message"] = f"SKU {sku_info.sku} 同步失败: {e}"
                print(f"sync sku {sku_info.sku} fail: {e}")
                traceback.print_exc()
            _write_status(status_path, status)
            if stop_requested["value"]:
                break
            time.sleep(0.3)

        status["end_time"] = now_str()
        status["current_sku"] = ""
        if stop_requested["value"]:
            status["status"] = "stopped"
            status["message"] = "同步任务已停止"
        else:
            status["status"] = "success"
            status["message"] = (
                f"同步完成：成功 {status.get('success_count', 0)}，"
                f"失败 {status.get('fail_count', 0)}")
        _write_status(status_path, status)
        return 0
    except Exception as e:
        status["status"] = "failed"
        status["end_time"] = now_str()
        status["current_sku"] = ""
        status["message"] = f"同步任务异常: {e}"
        _write_status(status_path, status)
        print(f"sync all sku task failed: {e}")
        traceback.print_exc()
        return 1


def main() -> int:
    args = _parse_args()
    status_path = args.status_file or get_status_file_path(args.project_id)
    return run(args.project_id, status_path)


if __name__ == '__main__':
    sys.exit(main())
