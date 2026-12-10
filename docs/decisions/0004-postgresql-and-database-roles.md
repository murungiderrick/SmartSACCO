# ADR 0004: PostgreSQL and Database Roles

## Status
Accepted

## Context
SmartSACCO is a multi-SACCO financial management system. It requires reliable transactions, strong data isolation, controlled database access and protection of financial audit records.

SQLite is not suitable as the target database for this project. PostgreSQL will be used from Phase 1.

## Decision

### 1. Database
- PostgreSQL is the primary database from Phase 1.
- Development, testing and production must use PostgreSQL.
- No automatic SQLite fallback is permitted.
- Database configuration must come from environment variables.

### 2. Database roles

Three separate roles will be used:

**smartsacco_owner**
- Owns the application database tables and schemas.
- Performs schema migrations.
- Must not be used by the running application.

**smartsacco_app**
- Used by the running Django application.
- Must not own database tables.
- Receives only the minimum permissions required to operate.
- Must not have permission to alter schemas or run migrations.
- Must not have permission to update, delete or truncate AuditEvent records.

**Development database role**
- Used only for development and test database administration.
- Must not be used as the production application account.

### 3. AuditEvent protection
- AuditEvent records are append-only.
- Database-level protections must prevent UPDATE, DELETE and TRUNCATE operations.
- The runtime role receives INSERT and SELECT permissions only.
- Django model and admin interfaces must also prevent modification and deletion.
- Database permissions must be tested using the actual runtime role.

### 4. Credentials and configuration
- Database credentials must be stored in environment variables.
- The owner, runtime and development credentials must be separate.
- Secrets must never be committed to Git.
- The `.env` file must be excluded through `.gitignore`.
- A safe `.env.example` may document required variable names without real credentials.

### 5. Migrations
- Only the owner role may execute schema migrations.
- Migrations must be reviewed and tested before application.
- Custom User model and core tenancy models must be established before the first migration.

### 6. Verification
Before production:
- Verify runtime permissions against PostgreSQL.
- Verify the runtime role cannot alter tables or execute migrations.
- Verify AuditEvent cannot be updated, deleted or truncated by the runtime role.
- Test transaction rollback and database integrity.
- Test backup restoration.
- Test the application using the runtime role rather than the owner role.

## Consequences

This separation reduces the impact of compromised application credentials and protects critical audit records.

It introduces additional database setup and permission-management work, but that complexity is justified for a financial system.

## Future consideration
Database connection pooling, monitoring, replication, backup automation and capacity planning will be addressed as the system approaches production and grows.