
## Final review additions
- AuditEvent severity: INFO for ordinary successful events, WARNING for failed logins, lockouts and suspicious activity, HIGH for emergency access, privileged access and serious security events. Every emergency access record is HIGH.
- AuditEvent severity: INFO for ordinary successful events, WARNING for failed logins, lockouts and suspicious activity, HIGH for emergency access, privileged access and serious security events. Every emergency access record is HIGH.
- Sacco.contact_email is required and every change to it is audited as SACCO_UPDATED.
- Delivery of each emergency notification is recorded as an audit event, EMERGENCY_NOTIFICATION_SENT or EMERGENCY_NOTIFICATION_FAILED, so delivery failures can be detected.
