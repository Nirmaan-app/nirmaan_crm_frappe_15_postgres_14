# Story fit (before run 20261212-200542)

| Story | Fit | Passed | Failing | Open gaps |
|---|---|---|---|---|
| US-AUTH-01 | fits | 9/9 |  |  |
| US-AUTH-02 | fits_with_gaps | 19/19 |  | RBAC-ROUTE-019: The guard reads the role before it is stored, so the very first page after login can let a Sales user into an Admin page. |
| US-AUTH-03 | fits_with_gaps | 12/12 |  | SEC-ROLE-003: The task filter fails open: an empty CRM role field shows every task. | SEC-SYS-001: Estimations profiles carry System Manager and can read system tables. |
| US-AUTH-04 | fits | 3/3 |  |  |
| US-COMP-01 | fits | 11/11 |  |  |
| US-COMP-02 | fits | 10/10 |  |  |
| US-COMP-03 | fits | 17/17 |  |  |
| US-COMP-04 | fits_with_gaps | 4/4 |  | API-REC-003: Any role (even Sales and Estimations) can edit any company, including its salesperson. |
| US-COMP-05 | fits | 4/4 |  |  |
| US-COMP-06 | fits | 1/1 |  |  |
| US-CONT-01 | fits | 8/8 |  |  |
| US-CONT-02 | fits | 6/6 |  |  |
| US-CONT-03 | fits | 6/6 |  |  |
| US-BOQ-01 | fits_with_gaps | 15/15 |  | API-REC-001: The 'own projects only' rule applies to lists; a Sales user can still open another person's project by its name. |
| US-BOQ-02 | fits | 13/13 |  |  |
| US-BOQ-03 | fits_with_gaps | 19/19 |  | RULE-NEWBOQ-003: Re-using an existing project name is not caught by the form; the user gets a generic error instead of 'Duplicate BOQ'. |
| US-BOQ-04 | fits_with_gaps | 9/9 |  | RULE-BOQ-014: Choosing 'No, keep as is' after changing the deadline discards the whole edit (confirmed in the UI). | FEAT-BOQ-005: Choosing 'No, keep as is' discards the whole save instead of saving without cascading. |
| US-BOQ-05 | fits_with_gaps | 21/21 |  | RULE-BOQ-005: Once Won/Lost/Hold/Dropped/Negotiation, the UI offers no way back to an automatic status. | RULE-BOQ-006: Confirm without a status gives no message at all. |
| US-BOQ-06 | fits_with_gaps | 7/7 |  | RULE-REM-001: An empty Title shows 'Remark content cannot be empty.' (wrong field named). |
| US-EST-01 | fits | 10/10 |  |  |
| US-EST-02 | fits_with_gaps | 27/27 |  | RULE-EST-004: Submitting a BOQ row silently clears its deadline and sub-status. |
| US-EST-03 | fits | 11/11 |  |  |
| US-EST-04 | fits | 12/12 |  |  |
| US-EST-06 | fits | 17/17 |  |  |
| US-HOME-01 | fits | 8/8 |  |  |
| US-HOME-02 | fits_with_gaps | 15/15 |  | API-CALL-008: Performance and exception APIs have no role check; any CRM role can call them. |
| US-HOME-03 | fits | 9/9 |  |  |
| US-HOME-04 | fits | 6/6 |  |  |
| US-TASK-01 | fits | 15/15 |  |  |
| US-TASK-02 | fits | 19/19 |  |  |
| US-TASK-03 | fits_with_gaps | 19/19 |  | RULE-TASK-004: A 'Pending' task shows no actions on its page, while Home lists it with an Update button. | STATE-TASK-001: The server accepts any status move (e.g. re-opening a Completed task); only the screens restrict it. | API-REC-002: A Sales user can edit another salesperson's task by its id. |
| US-TASK-04 | fits | 13/13 |  |  |
| US-TASK-05 | fits_with_gaps | 2/2 |  | INT-TASK-001: A meeting created already Completed does not update the last meeting date. |
| US-TASK-06 | fits | 4/4 |  |  |
| US-TASK-07 | fits | 4/4 |  |  |
| US-TEAM-01 | fits | 11/11 |  |  |
| US-TEAM-02 | fits | 5/5 |  |  |
| US-TEAM-03 | fits | 6/6 |  |  |
| US-TEAM-04 | fits | 16/16 |  |  |
| US-TEAM-05 | fits_with_gaps | 15/15 |  | API-CALL-004: Estimations users can call the member-update API and promote anyone, including themselves. | SEC-ROLE-001: Sales can write their own CRM role field directly through the API. | SEC-ROLE-002: Sales can change another person's CRM role field. | SEC-ROLE-004: Sales can delete another person's CRM people row. |
| US-SRCH-01 | fits_with_gaps | 10/10 |  | SEC-SEARCH-001: The server trusts the role the browser sends; a Sales user can claim Admin and search everyone's companies and contacts. |
| US-REP-01 | fits_with_gaps | 18/18 |  | SEC-ROLE-001: The report's role check reads the CRM role field, which Sales can overwrite. |
| US-REP-02 | fits | 10/10 |  |  |
| US-INT-01 | fits | 2/2 |  |  |
| US-INT-02 | fits | 2/2 |  |  |
| US-INT-03 | fits | 1/1 |  |  |
