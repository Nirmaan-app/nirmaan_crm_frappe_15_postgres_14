// src/components/table/active-filters-display.tsx
// Displays active column filters as subtle inline chips
// Design: Industrial minimalism - informative but unobtrusive
// Performance: Memoized to prevent unnecessary re-renders

import React, { useMemo } from 'react';
import { ColumnFiltersState, Table } from '@tanstack/react-table';
import { cn } from '@/lib/utils';
import { DataTableColumnDef } from './utils/table-filters';

interface DateFilterValue {
  operator: string;
  value: string | string[];
}

interface ActiveFiltersDisplayProps<TData> {
  table: Table<TData>;
  columnFilters: ColumnFiltersState;
  className?: string;
}

type FilterOption = { label: string; value: string };

/**
 * Formats a filter value into a readable string. A chosen value is shown by its option's label when the column has
 * one: "Not set" rather than the internal value "__NOT_SET__", a salesperson's name rather than their email.
 */
function formatFilterValue(
  value: unknown,
  filterVariant?: string,
  options?: FilterOption[]
): string {
  const label = (v: unknown) => options?.find(option => option.value === v)?.label ?? String(v);
  // Handle date filters
  if (filterVariant === 'date' && typeof value === 'object' && value !== null) {
    const dateFilter = value as DateFilterValue;

    if (dateFilter.operator === 'Timespan' && typeof dateFilter.value === 'string') {
      // Capitalize timespan for display
      return dateFilter.value
        .split(' ')
        .map(word => word.charAt(0).toUpperCase() + word.slice(1))
        .join(' ');
    }

    if (dateFilter.operator === 'Is' && typeof dateFilter.value === 'string') {
      return new Date(dateFilter.value).toLocaleDateString('en-GB', {
        day: 'numeric',
        month: 'short',
      });
    }

    if (dateFilter.operator === 'Between' && Array.isArray(dateFilter.value)) {
      const from = new Date(dateFilter.value[0]).toLocaleDateString('en-GB', {
        day: 'numeric',
        month: 'short',
      });
      const to = new Date(dateFilter.value[1]).toLocaleDateString('en-GB', {
        day: 'numeric',
        month: 'short',
      });
      return `${from} - ${to}`;
    }

    if (dateFilter.operator === '<=' && typeof dateFilter.value === 'string') {
      return `Before ${new Date(dateFilter.value).toLocaleDateString('en-GB', {
        day: 'numeric',
        month: 'short',
      })}`;
    }

    if (dateFilter.operator === '>=' && typeof dateFilter.value === 'string') {
      return `After ${new Date(dateFilter.value).toLocaleDateString('en-GB', {
        day: 'numeric',
        month: 'short',
      })}`;
    }

    return 'Date filter';
  }

  // Handle array values (faceted/multi-select filters)
  if (Array.isArray(value)) {
    if (value.length === 0) return '';
    if (value.length === 1) return label(value[0]);
    if (value.length === 2) return value.map(label).join(', ');
    return `${label(value[0])} +${value.length - 1}`;
  }

  // Handle string values
  if (typeof value === 'string') {
    return label(value);
  }

  return String(value);
}

/**
 * Gets the column title from the column definition
 */
function getColumnTitle<TData>(
  table: Table<TData>,
  columnId: string
): string {
  const column = table.getColumn(columnId);
  if (!column) return columnId;

  const columnDef = column.columnDef as DataTableColumnDef<TData>;
  return columnDef.meta?.title || columnId;
}

/**
 * Gets the filter's options (value and label) from the column definition
 */
function getFilterOptions<TData>(
  table: Table<TData>,
  columnId: string
): FilterOption[] | undefined {
  const column = table.getColumn(columnId);
  if (!column) return undefined;

  const columnDef = column.columnDef as DataTableColumnDef<TData>;
  return columnDef.meta?.filterOptions;
}

/**
 * Gets the filter variant from the column definition
 */
function getFilterVariant<TData>(
  table: Table<TData>,
  columnId: string
): string | undefined {
  const column = table.getColumn(columnId);
  if (!column) return undefined;

  const columnDef = column.columnDef as DataTableColumnDef<TData>;
  return columnDef.meta?.filterVariant;
}

function ActiveFiltersDisplayInner<TData>({
  table,
  columnFilters,
  className,
}: ActiveFiltersDisplayProps<TData>) {
  // Memoize active filters calculation to prevent recalculation on every render
  const activeFilters = useMemo(() => {
    if (!columnFilters || columnFilters.length === 0) {
      return [];
    }

    return columnFilters.filter(filter => {
      if (Array.isArray(filter.value)) {
        return filter.value.length > 0;
      }
      if (typeof filter.value === 'object' && filter.value !== null) {
        return true; // Date filters are always considered active if present
      }
      return filter.value !== '' && filter.value !== undefined;
    });
  }, [columnFilters]);

  // Memoize formatted filter items
  const formattedFilters = useMemo(() => {
    return activeFilters.map((filter) => {
      const title = getColumnTitle(table, filter.id);
      const filterVariant = getFilterVariant(table, filter.id);
      const formattedValue = formatFilterValue(filter.value, filterVariant, getFilterOptions(table, filter.id));
      return { id: filter.id, title, formattedValue };
    }).filter(item => item.formattedValue);
    // the columns too: a filter's options (its labels) often arrive from the server after the first render
  }, [activeFilters, table, table.options.columns]);

  // Don't render if no filters
  if (formattedFilters.length === 0) {
    return null;
  }

  return (
    <div className={cn("flex items-center gap-1.5 flex-wrap", className)}>
      {formattedFilters.map((filter) => (
        <span
          key={filter.id}
          className={cn(
            "inline-flex items-center gap-1",
            "text-[11px] text-muted-foreground",
            "transition-colors"
          )}
        >
          <span className="text-muted-foreground/50">·</span>
          <span className="font-medium text-foreground/70">{filter.title}:</span>
          <span className="text-primary/80">{filter.formattedValue}</span>
        </span>
      ))}
    </div>
  );
}

// Export memoized component to prevent re-renders when parent re-renders
export const ActiveFiltersDisplay = React.memo(ActiveFiltersDisplayInner) as typeof ActiveFiltersDisplayInner;
