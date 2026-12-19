import { useEffect } from "react";

/**
 * Which site the CRM runs on (plan step 2.6). On Stack's site one sign-in serves both apps, so the CRM's own
 * sign-in and forgot-password screens are replaced by Stack's. The server's door (`www/crm.py`) handles every
 * page load; this covers the moves the app makes by itself, such as opening its sign-in route after sign-out.
 * The page sets `window.crm_on_stack` (index.html); the dev server leaves the template text there, which reads
 * as "not on Stack's site".
 */
export const onStackSite: boolean = (window as unknown as { crm_on_stack?: boolean }).crm_on_stack === true;

export const STACK_LOGIN = "/frontend/login";

/** Stands in for the CRM's sign-in screens on Stack's site: a full page load to Stack's sign-in. */
export function StackLoginRedirect() {
  useEffect(() => {
    window.location.replace(STACK_LOGIN);
  }, []);
  return null;
}
