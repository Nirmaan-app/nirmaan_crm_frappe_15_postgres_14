// src/components/table/data-table-server-export-button.tsx
// CSV export for server-side paginated tables: the table only holds the current
// page, so the rows to export are fetched from the backend on click.
import * as React from 'react';
import { Download, Loader2 } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { exportToCsv } from '@/utils/export-to-csv';
import { toast } from '@/hooks/use-toast';
import { cn } from '@/lib/utils';
import { DataTableColumnDef } from './utils/table-filters';

interface DataTableServerExportButtonProps<TData> {
  fetchAllRows: () => Promise<TData[]>; // Every row matching the current search/filters/sort, not just the page
  columns: DataTableColumnDef<TData>[];
  fileName?: string;
  label?: string;
  className?: string;
  disabled?: boolean;
}

export function DataTableServerExportButton<TData>({
  fetchAllRows,
  columns,
  fileName = 'export',
  label = 'Export CSV',
  className,
  disabled,
}: DataTableServerExportButtonProps<TData>) {
  const [isExporting, setIsExporting] = React.useState(false);

  const handleExport = async () => {
    setIsExporting(true);
    try {
      const rows = await fetchAllRows();
      if (!rows.length) {
        toast({ title: 'No data found', description: 'Nothing matches the current filters.', variant: 'destructive' });
        return;
      }
      exportToCsv(fileName, rows, columns);
    } catch (error: any) {
      console.error('Export error:', error);
      toast({
        title: 'Export failed',
        description: error?.message || 'Could not fetch data for export.',
        variant: 'destructive',
      });
    } finally {
      setIsExporting(false);
    }
  };

  return (
    <Button
      variant="outline"
      size="sm"
      onClick={handleExport}
      disabled={disabled || isExporting}
      className={cn('h-9 w-full md:w-auto', 'hidden md:inline-flex', className)}
    >
      {isExporting ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Download className="mr-2 h-4 w-4" />}
      {label}
    </Button>
  );
}
