# 0005: One active SACCO Admin per SACCO

Status: Accepted (2026-12-15).

Database enforcement: migration tenancy 0004 (commit 4cb5d37), applied to the development database on 2026-12-15.

## Decision
| Question | Decision |
| --- | --- |
| Active SACCO Admins per SACCO | At most one at any time |
| Other roles | Not limited by this rule |
| Other administrator accounts | A SACCO may hold other admin memberships that are suspended or terminated; only one may be active |
| Same person in several SACCOs | Allowed; the rule applies per SACCO |
| Enforcement | Partial unique index tenancy_membership_one_active_admin_per_sacco on tenancy_membership(sacco_id) where role is sacco_admin and status is active |

## Reasons
- Clear accountability: one person holds the primary administrator role.
- Simpler permission management.
- Fewer conflicting administrative actions.
- Easier audit trails and responsibility tracking.

## Handover (requirement for the future "change administrator" feature)
Everything below happens in one database transaction:
1. Lock the SACCO row.
2. Suspend or terminate the current administrator's membership.
3. Create or promote the replacement as the active SACCO Admin.
4. Write the handover to the audit trail (not built yet).

The handover is atomic. If creating the replacement fails for any reason, the suspension in step 2 is rolled back and the current administrator stays active, so a failed handover never leaves a SACCO without its administrator.

The database already rejects step 3 while the previous administrator is still active, so the order cannot be skipped; this is covered by tests in tenancy/test_membership_constraints.py. The handover feature itself is not built or tested yet.

## Consequences
- The application checks the rule first to give clear messages; the database is the final guard and also blocks changes that skip application code (bulk updates, role changes, raw SQL).
- Migration 0004 stops with an error if any SACCO already has more than one active SACCO Admin. It never deletes or suspends memberships by itself; such cases are resolved by hand.
- There is no screen yet to suspend an administrator or hand over to a new one. A "change administrator" feature is needed.
- The database does not stop a platform administrator account from being given a membership. This is enforced in service code and tests, and can be hardened later.