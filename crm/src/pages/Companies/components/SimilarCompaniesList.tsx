import { Link } from "react-router-dom";

import type { SimilarCompany } from "@/hooks/useSimilarCompanies";

/** The second line of a suggestion: city and the salesperson's name. */
export const similarCompanyDetails = (company: SimilarCompany): string =>
	[company.company_city, company.assigned_sales ? `salesperson ${company.assigned_sales_name || company.assigned_sales}` : "Unassigned"]
		.filter(Boolean)
		.join(" · ");

/** "Did you mean…?": each similar company opens its page, so the person can work there instead of adding a copy. */
export const SimilarCompaniesList = ({ companies, onOpen }: { companies: SimilarCompany[]; onOpen?: () => void }) => {
	if (!companies.length) return null;
	return (
		<div className="rounded-md border border-amber-300 bg-amber-50 p-2 text-sm dark:border-amber-700 dark:bg-amber-950" role="status">
			<p className="font-medium">Did you mean one of these?</p>
			<ul className="mt-1 space-y-1">
				{companies.map((company) => (
					<li key={company.name}>
						<Link to={`/companies/company?id=${company.name}`} onClick={onOpen} className="text-primary hover:underline">
							{company.sales_reference_name || company.name}
						</Link>
						<span className="block text-xs text-muted-foreground">{similarCompanyDetails(company)}</span>
					</li>
				))}
			</ul>
		</div>
	);
};
