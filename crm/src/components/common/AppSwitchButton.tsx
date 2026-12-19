import { ArrowLeftRight } from "lucide-react";
import { useFrappeGetCall } from "frappe-react-sdk";

import { Button } from "@/components/ui/button";
import { onStackSite } from "@/auth/crmSite";

const STACK_HOME = "/frontend";

/**
 * Top bar: for a person who uses both the CRM and Stack, a one-click move to Stack (plan step 5.4). Only on Stack's
 * site, where both apps share one sign-in, so this is a plain page change. Stack says whether the person uses Stack
 * (`nirmaan_stack.api.app_access.get_my_access`); on the CRM's own site that call does not exist and is never made.
 */
export function AppSwitchButton() {
  const { data } = useFrappeGetCall<{ message: { is_stack_user: 0 | 1 } }>(
    "nirmaan_stack.api.app_access.get_my_access",
    undefined,
    onStackSite ? "crm-my-app-access" : null,
  );
  if (!onStackSite || data?.message?.is_stack_user !== 1) return null;
  return (
    <Button asChild variant="outline" size="sm" className="h-8 gap-1.5">
      <a href={STACK_HOME} title="Open Nirmaan Stack">
        <ArrowLeftRight className="h-3.5 w-3.5" aria-hidden />
        <span>Switch to Stack</span>
      </a>
    </Button>
  );
}
