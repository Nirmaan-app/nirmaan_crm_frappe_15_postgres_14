/**
 * The CRM's Admin, in one place.
 *
 * Every screen asks "is the signed-in person an Admin?" through `isAdminRole`, and every screen that
 * names the Admin profile uses `ADMIN_PROFILE`. Today an Admin is someone whose stored CRM role is the
 * "Nirmaan Admin User Profile". When the CRM moves onto Stack's site, Admin becomes Stack's Admin
 * profile (plan step B2): that switch is made here and in `useCurrentUser`, not in each screen.
 * The server has the same helper in `nirmaan_crm/roles.py`.
 */
export const ADMIN_PROFILE = "Nirmaan Admin User Profile";
export const ADMIN_ROLE = "Nirmaan Admin User";

/** Is the signed-in person an Admin? `role` is the stored CRM role (`useCurrentUser().role` or localStorage "role"). */
export const isAdminRole = (role: string | null | undefined): boolean => role === ADMIN_PROFILE;

/**
 * Checks if the current user has a specific role.
 * Relies on the frappe.boot object injected by Frappe.
 */
const hasRole = (role: string): boolean => {
    // In development, you might need to mock this if not running through Frappe's renderer
    if (import.meta.env.DEV && !(window as any).frappe) {
        // Example mock for development
        // return role === 'Standard User';
        return true; // Or grant all roles for easy dev
    }
    // @ts-ignore
    return (window?.frappe?.boot?.user?.roles ?? []).includes(role);
};

export const isSalesUser = () => hasRole('CRM Sales User');
export const isEstimationsUser = () => hasRole('CRM Estimations User');
export const isAdminUser = () => hasRole(ADMIN_ROLE);
