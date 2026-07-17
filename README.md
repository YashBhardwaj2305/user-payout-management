# User Payout Management System

A backend REST API for managing affiliate sales payouts — built with **FastAPI + SQLAlchemy + SQLite**.

---

## What it does

The system manages three phases of an affiliate earnings lifecycle:

1. **Advance Payout** — Pays affiliates 10% of their pending sale earnings upfront, before confirmation. The job is idempotent: each sale receives an advance at most once, regardless of how many times the endpoint is called.

2. **Reconciliation** — Admin approves or rejects pending sales. The system calculates final payout:
   - **Approved**: `earnings − advance_paid` (e.g. ₹40 − ₹4 = ₹36)
   - **Rejected**: `−advance_paid` (clawback — e.g. −₹4)

3. **Withdrawal** — Users can withdraw their available balance, subject to a **24-hour cooldown**. If a withdrawal fails, the amount is credited back and the cooldown resets.

**Negative balance handling:** If sales are rejected after an advance was already withdrawn, the balance goes negative. This debt is carried forward and offset against future earnings.

---

## Tech stack

| Layer | Technology |
|---|---|
| Framework | FastAPI 0.115 |
| ORM | SQLAlchemy 2.0 |
| Database | SQLite (`payout.db`) |
| Validation | Pydantic v2 |
| Testing | pytest + hypothesis |
| Server | Uvicorn |

---

## Getting started

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Run the server

```bash
uvicorn app.main:app --reload
```

The server starts at `http://localhost:8000`. The SQLite database (`payout.db`) and seed data are created automatically on first run.

### 3. Explore the API

Open `http://localhost:8000/docs` in your browser to see the interactive Swagger UI with all endpoints.

---

## Seed data

On startup, the system automatically creates:
- User: `john_doe`
- 3 pending sales, each with earnings of ₹40

This lets you test the full flow immediately without manual setup.

---

## API reference

### Sales

| Method | Path | Description |
|---|---|---|
| `GET` | `/sales?user_id=john_doe` | List all sales for a user |
| `POST` | `/sales` | Create a pending sale |

```json
// GET /sales?user_id=john_doe — Response 200
[
  { "id": "uuid", "user_id": "uuid", "earnings": "40.0000", "advance_paid": "0.0000", "status": "pending", "created_at": "..." },
  ...
]

// POST /sales — Request
{ "user_id": "john_doe", "amount": 40 }

// POST /sales — Response 201
{ "id": "uuid", "user_id": "uuid", "earnings": "40.0000", "advance_paid": "0.0000", "status": "pending", "created_at": "..." }
```

---

### Advance Payout

| Method | Path | Description |
|---|---|---|
| `POST` | `/payouts/advance` | Trigger advance payout job for a user |

```json
// Request
{ "user_id": "john_doe" }

// Response 200
{ "user_id": "john_doe", "sales_processed": 3, "total_advance_credited": "12.0000" }
```

---

### Admin Reconciliation

| Method | Path | Description |
|---|---|---|
| `POST` | `/admin/reconcile` | Approve or reject a sale |

```json
// Request
{ "sale_id": "uuid", "status": "approved" }

// Response 200
{ "sale_id": "uuid", "status": "approved", "final_payout": "36.0000", "user_balance": "48.0000" }
```

---

### Balance

| Method | Path | Description |
|---|---|---|
| `GET` | `/users/{user_id}/balance` | Get user's current balance |

```json
// Response 200
{ "user_id": "john_doe", "balance": "48.0000" }
```

---

### Withdrawals

| Method | Path | Description |
|---|---|---|
| `POST` | `/withdrawals` | Initiate a withdrawal |
| `POST` | `/withdrawals/{id}/fail` | Simulate a failed withdrawal |

```json
// POST /withdrawals — Request
{ "user_id": "john_doe" }

// Response 201
{ "id": "uuid", "user_id": "uuid", "amount": "48.0000", "status": "pending", "created_at": "..." }
```

---

## End-to-end example (from the assignment)

```bash
# 1. Check starting balance
GET /users/john_doe/balance  →  { "balance": "0.0000" }

# 2. List the seeded sales and copy their IDs
GET /sales?user_id=john_doe  →  3 sales, each status: "pending", earnings: "40.0000"

# 3. Run advance payout (3 sales × ₹40 × 10% = ₹12)
POST /payouts/advance  { "user_id": "john_doe" }
→  { "sales_processed": 3, "total_advance_credited": "12.0000" }

# 4. Check balance after advance
GET /users/john_doe/balance  →  { "balance": "12.0000" }

# 5. Admin reconciles (use IDs from step 2)
POST /admin/reconcile  { "sale_id": "<id1>", "status": "rejected" }   →  final_payout: "-4.0000",  user_balance: "8.0000"
POST /admin/reconcile  { "sale_id": "<id2>", "status": "approved" }   →  final_payout: "36.0000",  user_balance: "44.0000"
POST /admin/reconcile  { "sale_id": "<id3>", "status": "approved" }   →  final_payout: "36.0000",  user_balance: "80.0000"

# Breakdown:
#   advance credited        = ₹12
#   final payouts           = -₹4 + ₹36 + ₹36 = ₹68
#   total balance           = ₹12 + ₹68 = ₹80  ✓  (matches PDF)

# 6. User withdraws
POST /withdrawals  { "user_id": "john_doe" }
→  { "amount": "80.0000", "status": "pending" }   ← copy the id

# 7. Balance is now zero
GET /users/john_doe/balance  →  { "balance": "0.0000" }

# 8. Simulate withdrawal failure
POST /withdrawals/<id>/fail
→  { "status": "failed" }

# 9. Balance restored, cooldown reset — user can withdraw again immediately
GET /users/john_doe/balance  →  { "balance": "80.0000" }
POST /withdrawals  { "user_id": "john_doe" }  →  201 ✓
```

---

## Running tests

```bash
pytest tests/ -v
```

**24 tests** covering:
- Advance payout: 10% calculation, idempotency, no-eligible-sales, user not found, skipping already-advanced sales
- Reconciliation: approved/rejected balance math, negative balance, double-reconcile 409, not found 404, invalid status 422
- Withdrawals: full balance capture, zero/negative balance 400, 24h cooldown 429, cooldown bypass after failure, failure round-trip
- Seed data: john_doe creation, 3 sales, idempotency

---

## Design decisions

**`advance_paid > 0` as idempotency flag**
No separate `has_advance` boolean column. The advance payout query filters `WHERE advance_paid = 0` — a second run finds nothing and returns early. Clean and no extra column needed.

**Balance as a single mutable column**
`user.balance` is mutated directly rather than computed from transaction history. This keeps balance reads O(1). Correctness is guaranteed by wrapping all mutations in a single `db.commit()`.

**Negative balance is intentional**
Rejected sales clawback the advance even if it drives balance negative. The debt is carried forward and offset naturally as future credits arrive. The system never clamps to zero — that would silently forgive debt.

**24-hour cooldown reset on failure**
When a withdrawal is failed, `user.last_withdrawal_at` is set to `None`. The cooldown check is `if last_withdrawal_at is not None and elapsed < 24h` — so a `None` value bypasses the check entirely. No special-casing needed.

**SQLite for simplicity**
No external database server required. `payout.db` is created at the project root. Swapping to PostgreSQL requires only changing the `DATABASE_URL` in `app/db/database.py`.

---

## Project structure

```
payout-system/
├── app/
│   ├── api/                  # FastAPI routers (HTTP layer)
│   │   ├── sales.py
│   │   ├── payouts.py
│   │   ├── admin.py
│   │   ├── users.py
│   │   └── withdrawals.py
│   ├── models/               # SQLAlchemy ORM table definitions
│   │   ├── user.py
│   │   ├── sale.py
│   │   └── withdrawal.py
│   ├── schemas/              # Pydantic request/response models
│   │   ├── sale.py
│   │   ├── payout.py
│   │   ├── admin.py
│   │   ├── user.py
│   │   └── withdrawal.py
│   ├── services/             # Business logic
│   │   ├── advance_payout.py
│   │   ├── reconciliation.py
│   │   ├── withdrawal.py
│   │   └── payout_recovery.py
│   ├── db/
│   │   ├── database.py       # Engine, session, get_db dependency
│   │   └── seed.py           # Seed data (john_doe + 3 sales)
│   ├── core/
│   │   └── exceptions.py     # Custom exceptions → HTTP status codes
│   └── main.py               # App entry point, routers, exception handlers
├── tests/
│   ├── conftest.py           # Shared fixtures (in-memory SQLite, TestClient)
│   ├── test_advance_payout.py
│   ├── test_reconciliation.py
│   ├── test_withdrawals.py
│   └── test_seed.py
├── requirements.txt
└── README.md
```
