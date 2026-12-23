import type { Company } from "@/types/NirmaanCRM/Company";

/**
 * The name the CRM shows for a company: the name Sales use (`sales_reference_name`), else its ID. Never the legal
 * name, which the CRM shows only on the company page's read-only line (merge plan decisions 1 and 39).
 */
export const companyLabel = (company: Pick<Company, "name" | "sales_reference_name"> | null | undefined): string =>
	company?.sales_reference_name?.trim() || company?.name || "";

/** `Nimbus Infra (Nimbus)`: the shown name with the nickname, for a company dropdown. */
export const companyLabelWithNickname = (
	company: Pick<Company, "name" | "sales_reference_name" | "customer_nickname"> | null | undefined,
): string => {
	const label = companyLabel(company);
	return company?.customer_nickname ? `${label} (${company.customer_nickname})` : label;
};

/**
 * Labels for a company column left empty (company merge decisions 27 and 33): a company from Stack starts with no type
 * or city (Stack has neither), and a company can have no salesperson. The first CRM edit asks for type and city.
 */
export const TYPE_NOT_SET_LABEL = "Type not set";
export const CITY_NOT_SET_LABEL = "City not set";
export const UNASSIGNED_LABEL = "Unassigned";

export const companyTypeLabel = (companyType: string | null | undefined): string => companyType || TYPE_NOT_SET_LABEL;
export const companyCityLabel = (companyCity: string | null | undefined): string => companyCity || CITY_NOT_SET_LABEL;

/** The marker the server's company filters use for "Not set" / "Unassigned" (the one Stack's tables use). */
export const NOT_SET_FILTER_VALUE = "__NOT_SET__";
