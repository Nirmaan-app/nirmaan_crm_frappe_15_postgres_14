import { zodResolver } from "@hookform/resolvers/zod";
import { useFrappeUpdateDoc, useSWRConfig } from "frappe-react-sdk";
import { useForm } from "react-hook-form";
import * as z from "zod";

import { Button } from "@/components/ui/button";
import { Form, FormControl, FormField, FormItem, FormLabel, FormMessage } from "@/components/ui/form";
import { Input } from "@/components/ui/input";
import { companyNameSchema, tidyCompanyName } from "@/constants/nameValidation";
import { toast } from "@/hooks/use-toast";
import { COMPANIES_CACHE_KEY, COMPANY_DOCTYPE, companyCacheKey } from "@/hooks/useCompanies";
import { useDialogStore } from "@/store/dialogStore";
import { serverErrorMessage } from "@/utils/serverErrorMessage";

/**
 * Rename a company: changes the name Sales use (`sales_reference_name`), never the company's ID (CUST-####), so every
 * deal, task, contact and Stack record keeps pointing at it (company merge decisions 16 and 17). A rename to a name
 * another company in the same city already has is refused by the server's duplicate check.
 */
const renameCompanySchema = z.object({ newName: companyNameSchema });

type RenameCompanyFormValues = z.infer<typeof renameCompanySchema>;

interface RenameCompanyNameProps {
  companyId: string; // CUST-####: stays as it is
  currentName: string; // the name shown today
  onSuccess?: () => void;
}

export const RenameCompanyName = ({ companyId, currentName, onSuccess }: RenameCompanyNameProps) => {
  const { closeRenameCompanyNameDialog } = useDialogStore();
  const { mutate } = useSWRConfig();
  const { updateDoc, loading } = useFrappeUpdateDoc();

  const form = useForm<RenameCompanyFormValues>({
    resolver: zodResolver(renameCompanySchema),
    defaultValues: { newName: currentName },
  });

  const onSubmit = async ({ newName }: RenameCompanyFormValues) => {
    if (newName === tidyCompanyName(currentName)) {
      toast({ title: "No change", description: "The new name is the same as the current name." });
      onSuccess?.();
      return;
    }
    try {
      await updateDoc(COMPANY_DOCTYPE, companyId, { sales_reference_name: newName });
      await mutate(companyCacheKey(companyId)); // the company page
      // every list that names the company: companies, deals, contacts, tasks
      await mutate((key) => typeof key === "string" && [COMPANIES_CACHE_KEY, "all-companies", "all-boqs", "all-contacts", "all-tasks"]
        .some((prefix) => key.startsWith(prefix)));
      toast({ title: "Company renamed", description: `"${currentName}" is now "${newName}".`, variant: "success" });
      onSuccess?.();
    } catch (error) {
      toast({ title: "Could not rename the company", description: serverErrorMessage(error), variant: "destructive" });
    }
  };

  return (
    <Form {...form}>
      <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
        <p className="text-sm text-muted-foreground">
          Current name: <span className="font-medium text-gray-800 dark:text-gray-200">{currentName}</span>
        </p>
        <FormField
          control={form.control}
          name="newName"
          render={({ field }) => (
            <FormItem>
              <FormLabel>New name</FormLabel>
              <FormControl>
                <Input placeholder="e.g. Arka Turnkey" {...field} />
              </FormControl>
              <FormMessage />
            </FormItem>
          )}
        />
        <div className="flex justify-end gap-2">
          <Button type="button" variant="outline" onClick={closeRenameCompanyNameDialog} disabled={loading}>Cancel</Button>
          <Button type="submit" disabled={loading}>{loading ? "Renaming..." : "Rename"}</Button>
        </div>
      </form>
    </Form>
  );
};
