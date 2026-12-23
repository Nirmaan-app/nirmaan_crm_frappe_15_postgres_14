// src/pages/Companies/CompanyDetailsCard.tsx

import { Button } from "@/components/ui/button";
import type { Company } from "@/types/NirmaanCRM/Company";
import { companyCityLabel, companyLabel, companyTypeLabel, UNASSIGNED_LABEL } from "@/utils/companyLabel";
import { SquarePen } from "lucide-react";
import { useDialogStore } from "@/store/dialogStore";
import { formatDate, formatTime12Hour, formatDateWithOrdinal } from "@/utils/FormatDate";
import { useUserRoleLists } from "@/hooks/useUserRoleLists"
import { ArrowLeft, ChevronLeft, ChevronRight, Plus } from "lucide-react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";


interface CompanyDetailsCardProps {
    company?: Company; // nothing is shown until the company has loaded
    /** The legal name from the client's work order: shown read-only, when there is one (decision 4). */
    legalName?: string | null;
    totalProjects: number;
    totalContacts: number;
    activeProjects: number
}

export const CompanyDetailsCard = ({ company, legalName, totalProjects, totalContacts, activeProjects }: CompanyDetailsCardProps) => {
    const { openEditCompanyDialog, openRenameCompanyNameDialog } = useDialogStore();
    const navigate = useNavigate();
    if (!company) {
        return null; // Or a loading skeleton
    }
    const { getUserFullNameByEmail, isLoading: usersLoading } = useUserRoleLists();


    // --- NEW: Handler for opening the rename dialog ---
    const handleRenameCompanyClick = () => {
        // Ensure boq.name is available before opening
        if (company?.name) {
            openRenameCompanyNameDialog({ companyId: company.name, currentName: companyLabel(company) });
        } else {
            toast({ title: "Error", description: "The company has not loaded yet.", variant: "destructive" });
        }
    };

   

    return (
        <div>
            <div className="bg-background p-4 rounded-lg border shadow-sm">
                <div className="grid grid-cols-2 gap-y-4 gap-x-2">
                    <div>
                        {/* <p className="text-xs text-muted-foreground">Company Name</p> */}
                        <div className="flex items-center gap-2">
                            <p className="text-sm text-muted-foreground">Company Name</p>

                            <Button
                                variant="ghost" // Use a ghost variant for a subtle, icon-only button
                                size="icon"     // Make it a small, icon-only button
                                className="h-7 w-7 text-muted-foreground hover:text-primary" // Adjust size/color
                                onClick={handleRenameCompanyClick}
                                aria-label="Rename company"
                            >
                                <SquarePen className="w-4 h-4" /> {/* Pencil icon */}
                            </Button>
                        </div>
                        <p className="font-semibold">
                            {companyLabel(company)}
                            {company?.customer_nickname && (
                                <span className="text-muted-foreground font-normal ml-1">
                                    ({company.customer_nickname})
                                </span>
                            )}
                        </p>
                        {legalName && (
                            <p className="text-xs text-muted-foreground mt-1" title="From the client's work order; edited in Stack">
                                Legal name: {legalName}
                            </p>
                        )}
                    </div>
                    <div className="text-right">
                        <p className="text-xs text-muted-foreground">City</p>
                        <p className="font-semibold">{companyCityLabel(company?.company_city)}</p>
                    </div>
                    <div>
                        <p className="text-xs text-muted-foreground">Company Type</p>
                        <p className="font-semibold">{companyTypeLabel(company?.company_type)}</p>
                    </div>
                    <div className="text-right">
                        <p className="text-xs text-muted-foreground">Last Meeting Date</p>
                        <p className="font-bold text-sm">{formatDateWithOrdinal(company.last_meeting ?? undefined)}</p> {/* This is static for now */}
                    </div>
                    <div>
                        <p className="text-xs text-muted-foreground">Total Projects</p>
                        <p className="font-bold text-lg">{String(totalProjects).padStart(2, '0')}</p>
                    </div>
                    <div className="text-right">
                        <p className="text-xs text-muted-foreground">Active Projects</p>
                        <p className="font-bold text-lg">{activeProjects}</p> {/* This is static for now */}
                    </div>
                    <div>
                        <p className="text-xs text-muted-foreground">Total Contacts</p>
                        <p className="font-bold text-lg">{String(totalContacts).padStart(2, '0')}</p>
                    </div>
                    <div className="text-right">
                        <p className="text-xs text-muted-foreground">Assigned Sales</p>
                        <p className="font-bold text-sm">{company?.assigned_sales ? getUserFullNameByEmail(company.assigned_sales) || company.assigned_sales : UNASSIGNED_LABEL}</p>
                    </div>
                    <div>
                        <p className="text-xs text-muted-foreground">Projects Per Month</p>
                        <p className="font-bold text-lg">{company?.projects_per_month || "N/A"}</p>
                    </div>
                    <div className="text-right">
                        <p className="text-xs text-muted-foreground">Team Size</p>
                        <p className="font-bold text-sm">{company?.team_size || "N/A"}</p>
                    </div>
                </div>
                <div className="mt-4 pt-4 border-t">
                    <p className="text-xs text-muted-foreground">Website</p>
                    {company?.company_website ? (
                        <a
                            href={company.company_website}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="font-semibold text-sm text-primary underline underline-offset-2 hover:opacity-80 break-all"
                        >
                            {company.company_website}
                        </a>
                    ) : (
                        <p className="font-semibold text-sm">N/A</p>
                    )}
                </div>
            </div>
        </div>
    );
};