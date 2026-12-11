
// src/components/table/hooks/useDataTableLogic.ts
import { useState, useRef, useEffect, useCallback,useMemo } from 'react';
import {
  getCoreRowModel,
  getFilteredRowModel,
  getSortedRowModel,
  useReactTable,
  SortingState,
  ColumnFiltersState,
  VisibilityState,
  FilterFn,
   Row, // Added Row import
  getExpandedRowModel,
  ExpandedState,
} from '@tanstack/react-table';
import { createGlobalFilterFn } from '../utils/global-filters';
import type { ServerTableState, SortFilterSearchState } from './useServerTableState';

import { DataTableColumnDef, dateRangeFilterFn, facetedFilterFn } from '../utils/table-filters';

interface UseDataTableLogicProps<TData> {
  data: TData[];
  columns: DataTableColumnDef<TData, any>[];
  initialSorting?: SortingState;
  initialColumnFilters?: ColumnFiltersState;
  initialColumnVisibility?: VisibilityState;
  // NEW: Allow a custom global filter function to be passed,
  // or define a robust default one here.
  customGlobalFilterFn?: string[];
  // Server-side mode: search, filters, sorting and pagination are done by the backend.
  // `data` is the current page only and `totalCount` is the number of rows matching the query.
  serverSide?: {
    state: ServerTableState;
    totalCount: number;
  };
  // Stable row identity (e.g. the document name). Without it rows are identified by their
  // position in `data`, so per-row state such as expanded rows sticks to a position and
  // jumps to another record when `data` changes (every page/search/sort in server mode).
  getRowId?: (row: TData) => string;
}

export function useDataTableLogic<TData extends Record<string, any>>({ // NEW: Extend TData
  data,
  columns,
  initialSorting = [],
  initialColumnFilters = [],
  initialColumnVisibility = {},
  customGlobalFilterFn:searchableKeys, // NEW: Destructure custom global filter function
  serverSide,
  getRowId,
}: UseDataTableLogicProps<TData>) {
  const defaultSortingRef = useRef(initialSorting);


  useEffect(() => {
    if (JSON.stringify(initialSorting) !== JSON.stringify(defaultSortingRef.current)) {
      defaultSortingRef.current = initialSorting;
    }
  }, [initialSorting]);

  const [internalSorting, setInternalSorting] = useState<SortingState>(defaultSortingRef.current);
  const [internalColumnFilters, setInternalColumnFilters] = useState<ColumnFiltersState>(initialColumnFilters);
  const [internalGlobalFilter, setInternalGlobalFilter] = useState('');

  // internal* = state held inside this hook (React useState only, nothing is persisted),
  // used by client-side tables. Server-side tables pass their state from
  // useServerTableState instead, so the caller can build the API request from it.
  // Hooks can't be called conditionally, so the internal state always exists and
  // one of the two is picked below.
  const internalState: SortFilterSearchState = {
    sorting: internalSorting,
    setSorting: setInternalSorting,
    columnFilters: internalColumnFilters,
    setColumnFilters: setInternalColumnFilters,
    globalFilter: internalGlobalFilter,
    setGlobalFilter: setInternalGlobalFilter,
    initialSorting: defaultSortingRef.current,
    initialColumnFilters,
  };
  const serverState = serverSide?.state;
  const isServerSide = !!serverState;
  const {
    sorting,
    setSorting,
    columnFilters,
    setColumnFilters,
    globalFilter,
    setGlobalFilter,
    initialSorting: sortingToRestore,
    initialColumnFilters: columnFiltersToRestore,
  } = serverState ?? internalState;
  const pagination = serverState?.pagination;
  const [columnVisibility, setColumnVisibility] = useState<VisibilityState>(initialColumnVisibility);
  const [expanded, setExpanded] = useState<ExpandedState>({});

  const activeGlobalFilterFn = useMemo<FilterFn<TData>>(() => {
    // If custom searchable keys are provided and not empty, use the factory function
    if (searchableKeys && searchableKeys?.length > 0) {
      return createGlobalFilterFn(searchableKeys);
    }

    // Otherwise, define a robust default global filter function inline.
    // This default function conforms to the GlobalFilterFn signature:
    // (row: Row<TData>, columnId: string, filterValue: any) => boolean
    return (row: Row<TData>, _columnId: string, filterValue: string): boolean => {
      if (!filterValue) return true; // No filter applied

      const search = filterValue.toLowerCase();
      const rowData = row.original;

      // Helper to safely get a string value from a potentially nested object
      const getStringValue = (obj: any, key: string): string => {
        if (!obj) return '';
        const keys = key.split('.');
        let value = obj;
        for (const k of keys) {
          if (value && typeof value === 'object' && k in value) {
            value = value[k];
          } else {
            return '';
          }
        }
        return String(value || '');
      };

      // Define default searchable fields if no custom ones are provided.
      // These should be fields from your BOQ interface that are likely candidates for global search.
      const defaultSearchableFields = [
        'boq_name',
        'company',
        'boq_status',
        'boq_sub_status',
        'owner',
        'salesperson',
        'assigned_sales',
        'contact',
        'city',
        'remarks',
      ];

      // Check if any of the default searchable field values include the search term
      return defaultSearchableFields.some(fieldKey =>
        getStringValue(rowData, fieldKey).toLowerCase().includes(search)
      );
    };
  }, [searchableKeys]); // Re-run this memo if searchableKeys change


  const table = useReactTable({
    data,
    columns,
    ...(getRowId ? { getRowId: (row: TData) => getRowId(row) } : {}),
    getCoreRowModel: getCoreRowModel(),
    onSortingChange: setSorting,
    onColumnFiltersChange: setColumnFilters,
    onGlobalFilterChange: setGlobalFilter,
    onColumnVisibilityChange: setColumnVisibility,
    onExpandedChange: setExpanded,
    getExpandedRowModel: getExpandedRowModel(),
    ...(isServerSide
      ? {
          // The backend already returned the filtered, sorted page.
          manualSorting: true,
          manualFiltering: true,
          manualPagination: true,
          rowCount: serverSide!.totalCount,
          onPaginationChange: serverState!.setPagination,
          autoResetPageIndex: false,
        }
      : {
          getSortedRowModel: getSortedRowModel(),
          getFilteredRowModel: getFilteredRowModel(),
        }),
    state: {
      sorting,
      columnFilters,
      globalFilter,
      columnVisibility,
      expanded,
      ...(pagination ? { pagination } : {}),
    },
    filterFns: {
      dateRange: dateRangeFilterFn,
      faceted: facetedFilterFn,
    },
    // NEW: Use the custom global filter function or our robust default
    globalFilterFn: activeGlobalFilterFn,
  });

  // Memoize hasActiveFilters to prevent recalculation on every render
  const hasActiveFilters = useMemo(() => {
    return columnFilters.length > 0 || globalFilter !== '';
  }, [columnFilters.length, globalFilter]);

  // Memoize filtered rows count - only recalculate when table state changes
  // Server-side mode: if the number of matching rows shrinks while the user is on a later
  // page (data refreshed, rows deleted or reassigned), move to the last page that exists
  // instead of showing an empty page with "no results".
  const serverTotalCount = serverSide?.totalCount;
  const setServerPagination = serverState?.setPagination;
  const serverPageSize = pagination?.pageSize;
  const serverPageIndex = pagination?.pageIndex;
  useEffect(() => {
    if (!setServerPagination || serverTotalCount === undefined || !serverPageSize || serverPageIndex === undefined) return;
    const lastPageIndex = Math.max(Math.ceil(serverTotalCount / serverPageSize) - 1, 0);
    if (serverPageIndex > lastPageIndex) {
      setServerPagination(current => ({ ...current, pageIndex: lastPageIndex }));
    }
  }, [serverTotalCount, serverPageSize, serverPageIndex, setServerPagination]);

  const clientFilteredCount = table.getFilteredRowModel().rows?.length ?? 0;
  const filteredRowsCount = isServerSide ? serverSide!.totalCount : clientFilteredCount;

  const resetFilters = useCallback(() => {
    setColumnFilters(columnFiltersToRestore);
    setGlobalFilter('');
    setSorting(sortingToRestore);
  }, [columnFiltersToRestore, sortingToRestore, setColumnFilters, setGlobalFilter, setSorting]);

  // Memoize the return object to prevent unnecessary re-renders in consumers
  return useMemo(() => ({
    table,
    isServerSide,
    globalFilter,
    setGlobalFilter,
    resetFilters,
    hasActiveFilters,
    filteredRowsCount,
    columnVisibility,
    setColumnVisibility,
    expanded,
    setExpanded,
  }), [
    table,
    isServerSide,
    globalFilter,
    setGlobalFilter,
    resetFilters,
    hasActiveFilters,
    filteredRowsCount,
    columnVisibility,
    setColumnVisibility,
    expanded,
    setExpanded,
  ]);
}
