// src/pages/BOQS/BoqList.tsx

import { useDialogStore } from "@/store/dialogStore";
import { useStatusStyles } from "@/hooks/useStatusStyles";
import { CRMBOQ } from "@/types/NirmaanCRM/CRMBOQ";
import { useFrappeGetDocList } from "frappe-react-sdk";
import { useNavigate } from "react-router-dom";
import { useState, useMemo, useCallback } from "react";
import { format, subDays } from "date-fns";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { MoreVertical, Plus, SquarePen } from "lucide-react";
import { Separator } from "@/components/ui/separator";
import { useViewport } from "@/hooks/useViewPort";
import { BoqListHeader } from "./BoqListHeader"; // Import the new header component
import { AssignmentFilterControls } from "@/components/ui/AssignmentFilterControls";
import { useTaskCreationHandler } from "@/hooks/useTaskCreationHandler";
import { parsePackages } from "@/constants/boqPackages";


// The dotted fields are what the list asks for; they come back under their plain names (`sales_reference_name`,
// `first_name`, `last_name`).
type EnrichedBoq = CRMBOQ & {
    "company.sales_reference_name"?: string; "contact.first_name"?: string; "contact.last_name"?: string;
    sales_reference_name?: string; first_name?: string; last_name?: string;
};

/** The deal's company as the CRM shows it: its sales reference name, else its ID. */
const dealCompanyLabel = (boq: EnrichedBoq) => boq.sales_reference_name || boq.company || "";
interface BoqListProps { onBoqSelect?: (id: string) => void; activeBoqId?: string | null; }

const DesktopBoqListItem = ({ boq, companyName, onSelect, isActive }: { boq: EnrichedBoq, companyName: string, onSelect: () => void, isActive: boolean }) => {
    const getBoqStatusClass = useStatusStyles("boq");
    // console.log("boq",boq)
    return (
        <div role="button" aria-label={boq.boq_name} onClick={onSelect} className={`flex items-center justify-between p-4 cursor-pointer transition-colors rounded-lg ${isActive ? "bg-destructive/10" : "hover:bg-secondary"}`}>
            <div>
                <p className="font-semibold">{boq.name}</p>
                <p className="text-sm text-muted-foreground">{companyName}</p>
            </div>
            <span className={`text-xs font-semibold px-2 py-1 rounded-full whitespace-nowrap ${getBoqStatusClass(boq.boq_status)}`}>
                {boq.boq_status || 'N/A'}
            </span>
        </div>
    );
};

const MobileBoqListItem = ({ boq }: { boq: EnrichedBoq }) => {
    const navigate = useNavigate();
    const { openNewTaskDialog, openEditBoqDialog } = useDialogStore();
    const getBoqStatusClass = useStatusStyles("boq");
    const role = localStorage.getItem('role');
      const handleCreateTask = useTaskCreationHandler();
    
    return (
        <div className="py-4">
            <div className="flex justify-between items-center">
                <div className="space-y-1 cursor-pointer" onClick={() => navigate(`/boqs/boq?id=${boq.name}`)}>
                    <p className="font-bold text-blue-600 underline underline-offset-2">{boq.name}</p>
                    <p className="text-sm text-muted-foreground">{dealCompanyLabel(boq) || 'N/A'}</p>
                </div>
                <div className="flex items-center gap-3">
                    <span className={`text-xs font-semibold px-2 py-1 rounded-md ${getBoqStatusClass(boq.boq_status)}`}>
                        {boq.boq_status || 'N/A'}
                    </span>

                    {
                        (role != "CRM Estimations User Profile" && role != "CRM Estimations Lead Profile") && (
<Button variant="outline" size="sm" className="h-8 w-8 rounded-full border-destructive text-destructive" onClick={(e) => { e.stopPropagation();handleCreateTask({ boqId: boq.name, companyId: boq.company, contactId: boq.contact })  }}>
                        <Plus className="w-4 h-4 mr-0" /> 


                        {/* Add Task */}

                    </Button>
                        )
                    }
                    
                    <Button variant="ghost" size="icon" className="h-8 w-8" onClick={(e) => { e.stopPropagation(); openEditBoqDialog({ boqData: boq, mode: 'details' }); }}>
                        <SquarePen className="w-5 h-5" />
                    </Button>
                </div>
            </div>
        </div>
    );
};

export const BoqList = ({ onBoqSelect, activeBoqId }: BoqListProps) => {
    const { isMobile } = useViewport();
    // const { role, isLoading: isUserLoading } = useCurrentUser();
          const role = localStorage.getItem('role');
    
    const [searchQuery, setSearchQuery] = useState("");
    const [filterType, setFilterType] = useState("By Project"); // Changed default to "By Project"
    // const [dateRange, setDateRange] = useState<{ from: string; to: string } | null>(null);
 
    const [assignmentFilters, setAssignmentFilters] = useState([]);
    
    // NEW: Multi-select state
    const [selectedBoqs, setSelectedBoqs] = useState<string[]>([]);
    const [selectedCompanies, setSelectedCompanies] = useState<string[]>([]);
    const [selectedContacts, setSelectedContacts] = useState<string[]>([]);
    const [selectedStatuses, setSelectedStatuses] = useState<string[]>([]);

    // const allFilters = useMemo(() => {
    //     const dateFilters = dateRange ? [['modified', 'between', [dateRange.from, dateRange.to]]] : [];
    //     return [...dateFilters, ...assignmentFilters];
    // }, [dateRange, assignmentFilters]);

    // const swrKey = `all-boqs-${JSON.stringify(allFilters)}`;
    const swrKey = `all-boqs-${JSON.stringify(assignmentFilters)}`;

    const { data: boqs, isLoading } = useFrappeGetDocList<EnrichedBoq>("CRM BOQ", {
        fields: ["name", "boq_name", "boq_status","city","boq_sub_status","boq_submission_date", "boq_type","create_bcs","boq_value", "company", "contact", "boq_size","company.sales_reference_name", "contact.first_name","boq_link", "contact.last_name", "modified","assigned_sales"],
        filters: assignmentFilters,
        limit: 0,
        orderBy: { field: "modified", order: "desc" }
    },swrKey);

    // NEW: Compute unique BOQ options for the dropdown
    const boqOptions = useMemo(() => {
        if (!boqs) return [];
        return Array.from(new Set(boqs.map(b => b.boq_name || b.name)))
            .map(name => ({ label: name, value: name }));
    }, [boqs]);

    const companyOptions = useMemo(() => {
        if (!boqs) return [];
        const labelById = new Map(boqs.flatMap(b => (b.company ? [[b.company, dealCompanyLabel(b)] as const] : [])));
        return Array.from(labelById, ([value, label]) => ({ label, value }));
    }, [boqs]);

    const contactOptions = useMemo(() => {
        if (!boqs) return [];
        const contacts = boqs.map(b => {
             const name = `${b.first_name || ''} ${b.last_name || ''}`.trim();
             return name || null;
        }).filter(Boolean) as string[];
        return Array.from(new Set(contacts)).map(c => ({ label: c, value: c }));
    }, [boqs]);

    const statusOptions = useMemo(() => {
        if (!boqs) return [];
        const statuses = boqs.map(b => b.boq_status || "").filter(Boolean);
        return Array.from(new Set(statuses)).map(s => ({ label: s, value: s }));
    }, [boqs]);
    
    const filteredBoqs = useMemo(() => {
        if (!boqs) return [];
        
        let filtered = boqs;

        // Apply filters independently if they have values
        if (filterType === 'By Project' && selectedBoqs.length > 0) {
             filtered = filtered.filter(boq => boq.boq_name && selectedBoqs.includes(boq.boq_name));
        } else if (filterType === 'By Company' && selectedCompanies.length > 0) {
             filtered = filtered.filter(boq => boq.company && selectedCompanies.includes(boq.company));
        } else if (filterType === 'By Contact' && selectedContacts.length > 0) {
             filtered = filtered.filter(boq => {
                 const contactName = `${boq.first_name || ''} ${boq.last_name || ''}`.trim();
                 return selectedContacts.includes(contactName);
             });
        } else if (filterType === 'By Status' && selectedStatuses.length > 0) {
             filtered = filtered.filter(boq => boq.boq_status && selectedStatuses.includes(boq.boq_status));
        }


        const lowercasedQuery = searchQuery.toLowerCase().trim();
        if (!lowercasedQuery) return filtered;

        // If search query exists, apply it on top (though typically hidden in multi-select mode)
        return filtered.filter(boq => {
             switch (filterType) {
                 // For text search fallback (e.g. By Package) - search within parsed packages array
                case 'By Package': return parsePackages(boq.boq_type).some(pkg => pkg.toLowerCase().includes(lowercasedQuery));
                // Keep default search behavior for others if select is empty/not used
                case 'By Company': return dealCompanyLabel(boq).toLowerCase().includes(lowercasedQuery);
                case 'By Contact':
                    const contactName = `${boq?.first_name || ''} ${boq?.last_name || ''}`.toLowerCase();
                    return contactName.includes(lowercasedQuery);
                case 'By Project': return boq.boq_name?.toLowerCase().includes(lowercasedQuery);
                case 'By Status': return boq.boq_status?.toLowerCase().includes(lowercasedQuery);

                default: return true;
            }
        });
    }, [boqs, searchQuery, filterType, selectedBoqs, selectedCompanies, selectedContacts, selectedStatuses]); 

    // if (isLoading) { return <div className="p-4 text-center">Loading BOQs...</div>; }
    
    // Pass all necessary state and functions to the new header component
    const headerProps = {
        searchQuery,
        setSearchQuery,
        filterType,
        setFilterType,
        // onDateRangeChange: setDateRange,
        // dateRange: dateRange, // Use camelCase `dateRange`
        isMobile,
        selectedBoqs,    // Pass prop
        setSelectedBoqs, // Pass prop
        boqOptions,       // Pass prop
        
        selectedCompanies,
        setSelectedCompanies,
        companyOptions,

        selectedContacts,
        setSelectedContacts,
        contactOptions,

        selectedStatuses,
        setSelectedStatuses,
        statusOptions,
        filteredProjectIds: filteredBoqs?.map(b => b.name) || []
    };

    return (
        <div>
            <BoqListHeader {...headerProps} />
            
            {role !== 'CRM Sales User Profile' && (
                <div className="mt-4">
                    <AssignmentFilterControls onFilterChange={setAssignmentFilters} filterType="boq" />
                </div>
            )}

            <div>
                {isMobile ? (
                    // MOBILE LIST RENDER
                    <div className="flex flex-col">
                        {filteredBoqs.map((boq, index) => (
                            <div key={boq.name}>
                                <MobileBoqListItem boq={boq} />
                                {index < filteredBoqs.length - 1 && <Separator />}
                            </div>
                        ))}
                    </div>
                ) : (
                    // DESKTOP LIST RENDER
                    <div className="space-y-2 -mr-4 pr-4">
                        {filteredBoqs?.map((boq) => (
                            <DesktopBoqListItem
                                key={boq.name}
                                boq={boq}
                                companyName={dealCompanyLabel(boq) || 'N/A'}
                                onSelect={() => onBoqSelect(boq.name)}
                                isActive={boq.name === activeBoqId}
                            />
                        ))}
                    </div>
                )}
            </div>
        </div>
    );
};
