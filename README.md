# Finance Tracking Backend (FastAPI + SQLite)

Python backend for managing income/expense transactions with role-based access (Viewer / Analyst / Admin) and basic analytics.

## Tech Stack

- FastAPI
- SQLAlchemy (ORM)
- SQLite
- JWT auth (OAuth2 Bearer token)

## Setup

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
```

## Run

```powershell
py -m uvicorn app.main:app --reload
```

The API will auto-create the SQLite database file (`finance.db`) on startup.

## Access Points

- Swagger UI (API testing): `http://127.0.0.1:8000/docs`
- OpenAPI JSON: `http://127.0.0.1:8000/openapi.json`
- Web UI (backend-rendered): `http://127.0.0.1:8000/ui`

## Web UI (Backend-rendered)

A simple backend-rendered UI is included (FastAPI + Jinja2 templates) so reviewers can test without writing JSON.

- Register: `http://127.0.0.1:8000/ui/register`
- Login: `http://127.0.0.1:8000/ui/login`
- Dashboard: `http://127.0.0.1:8000/ui/dashboard`
- Transactions: `http://127.0.0.1:8000/ui/transactions`

UI auth uses an HttpOnly cookie (`access_token`). The first registered user becomes Admin (same rule as the API).

## Environment Variables

- `DATABASE_URL` (default: `sqlite:///./finance.db`)
- `JWT_SECRET_KEY` (default: `change-me`) (change this for any real use)
- `JWT_ALGORITHM` (default: `HS256`)
- `JWT_ACCESS_TOKEN_EXPIRES_MINUTES` (default: `1440`)

Example `.env`:

```env
DATABASE_URL=sqlite:///./finance.db
JWT_SECRET_KEY=change-this-to-a-long-random-secret
JWT_ALGORITHM=HS256
JWT_ACCESS_TOKEN_EXPIRES_MINUTES=1440
```

## Roles (RBAC)

- Viewer: can view transactions (no filters) and summary
- Analyst: can view + filter transactions and access analytics
- Admin: full CRUD on transactions, can manage users, sees all users’ transactions

Admin rule:

- The first registered user in a fresh database becomes `Admin`
- All later registrations default to `Viewer`

If you already created an Admin earlier and you register again, you will get `Viewer` (because the database already has users).

## Complete Step-by-Step (Swagger UI)

Swagger UI groups endpoints with tags (Auth/Transactions/Users/Analytics). For some actions there are two endpoints:

- JSON endpoints: best for Postman/frontend clients
- Form UI endpoints: same behavior, but easier to test directly in Swagger (application/x-www-form-urlencoded)

### Step 1: Register the first user (becomes Admin)

Use either endpoint:

- `POST /auth/register-form` (form fields in Swagger; easiest)
- `POST /auth/register` (JSON)

Submit name/email/password. The first ever user in the database is automatically created as `Admin`.

### Step 2: Login and get JWT token

Use either endpoint:

- `POST /auth/login-form` (form fields)
- `POST /auth/login` (JSON)

Copy the `access_token` from the response.

### Step 3: Authorize Swagger requests

- Click the Authorize button in Swagger UI
- Paste: `Bearer <access_token>`

After this, endpoints with a lock icon will work.

### Step 4: Create role-based users (Admin only)

Use `POST /users` and set the role:

```json
{ "name": "Analyst", "email": "analyst@example.com", "password": "Password123!", "role": "Analyst" }
```

```json
{ "name": "Viewer", "email": "viewer@example.com", "password": "Password123!", "role": "Viewer" }
```

### Step 5: Create transactions (Admin only)

Use either endpoint:

- `POST /transactions/form` (form fields)
- `POST /transactions` (JSON)

Date format: ISO 8601, e.g. `2026-01-10T10:00:00` (or `2026-01-10` in the form endpoint).

Admin can create a transaction for another user by providing `user_id`.

### Step 6: Verify role behavior (Viewer vs Analyst vs Admin)

1. Login as Viewer and authorize Swagger using Viewer token:
   - Can call `GET /transactions` without filters
   - Cannot use filters (`type`, `category`, `start_date`, `end_date`, `search`) on `/transactions`
   - Can call `GET /analytics/summary` (without date filters)
2. Login as Analyst and authorize using Analyst token:
   - Can filter/search/paginate `GET /transactions`
   - Can call `GET /analytics/category-breakdown` and `GET /analytics/monthly`
3. Login as Admin and authorize using Admin token:
   - Full CRUD on `/transactions`
   - Can manage users via `/users`

## Complete Step-by-Step (Web UI)

The UI uses the same RBAC rules, but authenticates with a secure HttpOnly cookie (no Swagger “Authorize” step).

1. Register Admin (first time only): `http://127.0.0.1:8000/ui/register`
2. Login: `http://127.0.0.1:8000/ui/login`
3. Dashboard: `http://127.0.0.1:8000/ui/dashboard`
4. Transactions page: `http://127.0.0.1:8000/ui/transactions`
   - Viewer: list only
   - Analyst: list + filters
   - Admin: list + filters + create form

### Reset to a clean database (for reviewers)

To simulate a “first run” again (so the first registered user becomes Admin), delete the SQLite DB file and restart the server:

- Delete `finance.db`
- Restart `uvicorn`

PowerShell:

```powershell
Remove-Item .\finance.db -ErrorAction SilentlyContinue
py -m uvicorn app.main:app --reload
```

## API Endpoints

### Auth

- `POST /auth/register` (JSON)
- `POST /auth/register-form` (Form UI for Swagger testing)
- `POST /auth/login` (JSON)
- `POST /auth/login-form` (Form UI for Swagger testing)

### Transactions

- `POST /transactions` (Admin) (JSON)
- `POST /transactions/form` (Admin) (Form UI for Swagger testing)
- `GET /transactions` (Viewer/Analyst/Admin)
- `GET /transactions/{id}` (Viewer/Analyst/Admin; non-admins only see their own)
- `PUT /transactions/{id}` (Admin)
- `DELETE /transactions/{id}` (Admin)

Filters (Analyst/Admin only):

- `GET /transactions?type=&category=&start_date=&end_date=&search=&limit=&offset=`
- Use ISO 8601 for dates, e.g. `start_date=2026-01-01T00:00:00&end_date=2026-01-31T23:59:59`

### Analytics

- `GET /analytics/summary` (Viewer/Analyst/Admin)
- `GET /analytics/category-breakdown?type=expense` (Analyst/Admin)
- `GET /analytics/monthly` (Analyst/Admin)

### Users (Admin only)

- `GET /users`
- `POST /users`
- `DELETE /users/{id}`

## Sample Requests

### Register

```powershell
curl -X POST http://localhost:8000/auth/register ^
  -H "Content-Type: application/json" ^
  -d "{\"name\":\"Admin\",\"email\":\"admin@example.com\",\"password\":\"Password123!\"}"
```

### Login

```powershell
curl -X POST http://localhost:8000/auth/login ^
  -H "Content-Type: application/json" ^
  -d "{\"email\":\"admin@example.com\",\"password\":\"Password123!\"}"
```

Response:

```json
{ "access_token": "...", "token_type": "bearer" }
```

### Create Transaction (Admin)

```powershell
curl -X POST http://localhost:8000/transactions ^
  -H "Authorization: Bearer YOUR_TOKEN" ^
  -H "Content-Type: application/json" ^
  -d "{\"amount\":1200,\"type\":\"income\",\"category\":\"Salary\",\"date\":\"2026-01-10T10:00:00\",\"notes\":\"January\"}"
```

Admin can also set `user_id` to create a transaction for another user:

```json
{ "amount": 50, "type": "expense", "category": "Food", "date": "2026-01-12T10:00:00", "user_id": 2 }
```

### Summary (Frontend-friendly)

```powershell
curl http://localhost:8000/analytics/summary -H "Authorization: Bearer YOUR_TOKEN"
```

Example response:

```json
{
  "total_income": 50000,
  "total_expense": 20000,
  "balance": 30000,
  "recent_transactions": []
}
```

## Tests

```powershell
py -m pytest -q
```
