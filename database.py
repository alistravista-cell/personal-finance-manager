"""SQLite financial database schema, seed data, and helper functions.
Supports India-first personal finance planning for multiple individual profiles.
"""
import datetime
import json
import os
import sqlite3

if os.environ.get("VERCEL"):
    DB_PATH = "/tmp/finance.db"
else:
    DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "finance.db")

DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
USE_POSTGRES = bool(DATABASE_URL and DATABASE_URL.startswith(("postgres://", "postgresql://")))


class _PGCursorWrapper:
    """Thin wrapper so existing SQLite-style '?' queries work on Postgres."""

    def __init__(self, cur):
        self._cur = cur
        self.lastrowid = None

    def execute(self, sql, params=()):
        q = sql.replace("?", "%s")
        q = q.replace("INSERT OR IGNORE INTO", "INSERT INTO")
        if "ON CONFLICT" not in q and "INSERT INTO" in sql and "INSERT OR IGNORE" in sql:
            q = q.rstrip().rstrip(";") + " ON CONFLICT DO NOTHING"
        needs_returning = q.lstrip().upper().startswith("INSERT INTO") and "RETURNING" not in q.upper()
        if needs_returning and "ON CONFLICT DO NOTHING" not in q:
            q = q.rstrip().rstrip(";") + " RETURNING id"
            self._cur.execute(q, params)
            row = self._cur.fetchone()
            self.lastrowid = row["id"] if isinstance(row, dict) else (row[0] if row else None)
            return self
        self._cur.execute(q, params)
        return self

    def executemany(self, sql, seq):
        q = sql.replace("?", "%s")
        self._cur.executemany(q, seq)
        return self

    def executescript(self, script):
        self._cur.execute(script)
        return self

    def fetchone(self):
        return self._cur.fetchone()

    def fetchall(self):
        return self._cur.fetchall()

    def __iter__(self):
        return iter(self._cur)


class _PGConnWrapper:
    def __init__(self, conn):
        self._conn = conn

    def cursor(self):
        return _PGCursorWrapper(self._conn.cursor())

    def execute(self, sql, params=()):
        return self.cursor().execute(sql, params)

    def executemany(self, sql, seq):
        return self.cursor().executemany(sql, seq)

    def executescript(self, script):
        return self.cursor().executescript(script)

    def commit(self):
        self._conn.commit()

    def close(self):
        self._conn.close()


_sqlite_initialized = False


def _ensure_sqlite_schema(conn):
    global _sqlite_initialized
    if _sqlite_initialized:
        return
    cur = conn.cursor()
    row = cur.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name='users'"
    ).fetchone()
    if row is None:
        _init_sqlite_tables(conn)
    _sqlite_initialized = True


def get_conn():
    if USE_POSTGRES:
        try:
            import psycopg
            from psycopg.rows import dict_row
            conn = psycopg.connect(DATABASE_URL, row_factory=dict_row, autocommit=False, connect_timeout=5)
            return _PGConnWrapper(conn)
        except Exception as exc:
            print(f"[DB] Postgres connection failed, falling back to SQLite: {exc}")
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    _ensure_sqlite_schema(conn)
    return conn


def init_db():
    conn = get_conn()
    try:
        if isinstance(conn, _PGConnWrapper):
            count = conn.execute("SELECT COUNT(*) AS cnt FROM users").fetchone()
            cnt_val = count["cnt"] if isinstance(count, dict) else count[0]
            if cnt_val == 0:
                seed_sample_user(conn)
        else:
            _init_sqlite_tables(conn)
    finally:
        conn.close()


def _init_sqlite_tables(conn):
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT DEFAULT '',
            phone TEXT DEFAULT '',
            email_verified INTEGER NOT NULL DEFAULT 0,
            phone_verified INTEGER NOT NULL DEFAULT 0,
            city TEXT DEFAULT 'Bengaluru',
            monthly_salary REAL NOT NULL DEFAULT 100000,
            payday INTEGER NOT NULL DEFAULT 1,
            currency TEXT NOT NULL DEFAULT 'INR',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS otp_challenges (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            channel TEXT NOT NULL,
            target TEXT NOT NULL,
            code TEXT NOT NULL,
            purpose TEXT NOT NULL DEFAULT 'login',
            expires_at TEXT NOT NULL,
            verified INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS accounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            type TEXT NOT NULL,
            balance REAL NOT NULL DEFAULT 0,
            is_asset INTEGER NOT NULL DEFAULT 1,
            source TEXT NOT NULL DEFAULT 'Manual',
            account_number TEXT DEFAULT '',
            ifsc_code TEXT DEFAULT '',
            as_of_date TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            group_type TEXT NOT NULL,
            color TEXT NOT NULL DEFAULT '#0f766e',
            is_transfer INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            account_id INTEGER,
            category_id INTEGER,
            date TEXT NOT NULL,
            amount REAL NOT NULL,
            type TEXT NOT NULL,
            merchant TEXT NOT NULL,
            mode TEXT NOT NULL DEFAULT 'UPI',
            notes TEXT DEFAULT '',
            source TEXT NOT NULL DEFAULT 'Manual',
            confidence REAL NOT NULL DEFAULT 1.0,
            status TEXT NOT NULL DEFAULT 'confirmed',
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (account_id) REFERENCES accounts(id) ON DELETE SET NULL,
            FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS budgets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            category_id INTEGER NOT NULL,
            month_key TEXT NOT NULL,
            planned_amount REAL NOT NULL DEFAULT 0,
            UNIQUE(user_id, category_id, month_key),
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS recurring_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            category_id INTEGER,
            account_id INTEGER,
            amount REAL NOT NULL,
            type TEXT NOT NULL DEFAULT 'expense',
            frequency TEXT NOT NULL DEFAULT 'monthly',
            due_day INTEGER NOT NULL DEFAULT 5,
            status TEXT NOT NULL DEFAULT 'confirmed',
            next_due_date TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE SET NULL,
            FOREIGN KEY (account_id) REFERENCES accounts(id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS goals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            template TEXT NOT NULL DEFAULT 'Custom',
            target_amount REAL NOT NULL,
            current_saved REAL NOT NULL DEFAULT 0,
            target_date TEXT NOT NULL,
            monthly_contribution REAL NOT NULL DEFAULT 0,
            priority TEXT NOT NULL DEFAULT 'Medium',
            linked_account_id INTEGER,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY (linked_account_id) REFERENCES accounts(id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS scenarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            description TEXT DEFAULT '',
            spending_delta REAL NOT NULL DEFAULT 0,
            contribution_delta REAL NOT NULL DEFAULT 0,
            one_time_event_name TEXT DEFAULT '',
            one_time_event_amount REAL NOT NULL DEFAULT 0,
            one_time_event_date TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
        );
        """
    )
    conn.commit()

    # Safe migrations for existing finance.db files
    user_cols = {r["name"] for r in cur.execute("PRAGMA table_info(users)").fetchall()}
    for col, ddl in (
        ("phone", "TEXT DEFAULT ''"),
        ("email_verified", "INTEGER NOT NULL DEFAULT 0"),
        ("phone_verified", "INTEGER NOT NULL DEFAULT 0"),
    ):
        if col not in user_cols:
            cur.execute(f"ALTER TABLE users ADD COLUMN {col} {ddl}")

    acc_cols = {r["name"] for r in cur.execute("PRAGMA table_info(accounts)").fetchall()}
    for col, ddl in (
        ("account_number", "TEXT DEFAULT ''"),
        ("ifsc_code", "TEXT DEFAULT ''"),
    ):
        if col not in acc_cols:
            cur.execute(f"ALTER TABLE accounts ADD COLUMN {col} {ddl}")

    # Populate sample phone/verification/bank metadata for seeded user if empty
    cur.execute(
        """UPDATE users SET phone = '+919876543210', email_verified = 1, phone_verified = 1
           WHERE id = 1 AND (phone IS NULL OR phone = '')"""
    )
    cur.execute(
        """UPDATE accounts SET account_number = '50100234891234', ifsc_code = 'HDFC0001234'
           WHERE name = 'HDFC Salary Account' AND (account_number IS NULL OR account_number = '')"""
    )
    cur.execute(
        """UPDATE accounts SET account_number = '00020156784321', ifsc_code = 'ICIC0000002'
           WHERE name = 'ICICI Savings' AND (account_number IS NULL OR account_number = '')"""
    )
    conn.commit()

    count = cur.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if count == 0:
        seed_sample_user(conn)

    conn.close()


DEFAULT_CATEGORIES = [
    ("Salary", "Income", "#059669", 0),
    ("Bonus & Reimbursement", "Income", "#10b981", 0),
    ("Rent", "Needs", "#0f766e", 0),
    ("Groceries", "Needs", "#0284c7", 0),
    ("Bills & Utilities", "Needs", "#2563eb", 0),
    ("Transport", "Needs", "#4f46e5", 0),
    ("EMI & Loans", "Debt", "#7c3aed", 0),
    ("Insurance", "Needs", "#0891b2", 0),
    ("Dining & Coffee", "Wants", "#d97706", 0),
    ("Shopping", "Wants", "#e11d48", 0),
    ("Subscriptions", "Wants", "#9333ea", 0),
    ("Medical & Family Support", "Needs", "#be123c", 0),
    ("SIP & Savings", "Savings", "#0d9488", 0),
    ("Own Account Transfer", "Transfer", "#64748b", 1),
]


def seed_sample_user(conn):
    cur = conn.cursor()
    now = datetime.date.today().isoformat()

    cur.execute(
        """INSERT INTO users (name, email, city, monthly_salary, payday, currency, created_at)
           VALUES (?, ?, ?, ?, ?, 'INR', ?)""",
        ("Priya Sharma", "priya.sharma@example.in", "Bengaluru", 125000, 1, now),
    )
    uid = cur.lastrowid

    # Accounts
    accounts_data = [
        (uid, "HDFC Salary Account", "Bank", 184500, 1, "Manual", now),
        (uid, "ICICI Savings", "Bank", 312000, 1, "Imported", now),
        (uid, "EPF / PPF", "Investment", 465000, 1, "Manual", now),
        (uid, "Axis Ace Credit Card", "Card", 18400, 0, "Imported", now),
        (uid, "Education Loan", "Loan", 240000, 0, "Manual", now),
    ]
    cur.executemany(
        """INSERT INTO accounts (user_id, name, type, balance, is_asset, source, as_of_date)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        accounts_data,
    )
    acc_map = {
        r["name"]: r["id"]
        for r in cur.execute("SELECT id, name FROM accounts WHERE user_id = ?", (uid,))
    }

    # Categories
    for name, gtype, color, is_tr in DEFAULT_CATEGORIES:
        cur.execute(
            """INSERT INTO categories (user_id, name, group_type, color, is_transfer)
               VALUES (?, ?, ?, ?, ?)""",
            (uid, name, gtype, color, is_tr),
        )
    cat_map = {
        r["name"]: r["id"]
        for r in cur.execute("SELECT id, name FROM categories WHERE user_id = ?", (uid,))
    }

    # Budgets for current and recent months
    default_budgets = {
        "Rent": 28000,
        "Groceries": 10000,
        "Bills & Utilities": 5500,
        "Transport": 4500,
        "EMI & Loans": 12000,
        "Insurance": 3500,
        "Dining & Coffee": 6000,
        "Shopping": 8000,
        "Subscriptions": 2000,
        "Medical & Family Support": 10000,
        "SIP & Savings": 25000,
    }

    today = datetime.date.today()
    months = []
    # Seed 15 months ending this month so FY 2025-26 and FY 2026-27 both have rich data
    y, m = today.year, today.month
    for _ in range(15):
        months.append((y, m))
        m -= 1
        if m == 0:
            m = 12
            y -= 1
    months.reverse()

    for yr, mo in months:
        mkey = f"{yr:04d}-{mo:02d}"
        for cname, amt in default_budgets.items():
            cur.execute(
                """INSERT OR IGNORE INTO budgets (user_id, category_id, month_key, planned_amount)
                   VALUES (?, ?, ?, ?)""",
                (uid, cat_map[cname], mkey, amt),
            )

        # Deterministic slight variations per month
        idx = (yr * 12 + mo) % 7
        tx_rows = [
            (f"{mkey}-01", 125000, "income", "TechCorp India Salary", "NEFT", "Monthly take-home salary", "HDFC Salary Account", "Salary", "Imported", 1.0, "confirmed"),
            (f"{mkey}-03", 28000, "expense", "Landlord Rent", "UPI", "Flat rent Indiranagar", "HDFC Salary Account", "Rent", "Manual", 1.0, "confirmed"),
            (f"{mkey}-05", 12000, "expense", "SBI Education Loan EMI", "AutoPay", "Monthly EMI", "HDFC Salary Account", "EMI & Loans", "Imported", 1.0, "confirmed"),
            (f"{mkey}-07", 25000, "expense", "Mutual Fund SIP", "AutoPay", "Core savings SIP", "HDFC Salary Account", "SIP & Savings", "Imported", 1.0, "confirmed"),
            (f"{mkey}-08", 4200 + idx * 350, "expense", "Blinkit & BigBasket", "UPI", "Monthly groceries", "HDFC Salary Account", "Groceries", "Imported", 0.96, "confirmed"),
            (f"{mkey}-10", 3400 + idx * 180, "expense", "BESCOM & JioFiber", "UPI", "Electricity and broadband", "HDFC Salary Account", "Bills & Utilities", "Imported", 0.95, "confirmed"),
            (f"{mkey}-12", 1600 + idx * 120, "expense", "Namma Metro & Uber", "UPI", "Office commute", "Axis Ace Credit Card", "Transport", "Imported", 0.94, "confirmed"),
            (f"{mkey}-14", 10000, "expense", "Parents Support", "IMPS", "Planned monthly family support", "HDFC Salary Account", "Medical & Family Support", "Manual", 1.0, "confirmed"),
            (f"{mkey}-15", 1850, "expense", "Spotify & Netflix & Cloud", "Card", "Monthly subscriptions", "Axis Ace Credit Card", "Subscriptions", "Imported", 0.98, "confirmed"),
            (f"{mkey}-17", 2900 + idx * 420, "expense", "Swiggy & Third Wave", "UPI", "Dining out & coffee", "Axis Ace Credit Card", "Dining & Coffee", "Imported", 0.88, "confirmed"),
            (f"{mkey}-19", 3600 + idx * 700, "expense", "Myntra & Amazon", "Card", "Clothes & home items", "Axis Ace Credit Card", "Shopping", "Imported", 0.91, "confirmed"),
            (f"{mkey}-21", 15000, "transfer", "HDFC to ICICI Transfer", "IMPS", "Own account transfer", "HDFC Salary Account", "Own Account Transfer", "Imported", 0.99, "confirmed"),
        ]
        # Annual bonus in March
        if mo == 3:
            tx_rows.append(
                (f"{mkey}-25", 45000, "income", "Annual Performance Bonus", "NEFT", "FY bonus", "HDFC Salary Account", "Bonus & Reimbursement", "Imported", 1.0, "confirmed")
            )
        # Annual health insurance in August
        if mo == 8:
            tx_rows.append(
                (f"{mkey}-20", 18500, "expense", "Star Health Renewal", "Card", "Annual family floater", "Axis Ace Credit Card", "Insurance", "Manual", 1.0, "confirmed")
            )
        # A couple of low-confidence items in the current month for the Review Queue
        if (yr, mo) == (today.year, today.month):
            tx_rows.append(
                (f"{mkey}-22", 2450, "expense", "UPI-RAMESH-8821", "UPI", "Unlabelled merchant transfer", "HDFC Salary Account", "Shopping", "Imported", 0.52, "review")
            )
            tx_rows.append(
                (f"{mkey}-23", 1200, "expense", "PHONEPE-QR-903", "UPI", "Verify if groceries or dining", "HDFC Salary Account", "Dining & Coffee", "Imported", 0.61, "review")
            )

        for dt, amt, ttype, merch, mode, notes, aname, cname, src, conf, st in tx_rows:
            cur.execute(
                """INSERT INTO transactions
                   (user_id, account_id, category_id, date, amount, type, merchant, mode, notes, source, confidence, status)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (uid, acc_map[aname], cat_map[cname], dt, amt, ttype, merch, mode, notes, src, conf, st),
            )

    # Recurring obligations
    mkey_now = f"{today.year:04d}-{today.month:02d}"
    recurring_data = [
        (uid, "Flat Rent", cat_map["Rent"], acc_map["HDFC Salary Account"], 28000, "expense", "monthly", 3, "confirmed", f"{mkey_now}-03"),
        (uid, "Education Loan EMI", cat_map["EMI & Loans"], acc_map["HDFC Salary Account"], 12000, "expense", "monthly", 5, "confirmed", f"{mkey_now}-05"),
        (uid, "Mutual Fund SIP", cat_map["SIP & Savings"], acc_map["HDFC Salary Account"], 25000, "expense", "monthly", 7, "confirmed", f"{mkey_now}-07"),
        (uid, "Parents Family Support", cat_map["Medical & Family Support"], acc_map["HDFC Salary Account"], 10000, "expense", "monthly", 14, "confirmed", f"{mkey_now}-14"),
        (uid, "BESCOM & JioFiber", cat_map["Bills & Utilities"], acc_map["HDFC Salary Account"], 4200, "expense", "monthly", 28, "estimated", f"{mkey_now}-28"),
        (uid, "Health Insurance Premium", cat_map["Insurance"], acc_map["Axis Ace Credit Card"], 18500, "expense", "yearly", 20, "confirmed", f"{today.year}-08-20"),
    ]
    cur.executemany(
        """INSERT INTO recurring_items
           (user_id, name, category_id, account_id, amount, type, frequency, due_day, status, next_due_date)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        recurring_data,
    )

    # Goals
    goals_data = [
        (uid, "Emergency Fund (6 Months)", "Emergency Fund", 450000, 312000, f"{today.year + 1}-03-31", 15000, "High", acc_map["ICICI Savings"]),
        (uid, "Europe Summer Trip", "Travel", 180000, 72000, f"{today.year + 1}-06-15", 10000, "Medium", acc_map["ICICI Savings"]),
        (uid, "Annual Insurance Reserve", "Annual Insurance", 36000, 18000, f"{today.year + 1}-08-15", 3000, "High", acc_map["HDFC Salary Account"]),
        (uid, "Home Down Payment", "Home Purchase", 1500000, 420000, f"{today.year + 4}-12-31", 20000, "Medium", acc_map["ICICI Savings"]),
    ]
    cur.executemany(
        """INSERT INTO goals
           (user_id, name, template, target_amount, current_saved, target_date, monthly_contribution, priority, linked_account_id)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        goals_data,
    )

    # Scenarios
    scenarios_data = [
        (uid, "Trim Dining & Shopping", "Cut ₹4,000/month in discretionary spend and redirect to goals.", -4000, 4000, "", 0, "", now),
        (uid, "Annual Bonus Boost", "Add expected ₹45,000 bonus straight into Emergency Fund.", 0, 0, "Performance Bonus", 45000, f"{today.year + 1}-03-25", now),
    ]
    cur.executemany(
        """INSERT INTO scenarios
           (user_id, name, description, spending_delta, contribution_delta, one_time_event_name, one_time_event_amount, one_time_event_date, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        scenarios_data,
    )

    conn.commit()


def create_user_with_defaults(conn, name, email, city, monthly_salary, payday, phone="", email_verified=0, phone_verified=0):
    cur = conn.cursor()
    now = datetime.date.today().isoformat()
    cur.execute(
        """INSERT INTO users (name, email, phone, email_verified, phone_verified, city, monthly_salary, payday, currency, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'INR', ?)""",
        (name, email, phone, int(email_verified), int(phone_verified), city, float(monthly_salary), int(payday), now),
    )
    uid = cur.lastrowid
    cur.execute(
        """INSERT INTO accounts (user_id, name, type, balance, is_asset, source, as_of_date)
           VALUES (?, 'Primary Bank Account', 'Bank', ?, 1, 'Manual', ?)""",
        (uid, float(monthly_salary), now),
    )
    for cname, gtype, color, is_tr in DEFAULT_CATEGORIES:
        cur.execute(
            """INSERT INTO categories (user_id, name, group_type, color, is_transfer)
               VALUES (?, ?, ?, ?, ?)""",
            (uid, cname, gtype, color, is_tr),
        )
    conn.commit()
    return uid
