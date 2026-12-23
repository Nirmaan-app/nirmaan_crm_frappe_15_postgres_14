import { type Filter, type FrappeDoc, useFrappeGetDoc, useFrappeGetDocList } from "frappe-react-sdk";

import type { Company } from "@/types/NirmaanCRM/Company";

/**
 * The CRM's companies, in one place (merge plan decision 39).
 *
 * Since the company merge a company is a row of Stack's "Customers" table. Screens read companies only through these
 * hooks, which name that table once (`COMPANY_DOCTYPE`), fetch only the fields the CRM shows, and share one cache key,
 * so the company list is downloaded once per session instead of once per screen (before the merge, each screen used
 * its own key).
 *
 * Typed with `Company`, which has no legal-name field: asking for the legal name by mistake fails the type check.
 */
export const COMPANY_DOCTYPE = "Customers";

/** Every field a CRM company list shows. One list, so every screen shares one cached download. */
export const COMPANY_LIST_FIELDS: (keyof Company)[] = [
	"name",
	"sales_reference_name",
	"customer_nickname",
	"company_city",
	"company_type",
	"assigned_sales",
	"priority",
	"last_meeting",
	"creation",
];

/** The one cache key of the CRM's company list. */
export const COMPANIES_CACHE_KEY = "crm-companies";

/** Every company the person may see, newest first; `filters` narrow it (e.g. by salesperson). Unfiltered, every
 * screen shares one cached download; a filtered list is cached under its own key. */
export const useCompanies = (filters: Filter<FrappeDoc<Company>>[] = []) =>
	useFrappeGetDocList<Company>(
		COMPANY_DOCTYPE,
		{ fields: COMPANY_LIST_FIELDS, filters, limit: 0, orderBy: { field: "creation", order: "desc" } },
		filters.length ? `${COMPANIES_CACHE_KEY}-${JSON.stringify(filters)}` : COMPANIES_CACHE_KEY,
	);

/** The cache key of one company: `Customers <id>`, the key Stack's customer page uses too. */
export const companyCacheKey = (companyId: string) => `${COMPANY_DOCTYPE} ${companyId}`;

/** One company by its ID (CUST-####); nothing is fetched without an ID. */
export const useCompany = (companyId: string | null | undefined) =>
	useFrappeGetDoc<Company>(COMPANY_DOCTYPE, companyId ?? undefined, companyId ? companyCacheKey(companyId) : null);
