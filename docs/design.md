# System Design — User Payout Management System

## Overview

The User Payout Management System is a backend REST API that manages three lifecycle phases for affiliate sales earnings: advance payout, reconciliation, and withdrawal. It is built with Python (FastAPI + SQLAlchemy + SQLite) and follows a strict layered architecture.

---

## Architecture

```
Request
   ↓
API Layer (app/api/)        ← receives HTTP request, validates input via Pydantic schemas
   ↓
Service Layer (app/services/) ← all business logic lives here
   ↓
Model Layer (app/models/)   ← SQLAlchemy ORM definitions
   ↓
SQLite (payout.db)          ← persistent storage
```

### Layer Responsibilities

| Layer | Location | Responsibility |
|---|---|---|
| API | `app/api/` | HTTP routing, request validation, status codes |
| Service | `app/services/` | Business rules, balance mutations, idempotency |
| Models | `app/models/` | ORM table definitions |
| Schemas | `app/schemas/` | Pydantic request/response contracts |
| DB | `app/db/` | Engine, session factory, seed data |
| Core | `app/core/` | Custom exceptions mapped to HTTP status codes |

---

## Database Schema

### users
| Column | Type | Notes |
|---|---|---|
| id | String (UUID) | Primary key |
| username | String | Unique, used as user identifier in API |
| balance | Numeric(18,4) | Current net balance, can be negative (debt) |
| last_withdrawal_at | DateTime | Nullable — used for 24h cooldown check |
| created_at | DateTime | Auto-set on creation |

### sales
| Column | Type | Notes |
|---|---|---|
| id | String (UUID) | Primary key |
| user_id | String (FK → users.id) | Owner of the sale |
| earnings | Numeric(18,4) | Total commission earned on this sale |
| advance_paid | Numeric(18,4) | Amount already advanced (0 = not yet advanced) |
| status | Enum | `pending` / `approved` / `rejected` |
| created_at | DateTime | Auto-set on creation |

### withdrawals
| Column | Type | Notes |
|---|---|---|
| id | String (UUID) | Primary key |
| user_id | String (FK → users.id) | User who initiated the withdrawal |
| amount | Numeric(18,4) | Amount withdrawn |
| status | Enum | `pending` / `completed` / `failed` |
| created_at | DateTime | Auto-set on creation |

### Entity Relationships
- `User` has many `Sale` records (one-to-many)
- `User` has many `Withdrawal` records (one-to-many)

---

## Core Algorithms

### 1. Advance Payout (Idempotent)

```
FUNCTION run_advance_payout(user_id):
  1. Find user by username; 404 if not found
  2. Query: SELECT sales WHERE user_id = user.id
                           AND status = 'pending'
                           AND advance_paid = 0
  3. If no results → return { sales_processed: 0 }
  4. For each sale:
       advance = earnings × 0.10
       sale.advance_paid = advance
       user.balance += advance
  5. COMMIT
```

**Idempotency:** The `advance_paid = 0` filter acts as the guard. A second run finds zero eligible sales and exits immediately — no double-crediting possible.

---

### 2. Reconciliation

```
FUNCTION reconcile_sale(sale_id, status):
  1. Find sale by id; 404 if not found
  2. If sale.status != 'pending' → 409 Conflict
  3. If status == 'approved':
       final = earnings - advance_paid
       user.balance += final
  4. If status == 'rejected':
       user.balance -= advance_paid   ← may go negative (intentional debt)
  5. sale.status = status
  6. COMMIT
```

**Debt semantics:** Balance is never clamped. A negative balance is valid — it represents money owed back that will be offset against future credits.

---

### 3. Withdrawal with 24-hour Cooldown

```
FUNCTION initiate_withdrawal(user_id):
  1. Find user; 404 if not found
  2. If balance <= 0 → 400 Insufficient balance
  3. If last_withdrawal_at is set AND elapsed < 24h → 429 Cooldown active
  4. amount = user.balance
     user.balance = 0
     user.last_withdrawal_at = now()
  5. Create Withdrawal(amount, status='pending')
  6. COMMIT
```

---

### 4. Withdrawal Failure Recovery

```
FUNCTION fail_withdrawal(withdrawal_id):
  1. Find withdrawal; 404 if not found
  2. If status != 'pending' → 409 Conflict
  3. withdrawal.status = 'failed'
  4. user.balance += withdrawal.amount
  5. user.last_withdrawal_at = NULL   ← resets 24h cooldown
  6. COMMIT
```

Setting `last_withdrawal_at = NULL` means the next withdrawal attempt bypasses the cooldown check entirely — no special casing needed.

---

## API Contract

| Method | Path | Description | Success Code |
|---|---|---|---|
| GET | `/sales?user_id=` | List all sales for a user | 200 |
| POST | `/sales` | Create a pending sale | 201 |
| POST | `/payouts/advance` | Trigger advance payout job | 200 |
| POST | `/admin/reconcile` | Approve or reject a sale | 200 |
| GET | `/users/{user_id}/balance` | Get current balance | 200 |
| POST | `/withdrawals` | Initiate a withdrawal | 201 |
| POST | `/withdrawals/{id}/fail` | Simulate withdrawal failure | 200 |

### Error Responses

| Exception | HTTP Code | When |
|---|---|---|
| `NotFoundError` | 404 | User or sale not found |
| `ConflictError` | 409 | Sale already reconciled / withdrawal already failed |
| `InsufficientBalanceError` | 400 | Withdrawal with balance ≤ 0 |
| `WithdrawalCooldownError` | 429 | Withdrawal within 24h of last |
| Pydantic `ValidationError` | 422 | Invalid request body |

All error responses follow: `{ "detail": "human-readable message" }`

---

## Key Design Decisions

### `advance_paid > 0` as idempotency flag
Rather than adding a separate `has_received_advance` boolean column, the `advance_paid` field itself serves as the idempotency flag. The advance query filters `WHERE advance_paid = 0` — so any sale that has already been advanced simply won't appear in the results. Clean, no extra column needed.

### Balance as a single mutable column
`user.balance` is updated in-place on every service operation rather than being computed from a transaction log. This gives O(1) balance reads. Correctness is enforced by wrapping all mutations in a single atomic `db.commit()` — if anything fails, the entire operation rolls back.

### Negative balance = debt carry-forward
When a rejected sale's advance is clawed back, the balance is allowed to go negative. There is no floor. This debt is automatically recovered as future credits (new advances or reconciled approvals) are added to the same balance field. No separate debt tracking table is needed.

### Cooldown reset via NULL
Setting `last_withdrawal_at = None` on failure means the cooldown check (`if last_withdrawal_at is not None and elapsed < 24h`) evaluates to `False` naturally — no special "failed withdrawal" flag or separate bypass logic required.

### SQLite for portability
No external database server is required. The entire database is a single `payout.db` file created automatically on first run. To switch to PostgreSQL for production, only `DATABASE_URL` in `app/db/database.py` needs to change.

---

## Trade-offs

| Decision | Trade-off |
|---|---|
| Single `balance` column | Fast reads, but requires careful transactional discipline — no audit trail of individual balance changes |
| SQLite | Zero setup, but not suitable for concurrent production traffic |
| No authentication | Simpler for assignment scope, but in production every endpoint would require user identity verification |
| Sync SQLAlchemy | Simpler code and easier to reason about, but async would be needed for high-throughput production use |
| `advance_paid` as idempotency flag | Relies on numeric equality — works perfectly for this domain since advances are always a fixed 10% calculation |
