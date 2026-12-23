# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Quick Reference

| Documentation | When to Read |
|---------------|--------------|
| [context/doctypes.md](context/doctypes.md) | Working with DocType fields and relationships |
| [context/apis.md](context/apis.md) | Adding/modifying API endpoints |
| [context/patterns.md](context/patterns.md) | Code conventions and patterns |
| [context/workflows.md](context/workflows.md) | Doc events, permissions, BOQ pipeline, task lifecycle |
| [context/integrations.md](context/integrations.md) | Frontend-backend communication, REST hooks, real-time |
| [crm/CLAUDE.md](../crm/CLAUDE.md) | Frontend architecture and React patterns |
| [crm/.claude/context/](../crm/.claude/context/_index.md) | Frontend context files (hooks, roles) |

## Project Overview

Nirmaan CRM is a hybrid Frappe/ERPNext + React SPA application for managing offline leads. It combines a Python backend (Frappe framework) with a modern React frontend built with Vite, TypeScript, and Tailwind CSS.

## Development Commands

```bash
# Frontend (from crm/ directory)
yarn dev             # Vite dev server on port 8081
yarn build           # Production build to nirmaan_crm/public/crm/
yarn preview         # Preview production build

# Backend (via Frappe Bench from bench directory)
bench start          # Start development server
bench --site <site> migrate   # Run migrations
bench --site <site> console   # Python REPL with Frappe context
```

## Architecture

### Dual-Stack Structure

```
nirmaan_crm/
├── crm/                    # React SPA (Vite + TypeScript)
│   └── src/
│       ├── pages/          # Route components (BOQS, Companies, Contacts, Tasks, etc.)
│       ├── components/ui/  # 37+ Radix UI-based components
│       ├── hooks/          # 19 custom React hooks
│       └── store/          # Zustand state management
│
└── nirmaan_crm/            # Frappe Python backend
    ├── nirmaan_crm/doctype/  # 9 DocTypes (core business entities)
    ├── api/                  # Custom REST endpoints
    ├── integrations/         # Event handlers & controllers
    └── patches/              # Database migrations
```

### Core DocTypes

| DocType | Purpose |
|---------|---------|
| Customers (Stack's) | Companies since the company merge: CUST-####, named by `sales_reference_name`; read through `nirmaan_crm/companies.py` / `useCompanies` |
| CRM Contacts | Contact persons linked to companies (incl. global `unknown@nirmaan.app` placeholder — see Unknown Contact Placeholder) |
| CRM BOQ | Project container with package-based estimation pipeline (UI: 'Projects') |
| CRM Project Estimation | Per-package estimation child of CRM BOQ (BOQ/BCS per package) |
| CRM BOQ Package | Master package list with lead auto-routing (managed via `/team/packages` UI; seed fixture removed Apr 2026) |
| CRM Task | Activities with date, status, task_profile |
| CRM Users | CRM profile extending Frappe User |
| CRM Note | Internal notes/comments |
| CRM Company Type | Classification fixture |

### Frontend Data Flow

- **frappe-react-sdk** for API calls to Frappe backend
- **Zustand** for client-side state management
- **React Hook Form + Zod** for form validation
- Custom hooks in `src/hooks/` abstract data fetching patterns

### Key Files

| File | Purpose |
|------|---------|
| `nirmaan_crm/hooks.py` | Frappe app config: doc events, permissions, fixtures |
| `nirmaan_crm/permissions.py` | Permission query conditions for Tasks/BOQs |
| `crm/vite.config.ts` | Build config with PWA, aliases, output path |
| `crm/tailwind.config.js` | Theme with CSS variable-based colors |

## API Patterns

### Backend (Python)

Whitelisted methods in `nirmaan_crm/api/`:
- `add_crm_user.py` - User profile creation
- `companies_list.py` - The companies table (paginated, filtered, sorted)
- `global_search.py` - Cross-doctype search
- `users/get_sales_performance.py` - Sales metrics
- `update_crm_member_profile.py` - Admin-only team member profile updates

DocType controllers handle lifecycle events via `hooks.py` doc_events.

### Frontend (TypeScript)

Use `frappe-react-sdk` hooks:
```typescript
import { useFrappeGetDocList, useFrappeCreateDoc } from 'frappe-react-sdk'
```

Path aliases configured: `@/*` → `./src/*`

## Permissions

Custom permission query conditions in `permissions.py`:
- `task_permission_query_conditions` - Filter tasks by assigned_sales
- `boq_permission_query_conditions` - Admin and Estimations see every BOQ (`roles.sees_all_crm_records`); Sales only their own (assigned_sales)

No CRM profile except Admin carries System Manager, and no CRM table grants it (B1, 2026-12-15): on Stack's site that
Frappe-wide role opened all of Stack to Estimations, and the CRM's tables to Stack's HR, PMO and others who carry it.
Use the CRM's own roles (`roles.py`), never `"System Manager" in frappe.get_roles()`. A project's status history is read
through `api/record_history.get_record_history` (Frappe's Version table is System Manager-only).

People are created and changed only by the CRM's own Add / Edit (`people.py`); on Stack's site by Stack's Users screen.

4 role profiles exist: Admin, Sales, Estimations User, Estimations Lead. The Lead profile shares backend roles with Estimations User but is differentiated by role-profile name string.

## Unknown Contact Placeholder

A CRM Task effectively needs a contact, but a company can exist with zero contacts. To let a task still be logged, a single **global placeholder contact** `unknown@nirmaan.app` (first name "Unknown", no company) is seeded via `patches/v0_0/seed_unknown_contact.py`. The shared id lives in `integrations/controllers/unknown_contact.py` (`UNKNOWN_CONTACT`), mirrored on the frontend by `crm/src/constants/unknownContact.ts` (`UNKNOWN_CONTACT_ID`).

Resolution is **manual/inline — there is no doc_events hook**: from the task update dialog the user either selects an existing company contact or creates a new one, which replaces the placeholder on that task (frontend `ResolveContactSection`). `CRM Contacts.before_insert` (`crm_contacts.py`) still stamps `assigned_sales = owner` for Sales-user creators; Admins pick `assigned_sales` in the resolve form.

## Database Migrations

Patches in `nirmaan_crm/patches/v0_0/` run in order specified by `patches.txt`.

Create new patches:
1. Add Python file in `patches/v0_0/`
2. Register in `patches.txt`: `nirmaan_crm.patches.v0_0.patch_name`

## Build & Deploy

Frontend builds to `nirmaan_crm/public/crm/`, served by Frappe at `/assets/nirmaan_crm/crm/`.

CI/CD via GitHub Actions builds Docker image on git tags, pushing to Google Artifact Registry.

## Changelog

Session insights and documentation updates are tracked in [CHANGELOG.md](CHANGELOG.md).
