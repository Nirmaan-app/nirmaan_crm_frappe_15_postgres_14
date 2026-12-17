/**
 * The keys the CRM keeps in the browser's local storage (useCurrentUser.ts). After the merge the CRM and Stack
 * share one web address, so they share local storage: the CRM's sign-out removes only these, never Stack's saved
 * drafts and settings (plan step 2.7). Add a key here when the CRM starts storing a new one.
 */
export const CRM_STORAGE_KEYS = ["userId", "role", "has_company", "fullName", "mobileNO"] as const;

export function clearCrmStorage(): void {
  for (const key of CRM_STORAGE_KEYS) localStorage.removeItem(key);
}
