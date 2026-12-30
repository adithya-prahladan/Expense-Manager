# Smart Personal Expense Manager with Chitty and Loan Management

A complete, modular, beginner-friendly **MCA college micro project** built with **Python Flask, SQLite, SQLAlchemy, Bootstrap 5, JavaScript, and Chart.js**.

The application helps users track daily income, expenses, monthly budgets, savings goals, traditional **Kerala chitties/chit funds**, borrowed and lent loans, automatic payment reminders, and rich financial reports—all inside a secure multi-user dashboard with light and dark modes.

---

## Key Objectives

- Maintain clean, non-double-counted personal cash-flow accounting using **integer paise** (`100 paise = ₹1.00`) instead of floating-point numbers.
- Separate regular income and expenses from **financing flows** (savings transfers, chitty installments, chitty prize receipts, and loan principals).
- Keep loan interest tracked once as an **Expense** (for borrowed loans) or **Income** (for lent loans), automatically synced with loan repayments.
- Provide a modern SaaS dashboard that is easy to run locally on **Windows using VS Code** and easy to explain in a viva examination.

---

## Modules & Features

1. **Authentication & User Management** — Registration, login, logout, Werkzeug password hashing, unique email/username checks, profile editing, change password, CSRF protection, and strict per-user data privacy.
2. **Financial Dashboard** — Dynamic KPI cards (Available Balance, Total Income, Total Expenses, Savings, Pending Borrowed/Lent Loans, Monthly Chitty Paid, Budget Utilization), quick action buttons, upcoming/overdue reminders, active module summaries, and Chart.js visualizations.
3. **Income Management** — Full CRUD, search, category/month/date filtering, default + custom categories, pagination.
4. **Expense Management** — Full CRUD, search, category/method/date filtering, monthly expense history, default + custom categories, pagination.
5. **Unified Transaction History** — Combined ledger across income, expenses, savings transfers, chitty payments, chitty prizes, and loan principal transactions with filters, sorting, and pagination.
6. **Budget Management** — Overall monthly budget and category-wise monthly budgets, duplicate prevention, color-coded progress bars (green/orange/red), overspending alerts, and monthly history.
7. **Savings Goals** — Goal creation, contributions recorded as balance transfers (not expenses), progress tracking, active/completed filter, auto-completion when target is reached.
8. **Kerala Chitty Management** — Multiple active/completed chitties, editable monthly installment amounts, dividend & auction discount tracking, auto-calculation helper, prize receipts, overdue/upcoming schedule, completion percentage.
9. **Loan Management (Borrowed & Lent)** — Fixed EMI or flexible loans, principal vs. interest separation (auto-linked once to Expense/Income), outstanding balance tracking, overdue detection, repayment history, mark fully paid.
10. **Payment Reminders & Notifications** — Automatic date-based checks when opening the app (no Celery/Redis required), navbar unread badge, dropdown preview, mark read/all read, delete, deduplication.
11. **Reports & Analytics** — Daily, monthly, yearly, and custom date-range reports, 5 interactive Chart.js charts, Excel-ready UTF-8 CSV exports, and a print-friendly PDF report page.
12. **Custom Categories** — Add, rename, and safely delete categories with record reassignment if already in use.
13. **Settings & Dark Mode** — Light/dark theme toggle saved in `localStorage` and user preferences, configurable reminder window and currency symbol.

---

## Technology Stack

- **Backend:** Python 3.10+, Flask, Flask-SQLAlchemy, Flask-Login, Flask-WTF, Flask-Migrate, Werkzeug, python-dotenv
- **Database:** SQLite (with foreign keys enabled via `PRAGMA foreign_keys=ON`)
- **Frontend:** HTML5, CSS3, JavaScript, Bootstrap 5, Bootstrap Icons, Chart.js, Jinja2
- **Testing:** pytest

---

## Folder Structure

```text
smart_expense_manager/
├── app/
│   ├── __init__.py          # App factory, blueprint registration, filters, error handlers
│   ├── extensions.py        # db, migrate, login_manager, csrf
│   ├── models.py            # Normalized SQLAlchemy models (paise integers)
│   ├── forms.py             # Flask-WTF forms and validation
│   ├── utils.py             # Financial calculations, paise helpers, reminders, CSV
│   ├── auth/                # Register, Login, Logout
│   ├── main/                # Landing, Dashboard, Profile, Password, Settings
│   ├── income/              # Income CRUD
│   ├── expenses/            # Expense CRUD + history
│   ├── transactions/        # Unified transaction ledger
│   ├── budgets/             # Monthly budgets
│   ├── savings/             # Savings goals & contributions
│   ├── chitty/              # Kerala chitty management
│   ├── loans/               # Borrowed & lent loans
│   ├── reports/             # Analytics, charts, CSV export, print view
│   ├── notifications/       # Auto-generated reminders
│   ├── categories/          # Custom categories
│   ├── templates/           # Reusable Jinja2 templates
│   └── static/              # CSS, JS, Chart.js helpers
├── migrations/              # Flask-Migrate / Alembic migrations
├── instance/                # Local SQLite database location
├── tests/                   # Automated pytest test suite
├── config.py
├── run.py
├── seed.py                  # Optional safe demo data generator
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

---

## Installation & Running on Windows (VS Code)

### 1. Open the project folder
Extract `smart_personal_expense_manager.zip` and open the `smart_expense_manager` folder in **VS Code** (`File -> Open Folder`).

### 2. Create and activate a virtual environment
Open VS Code Terminal (`Ctrl + ~`):

```powershell
python -m venv venv
venv\Scripts\Activate.ps1
```

> If PowerShell blocks script activation, run this once and retry:
> ```powershell
> Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
> ```
> On Command Prompt (`cmd`), activate with `venv\Scripts\activate.bat`.

### 3. Install dependencies
```powershell
pip install -r requirements.txt
```

### 4. Configure environment variables
Copy `.env.example` to `.env`:
```powershell
copy .env.example .env
```
Generate a secure random secret key:
```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```
Paste that value into `.env` for `SECRET_KEY`.

### 5. Apply database migrations
The project already includes the initial Alembic migration inside `migrations/`. Run:
```powershell
flask --app run.py db upgrade
```
*(If you modify `models.py` later, generate and apply a new migration using:)*
```powershell
flask --app run.py db migrate -m "Describe your change"
flask --app run.py db upgrade
```

### 6. (Optional) Load sample demo data
```powershell
python seed.py
```
Demo login credentials:
- **Email:** `demo@smartledger.local`
- **Password:** `Demo@1234`

Running `seed.py` again will **not** overwrite or delete existing data.

### 7. Start the application
```powershell
python run.py
```
Open your browser and go to: **`http://127.0.0.1:5000`**

---

## Running Automated Tests

With `(venv)` activated, run:
```powershell
pytest -v
```
Tests run against an isolated in-memory SQLite database (`TestingConfig`) covering registration, login, duplicate checks, password validation, protected routes, balance calculations, budget rules, savings transfers, chitty payments/prizes, loan principal/interest separation, user data isolation, and report exports.

---

## Troubleshooting

- **ModuleNotFoundError (e.g., `No module named 'flask'`):** Ensure `(venv)` is active in your terminal before running `python run.py`.
- **Charts/Icons don't load:** Bootstrap 5, Bootstrap Icons, and Chart.js are loaded from jsDelivr CDN, so an active internet connection is required when viewing the UI in the browser.
- **Database table missing error:** Run `flask --app run.py db upgrade` to apply migrations to `instance/smart_expense.db`.
- **Port 5000 already in use:** Stop the old terminal process (`Ctrl + C`) or change the port inside `run.py`.
- **Resetting local demo database:** Stop the server, delete `instance\smart_expense.db`, run `flask --app run.py db upgrade`, and optionally run `python seed.py`.
