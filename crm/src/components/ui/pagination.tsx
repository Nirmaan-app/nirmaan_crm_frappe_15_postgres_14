// src/components/ui/pagination.tsx
// Reusable pagination bar: "1–50 of 433", rows-per-page picker, page x of y, first/prev/next/last.
// Plain props (0-based pageIndex) so it works with DataTable or any other list.
import { ChevronLeft, ChevronRight, ChevronsLeft, ChevronsRight, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { cn } from "@/lib/utils";

export const DEFAULT_PAGE_SIZE_OPTIONS = [25, 50, 100];

export interface PaginationProps {
  pageIndex: number; // 0-based
  pageSize: number;
  totalCount: number;
  onPageChange: (pageIndex: number) => void;
  onPageSizeChange?: (pageSize: number) => void; // Omit to hide the rows-per-page picker
  pageSizeOptions?: number[];
  isLoading?: boolean; // Disables navigation
  isFetching?: boolean; // Shows a spinner while the next page loads
  className?: string;
}

export function Pagination({
  pageIndex,
  pageSize,
  totalCount,
  onPageChange,
  onPageSizeChange,
  pageSizeOptions = DEFAULT_PAGE_SIZE_OPTIONS,
  isLoading = false,
  isFetching = false,
  className,
}: PaginationProps) {
  const pageCount = Math.max(Math.ceil(totalCount / pageSize), 1);
  // pageIndex can briefly point past the last page (e.g. after a filter shrinks the result).
  const safePageIndex = Math.min(pageIndex, pageCount - 1);
  const canGoPrevious = safePageIndex > 0 && !isLoading;
  const canGoNext = safePageIndex < pageCount - 1 && !isLoading;

  // 1-based row numbers shown as "first–last of total".
  const firstRowNumber = totalCount === 0 ? 0 : safePageIndex * pageSize + 1;
  const lastRowNumber = Math.min((safePageIndex + 1) * pageSize, totalCount);

  const renderNavButton = (
    ariaLabel: string,
    targetPageIndex: number,
    isEnabled: boolean,
    Icon: typeof ChevronLeft,
    buttonClassName?: string
  ) => (
    <Button
      variant="outline"
      size="icon"
      className={cn("h-8 w-8", buttonClassName)}
      onClick={() => onPageChange(targetPageIndex)}
      disabled={!isEnabled}
      aria-label={ariaLabel}
    >
      <Icon className="h-4 w-4" />
    </Button>
  );

  return (
    <div
      className={cn(
        "flex flex-col md:flex-row items-center justify-between gap-2 text-xs text-muted-foreground",
        className
      )}
    >
      <div className="flex items-center gap-2">
        {isFetching && <Loader2 className="h-3.5 w-3.5 animate-spin" aria-label="Loading" />}
        <span className="tabular-nums">
          {totalCount === 0 ? "No rows" : `${firstRowNumber}–${lastRowNumber} of ${totalCount}`}
        </span>
      </div>

      <div className="flex items-center gap-3">
        {onPageSizeChange && (
          <div className="flex items-center gap-1.5">
            <span className="hidden sm:inline">Rows per page</span>
            <Select value={String(pageSize)} onValueChange={(selectedSize) => onPageSizeChange(Number(selectedSize))}>
              <SelectTrigger className="h-8 w-[70px] text-xs" aria-label="Rows per page">
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {pageSizeOptions.map((size) => (
                  <SelectItem key={size} value={String(size)} className="text-xs">
                    {size}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        )}

        <span className="tabular-nums">
          Page {safePageIndex + 1} of {pageCount}
        </span>

        <div className="flex items-center gap-1">
          {renderNavButton("First page", 0, canGoPrevious, ChevronsLeft, "hidden sm:inline-flex")}
          {renderNavButton("Previous page", safePageIndex - 1, canGoPrevious, ChevronLeft)}
          {renderNavButton("Next page", safePageIndex + 1, canGoNext, ChevronRight)}
          {renderNavButton("Last page", pageCount - 1, canGoNext, ChevronsRight, "hidden sm:inline-flex")}
        </div>
      </div>
    </div>
  );
}
