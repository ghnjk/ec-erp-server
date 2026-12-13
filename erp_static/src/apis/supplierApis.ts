import request from '@/utils/request';
import { PageVO } from '@/apis/dto/common';

export interface IDeleteSkuReq {
  sku: string;
}

/**
 * 查询供应商信息
 * @param req
 */
export const searchSupplier = (req: any) => {
  return request.post<any, PageVO>('/erp_api/supplier/search_supplier', req);
};
/**
 * 添加供应商
 * @param req
 */
export const addSupplier = (req: any) => {
  return request.post<any, any>('/erp_api/supplier/add_supplier', req);
};
/**
 * 删除供应商
 * @param req
 */
export const deleteSupplier = (req: any) => {
  return request.post<any, any>('/erp_api/supplier/delete_supplier', req);
};
/**
 * 检索商品SKU
 * @param req
 */
export const searchSku = (req: any) => {
  return request.post<any, PageVO>('/erp_api/supplier/search_sku', req);
};
export const saveSku = (req: any) => {
  return request.post<any, PageVO>('/erp_api/supplier/save_sku', req);
};
export const addSku = (req: any) => {
  return request.post<any, any>('/erp_api/supplier/add_sku', req);
};
export const deleteSku = (req: IDeleteSkuReq) => {
  return request.post<IDeleteSkuReq, Record<string, never>>('/erp_api/supplier/delete_sku', req);
};

export type SyncSkuTaskStatus =
  | 'idle'
  | 'starting'
  | 'running'
  | 'stopping'
  | 'success'
  | 'failed'
  | 'stopped'
  | 'interrupted';

/* eslint-disable camelcase */
export interface ISyncSkuTask {
  project_id: string;
  status: SyncSkuTaskStatus;
  pid: number;
  process_name: string;
  start_time: string;
  end_time: string;
  total: number;
  success_count: number;
  fail_count: number;
  pending_count: number;
  progress: number;
  current_sku: string;
  message: string;
}
/* eslint-enable camelcase */

export const syncAllSku = () => {
  return request.post<any, { task: ISyncSkuTask }>('/erp_api/supplier/sync_all_sku', {});
};

export const querySyncAllSkuTask = () => {
  return request.post<any, { task: ISyncSkuTask }>('/erp_api/supplier/query_sync_all_sku_task', {}, { silent: true });
};

export const stopSyncAllSkuTask = () => {
  return request.post<any, { task: ISyncSkuTask }>('/erp_api/supplier/stop_sync_all_sku_task', {});
};

/* eslint-disable camelcase */
export interface ISkuManualFieldsReq {
  sku: string;
  sku_group: string;
  sku_name: string;
  sku_unit_name: string;
  sku_unit_quantity: number;
  sku_pack_length: number;
  sku_pack_width: number;
  sku_pack_height: number;
}
/* eslint-enable camelcase */

export const checkSkuInErp = (req: { sku: string }) => {
  return request.post<{ sku: string }, { sku: string; exists: boolean }>('/erp_api/supplier/check_sku_in_erp', req, {
    silent: true,
  });
};

export const importSkuManualFields = (req: ISkuManualFieldsReq) => {
  return request.post<ISkuManualFieldsReq, Record<string, unknown>>('/erp_api/supplier/import_sku_manual_fields', req, {
    silent: true,
  });
};

export const syncSku = (req: { sku: string }) => {
  return request.post<{ sku: string }, Record<string, unknown>>('/erp_api/supplier/sync_sku', req, {
    silent: true,
  });
};
/**
 * 检索商品SKU采购价
 * @param req
 */
export const searchSkuPurchasePrice = (req: any) => {
  return request.post<any, PageVO>('/erp_api/supplier/search_sku_purchase_price', req);
};

/**
 * 检索采购单
 * @param req
 */
export const searchPurchaseOrder = (req: any) => {
  return request.post<any, PageVO>('/erp_api/supplier/search_purchase_order', req);
};
/**
 * 保存采购单
 * @param req
 */
export const savePurchaseOrder = (req: any) => {
  return request.post<any, any>('/erp_api/supplier/save_purchase_order', req);
};
/**
 * 提交采购单并扭转到下一环节
 * @param req
 */
export const submitPurchaseOrderAndNextStep = (req: any) => {
  return request.post<any, any>('/erp_api/supplier/submit_purchase_order_and_next_step', req);
};
/**
 * 查询sku的供应价格
 */
export const querySkuPurchasePrice = (req: any) => {
  return request.post<any, any>('/erp_api/supplier/query_sku_purchase_price', req);
};
