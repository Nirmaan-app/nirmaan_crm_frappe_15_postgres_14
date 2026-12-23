import { AlertDialog, AlertDialogContent, AlertDialogHeader, AlertDialogTitle, AlertDialogDescription, AlertDialogCancel } from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { toast } from "@/hooks/use-toast";
import { useStateSyncedWithParams } from "@/hooks/useSearchParamsManager";
import { CRMBOQ } from "@/types/NirmaanCRM/CRMBOQ";
import { useCompany } from "@/hooks/useCompanies";
import { CRMContacts } from "@/types/NirmaanCRM/CRMContacts";
import { CRMTask } from "@/types/NirmaanCRM/CRMTask";
import { useFrappeDeleteDoc, useFrappeGetDoc, useFrappeGetDocList, useSWRConfig } from "frappe-react-sdk";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useDialogStore } from "@/store/dialogStore";
import { ArrowLeft, SquarePen, ChevronRight, Plus } from "lucide-react";
import { FullPageSkeleton } from "@/components/common/FullPageSkeleton";




// Import the new child components
import { ContactDetailsCard } from "./ContactDetailsCard";
import { ContactSubPages } from "./ContactSubPages";


export const Contact = () => {
    const navigate = useNavigate();
    const { mutate } = useSWRConfig();
    const [id] = useStateSyncedWithParams<string>("id", "");
    
    // Using Zustand for edit dialog, but keeping delete local for simplicity
    const { editContact,openEditContactDialog } = useDialogStore();
    const [deleteDialog, setDeleteDialog] = useState(false);

    // --- Data Fetching ---
    const { data: contactData, isLoading: contactLoading } = useFrappeGetDoc<CRMContacts>("CRM Contacts", id,`Contact/${id}`);

    const { data: companyData, isLoading: companyLoading } = useCompany(contactData?.company);

    const { data: boqsList, isLoading: boqsLoading } = useFrappeGetDocList<CRMBOQ>("CRM BOQ", { filters: { contact: id }, fields: ["*"], limit: 0,orderBy: { field: "creation", order: "asc"}, },`all-boqs-filterbyContact-id${id}`);

    const { data: tasksList, isLoading: tasksLoading } = useFrappeGetDocList<CRMTask>("CRM Task", {   fields: ["name", "status","start_date", "type", "modified", "company", "contact.first_name", "contact.last_name" ,"company.sales_reference_name","creation","remarks"], limit: 0, filters: { contact: id }, orderBy: { field: "start_date", order: "desc"}, },`all-tasks-filterbyContact-id${id}`);

    // console.log("tasksList",tasksList)

    const { deleteDoc } = useFrappeDeleteDoc();


    const handleConfirmDelete = async () => {
        try {
            await deleteDoc("CRM Contacts", contactData?.name);
            await mutate("CRM Contacts");
            toast({ title: "Success!", description: "Contact deleted successfully!" });
            navigate('/contacts');
        } catch (error) {
            toast({ title: "Error", description: "Failed to delete contact.", variant: "destructive" });
        } finally {
            setDeleteDialog(false);
        }
    };
    
    if (contactLoading || companyLoading || boqsLoading || tasksLoading) {
        return <FullPageSkeleton />
    }

     const handleBackToCompanysList = () => {
        // Construct the path back to /boqs, including statusTab if it exists

        navigate(-1);
    };


    // openEditContactDialog({ contactData: contactData })
    return (
         <div className="flex flex-col h-full max-h-screen overflow-y-auto space-y-2">

            <div className="sticky top-0 z-20 bg-background p-2 flex items-center justify-between flex-shrink-0">
                        
                                        <div className="flex items-center gap-4"> {/* Added a container for back button and header */}
                                            <Button variant="ghost" size="icon" onClick={handleBackToCompanysList} aria-label="Back to Company List" className="hidden md:inline-flex">
                                                <div className="bg-destructive text-black font-bold p-2 rounded-full">
                                                    <ArrowLeft color="#ffffff" className="w-8 h-8" />
                                                </div>
                                            </Button>
                                            <h1 className="text-md md:text-2xl font-bold ">Contact Details</h1> {/* Main title for the page */}
                                        </div>
                        
                                        <Button variant="ghost" size="sm" className="text-destructive" onClick={() => openEditContactDialog({ contactData: contactData })}>
                                            <SquarePen className="w-4 h-4 mr-2" />
                                            EDIT
                                        </Button>
                            </div>

            <ContactDetailsCard
                contact={contactData}
                company={companyData}
            />

            <ContactSubPages
                boqs={boqsList}
                tasks={tasksList}
            />

            {/* Delete Dialog */}
            <AlertDialog open={deleteDialog} onOpenChange={setDeleteDialog}>
                <AlertDialogContent>
                    <AlertDialogHeader>
                        <AlertDialogTitle>Are you sure?</AlertDialogTitle>
                        <AlertDialogDescription>
                            This will permanently delete the contact.
                        </AlertDialogDescription>
                    </AlertDialogHeader>
                    <div className="flex gap-2 justify-end">
                        <AlertDialogCancel>Cancel</AlertDialogCancel>
                        <Button variant="destructive" onClick={handleConfirmDelete}>Delete</Button>
                    </div>
                </AlertDialogContent>
            </AlertDialog>
            <div className="pb-16"/>

            
            {/* The Edit Dialog is now handled in MainDialogs.tsx */}
        </div>
    );
};
