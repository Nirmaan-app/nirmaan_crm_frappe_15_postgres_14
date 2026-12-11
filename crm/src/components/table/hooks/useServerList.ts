// src/components/table/hooks/useServerList.ts
//
// Data access for server-side paginated tables. Calls a paginated list endpoint
// (see nirmaan_crm/api/list_utils.py: paginated_response) with the params produced by
// useServerTableState and returns the current page, the total, and a function that
// fetches every matching row for exports.

import { useCallback, useMemo } from 'react';
import { useFrappeGetCall, useFrappePostCall } from 'frappe-react-sdk';

// Response shape shared by every paginated list endpoint.
interface ServerListResponse<TRow> {
  data: TRow[];
  total_count: number;
  page: number;
  page_size: number;
}

interface UseServerListOptions {
  method: string; // Whitelisted backend method, e.g. 'nirmaan_crm.api.companies_list.get_companies_list'
  params: Record<string, unknown>; // queryParams from useServerTableState
  // Prefix of the SWR cache key. Use the prefix the create/update forms already refresh
  // (e.g. 'all-companies', 'all-boqs') so the table refetches after an edit.
  cacheKeyPrefix: string;
}

export function useServerList<TRow>({ method, params, cacheKeyPrefix }: UseServerListOptions) {
  // POST keeps long filter lists out of the URL. keepPreviousData shows the current
  // rows while the next page/query loads instead of flashing a skeleton.
  const { data, isLoading, isValidating, error } = useFrappeGetCall<{ message: ServerListResponse<TRow> }>(
    method,
    params,
    `${cacheKeyPrefix}-paginated-${JSON.stringify(params)}`,
    { keepPreviousData: true },
    'POST'
  );

  const pageRows = data?.message?.data;
  const rows = useMemo(() => pageRows ?? [], [pageRows]);
  const totalCount = data?.message?.total_count ?? 0;

  // The table only holds one page, so exports ask the backend for every matching row.
  const { call: callListApi } = useFrappePostCall<{ message: ServerListResponse<TRow> }>(method);
  const fetchAllRows = useCallback(async (): Promise<TRow[]> => {
    const response = await callListApi({ ...params, export: 1 });
    return response?.message?.data ?? [];
  }, [callListApi, params]);

  return {
    rows, // current page
    totalCount, // rows matching the search/filters across all pages
    isLoading, // first load, nothing to show yet
    isFetching: isValidating, // a request is in flight (rows may be the previous page)
    error,
    fetchAllRows,
  };
}

// Distinct values for a table's multi-select column filters, from a filter-options endpoint.
export function useServerFilterOptions<TOptions>(
  method: string,
  cacheKey: string,
  params?: Record<string, unknown>
): TOptions | undefined {
  const { data } = useFrappeGetCall<{ message: TOptions }>(method, params, cacheKey);
  return data?.message;
}
