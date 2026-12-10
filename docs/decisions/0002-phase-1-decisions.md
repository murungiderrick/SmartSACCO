# 0002: Phase 1 decisions (tenancy, staff accounts, audit)

Status: Accepted in principle (2026-12-10). Database design pending approval.

## Decisions
| Question | Decision |
| --- | --- |
| Custom Django user model | Yes, from day one |
| Users per SACCO | One SACCO per staff account initially; design must allow multi-SACCO staff later without rebuilding authentication |
| Roles | Six fixed roles: SACCO Admin, Manager/Approver, Loan Officer, Teller, Accountant, Auditor; enforced on the backend, not only in the interface |
| Branches | Phase 2; avoid choices that make them hard to add |
| Login | Email and password, Django password hashing, account lockout, session inactivity timeout |

## Additional requirements
- Audit records are protected against modification, including by SACCO administrators.
- Cross-SACCO access is tested through every HTTP endpoint (and any future API), not only the interface.
- Every financial operation must be traceable to an authenticated staff member.

## Rule
No module code until these decisions are recorded and the Phase 1 database design is approved.