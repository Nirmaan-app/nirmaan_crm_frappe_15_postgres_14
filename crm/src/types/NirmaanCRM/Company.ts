/**
 * A company as the CRM sees it, since the company merge: a row of Stack's "Customers" table (CUST-####), which holds
 * every CRM company and every Stack customer (merge plan decision 1).
 *
 * ⚠️ Deliberately has NO `company_name`. On Customers that field is the LEGAL name, set from the client's work order
 * and empty for a prospect, with no error when it is read. Before the merge it was the CRM's company name, and 46 CRM
 * screen files read it. Leaving it out of this type makes the data library's typed `fields` list reject it at the type
 * check (merge plan decision 39). The CRM names a company by its `sales_reference_name` (`companyLabel()`); the one
 * place that shows the legal name uses `CompanyLegalName`.
 */
export interface Company {
	/** CUST-####: the company's ID. */
	name: string
	creation: string
	modified: string
	owner: string
	modified_by: string
	/** The name Sales use for the company; every company has one. */
	sales_reference_name: string
	/** The company's short name: required by the CRM's and Stack's forms, 2 to 40 characters. */
	customer_nickname?: string | null
	company_website?: string | null
	/** Link to CRM Company Type; empty for a company added in Stack ("Type not set"). */
	company_type?: string | null
	/** The sales city; empty for a company added in Stack ("City not set"). */
	company_city?: string | null
	/** The salesperson's email; empty means Unassigned. */
	assigned_sales?: string | null
	last_meeting?: string | null
	priority?: string | null
	expected_boq_count?: number | null
	team_size?: string | null
	projects_per_month?: string | null
	/** The company's CRM ID before the merge; old links redirect through it. */
	legacy_crm_id?: string | null
}

/** The company's legal name, for the one read-only line on the company page (merge plan decision 4). */
export interface CompanyLegalName {
	name: string
	/** Empty until the client's work order brings it; edited only in Stack. */
	company_name?: string | null
}
