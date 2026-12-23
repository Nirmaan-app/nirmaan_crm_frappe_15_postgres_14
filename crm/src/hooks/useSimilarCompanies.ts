import { useFrappeGetCall } from "frappe-react-sdk";
import { useEffect, useState } from "react";

/**
 * "Did you mean…?" while someone adds a company (company merge decision 41): existing companies like the name being
 * typed, best first, at most 5. One server method serves the CRM's Add Company and Stack's Add New Customer
 * (`nirmaan_stack.api.customers.similar_companies.find_similar_companies`). Suggestions only: the server's duplicate
 * check is what refuses a true duplicate.
 */
export const SIMILAR_COMPANIES_METHOD = "nirmaan_stack.api.customers.similar_companies.find_similar_companies";

/** How long typing must pause before asking the server. */
export const SIMILAR_COMPANIES_WAIT_MS = 400;
/** A name shorter than this says too little to compare. */
export const SHORTEST_NAME_TO_COMPARE = 3;

export interface SimilarCompany {
	name: string; // CUST-####
	sales_reference_name?: string | null;
	company_city?: string | null;
	assigned_sales?: string | null;
	assigned_sales_name?: string | null; // the salesperson's full name, shown instead of their login email
	reason: string; // why it was suggested, e.g. "same name"; for the merge script, not shown on the form
}

/** `value`, once it has stopped changing for `waitMs`. */
const useSettledValue = <T,>(value: T, waitMs: number): T => {
	const [settled, setSettled] = useState(value);
	useEffect(() => {
		const timer = setTimeout(() => setSettled(value), waitMs);
		return () => clearTimeout(timer);
	}, [value, waitMs]);
	return settled;
};

/** The suggestions for `typedName`, asked once typing pauses; none for a name too short to compare. */
export const useSimilarCompanies = (typedName: string | undefined): SimilarCompany[] => {
	const trimmed = (typedName ?? "").trim();
	const name = useSettledValue(trimmed.length >= SHORTEST_NAME_TO_COMPARE ? trimmed : "", SIMILAR_COMPANIES_WAIT_MS);
	const { data } = useFrappeGetCall<{ message: SimilarCompany[] }>(
		SIMILAR_COMPANIES_METHOD,
		{ name },
		name ? ["similar-companies", name] : null,
	);
	return name ? data?.message ?? [] : [];
};
