import { useFrappeGetDoc, useFrappeGetDocList } from "frappe-react-sdk";

/**
 * The CRM's people, in one place.
 *
 * Screens load people (the signed-in person, one member, or lists of people by role) only through these
 * hooks. Today the table is "CRM Users" and the role is stored in `nirmaan_role_name`. When the CRM moves
 * onto Stack's site, people move to Stack's "Nirmaan Users" and the role to `crm_profile` (plan step B2):
 * that switch is made here, and rows keep exposing the role as `nirmaan_role_name` so screens need no change.
 * The server has the same in `nirmaan_crm/people.py`.
 *
 * Filter and request the role with `ROLE_FIELD`. The hooks take the same arguments, cache keys and options
 * as the frappe-react-sdk hooks they wrap, so caching and refreshing behave exactly as before.
 */
export const PEOPLE_DOCTYPE = "CRM Users";
export const ROLE_FIELD = "nirmaan_role_name";

// The wrapped hooks' own parameter types, for a given record type T.
type ListParams<T> = Parameters<typeof useFrappeGetDocList<T>>;
type DocParams<T> = Parameters<typeof useFrappeGetDoc<T>>;

/** A list of people, e.g. everyone with a given CRM role. */
export const useCrmPeople = <T = any,>(args?: ListParams<T>[1], swrKey?: ListParams<T>[2], options?: ListParams<T>[3]) =>
    useFrappeGetDocList<T>(PEOPLE_DOCTYPE, args, swrKey, options);

/** One person's full record, by their id (their email). */
export const useCrmPerson = <T = any,>(name?: DocParams<T>[1], swrKey?: DocParams<T>[2], options?: DocParams<T>[3]) =>
    useFrappeGetDoc<T>(PEOPLE_DOCTYPE, name, swrKey, options);
