"""The CRM's people, in one place.

Server code and the CRM's screens read people (who someone is, their CRM role, lists of people by role) only
through this module; the screens through `get_crm_people` / `get_crm_person` (crm/src/hooks/useCrmPeople.ts).

The CRM runs on Stack's site (plan step 2.4; its own site retired in the company merge's release B). People live in
Stack's "Nirmaan Users" and the CRM role in `crm_profile`. A Stack Admin or Software Developer counts as the CRM's
Admin (`roles.ADMIN_PROFILE`): the CRM trusts Stack's Admin. CRM people hold no Stack role, so they may not read
Nirmaan Users themselves; these functions read it for them and return only CRM people and only the fields below,
never the rest of a Stack person's record.

Rows name the role `nirmaan_role_name` (`ROLE_FIELD`), the name the CRM always used, so callers and screens need no
change.
Setting someone's CRM role (My Team: Add New CRM User, Edit designation) goes through `set_crm_role`.
"""

import frappe
from nirmaan_crm.companies import COMPANY_DOCTYPE
from frappe import _

from nirmaan_crm.roles import ADMIN_PROFILE, is_admin

STACK_PEOPLE_DOCTYPE = "Nirmaan Users"  # Stack's people table
ROLE_FIELD = "nirmaan_role_name"  # the role's name in rows and filters
STACK_ROLE_FIELD = "crm_profile"

#: The CRM records' person fields that hold a plain email (not a link to the login), as (doctype, field). A rename of a
#: login on Stack's site moves them to the new address (`on_login_rename`, B10); Frappe's rename updates only links,
#: `owner` and `modified_by`. A new plain-email person field belongs here (test_people_rename checks the list).
#: A company's salesperson lives on Stack's Customers since the company merge (merge plan decision 35); it stays plain
#: text while the link to users is postponed (decision 11).
PERSON_EMAIL_FIELDS = (
    ("CRM BOQ", "assigned_sales"),
    ("CRM BOQ", "assigned_estimations"),
    (COMPANY_DOCTYPE, "assigned_sales"),
    ("CRM Contacts", "assigned_sales"),
    ("CRM Task", "assigned_sales"),
)

#: The fields a CRM person's row may carry on Stack's site.
PERSON_FIELDS = ("name", "email", "first_name", "last_name", "full_name", "mobile_no", "has_company", ROLE_FIELD)


def people_doctype() -> str:
    """Stack's people table. Kept for the patch remove_system_manager_from_estimations, which calls it."""
    return STACK_PEOPLE_DOCTYPE


# --------------------------------------------------------------------------------------------- roles of people
def _stack_crm_role(role_profile: str | None, crm_profile: str | None) -> str | None:
    """A person's CRM role on Stack's site: their CRM Role, or the CRM's Admin for a Stack Admin or developer."""
    if crm_profile:
        return crm_profile
    from nirmaan_stack.services.role_profiles import is_admin_profile, is_developer_profile

    if is_admin_profile(role_profile) or is_developer_profile(role_profile):
        return ADMIN_PROFILE
    return None


def get_crm_role(user: str, *, missing_ok: bool = False) -> str | None:
    """The CRM role of `user`.

    By default a person with no record raises DoesNotExistError, as the record-ownership checks always
    did (they loaded the whole record). With `missing_ok=True` it returns None instead, as the reports did.
    """
    row = frappe.db.get_value(STACK_PEOPLE_DOCTYPE, user, ["role_profile", STACK_ROLE_FIELD])
    if not row:
        if missing_ok:
            return None
        raise frappe.DoesNotExistError(_("{0} {1} not found").format(STACK_PEOPLE_DOCTYPE, user))
    return _stack_crm_role(*row)


def crm_role_for_login(user_doc) -> str | None:
    """The CRM role the role service gives a login, read during the login's own save.

    On Stack's site the Admin part comes from the login's Stack role as it is in THIS save (a new Admin, or one just
    made Admin, before Stack has copied the role onto the Nirmaan Users record); the CRM Role from Nirmaan Users.
    """
    crm_profile = frappe.db.get_value(STACK_PEOPLE_DOCTYPE, user_doc.name, STACK_ROLE_FIELD)
    return _stack_crm_role(user_doc.role_profile_name, crm_profile)


def has_crm_access(user: str) -> bool:
    """May `user` use the CRM: they have a CRM role, or are Admin (plan step 2.6, the /crm door)."""
    return bool(get_crm_role(user, missing_ok=True)) or is_admin(user)


def is_crm_member(user: str) -> bool:
    """True when `user` has a record in the people table."""
    return bool(frappe.db.exists(people_doctype(), user))


# ------------------------------------------------------------------------------------------- lists of people
def _stack_people() -> list[dict]:
    """Every CRM person on Stack's site, as rows of `PERSON_FIELDS`."""
    rows = frappe.get_all(
        STACK_PEOPLE_DOCTYPE,
        filters={"is_crm_user": 1},
        fields=["name", "email", "first_name", "last_name", "full_name", "mobile_no", "has_company",
                "role_profile", STACK_ROLE_FIELD],
    )
    people = []
    for r in rows:
        person = {f: r.get(f) for f in PERSON_FIELDS if f != ROLE_FIELD}
        person[ROLE_FIELD] = _stack_crm_role(r.role_profile, r.get(STACK_ROLE_FIELD))
        people.append(person)
    return people


def _conditions(filters) -> list[tuple]:
    """Filters as (field, operator, value): a dict {field: value} or {field: [op, value]}, or a list of
    [field, op, value] / [doctype, field, op, value]."""
    if not filters:
        return []
    if isinstance(filters, str):
        filters = frappe.parse_json(filters)
    if isinstance(filters, dict):
        items = []
        for field, value in filters.items():
            if isinstance(value, (list, tuple)) and len(value) == 2 and isinstance(value[0], str):
                items.append((field, value[0], value[1]))
            else:
                items.append((field, "=", value))
        return items
    return [tuple(f[-3:]) for f in filters]


def _matches(person: dict, field: str, op: str, value) -> bool:
    if field not in PERSON_FIELDS:
        frappe.throw(_("People cannot be filtered on {0}.").format(field))
    have, op = person.get(field), (op or "=").strip().lower()
    if op == "=":
        return have == value
    if op == "!=":
        return have != value
    if op in ("in", "not in"):
        values = value.split(",") if isinstance(value, str) else list(value or [])
        return (have in values) == (op == "in")
    frappe.throw(_("People cannot be filtered with {0}.").format(op))


def stack_people(fields=None, filters=None, order_by=None, limit=None) -> list[dict]:
    """CRM people on Stack's site, filtered, sorted and cut like `frappe.get_list` would."""
    if isinstance(fields, str):
        fields = frappe.parse_json(fields) if fields.startswith("[") else [fields]
    wanted = list(PERSON_FIELDS) if not fields or "*" in fields else list(fields)
    unknown = [f for f in wanted if f not in PERSON_FIELDS]
    if unknown:
        frappe.throw(_("People do not have the field(s) {0}.").format(", ".join(unknown)))
    people = [p for p in _stack_people() if all(_matches(p, *c) for c in _conditions(filters))]
    if order_by:
        field, _sep, direction = order_by.strip().partition(" ")
        field = field.split(".")[-1].strip("`\"")
        people.sort(key=lambda p: (p.get(field) or "").lower() if isinstance(p.get(field), str) else p.get(field) or "",
                    reverse=direction.strip().lower() == "desc")
    limit = int(limit or 0)  # from the screens it arrives as text; 0 means no limit, as in frappe.get_list
    if limit > 0:
        people = people[:limit]
    return [frappe._dict({f: p.get(f) for f in wanted}) for p in people]


def list_crm_people(**kwargs):
    """Lists of people for server code: the CRM people from Nirmaan Users (callers check access first).

    Filter on the role with `ROLE_FIELD`, e.g. `filters={ROLE_FIELD: "CRM Sales User Profile"}`.
    """
    limit = kwargs.get("limit", kwargs.get("limit_page_length"))
    return stack_people(kwargs.get("fields"), kwargs.get("filters"), kwargs.get("order_by"), limit)


# ------------------------------------------------------------------------------------------ for the screens
def _assert_crm_access() -> None:
    if not has_crm_access(frappe.session.user):
        frappe.throw(_("You do not have access to the CRM."), frappe.PermissionError)


@frappe.whitelist()
def get_crm_people(fields=None, filters=None, order_by=None, limit=None):
    """People for the CRM's screens (`useCrmPeople`): CRM people only, for a person with CRM access."""
    _assert_crm_access()
    return stack_people(fields, filters, order_by, limit)


@frappe.whitelist()
def get_crm_person(name: str):
    """One person's record for the CRM's screens (`useCrmPerson`): the signed-in person, or a member on My Team."""
    if name != frappe.session.user:
        _assert_crm_access()
    if not frappe.db.exists(STACK_PEOPLE_DOCTYPE, name):
        raise frappe.DoesNotExistError(_("{0} {1} not found").format(STACK_PEOPLE_DOCTYPE, name))
    row = frappe.db.get_value(STACK_PEOPLE_DOCTYPE, name,
                              [f for f in PERSON_FIELDS if f != ROLE_FIELD] + ["role_profile", STACK_ROLE_FIELD],
                              as_dict=True)
    person = {f: row.get(f) for f in PERSON_FIELDS if f != ROLE_FIELD}
    person[ROLE_FIELD] = _stack_crm_role(row.role_profile, row.get(STACK_ROLE_FIELD))
    return person


# --------------------------------------------------------------------------------------- setting a CRM role
def crm_member_for(email: str, *, create: bool = False):
    """The person's people record, found by email; a new unsaved one when `create` is set; else None.
    On Stack's site the record of a new person is made by Stack when their login is created (`set_crm_role`)."""
    doctype = people_doctype()
    name = frappe.db.exists(doctype, {"email": email})
    if name:
        return frappe.get_doc(doctype, name)
    if create:
        return frappe.new_doc(doctype)
    return None


def set_crm_role(user_doc, crm_profile: str, crm_member=None) -> None:
    """Set a person's CRM role, then save their login (`user_doc`, new or existing).

    Callers set any other fields (name, mobile) on both records before calling; both are saved here.

    The login's role profile is the person's STACK role and is never written. A new login is saved
    first (Stack creates its Nirmaan Users record), then the CRM Role is set on that record, then the login is
    saved again so the role service gives the CRM roles. Stack's Admin is the only CRM Admin: the CRM's Admin
    profile is never given as a CRM Role there.
    """
    if crm_profile == ADMIN_PROFILE:
        frappe.throw(_("On Stack's site, a CRM Admin is a Stack Admin: give the Admin role in Stack's Users screen."))
    _save(user_doc)  # a new login: Stack's after_insert makes the Nirmaan Users record
    # Loaded fresh: saving the login made Stack update the record (names, mobile), so any copy loaded before is
    # out of date and Frappe would refuse to save it. Stack copied the names and mobile from the login.
    member = frappe.get_doc(STACK_PEOPLE_DOCTYPE, user_doc.name)
    member.set(STACK_ROLE_FIELD, crm_profile)
    _save(member)
    frappe.get_doc("User", user_doc.name).save(ignore_permissions=True)  # the role service now sees the CRM Role


def _save(doc) -> None:
    if doc.is_new():
        doc.insert(ignore_permissions=True)
    else:
        doc.save(ignore_permissions=True)


# ------------------------------------------------------------------------------------------- renaming a login
def on_login_rename(doc, method=None, old_name=None, new_name=None, merge=False):
    """User `after_rename` (B10, 17 Dec 2026): move the CRM's plain-email person fields (`PERSON_EMAIL_FIELDS`) from
    the old address to the new one, so a person renamed with Stack's "Rename email" keeps their CRM work.

    A direct update on purpose: only the email text changes, the CRM has no hook on these fields, and a save per
    record would rewrite thousands of records' `modified`. Frappe's rename already moved links, `owner` and
    `modified_by` before this runs."""
    if not old_name or not new_name or old_name == new_name:
        return
    for doctype, field in PERSON_EMAIL_FIELDS:
        frappe.db.sql(
            f'UPDATE "tab{doctype}" SET "{field}" = %s WHERE lower("{field}") = lower(%s)',
            (new_name, old_name),
        )
