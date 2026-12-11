// src/components/table/hooks/useServerTableState.ts
//
// State for a DataTable whose data is searched, filtered, sorted and paginated
// by the backend. It owns the table state, debounces the search box, resets to
// the first page whenever the query changes, and exposes `queryParams` that a
// paginated list endpoint understands:
//   { page, page_size, search, filters, sort_by, sort_order }
//
// Pass the returned object to useDataTableLogic({ serverSide: { state, totalCount } }).

import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  ColumnFiltersState,
  OnChangeFn,
  PaginationState,
  SortingState,
  Updater,
} from '@tanstack/react-table';
import { useDebounce } from '@/hooks/useDebounce';

export const DEFAULT_SERVER_PAGE_SIZE = 50;

export interface ServerTableQueryParams {
  page: number; // 1-based
  page_size: number;
  search: string;
  filters: Record<string, unknown>;
  sort_by?: string;
  sort_order?: 'asc' | 'desc';
}

// Sort, column filter and search state of a table, plus the starting values that
// "Clear filters" restores. useDataTableLogic holds one of these internally for
// client-side tables; for server-side tables it comes from useServerTableState.
export interface SortFilterSearchState {
  sorting: SortingState;
  setSorting: OnChangeFn<SortingState>;
  columnFilters: ColumnFiltersState;
  setColumnFilters: OnChangeFn<ColumnFiltersState>;
  globalFilter: string;
  setGlobalFilter: (value: string) => void;
  initialSorting: SortingState;
  initialColumnFilters: ColumnFiltersState;
}

export interface ServerTableState extends SortFilterSearchState {
  pagination: PaginationState;
  setPagination: OnChangeFn<PaginationState>;
  // Table state plus any extraQueryParams, ready to send to the list endpoint.
  queryParams: ServerTableQueryParams & Record<string, unknown>;
}

interface UseServerTableStateOptions {
  initialSorting?: SortingState;
  initialColumnFilters?: ColumnFiltersState;
  initialPageSize?: number;
  searchDebounceMs?: number;
  // Filters that live outside the table (toolbar filters, a fixed scope, ...). They are
  // sent with every request, and changing them goes back to the first page.
  extraQueryParams?: Record<string, unknown>;
}

// TanStack passes either a new value or a function of the previous value.
const applyUpdater = <T,>(updater: Updater<T>, prev: T): T =>
  typeof updater === 'function' ? (updater as (old: T) => T)(prev) : updater;

export function useServerTableState({
  initialSorting = [],
  initialColumnFilters = [],
  initialPageSize = DEFAULT_SERVER_PAGE_SIZE,
  searchDebounceMs = 300,
  extraQueryParams,
}: UseServerTableStateOptions = {}): ServerTableState {
  // Keep the first values so a parent re-render with new array literals doesn't reset state.
  const initialSortingRef = useRef(initialSorting);
  const initialColumnFiltersRef = useRef(initialColumnFilters);

  const [sorting, setSortingState] = useState<SortingState>(initialSortingRef.current);
  const [columnFilters, setColumnFiltersState] = useState<ColumnFiltersState>(initialColumnFiltersRef.current);
  const [globalFilter, setGlobalFilterState] = useState('');
  const [pagination, setPagination] = useState<PaginationState>({ pageIndex: 0, pageSize: initialPageSize });

  const debouncedSearch = useDebounce(globalFilter.trim(), searchDebounceMs);

  const goToFirstPage = useCallback(
    () => setPagination(p => (p.pageIndex === 0 ? p : { ...p, pageIndex: 0 })),
    []
  );

  const setSorting = useCallback<OnChangeFn<SortingState>>(updater => {
    setSortingState(prev => applyUpdater(updater, prev));
    goToFirstPage();
  }, [goToFirstPage]);

  const setColumnFilters = useCallback<OnChangeFn<ColumnFiltersState>>(updater => {
    setColumnFiltersState(prev => applyUpdater(updater, prev));
    goToFirstPage();
  }, [goToFirstPage]);

  const setGlobalFilter = useCallback((value: string) => {
    setGlobalFilterState(value ?? '');
  }, []);

  // Compared by content, so a new object with the same values is not a change.
  const extraQueryParamsJson = JSON.stringify(extraQueryParams ?? {});

  // The search box is debounced, so reset the page when the debounced value changes.
  // Extra params change the result set too.
  const isFirstRender = useRef(true);
  useEffect(() => {
    if (isFirstRender.current) {
      isFirstRender.current = false;
      return;
    }
    goToFirstPage();
  }, [debouncedSearch, extraQueryParamsJson, goToFirstPage]);

  const queryParams = useMemo<ServerTableQueryParams & Record<string, unknown>>(() => {
    const filters: Record<string, unknown> = {};
    columnFilters.forEach(columnFilter => {
      const { id, value } = columnFilter;
      if (value !== undefined && value !== null && !(Array.isArray(value) && value.length === 0)) {
        filters[id] = value;
      }
    });
    const primarySort = sorting[0]; // The table sorts by one column at a time
    return {
      ...(JSON.parse(extraQueryParamsJson) as Record<string, unknown>),
      page: pagination.pageIndex + 1,
      page_size: pagination.pageSize,
      search: debouncedSearch,
      filters,
      sort_by: primarySort?.id,
      sort_order: primarySort ? (primarySort.desc ? 'desc' : 'asc') : undefined,
    };
  }, [columnFilters, sorting, pagination, debouncedSearch, extraQueryParamsJson]);

  return {
    sorting,
    setSorting,
    columnFilters,
    setColumnFilters,
    globalFilter,
    setGlobalFilter,
    pagination,
    setPagination,
    initialColumnFilters: initialColumnFiltersRef.current,
    initialSorting: initialSortingRef.current,
    queryParams,
  };
}
