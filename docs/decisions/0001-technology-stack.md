# 0001: Technology stack

Status: Accepted (2026-12-10)

## Decision
Python, Django, SQLite initially with PostgreSQL later, HTML/CSS/JavaScript, Git.

## Context
Commercial multi-SACCO system for Uganda. The development machine has 4 GB RAM.

## Consequences
- Code stays database-portable so the move to PostgreSQL is a configuration change.
- Any change to this stack needs a new decision record approved by the project owner.