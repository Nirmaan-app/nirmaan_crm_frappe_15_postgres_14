import { useFrappeGetCall } from "frappe-react-sdk";
import { useEffect } from "react";
import { Link, useNavigate } from "react-router-dom";

import { FullPageSkeleton } from "@/components/common/FullPageSkeleton";
import { companyCityLabel } from "@/utils/companyLabel";

/**
 * The company page for an ID that is no company: most likely a link from before the company merge, when a company's
 * ID was its name (decision 16). The server finds what it meant: one company opens in its place, several are listed
 * to choose from, none says "Company not found".
 */
export const OLD_COMPANY_LINK_METHOD = "nirmaan_crm.api.old_company_links.find_company_for_old_link";

interface CompanyMatch {
	name: string; // CUST-####
	sales_reference_name?: string | null;
	company_city?: string | null;
}

export const OldCompanyLink = ({ oldId }: { oldId: string }) => {
	const navigate = useNavigate();
	const { data, isLoading } = useFrappeGetCall<{ message: CompanyMatch[] }>(
		OLD_COMPANY_LINK_METHOD,
		{ old_id: oldId },
		oldId ? ["old-company-link", oldId] : null,
	);
	const matches = data?.message ?? [];
	const onlyMatch = matches.length === 1 ? matches[0].name : null;

	useEffect(() => {
		if (onlyMatch) navigate(`/companies/company?id=${encodeURIComponent(onlyMatch)}`, { replace: true });
	}, [onlyMatch, navigate]);

	if (isLoading || onlyMatch) return <FullPageSkeleton />;

	if (!matches.length) {
		return (
			<div className="p-6 text-center">
				<p className="font-semibold">Company not found</p>
				<p className="text-sm text-muted-foreground">No company matches "{oldId}".</p>
				<Link to="/companies" className="text-primary hover:underline text-sm">Go to companies</Link>
			</div>
		);
	}
	return (
		<div className="p-6 space-y-2">
			<p className="font-semibold">Which company did you mean?</p>
			<p className="text-sm text-muted-foreground">"{oldId}" matches more than one company.</p>
			<ul className="space-y-1">
				{matches.map((company) => (
					<li key={company.name}>
						<Link to={`/companies/company?id=${encodeURIComponent(company.name)}`} replace className="text-primary hover:underline">
							{company.sales_reference_name || company.name}
						</Link>
						<span className="text-xs text-muted-foreground"> · {companyCityLabel(company.company_city)}</span>
					</li>
				))}
			</ul>
		</div>
	);
};
