#!/usr/bin/env python3
# -*- coding:utf-8 _*-
"""
@file: sync_sku_inventory
@author: jkguo
@create: 2024/3/8

同步策略：仅显式更新 inventory / erp_sku_* / inventory_support_days / shipping_stock_quantity；
UpSeller 使用排除最近 3 天后的前 14 天本地销量缓存计算均量；BigSeller 继续使用库存接口
提供的 avg_daily_sales。UpSeller 销量加载失败或 BigSeller 均量为 0 时保留数据库已有值。
sku_pack_length / sku_pack_width / sku_pack_height 等手工维护字段保留旧值
（依赖复用既有 ORM 实例，未显式覆盖的字段不会变化）。
ERP 类型由 application.json:use_up_seller 决定，由 seller_util.build_seller_client() 统一路由。

具体同步逻辑已抽取到 ec_erp_api/business/sku_inventory_sync.py，供本脚本与后台同步进程共用。
"""
import time
import sys

sys.path.append("..")
from ec_erp_api.app_config import get_app_config
from ec_erp_api.common.big_seller_util import build_backend
from ec_erp_api.common.seller_util import build_seller_client
from ec_erp_api.business.sku_inventory_sync import (
    load_sku_avg_daily_sales,
    load_all_shipping_sku_info,
    sync_sku_inventory_item,
)


def sync_sku_inventory():
    config = get_app_config()
    project_id = config.get("sync_tool_project_id", "philipine")
    backend = build_backend(project_id)
    seller = build_seller_client()
    avg_daily_sales_map = load_sku_avg_daily_sales(seller)
    shipping_sku_map = load_all_shipping_sku_info(backend)
    _, sku_list = backend.search_sku(sku_group=None, sku_name=None, sku=None, offset=0, limit=10000)
    for sku_info in sku_list:
        try:
            sync_sku_inventory_item(backend, seller, sku_info, avg_daily_sales_map, shipping_sku_map)
        except Exception as e:
            print(f"sync sku {sku_info.sku} fail: {e}")
            continue
        time.sleep(0.3)


if __name__ == '__main__':
    sync_sku_inventory()
