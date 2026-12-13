#!/usr/bin/env python3
# -*- coding:utf-8 _*-
"""
@file: sku_inventory_sync
@author: jkguo
@create: 2026/12/13

SKU 库存同步共享逻辑：供 cron 脚本（auto_sync_tools/sync_sku_inventory.py）与
后台同步进程（auto_sync_tools/sync_all_sku_worker.py）复用。

同步策略：仅显式更新 inventory / erp_sku_* / inventory_support_days / shipping_stock_quantity；
UpSeller 使用排除最近 3 天后的前 14 天本地销量缓存计算均量；BigSeller 继续使用库存接口
提供的 avg_daily_sales。UpSeller 销量加载失败或 BigSeller 均量为 0 时保留数据库已有值。
sku_pack_length / sku_pack_width / sku_pack_height 等手工维护字段保留旧值。
"""
import datetime
import typing

from ec_erp_api.models.mysql_backend import MysqlBackend, SkuDto


def load_sku_avg_daily_sales(seller):
    end_date = datetime.date.today() - datetime.timedelta(days=3)
    begin_date = end_date - datetime.timedelta(days=14)
    try:
        avg_sales = seller.load_sku_avg_daily_sales(begin_date, end_date)
        if avg_sales is not None:
            print(
                f"load upseller sku avg daily sales {begin_date} ~ {end_date}, "
                f"sku_count: {len(avg_sales)}")
        return avg_sales
    except Exception as e:
        # 销量统计失败不阻断库存同步；返回 None 表示保留数据库历史均量。
        print(
            f"load sku avg daily sales {begin_date} ~ {end_date} failed, "
            f"keep history avg: {e}")
        return None


def load_all_shipping_sku_info(backend: MysqlBackend) -> typing.Dict[str, int]:
    """
    加载所有采购中的sku信息,按sku构建map
    :param backend:
    :return:
    """
    shipping_sku_map: typing.Dict[str, int] = {}
    for order in backend.load_shipping_purchase_order():
        for item in order.purchase_skus:
            sku = item["sku"]
            if sku not in shipping_sku_map.keys():
                shipping_sku_map[sku] = 0
            shipping_sku_map[sku] += item.get("quantity", 0) * item.get("sku_unit_quantity", 1)
    return shipping_sku_map


def sync_sku_inventory_item(backend: MysqlBackend,
                            seller,
                            sku_info: SkuDto,
                            avg_daily_sales_map: typing.Optional[typing.Dict[str, float]],
                            shipping_sku_map: typing.Dict[str, int]):
    """
    同步单个 SKU 的库存、ERP 信息、日均销量与海运中数量，并写回数据库。
    失败时抛出异常，由调用方决定是否继续后续 SKU。
    """
    sku_detail = seller.query_sku_detail(sku_info.sku)
    inv_detail = seller.query_sku_inventory_detail(sku_info.sku)
    sku_info.inventory = sku_detail.inventory_in_warehouse
    sku_info.erp_sku_id = sku_detail.erp_sku_id
    sku_info.erp_sku_name = sku_detail.title or inv_detail.title
    sku_info.erp_sku_image_url = sku_detail.image_url or inv_detail.image_url
    if avg_daily_sales_map is not None:
        # UpSeller 区间数据完整时，缓存中未出现的 SKU 是真实零销量。
        sku_info.avg_sell_quantity = round(
            avg_daily_sales_map.get(sku_info.sku, 0.0) * 1.1, 2)
    elif inv_detail.avg_daily_sales > 0:
        # BigSeller 保持现有 avgDailySales 行为；真实零销仍保留历史值。
        sku_info.avg_sell_quantity = round(inv_detail.avg_daily_sales * 1.1, 2)
    if sku_info.avg_sell_quantity and sku_info.avg_sell_quantity > 0.01:
        sku_info.inventory_support_days = int(sku_info.inventory / sku_info.avg_sell_quantity)
    else:
        sku_info.inventory_support_days = sku_info.inventory / 0.01
    sku_info.shipping_stock_quantity = shipping_sku_map.get(sku_info.sku, 0)
    backend.store_sku(sku_info)
