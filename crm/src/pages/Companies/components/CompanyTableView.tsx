// src/pages/Companies/components/CompanyTableView.tsx
// Redesigned with minimalist UI - consolidated columns for better scannability

import React, { useMemo } from 'react';
import { ColumnFiltersState, Row } from '@tanstack/react-table';
import { DataTable } from '@/components/table/data-table';
import { useDataTableLogic } from '@/components/table/hooks/useDataTableLogic';
import { useServerTableState } from '@/components/table/hooks/useServerTableState';
import { useServerList, useServerFilterOptions } from '@/components/table/hooks/useServerList';
import { DataTableColumnDef } from '@/components/table/utils/table-filters';
import { formatDateWithOrdinal } from '@/utils/FormatDate';
import { useUserRoleLists } from '@/hooks/useUserRoleLists';
import { Link } from 'react-router-dom';
import { DataTableServerExportButton } from '@/components/table/data-table-server-export-button';

// Cell components
import { MeetingStatusBadge, BOQsCell, PriorityBadge, RemarksCell } from './cells';

// ─────────────────────────────────────────────────────────────────────────────
// Types
// ─────────────────────────────────────────────────────────────────────────────

interface SelectOption {
  label: string;
  value: string;
}

interface BOQItem {
  name: string;
  boq_name?: string;
}

interface RemarkItem {
  remarks: string;
  modified: string | null;
}

interface CRMCompany {
  name: string;
  company_name: string;
  company_nick?: string;
  company_city?: string;
  company_type?: string;
  website?: string;
  assigned_sales?: string;
  priority?: string;
  last_meeting?: string;
  next_meeting_date?: string;
  next_meeting_id?: string;
  last_meeting_in_7_days?: string;
  next_meeting_in_14_days?: string;
  last_three_remarks_from_tasks?: RemarkItem[];
  active_boq?: BOQItem[];
  hot_boq?: BOQItem[];
  last_30_days_boqs?: BOQItem[];
}

interface CompanyTableOptions {
  assignedSalesOptions: SelectOption[];
  companyCityOptions: SelectOption[];
  companyPriorityOptions: SelectOption[];
  companyTypeOptions: SelectOption[];
  getUserFullNameByEmail: (email: string) => string | undefined;
}

// ─────────────────────────────────────────────────────────────────────────────
// API
// ─────────────────────────────────────────────────────────────────────────────

const COMPANY_LIST_API = 'nirmaan_crm.api.companies_list.get_companies_list';
const COMPANY_FILTER_OPTIONS_API = 'nirmaan_crm.api.companies_list.get_company_filter_options';

type CompanyFilterOptionsResponse = Record<'assigned_sales' | 'company_city' | 'company_type' | 'priority', string[]>;

// ─────────────────────────────────────────────────────────────────────────────
// Hook: Column filter options (distinct values across all companies, from the backend)
// ─────────────────────────────────────────────────────────────────────────────

export const useCompanyTableOptions = (): CompanyTableOptions => {
  const { getUserFullNameByEmail } = useUserRoleLists();
  // Key starts with "all-companies-" so existing create/update flows refresh it.
  const raw = useServerFilterOptions<CompanyFilterOptionsResponse>(
    COMPANY_FILTER_OPTIONS_API,
    'all-companies-filter-options'
  );

  const options = useMemo(() => {
    const toOptions = (values?: string[]) => (values || []).map(v => ({ label: v, value: v }));
    return {
      assignedSalesOptions: (raw?.assigned_sales || []).map(email => ({
        label: getUserFullNameByEmail(email)?.split(' ')[0] || email,
        value: email,
      })),
      companyCityOptions: toOptions(raw?.company_city),
      companyTypeOptions: toOptions(raw?.company_type),
      companyPriorityOptions: toOptions(raw?.priority),
    };
  }, [raw, getUserFullNameByEmail]);

  return { ...options, getUserFullNameByEmail };
};

// ─────────────────────────────────────────────────────────────────────────────
// Main Component
// ─────────────────────────────────────────────────────────────────────────────

export const CompanyTableView = () => {
  const currentUserEmail = localStorage.getItem('userId');
  const role = localStorage.getItem('role');

  // Sales users start filtered to their own companies (they can clear it).
  const initialFilters: ColumnFiltersState = useMemo(() => {
    if (currentUserEmail && role === 'Nirmaan Sales User Profile') {
      return [{ id: 'assigned_sales', value: [currentUserEmail] }];
    }
    return [];
  }, [currentUserEmail, role]);

  // Search, filters, sorting and pagination are handled by the backend.
  const serverState = useServerTableState({
    initialSorting: [{ id: 'next_meeting_date', desc: true }],
    initialColumnFilters: initialFilters,
  });

  // Cache keys start with "all-companies-" so existing create/update flows refresh the table.
  const swrKey = 'all-companies';

  const {
    rows: companies,
    totalCount,
    isLoading,
    isFetching,
    error,
    fetchAllRows: fetchAllCompaniesForExport,
  } = useServerList<CRMCompany>({
    method: COMPANY_LIST_API,
    params: serverState.queryParams,
    cacheKeyPrefix: swrKey,
  });

  const {
    assignedSalesOptions,
    companyCityOptions,
    companyPriorityOptions,
    companyTypeOptions,
    getUserFullNameByEmail,
  } = useCompanyTableOptions();

  // ─────────────────────────────────────────────────────────────────────────
  // Column Definitions - 9 columns
  // ─────────────────────────────────────────────────────────────────────────

  const columns = useMemo<DataTableColumnDef<CRMCompany>[]>(
    () => [
      // 1. Company Name
      {
        accessorKey: 'company_name',
        meta: { title: 'Company', enableSorting: true },
        cell: ({ row }) => (
          <div className="min-w-0">
            <Link
              to={`/companies/company?id=${row.original.name}`}
              className="text-primary font-medium hover:underline block truncate"
            >
              {row.original.company_name}
              {row.original.company_nick && (
                <span className="text-[11px] text-muted-foreground ml-1">
                  ({row.original.company_nick})
                </span>
              )}
            </Link>
          </div>
        ),
        filterFn: 'faceted',
      },

      // 2. Type (Company Type)
      {
        accessorKey: 'company_type',
        meta: {
          title: 'Type',
          filterVariant: 'select',
          filterOptions: companyTypeOptions,
          enableSorting: true,
        },
        cell: ({ row }) => (
          <span className="text-sm text-muted-foreground truncate block">
            {row.original.company_type || '—'}
          </span>
        ),
        filterFn: 'faceted',
      },

      // 3. City
      {
        accessorKey: 'company_city',
        meta: {
          title: 'City',
          filterVariant: 'select',
          filterOptions: companyCityOptions,
          enableSorting: true,
        },
        cell: ({ row }) => (
          <span className="text-sm text-muted-foreground truncate block">
            {row.original.company_city || '—'}
          </span>
        ),
        filterFn: 'faceted',
      },

      // 4. Sales (Assigned Sales - first name only)
      {
        accessorKey: 'assigned_sales',
        meta: {
          title: 'Sales',
          filterVariant: 'select',
          filterOptions: assignedSalesOptions,
          enableSorting: true,
        },
        cell: ({ row }) => (
          <span className="text-sm">
            {row.original.assigned_sales
              ? getUserFullNameByEmail(row.original.assigned_sales)?.split(' ')[0] ||
              row.original.assigned_sales
              : '—'}
          </span>
        ),
        filterFn: 'faceted',
      },

      // 5. Priority (Visual badge)
      {
        accessorKey: 'priority',
        meta: {
          title: 'Freq',
          filterVariant: 'select',
          filterOptions: companyPriorityOptions,
          enableSorting: false,
        },
        cell: ({ row }) => <PriorityBadge priority={row.original.priority} />,
        filterFn: 'faceted',
      },

      // 6. Last Meeting (separate column with date filter)
      {
        accessorKey: 'last_meeting',
        meta: { title: 'Last Met', enableSorting: true, filterVariant: 'date' },
        cell: ({ row }) => (
          <MeetingStatusBadge
            date={row.original.last_meeting}
            isWithinWindow={!!row.original.last_meeting_in_7_days}
            variant="last"
          />
        ),
        filterFn: 'dateRange',
      },

      // 7. Next Meeting (separate column with date filter)
      {
        accessorKey: 'next_meeting_date',
        meta: { title: 'Next Meet', enableSorting: true, filterVariant: 'date' },
        cell: ({ row }) => (
          <MeetingStatusBadge
            date={row.original.next_meeting_date}
            isWithinWindow={!!row.original.next_meeting_in_14_days}
            variant="next"
          />
        ),
        filterFn: 'dateRange',
      },

      // 8. BOQs (Consolidated: Recent/Active/Hot badges)
      {
        id: 'boqs', // Use id instead of accessorKey for computed columns
        accessorFn: (row) => {
          // Return total count for sorting
          return (row.active_boq?.length || 0) +
            (row.hot_boq?.length || 0) +
            (row.last_30_days_boqs?.length || 0);
        },
        meta: { title: 'BOQs', enableSorting: true },
        cell: ({ row }) => (
          <BOQsCell
            recentBOQs={row.original.last_30_days_boqs}
            activeBOQs={row.original.active_boq}
            hotBOQs={row.original.hot_boq}
          />
        ),
        // Default numeric sorting will work now since accessorFn returns a number
      },

      // 9. Remarks (Latest remarks with tooltip)
      {
        accessorKey: 'last_three_remarks_from_tasks',
        meta: { title: 'Remarks', enableSorting: false },
        cell: ({ row }) => (
          <RemarksCell remarks={row.original.last_three_remarks_from_tasks} />
        ),
      },
    ],
    [assignedSalesOptions, companyCityOptions, companyPriorityOptions, companyTypeOptions, getUserFullNameByEmail]
  );

  // ─────────────────────────────────────────────────────────────────────────
  // Table Configuration
  // ─────────────────────────────────────────────────────────────────────────

  const tableLogic = useDataTableLogic<CRMCompany>({
    data: companies,
    columns,
    serverSide: { state: serverState, totalCount },
    getRowId: (company) => company.name,
  });

  // ─────────────────────────────────────────────────────────────────────────
  // Export Configuration
  // ─────────────────────────────────────────────────────────────────────────

  const companyExportFields = useMemo<DataTableColumnDef<CRMCompany>[]>(
    () => [
      { accessorKey: 'name', meta: { exportHeaderName: 'Company ID' } },
      { accessorKey: 'company_name', meta: { exportHeaderName: 'Company Name' } },
      { accessorKey: 'company_nick', meta: { exportHeaderName: 'Nickname' } },
      { accessorKey: 'company_type', meta: { exportHeaderName: 'Company Type' } },
      { accessorKey: 'company_city', meta: { exportHeaderName: 'City' } },
      {
        accessorKey: 'assigned_sales',
        meta: {
          exportHeaderName: 'Assigned Sales',
          exportValue: row =>
            getUserFullNameByEmail(row.assigned_sales || '') || row.assigned_sales || '',
        },
      },
      { accessorKey: 'priority', meta: { exportHeaderName: 'Priority' } },
      {
        accessorKey: 'last_meeting',
        meta: {
          exportHeaderName: 'Last Meeting',
          exportValue: row =>
            row.last_meeting
              ? formatDateWithOrdinal(new Date(row.last_meeting), 'dd-MMM-yyyy')
              : '',
        },
      },
      {
        accessorKey: 'next_meeting_date',
        meta: {
          exportHeaderName: 'Next Meeting',
          exportValue: row =>
            row.next_meeting_date
              ? formatDateWithOrdinal(new Date(row.next_meeting_date), 'dd-MMM-yyyy')
              : '',
        },
      },
      {
        accessorKey: 'active_boq',
        meta: { exportHeaderName: 'Active BOQs', exportValue: row => row.active_boq?.length || 0 },
      },
      {
        accessorKey: 'hot_boq',
        meta: { exportHeaderName: 'Hot BOQs', exportValue: row => row.hot_boq?.length || 0 },
      },
      {
        accessorKey: 'last_30_days_boqs',
        meta: {
          exportHeaderName: 'BOQs (Last 30 Days)',
          exportValue: row => row.last_30_days_boqs?.length || 0,
        },
      },
      {
        accessorKey: 'last_three_remarks_from_tasks',
        meta: {
          exportHeaderName: 'Last 3 Remarks',
          exportValue: row => row.last_three_remarks_from_tasks?.map(r => r.remarks).join('; ') || '',
        },
      },
    ],
    [getUserFullNameByEmail]
  );

  // ─────────────────────────────────────────────────────────────────────────
  // Mobile Row Renderer
  // ─────────────────────────────────────────────────────────────────────────

  const renderMobileRow = (row: Row<CRMCompany>) => (
    <div className="space-y-3">
      {/* Header */}
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <Link
            to={`/companies/company?id=${row.original.name}`}
            className="font-semibold text-primary hover:underline block"
          >
            {row.original.company_name}
            {row.original.company_nick && ` (${row.original.company_nick})`}
          </Link>
          <p className="text-xs text-muted-foreground mt-0.5">
            {row.original.company_type || 'No type'}
            {row.original.company_city && ` · ${row.original.company_city}`}
          </p>
        </div>
        <PriorityBadge priority={row.original.priority} />
      </div>

      {/* Stats Row */}
      <div className="flex items-center justify-between pt-2 border-t border-border/50">
        <div className="flex items-center gap-3 text-xs text-muted-foreground">
          <span>
            Sales:{' '}
            <span className="text-foreground font-medium">
              {getUserFullNameByEmail(row.original.assigned_sales)?.split(' ')[0] || '—'}
            </span>
          </span>
        </div>
        <div className="flex items-center gap-2">
          <MeetingStatusBadge
            date={row.original.last_meeting}
            isWithinWindow={!!row.original.last_meeting_in_7_days}
            variant="last"
          />
          <MeetingStatusBadge
            date={row.original.next_meeting_date}
            isWithinWindow={!!row.original.next_meeting_in_14_days}
            variant="next"
          />
        </div>
      </div>

      {/* BOQs */}
      {(row.original.active_boq?.length ||
        row.original.hot_boq?.length ||
        row.original.last_30_days_boqs?.length) && (
          <div className="pt-2 border-t border-border/50">
            <BOQsCell
              recentBOQs={row.original.last_30_days_boqs}
              activeBOQs={row.original.active_boq}
              hotBOQs={row.original.hot_boq}
            />
          </div>
        )}
    </div>
  );

  // ─────────────────────────────────────────────────────────────────────────
  // Error State
  // ─────────────────────────────────────────────────────────────────────────

  if (error) {
    return (
      <div className="text-center text-destructive font-medium p-8 border border-destructive/20 rounded-lg bg-destructive/5">
        Failed to load companies. Please try again.
      </div>
    );
  }

  // ─────────────────────────────────────────────────────────────────────────
  // Render
  // ─────────────────────────────────────────────────────────────────────────

  return (
    <DataTable
      tableLogic={tableLogic}
      isLoading={isLoading}
      isFetching={isFetching}
      renderMobileRow={renderMobileRow}
      headerTitle={<span className="tracking-tight">Companies</span>}
      noResultsMessage="No companies match your filters."
      globalSearchPlaceholder="Search companies..."
      className="h-full"
      shouldExpandHeight={true}
      // Grid: Company | Type | City | Sales | Freq | Last Met | Next Meet | BOQs | Remarks
      gridColsClass="grid-cols-[minmax(140px,1.8fr),100px,90px,80px,90px,120px,120px,minmax(120px,1fr),minmax(130px,1.2fr)]"
      minWidth="1140px"
      renderToolbarActions={() => (
        <DataTableServerExportButton
          fetchAllRows={fetchAllCompaniesForExport}
          columns={companyExportFields}
          fileName="Companies_Export"
          disabled={totalCount === 0}
        />
      )}
    />
  );
};
