#!/usr/bin/env python3
# -*- coding:utf-8 _*-
"""
@file: sync_sku_task
@author: jkguo
@create: 2026/12/13

“同步所有库存”后台任务的状态文件与进程管理。

状态文件：<cookies_dir>/sync_all_sku_task_<project_id>.json
由 API 进程启动独立 worker 进程，worker 负责推进进度并原子写状态文件；
API 通过读取该文件向页面返回进度，并在停止时校验进程后发送信号。
"""
import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
from datetime import datetime

from ec_erp_api.app_config import get_app_config

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WORKER_MARKER = "sync_all_sku_worker.py"
WORKER_SCRIPT = os.path.join(REPO_ROOT, "auto_sync_tools", WORKER_MARKER)
STOP_GRACE_SECONDS = 5
PENDING_STATUSES = ("starting", "running", "stopping")

_TASK_LOCK = threading.Lock()
_STATUS_WRITE_LOCK = threading.Lock()


class SyncTaskError(Exception):
    """同步任务状态异常（例如已有任务在执行中）。"""


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _safe_project_id(project_id: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", project_id or "default")
    return safe or "default"


def _get_cookies_dir() -> str:
    cookies_dir = get_app_config().get("cookies_dir", "../cookies")
    return os.path.abspath(cookies_dir)


def get_status_file_path(project_id: str) -> str:
    dir_path = _get_cookies_dir()
    os.makedirs(dir_path, exist_ok=True)
    return os.path.join(dir_path, f"sync_all_sku_task_{_safe_project_id(project_id)}.json")


def get_log_file_path(project_id: str) -> str:
    log_dir = os.path.join(REPO_ROOT, "logs")
    os.makedirs(log_dir, exist_ok=True)
    return os.path.join(log_dir, f"sync_all_sku_task_{_safe_project_id(project_id)}.log")


def build_idle_status(project_id: str) -> dict:
    return {
        "project_id": project_id,
        "status": "idle",
        "pid": 0,
        "process_name": WORKER_MARKER,
        "start_time": "",
        "end_time": "",
        "total": 0,
        "success_count": 0,
        "fail_count": 0,
        "pending_count": 0,
        "progress": 0,
        "current_sku": "",
        "message": "",
    }


def _to_int(value) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def refresh_task_counts(status: dict) -> dict:
    """按 SKU 数重算 progress / pending_count，原地修改并返回。"""
    total = max(_to_int(status.get("total")), 0)
    success = max(_to_int(status.get("success_count")), 0)
    fail = max(_to_int(status.get("fail_count")), 0)
    processed = min(success + fail, total)
    status["total"] = total
    status["success_count"] = success
    status["fail_count"] = fail
    status["pending_count"] = max(total - processed, 0)
    status["progress"] = int(processed * 100 / total) if total > 0 else 0
    return status


def read_status_file(path: str, project_id: str = "") -> dict:
    try:
        with open(path, "r", encoding="utf-8") as fp:
            doc = json.load(fp)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return build_idle_status(project_id)
    if not isinstance(doc, dict):
        return build_idle_status(project_id)
    status = build_idle_status(project_id or doc.get("project_id", ""))
    status.update(doc)
    return status


def write_status_file(path: str, status: dict):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp_path = f"{path}.tmp.{os.getpid()}"
    with _STATUS_WRITE_LOCK:
        with open(tmp_path, "w", encoding="utf-8") as fp:
            json.dump(status, fp, ensure_ascii=False, indent=2)
        os.replace(tmp_path, path)


def read_task_status(project_id: str) -> dict:
    return read_status_file(get_status_file_path(project_id), project_id)


def write_task_status(project_id: str, status: dict):
    write_status_file(get_status_file_path(project_id), status)


def _read_process_cmdline(pid: int) -> str:
    proc_file = f"/proc/{pid}/cmdline"
    if os.path.exists(proc_file):
        try:
            with open(proc_file, "rb") as fp:
                raw = fp.read()
            return raw.replace(b"\x00", b" ").decode("utf-8", "replace").strip()
        except OSError:
            return ""
    try:
        completed = subprocess.run(
            ["ps", "-p", str(pid), "-o", "command="],
            capture_output=True, text=True, timeout=3,
        )
        return (completed.stdout or "").strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def is_task_process_alive(pid) -> bool:
    """进程存在，且命令行包含 worker 脚本名时视为有效同步进程。"""
    pid = _to_int(pid)
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        # 进程存在但当前用户无权限发信号，继续用命令行校验。
        pass
    except OSError:
        return False
    cmdline = _read_process_cmdline(pid)
    if not cmdline or "<defunct>" in cmdline:
        return False
    return WORKER_MARKER in cmdline


def heal_stale_status(project_id: str) -> dict:
    """状态为运行中但进程已不存在时，自动降级，避免按钮永久卡住。"""
    status = read_task_status(project_id)
    if status.get("status") not in PENDING_STATUSES:
        return status
    if is_task_process_alive(status.get("pid")):
        return status
    previous = status.get("status")
    status["status"] = "stopped" if previous == "stopping" else "interrupted"
    status["end_time"] = status.get("end_time") or now_str()
    status["current_sku"] = ""
    status["message"] = "任务进程已退出，同步任务已中断" if previous != "stopping" else "同步任务已停止"
    refresh_task_counts(status)
    write_task_status(project_id, status)
    return status


def get_task_status(project_id: str) -> dict:
    return heal_stale_status(project_id)


def start_sync_task(project_id: str) -> dict:
    with _TASK_LOCK:
        current = heal_stale_status(project_id)
        if current.get("status") in PENDING_STATUSES and is_task_process_alive(current.get("pid")):
            raise SyncTaskError("同步任务已在进行中，请等待任务结束或先停止任务")

        status_path = get_status_file_path(project_id)
        log_path = get_log_file_path(project_id)
        cmd = [
            sys.executable, "-u", WORKER_SCRIPT,
            "--project-id", project_id,
            "--status-file", status_path,
        ]
        with open(log_path, "ab") as log_fp:
            proc = subprocess.Popen(
                cmd,
                cwd=REPO_ROOT,
                stdout=log_fp,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )

        # worker 可能已经先写入 running，避免用旧的 starting 覆盖它的计数。
        latest = read_task_status(project_id)
        if latest.get("pid") == proc.pid and latest.get("status") in PENDING_STATUSES:
            return latest

        status = build_idle_status(project_id)
        status.update({
            "status": "starting",
            "pid": proc.pid,
            "process_name": WORKER_MARKER,
            "start_time": now_str(),
            "message": "同步任务启动中",
        })
        write_task_status(project_id, status)
        return status


def _terminate_process_group(pid: int, sig: int):
    try:
        os.killpg(os.getpgid(pid), sig)
    except (ProcessLookupError, PermissionError, OSError):
        try:
            os.kill(pid, sig)
        except OSError:
            pass


def _wait_process_exit(pid: int, timeout_seconds: float) -> bool:
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        if not is_task_process_alive(pid):
            return True
        time.sleep(0.2)
    return not is_task_process_alive(pid)


def stop_sync_task(project_id: str) -> dict:
    with _TASK_LOCK:
        status = heal_stale_status(project_id)
        if status.get("status") not in PENDING_STATUSES:
            # 任务已结束，避免 PID 复用误杀其它进程。
            return status
        pid = _to_int(status.get("pid"))
        if not is_task_process_alive(pid):
            # 进程已不存在：不杀进程，仅确保状态文件不再停留在运行中。
            if status.get("status") in PENDING_STATUSES:
                status["status"] = "stopped" if status.get("status") == "stopping" else "interrupted"
                status["end_time"] = status.get("end_time") or now_str()
                status["current_sku"] = ""
                status["message"] = "同步任务未在运行，状态已更新"
                refresh_task_counts(status)
                write_task_status(project_id, status)
            return status

        status["status"] = "stopping"
        status["current_sku"] = status.get("current_sku", "")
        status["message"] = "正在停止同步任务"
        write_task_status(project_id, status)

        _terminate_process_group(pid, signal.SIGTERM)
        if not _wait_process_exit(pid, STOP_GRACE_SECONDS):
            _terminate_process_group(pid, signal.SIGKILL)
            _wait_process_exit(pid, 2)

        # worker 收到 SIGTERM 后会自行写 stopped 并保留最新计数，优先采用。
        latest = read_task_status(project_id)
        if latest.get("status") not in PENDING_STATUSES:
            return latest

        latest["status"] = "stopped"
        latest["end_time"] = latest.get("end_time") or now_str()
        latest["current_sku"] = ""
        latest["message"] = "同步任务已停止"
        refresh_task_counts(latest)
        write_task_status(project_id, latest)
        return latest
