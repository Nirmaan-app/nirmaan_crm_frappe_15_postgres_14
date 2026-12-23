

// src/pages/BOQS/BoqTableView.tsx
import React, { useMemo, useEffect, useState, useCallback } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { Row, ColumnFiltersState } from '@tanstack/react-table';

// Core reusable DataTable components and hooks
import { DataTable } from '@/components/table/data-table';
import { useDataTableLogic } from '@/components/table/hooks/useDataTableLogic';
import { DataTableColumnDef } from '@/components/table/utils/table-filters';
import { DataTableServerExportButton } from '@/components/table/data-table-server-export-button';
import { useServerTableState } from '@/components/table/hooks/useServerTableState';
import { useServerList, useServerFilterOptions } from '@/components/table/hooks/useServerList';

// Project-specific hooks and utilities
import { useStatusStyles } from '@/hooks/useStatusStyles';
import { useUserRoleLists } from '@/hooks/useUserRoleLists';
import { formatDateWithOrdinal } from '@/utils/FormatDate'; // Your date formatting utility
import { Button } from '@/components/ui/button';
import { ChevronRight, ChevronDown, X } from 'lucide-react';
import { parsePackages } from "@/constants/boqPackages";
import {
    BoqTypeEstimationStatusOptions,
    BcsTypeEstimationStatusOptions,
} from '@/constants/dropdownData';
import { ConnectedProjectEstimationsTable } from './ProjectEstimationsTable';
import { BoqBcsTaskExport } from './BoqBcsTaskExport';
import { EstimationStatusFilter } from './EstimationStatusFilter';


// Interface for the BOQ data
interface BOQ {
    name: string; // Frappe ID (unique identifier)
    boq_name: string;
    boq_status: string;
    boq_sub_status?: string; // Ensured this is defined
    boq_submission_date: string;
    owner: string; // User email of the creator
    company: string;
    company_label?: string; // the company's shown name, added by the server (the row's `company` is its CUST ID)
    salesperson?: string;
    assigned_sales?: string; // Typically user email, needs lookup for display name
    modified: string; // Last modification timestamp
    // --- Additional fields for display/filtering/export, as per your requests ---
    contact?: string; // Contact's email/ID, needs lookup for display name
    boq_size?: number;
    boq_type?: string;
    boq_value?: number;
    boq_link?: string;
    city?: string;
    remarks?: string;
    assigned_estimations?: string; // Estimator's email/ID, needs lookup for display name
    deal_status?: string;
    client_deal_status?: string;
    creation: string;
    // Computed by the backend (nirmaan_crm.api.projects_list)
    project_value?: number | null; // Sum of BOQ-type estimations, else boq_value
    contact_name?: string | null;
}

const PROJECT_LIST_API = 'nirmaan_crm.api.projects_list.get_projects_list';
const PROJECT_FILTER_OPTIONS_API = 'nirmaan_crm.api.projects_list.get_project_filter_options';

// The company filter's choices are {value: CUST ID, label: shown name}; the others are plain values.
type ProjectFilterOptionsResponse = Record<'boq_status' | 'deal_status' | 'assigned_sales', string[]> & {
    company: { value: string; label: string }[];
};

const formatChipValues = (values: string[]): string => {
    if (values.length === 0) return '';
    if (values.length === 1) return values[0];
    if (values.length === 2) return values.join(', ');
    return `${values[0]} +${values.length - 1}`;
};

interface EstimationFilterChipsProps {
    boq: string[];
    bcs: string[];
    onClearBoq: () => void;
    onClearBcs: () => void;
}

const EstimationFilterChips: React.FC<EstimationFilterChipsProps> = ({ boq, bcs, onClearBoq, onClearBcs }) => {
    if (boq.length === 0 && bcs.length === 0) return null;
    const showOr = boq.length > 0 && bcs.length > 0;
    return (
        <span className="inline-flex items-center gap-1.5 flex-wrap font-normal text-[11px]">
            <span className="text-muted-foreground/50">·</span>
            {boq.length > 0 && (
                <span className="inline-flex items-center gap-1">
                    <span className="font-medium text-foreground/70">BOQ Status:</span>
                    <span className="text-primary/80">{formatChipValues(boq)}</span>
                    <button
                        type="button"
                        onClick={onClearBoq}
                        className="text-muted-foreground/60 hover:text-foreground transition-colors"
                        aria-label="Clear BOQ Status filter"
                    >
                        <X className="h-3 w-3" />
                    </button>
                </span>
            )}
            {showOr && (
                <span className="text-[10px] uppercase tracking-wider text-muted-foreground/70 px-1.5 py-0.5 border border-border/50 rounded-sm">
                    OR
                </span>
            )}
            {bcs.length > 0 && (
                <span className="inline-flex items-center gap-1">
                    <span className="font-medium text-foreground/70">BCS Status:</span>
                    <span className="text-primary/80">{formatChipValues(bcs)}</span>
                    <button
                        type="button"
                        onClick={onClearBcs}
                        className="text-muted-foreground/60 hover:text-foreground transition-colors"
                        aria-label="Clear BCS Status filter"
                    >
                        <X className="h-3 w-3" />
                    </button>
                </span>
            )}
        </span>
    );
};

interface BoqTableViewProps {
    onBoqSelect?: (id: string) => void;
    activeBoqId?: string;
    isStandalonePage?: boolean;
    className?: string;
    tableContainerClassName?: string;
    statusScope?: string[]; // Restrict fetched projects to these boq_status values (e.g. Home → Project Review)
    title?: string;
}

export const BoqTableView = ({
    onBoqSelect,
    activeBoqId,
    isStandalonePage = false,
    className,
    tableContainerClassName,
    statusScope,
    title = "Projects",
}: BoqTableViewProps) => {
    const navigate = useNavigate();
    const getBoqStatusClass = useStatusStyles("boq");
    const { getUserFullNameByEmail, isLoading: usersLoading } = useUserRoleLists();
    const role = localStorage.getItem('role');

    const showAssignedSalesColumn = role !== "CRM Sales User Profile"


    // Toolbar filter state — independent multi-selects for BOQ-type and BCS-type
    // estimation statuses, combined with OR semantics by the backend.
    const [selectedBoqStatuses, setSelectedBoqStatuses] = useState<string[]>([]);
    const [selectedBcsStatuses, setSelectedBcsStatuses] = useState<string[]>([]);
    const hasEstimationFilter = selectedBoqStatuses.length > 0 || selectedBcsStatuses.length > 0;

    // --- Server-side data: search, filters, sorting and pagination run in the backend ---
    // The status scope and estimation filters live outside the table, so they are passed
    // as extra query params (changing them also goes back to page 1).
    const serverState = useServerTableState({
        initialSorting: [{ id: 'modified', desc: true }],
        extraQueryParams: {
            status_scope: statusScope,
            boq_estimation_statuses: selectedBoqStatuses,
            bcs_estimation_statuses: selectedBcsStatuses,
        },
    });

    // Cache keys start with "all-boqs-" so existing create/update flows (mutate on that prefix) refresh the table.
    const {
        rows: boqs,
        totalCount,
        isLoading: isBoqsLoading,
        isFetching,
        error,
        fetchAllRows: fetchAllProjectsForExport,
    } = useServerList<BOQ>({
        method: PROJECT_LIST_API,
        params: serverState.queryParams,
        cacheKeyPrefix: 'all-boqs',
    });
    const fetchAllProjectIds = useCallback(
        async () => (await fetchAllProjectsForExport()).map(project => project.name),
        [fetchAllProjectsForExport]
    );

    const getProjectValue = (row: BOQ): number | undefined => row.project_value ?? undefined;

    // --- Filter options: distinct values across all (scoped) projects, from the backend ---
    const filterOptions = useServerFilterOptions<ProjectFilterOptionsResponse>(
        PROJECT_FILTER_OPTIONS_API,
        `all-boqs-filter-options-${JSON.stringify(statusScope ?? [])}`,
        statusScope ? { status_scope: JSON.stringify(statusScope) } : undefined
    );

    const companyOptions = useMemo(
        () => (filterOptions?.company || []).map(c => ({ id: c.value, label: c.label, value: c.value })),
        [filterOptions]
    );
    const statusOptions = useMemo(
        () => (filterOptions?.boq_status || []).map(s => ({ label: s, value: s })),
        [filterOptions]
    );
    const dealStatusOptions = useMemo(
        () => (filterOptions?.deal_status || []).map(s => ({ label: s, value: s })),
        [filterOptions]
    );
    // As before: only salespeople whose full name is known appear in the Sales filter.
    const salespersonOptions = useMemo(
        () => (filterOptions?.assigned_sales || []).flatMap(email => {
            const fullName = getUserFullNameByEmail(email);
            return fullName ? [{ id: email, label: fullName, value: email }] : [];
        }),
        [filterOptions, getUserFullNameByEmail]
    );

    const columns = useMemo<DataTableColumnDef<BOQ>[]>(() => {
        const baseColumns: DataTableColumnDef<BOQ>[] = [
            {
                id: 'expander',
                meta: { title: "", enableSorting: false },
                cell: ({ row }) => (
                    <Button
                        variant="ghost"
                        size="sm"
                        className="ml-1 p-0 h-8 w-8 text-muted-foreground hover:bg-muted/50"
                        onClick={(e) => {
                            e.stopPropagation();
                            row.toggleExpanded();
                        }}
                    >
                        {row.getIsExpanded() ? <ChevronDown className="h-5 w-5" /> : <ChevronRight className="h-5 w-5" />}
                    </Button>
                ),
                enableSorting: false,
            },
            {
                accessorKey: "boq_name",
                meta: { title: "Project Name", enableSorting: true },
                cell: ({ row }) => (
                    <Link
                        to={`/boqs/boq?id=${row.original.name}`}
                        className="text-primary font-semibold hover:underline text-left block"
                        title={row.original.boq_name}
                    >
                        {row.original.boq_name}
                    </Link>
                ),
            },
            {
                accessorKey: "company",
                meta: { title: "Company Name", filterVariant: 'select', enableSorting: true, filterOptions: companyOptions },
                cell: ({ row }) => <span className="text-left">{row.original.company_label || row.original.company || '--'}</span>,
                filterFn: 'faceted',
                enableSorting: true,
            },
            {
                accessorKey: "boq_value",
                meta: { title: "Project Value", enableSorting: true },
                cell: ({ row }) => {
                    const val = getProjectValue(row.original);
                    if (!val && val !== 0) return <span className="text-sm text-muted-foreground">--</span>;
                    const num = Number(val);
                    if (isNaN(num)) return <span className="text-sm text-muted-foreground">--</span>;
                    return (
                        <span className="text-sm font-medium">
                            ₹{num.toFixed(2)} L
                        </span>
                    );
                },
                enableSorting: true,
                sortingFn: (rowA, rowB) => {
                    const a = getProjectValue(rowA.original) ?? 0;
                    const b = getProjectValue(rowB.original) ?? 0;
                    return a - b;
                },
            },
            //      {
            //     accessorKey: "assigned_sales",
            //     meta: { title: "Salesperson", filterVariant: 'select', filterOptions: salespersonOptions, enableSorting: true },
            //     cell: ({ row }) => <span className="text-center text-sm">{getUserFullNameByEmail(row.original.assigned_sales) || "--"}</span>,
            //  
            // },

            {
                accessorKey: "boq_status",
                meta: { title: "Status", filterVariant: 'select', enableSorting: true, filterOptions: statusOptions },
                cell: ({ row }) => (
                    <span className={`text-xs font-semibold p-1 rounded-full ${getBoqStatusClass(row.original.boq_status)}`}>
                        {row.original.boq_status}
                    </span>
                ),
                filterFn: 'faceted',
                enableSorting: true,
            },

            {
                accessorKey: "creation",
                meta: { title: "Added Date", filterVariant: 'date', enableSorting: true },
                cell: ({ row }) => (
                    <span className="text-sm text-muted-foreground">
                        {row.original.creation
                            ? new Date(row.original.creation).toLocaleDateString("en-GB", {
                                day: "numeric",
                                month: "short",
                                year: "numeric",
                            })
                            : "--"}
                    </span>
                ),
                enableSorting: true,
                filterFn: 'dateRange',
            },
            {
                accessorKey: "modified",
                meta: { title: "Last Updated", filterVariant: 'date', enableSorting: true },
                cell: ({ row }) => (
                    <span className="text-sm  text-muted-foreground">
                        {row.original.modified
                            ? new Date(row.original.modified).toLocaleDateString("en-GB", {
                                day: "numeric",
                                month: "short",
                                year: "numeric",
                            })
                            : "--"}
                    </span>
                ),
                enableSorting: true,
                filterFn: 'dateRange',
            },
            {
                accessorKey: "deal_status",
                meta: { title: "Deal Status", filterVariant: 'select', enableSorting: true, filterOptions: dealStatusOptions },
                cell: ({ row }) => (
                    row.original.deal_status ? (
                        <span className={`text-xs  font-semibold px-4 py-0.5 rounded-full ${getBoqStatusClass(row.original.deal_status)}`}>
                            {row.original.deal_status}
                        </span>
                    ) : (<span className='px-4 py-0.5'>{'--'}</span>)
                ),
                filterFn: 'faceted',
                enableSorting: true,
            },
        ];

        // Conditionally insert the 'assigned_sales' column based on user roles
        if (showAssignedSalesColumn) {
            // Insert after 'company' column (which is at index 1)
            baseColumns.splice(2, 0, {
                accessorKey: "assigned_sales",
                meta: { title: "Sales", filterVariant: 'select', filterOptions: salespersonOptions, enableSorting: true },
                cell: ({ row }) => (
                    <span className="text-sm">
                        {row.original.assigned_sales
                            ? getUserFullNameByEmail(row.original.assigned_sales)?.split(' ')[0] || row.original.assigned_sales
                            : '—'}
                    </span>
                ),
                filterFn: 'faceted',
                enableSorting: true,
            });
        }


        // Add Actions Column
        baseColumns.push({
            id: 'actions',
            meta: { title: "Action", enableSorting: false, excludeFromExport: true },
            cell: ({ row }) => (
                <div className="flex justify-center">
                    <Button variant="ghost" size="icon" onClick={() => {
                        if (isStandalonePage) {
                            navigate(`/boqs/boq?id=${row.original.name}`);
                        } else {
                            onBoqSelect?.(row.original.name);
                        }
                    }}>
                        <ChevronRight className="h-4 w-4" />
                    </Button>
                </div>
            ),
            enableSorting: false,
            enableColumnFilter: false,
        });

        return baseColumns;

    }, [companyOptions, showAssignedSalesColumn, statusOptions, dealStatusOptions, salespersonOptions, getUserFullNameByEmail, getBoqStatusClass, isStandalonePage, navigate, onBoqSelect]);


    // --- Dynamic Filters & Visibility passed to useDataTableLogic ---

    const initialColumnFilters: ColumnFiltersState = [];

    // Keep status visible in the main projects grid.
    const initialColumnVisibility = useMemo(() => ({
        boq_status: true,
        actions: !isStandalonePage // Hide 'actions' column if it's a standalone page
    }), [isStandalonePage]); // Dependency only on isStandalonePage


    // --- Initialize `useDataTableLogic` Hook ---
    const tableLogic = useDataTableLogic<BOQ>({
        data: boqs, // current page, already searched/filtered/sorted by the backend
        columns: columns, // ALL column definitions (visibility handled separately)
        initialColumnFilters: initialColumnFilters,
        initialColumnVisibility: initialColumnVisibility,
        serverSide: { state: serverState, totalCount },
        getRowId: (project) => project.name, // keeps expanded rows attached to their project
    });

    // --- Effect for Dynamic Synchronization ---
    // Note: Using minimal dependencies to prevent excessive re-runs
    // tableLogic.table creates new references on each render, so we access it directly
    useEffect(() => {
        // Clear global search when a tab filter is applied/changed.
        tableLogic.setGlobalFilter('');

        // Dynamically set 'actions' column visibility
        tableLogic.setColumnVisibility(prev => ({
            ...prev,
            actions: !isStandalonePage
        }));
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [isStandalonePage]);


    // --- Mobile Row Renderer ---
    const renderBoqMobileRow = (row: Row<BOQ>) => (
        <div className="flex justify-between items-start p-3 border rounded-lg">
            <div className="flex flex-col text-left">
                <Link to={`/boqs/boq?id=${row.original.name}`} className="text-primary font-semibold hover:underline text-left">
                    {row.original.boq_name}
                </Link>
                <p className="text-sm text-muted-foreground">{row.original.company_label || row.original.company || '--'}</p>
                <p className="text-xs text-muted-foreground">Created By: {row.original.owner} </p>
            </div>
            <div className="flex flex-col items-end gap-1.5">
                <span className={`text-xs font-semibold px-3 py-1 rounded-full ${getBoqStatusClass(row.original.boq_status)}`}>
                    {row.original.boq_status}
                </span>
                <p className="text-xs text-muted-foreground">
                    {formatDateWithOrdinal(new Date(row.original.modified))}
                </p>
            </div>
        </div>
    );

    // --- Export Fields Definition ---
    const boqExportFields = useMemo<DataTableColumnDef<BOQ>[]>(() => ([
        { accessorKey: "name", meta: { exportHeaderName: "Project ID" } },
        { accessorKey: "boq_name", meta: { exportHeaderName: "Project Name" } },
        {
            accessorKey: "company",
            meta: {
                exportHeaderName: "Company",
                // `company` is the CUST ID since the company merge; export the shown name, as the table cell does.
                exportValue: (row) => row.company_label || row.company || ''
            }
        },
        {
            accessorKey: "contact",
            meta: {
                exportHeaderName: "Contact Person",
                exportValue: (row) => row.contact ? (row.contact_name || row.contact) : ''
            }
        },
        { accessorKey: "boq_size", meta: { exportHeaderName: "Carpet Area" } },
        {
            accessorKey: "boq_type",
            meta: {
                exportHeaderName: "Packages",
                exportValue: (row) => parsePackages(row.boq_type).join(', ')
            }
        },
        {
            accessorKey: "boq_value",
            meta: {
                exportHeaderName: "Project Value",
                isCurrency: true,
                exportValue: (row) => {
                    const value = getProjectValue(row);
                    return value !== undefined ? value : "";
                }
            }
        },
        { accessorKey: "boq_submission_date", meta: { exportHeaderName: "Submission Date" } },
        { accessorKey: "city", meta: { exportHeaderName: "City" } },
        { accessorKey: "boq_status", meta: { exportHeaderName: "Status" } },
        { accessorKey: "deal_status", meta: { exportHeaderName: "Deal Status" } },
        { accessorKey: "client_deal_status", meta: { exportHeaderName: "Client Status" } },
        {
            accessorKey: "assigned_sales",
            meta: {
                exportHeaderName: "Assigned Salesperson",
                exportValue: (row) => getUserFullNameByEmail(row.assigned_sales || "") || ''
            }
        },
        {
            accessorKey: "owner",
            meta: {
                exportHeaderName: "Created By",
                exportValue: (row) => row.owner ? (getUserFullNameByEmail(row.owner) || row.owner) : ''
            }
        },
        { accessorKey: "modified", meta: { exportHeaderName: "Last Modified" } },
        { accessorKey: "boq_link", meta: { exportHeaderName: "BOQ Link" } },
        { accessorKey: "remarks", meta: { exportHeaderName: "Remarks" } },
    ]), [getUserFullNameByEmail]);


    // ... (after tableLogic declaration)

    // NEW: Calculate gridColsClass dynamically based on visible columns
    const calculatedGridColsClass = useMemo(() => {
        const isSubmissionDateColumnVisible = false;
        const isActionsColumnVisible = tableLogic.columnVisibility.actions;
        if (showAssignedSalesColumn) {
            if (isSubmissionDateColumnVisible && isActionsColumnVisible) {
                return "md:pl-3 md:grid-cols-[40px_1.2fr_minmax(96px,1fr)_1.1fr_0.9fr_0.9fr_1fr_1fr_1fr_60px] md:gap-x-2";
            }
            if (isSubmissionDateColumnVisible && !isActionsColumnVisible) {
                return "md:pl-3 md:grid-cols-[40px_1.2fr_minmax(96px,1fr)_1.1fr_0.9fr_0.9fr_1fr_1fr_1fr] md:gap-x-2";
            }
            if (!isSubmissionDateColumnVisible && isActionsColumnVisible) {
                return "md:pl-3 md:grid-cols-[40px_1.3fr_minmax(96px,1fr)_1.1fr_0.9fr_0.9fr_1.1fr_1.1fr_1fr_60px] md:gap-x-2";
            }
            return "md:pl-3 md:grid-cols-[40px_1.3fr_minmax(96px,1fr)_1.1fr_0.9fr_0.9fr_1.1fr_1.1fr_1fr] md:gap-x-2";
        }

        if (isSubmissionDateColumnVisible && isActionsColumnVisible) {
            return "md:pl-3 md:grid-cols-[40px_1.2fr_1.1fr_0.9fr_0.9fr_1fr_1fr_1fr_60px] md:gap-x-2";
        }
        if (isSubmissionDateColumnVisible && !isActionsColumnVisible) {
            return "md:pl-3 md:grid-cols-[40px_1.2fr_1.1fr_0.9fr_0.9fr_1fr_1fr_1fr] md:gap-x-2";
        }
        if (!isSubmissionDateColumnVisible && isActionsColumnVisible) {
            return "md:pl-3 md:grid-cols-[40px_1.3fr_1.1fr_0.9fr_0.9fr_1.1fr_1.1fr_1fr_60px] md:gap-x-2";
        }
        return "md:pl-3 md:grid-cols-[40px_1.3fr_1.1fr_0.9fr_0.9fr_1.1fr_1.1fr_1fr] md:gap-x-2";
    }, [tableLogic.columnVisibility.actions, showAssignedSalesColumn]); // Dependencies for this memo
    // NEW: Calculate gridColsClass dynamically based on visible columns


    if (error) return <div className="text-red-500">Error loading BOQs.</div>;

    return (
        <DataTable
            tableLogic={tableLogic}
            isLoading={isBoqsLoading || usersLoading}
            isFetching={isFetching}
            // onRowClick={(row) => {
            //     if (isStandalonePage) {
            //         navigate(`/boqs/boq?id=${row.original.name}`); // Direct navigation for standalone page
            //     } else {
            //         onBoqSelect?.(row.original.name); // Callback for embedded use
            //     }
            // }}
            renderMobileRow={renderBoqMobileRow}
            globalSearchPlaceholder="Search Projects..."
            shouldExpandHeight={true} // BoqTableView always tells DataTable to expand to fill its parent's height
            className={className} // Pass parent's className to DataTable's root div
            minWidth="1000px"
            gridColsClass={calculatedGridColsClass}

            headerTitle={
                <span className="inline-flex items-center gap-3 tracking-tight">
                    <span>{title}</span>
                    <EstimationFilterChips
                        boq={selectedBoqStatuses}
                        bcs={selectedBcsStatuses}
                        onClearBoq={() => setSelectedBoqStatuses([])}
                        onClearBcs={() => setSelectedBcsStatuses([])}
                    />
                </span>
            }
            noResultsMessage="No Projects found."
            renderTopToolbarActions={(
                <div className="flex flex-col md:flex-row md:items-center gap-2 flex-wrap">
                    <EstimationStatusFilter
                        label="BOQ Status"
                        options={BoqTypeEstimationStatusOptions}
                        value={selectedBoqStatuses}
                        onChange={setSelectedBoqStatuses}
                    />
                    <EstimationStatusFilter
                        label="BCS Status"
                        options={BcsTypeEstimationStatusOptions}
                        value={selectedBcsStatuses}
                        onChange={setSelectedBcsStatuses}
                    />
                    {hasEstimationFilter && (
                        <button
                            type="button"
                            onClick={() => {
                                setSelectedBoqStatuses([]);
                                setSelectedBcsStatuses([]);
                            }}
                            className="inline-flex items-center gap-1 h-9 px-2 text-xs text-muted-foreground hover:text-foreground transition-colors"
                        >
                            <X className="h-3.5 w-3.5" />
                            Clear estimation filters
                        </button>
                    )}
                </div>
            )}
            renderToolbarActions={() => (
                <div className="flex items-center gap-2">
                    <DataTableServerExportButton
                        fetchAllRows={fetchAllProjectsForExport}
                        columns={boqExportFields}
                        fileName="Projects_List_Export"
                        label="Export Projects List"
                        className="md:w-48 justify-center"
                        disabled={totalCount === 0}
                    />
                    <BoqBcsTaskExport fetchProjectIds={fetchAllProjectIds} className="md:w-48 justify-center" />
                </div>
            )}
            renderSubComponent={(row) => {
                // Determine layout rules based on permissions or data context if necessary
                return (
                    <div className="py-2 pl-4 pr-8 md:pl-8 w-full cursor-default bg-white pb-4" onClick={(e) => e.stopPropagation()}>
                        <div className="w-full overflow-hidden">
                            <ConnectedProjectEstimationsTable projectId={row.original.name} enableCompactMode={true} />
                        </div>
                    </div>
                );
            }}
        />
    );
};
