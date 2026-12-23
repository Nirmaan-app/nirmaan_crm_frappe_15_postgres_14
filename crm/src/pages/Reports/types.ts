export interface CohortMonthSpec {
  key: string;
  label: string;
  end_date: string;
  is_cohort_month: boolean;
}

export interface CohortProjectRow {
  name: string;
  boq_name: string;
  company: string;
  company_label: string; // the company's shown name
  boq_status: string;
  creation: string;
  boq_value?: string;
  assigned_sales?: string;
}

export interface CohortMatrix {
  [monthKey: string]: { [status: string]: string[] };
}

export interface SalesCohortReportData {
  cohort_months: string[];
  cohort_label: string;
  cohort_size: number;
  salespersons: string[];
  statuses: string[];
  months: CohortMonthSpec[];
  projects: CohortProjectRow[];
  matrix: CohortMatrix;
}

export interface UseSalesCohortReportArgs {
  cohortMonths: string[];
  salespersons: string[];
}

export interface FlowProjectRow {
  name: string;
  boq_name: string;
  company: string;
  boq_status: string;
  creation: string;
  boq_value?: string;
  assigned_sales?: string;
}

export type FlowBucketKey =
  | 'received'
  | 'moved'
  | 'active'
  | 'negotiationHold'
  | 'won'
  | 'lost';

export type FlowActivityBucketKey = 'active' | 'negotiationHold' | 'won' | 'lost';

export interface FlowReportData {
  windowStart: string;
  windowEnd: string;
  windowLabel: string;
  selectedMonths: string[];
  received: FlowProjectRow[];
  moved: FlowProjectRow[];
  buckets: Record<FlowActivityBucketKey, FlowProjectRow[]>;
}

export interface UseFlowReportArgs {
  windowMonths: string[];
  salespersons: string[];
}
