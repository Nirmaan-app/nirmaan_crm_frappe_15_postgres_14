import { useFrappeGetCall, useFrappeGetDocList } from "frappe-react-sdk";

/**
 * The CRM's people, in one place.
 *
 * Screens load people (the signed-in person, one member, or lists of people by role) only through these hooks,
 * which ask the server (`nirmaan_crm/people.py`: `get_crm_people`, `get_crm_person`). The server decides where
 * people live (plan step 2.4): the CRM's "CRM Users" on its own site, Stack's "Nirmaan Users" on Stack's site,
 * where CRM people may not read that table themselves. Rows always name the role `nirmaan_role_name`
 * (`ROLE_FIELD`), and a Stack Admin comes back with the CRM's Admin profile, so screens need no change.
 *
 * The hooks take the same arguments as the frappe-react-sdk list hook (fields, filters on the role or email,
 * orderBy, limit) and return the rows as `data`, as before.
 */
export const ROLE_FIELD = "nirmaan_role_name";

const PEOPLE_METHOD = "nirmaan_crm.people.get_crm_people";
const PERSON_METHOD = "nirmaan_crm.people.get_crm_person";

// The list hook's own argument types, for a given record type T.
type ListParams<T> = Parameters<typeof useFrappeGetDocList<T>>;
type CallOptions = Parameters<typeof useFrappeGetCall>[3];

/** A list of people, e.g. everyone with a given CRM role. */
export const useCrmPeople = <T = any,>(args?: ListParams<T>[1], swrKey?: ListParams<T>[2], options?: CallOptions) => {
    const params = {
        fields: args?.fields ? JSON.stringify(args.fields) : undefined,
        filters: args?.filters ? JSON.stringify(args.filters) : undefined,
        order_by: args?.orderBy ? `${String(args.orderBy.field)} ${args.orderBy.order ?? "asc"}` : undefined,
        limit: args?.limit,
    };
    const response = useFrappeGetCall<{ message: T[] }>(PEOPLE_METHOD, params, swrKey ?? undefined, options);
    return { ...response, data: response.data?.message };
};

/** One person's record, by their id (their email). Nothing is fetched while `name` is empty. */
export const useCrmPerson = <T = any,>(name?: string | null, swrKey?: string, options?: CallOptions) => {
    const response = useFrappeGetCall<{ message: T }>(
        PERSON_METHOD,
        { name },
        name ? (swrKey ?? `crm-person-${name}`) : null,
        options,
    );
    return { ...response, data: response.data?.message };
};
