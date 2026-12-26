-- RupeePlan schema for Supabase Postgres (applied via Supabase MCP migration)
CREATE TABLE IF NOT EXISTS users (
    id BIGSERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT DEFAULT '',
    phone TEXT DEFAULT '',
    email_verified INTEGER NOT NULL DEFAULT 0,
    phone_verified INTEGER NOT NULL DEFAULT 0,
    city TEXT DEFAULT 'Bengaluru',
    monthly_salary DOUBLE PRECISION NOT NULL DEFAULT 100000,
    payday INTEGER NOT NULL DEFAULT 1,
    currency TEXT NOT NULL DEFAULT 'INR',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS otp_challenges (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT REFERENCES users(id) ON DELETE CASCADE,
    channel TEXT NOT NULL,
    target TEXT NOT NULL,
    code TEXT NOT NULL,
    purpose TEXT NOT NULL DEFAULT 'login',
    expires_at TEXT NOT NULL,
    verified INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS accounts (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    type TEXT NOT NULL,
    balance DOUBLE PRECISION NOT NULL DEFAULT 0,
    is_asset INTEGER NOT NULL DEFAULT 1,
    source TEXT NOT NULL DEFAULT 'Manual',
    account_number TEXT DEFAULT '',
    ifsc_code TEXT DEFAULT '',
    as_of_date TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS categories (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    group_type TEXT NOT NULL,
    color TEXT NOT NULL DEFAULT '#0f766e',
    is_transfer INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS transactions (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    account_id BIGINT REFERENCES accounts(id) ON DELETE SET NULL,
    category_id BIGINT REFERENCES categories(id) ON DELETE SET NULL,
    date TEXT NOT NULL,
    amount DOUBLE PRECISION NOT NULL,
    type TEXT NOT NULL,
    merchant TEXT NOT NULL,
    mode TEXT NOT NULL DEFAULT 'UPI',
    notes TEXT DEFAULT '',
    source TEXT NOT NULL DEFAULT 'Manual',
    confidence DOUBLE PRECISION NOT NULL DEFAULT 1.0,
    status TEXT NOT NULL DEFAULT 'confirmed'
);

CREATE TABLE IF NOT EXISTS budgets (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    category_id BIGINT NOT NULL REFERENCES categories(id) ON DELETE CASCADE,
    month_key TEXT NOT NULL,
    planned_amount DOUBLE PRECISION NOT NULL DEFAULT 0,
    UNIQUE(user_id, category_id, month_key)
);

CREATE TABLE IF NOT EXISTS recurring_items (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    category_id BIGINT REFERENCES categories(id) ON DELETE SET NULL,
    account_id BIGINT REFERENCES accounts(id) ON DELETE SET NULL,
    amount DOUBLE PRECISION NOT NULL,
    type TEXT NOT NULL DEFAULT 'expense',
    frequency TEXT NOT NULL DEFAULT 'monthly',
    due_day INTEGER NOT NULL DEFAULT 5,
    status TEXT NOT NULL DEFAULT 'confirmed',
    next_due_date TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS goals (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    template TEXT NOT NULL DEFAULT 'Custom',
    target_amount DOUBLE PRECISION NOT NULL,
    current_saved DOUBLE PRECISION NOT NULL DEFAULT 0,
    target_date TEXT NOT NULL,
    monthly_contribution DOUBLE PRECISION NOT NULL DEFAULT 0,
    priority TEXT NOT NULL DEFAULT 'Medium',
    linked_account_id BIGINT REFERENCES accounts(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS scenarios (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    description TEXT DEFAULT '',
    spending_delta DOUBLE PRECISION NOT NULL DEFAULT 0,
    contribution_delta DOUBLE PRECISION NOT NULL DEFAULT 0,
    one_time_event_name TEXT DEFAULT '',
    one_time_event_amount DOUBLE PRECISION NOT NULL DEFAULT 0,
    one_time_event_date TEXT DEFAULT '',
    created_at TEXT NOT NULL
);
