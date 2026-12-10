# Tasks

Every role lists tasks for a date range (default: the last 30 days) with three counters, All, Pending and Completed,
and the groups Today, Tomorrow and Upcoming 7 Days, and can add a task. What a user sees is limited by the server:
Sales and Estimations users see only tasks assigned to them; Admin sees every task. The Calendar shows tasks by day.

Last walked (walk_tasks.py): 2026-12-10 UTC at 999f7c760, passed.

## Sub-features

- `counters` the sidebar `Tasks` opens the list for the last 30 days (`?from=<today-30>&to=<today>`). All = the
  user's tasks with a start date in the range; Pending = those with status `Scheduled`; Completed = those with status
  `Completed`.
- `pending-label` the `Pending` counter counts status `Scheduled` only; tasks with status `Pending` (and
  `Incomplete`) are in All but in neither Pending nor Completed.
- `roles` Admin's counters cover every task; Sales and Estimations users' cover only their own (`assigned_sales`).
- `calendar` the `Calendar` button on Home opens `Calendar Tasks`, a month view of the user's tasks.

## How to get to it (user POV)

- The sidebar entry `Tasks` (every role).
- Home's header button `Calendar` for the calendar.
- A task opens its page (`/tasks/task?id=<name>`); the variants `/tasks/all`, `/tasks/pending`, `/tasks/completed`
  list one counter's tasks. Not mapped yet.

## Driving it with drive.py

Preconditions: as in [login-and-roles](./login-and-roles.md). Read the range from the URL (`from`, `to`) and count
the same tasks on the walk site as that user. Walked by `bin/walk_tasks.py`.

## Gotchas

- The counters are big numbers above the labels `All`, `Pending`, `Completed`; read the number in the same card.
- The qa Estimations logins have no tasks; their counters are 0.
