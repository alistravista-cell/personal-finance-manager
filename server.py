"""Local HTTP server + REST API backed by SQLite (finance.db).
Run with: python server.py
"""
import csv
import datetime
import io
import json
import mimetypes
import os
import random
import re
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from database import create_user_with_defaults, get_conn, init_db

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^\+?[0-9]{10,13}$")
IFSC_RE = re.compile(r"^[A-Z]{4}0[A-Z0-9]{6}$")


def mask_account(num):
    s = (num or "").strip().replace(" ", "")
    if not s:
        return ""
    if len(s) <= 4:
        return "•" * len(s)
    return "•" * (len(s) - 4) + s[-4:]


def rows_to_list(rows):
    return [dict(r) for r in rows]


def month_range(year, month):
    start = f"{year:04d}-{month:02d}-01"
    if month == 12:
        nxt = datetime.date(year + 1, 1, 1)
    else:
        nxt = datetime.date(year, month + 1, 1)
    end = (nxt - datetime.timedelta(days=1)).isoformat()
    return start, end


def get_period_months(year, mode):
    """Return list of (year, month) tuples for Indian FY (Apr-Mar) or CY (Jan-Dec)."""
    if mode == "cy":
        return [(year, m) for m in range(1, 13)]
    # Indian Financial Year: e.g. year=2026 means FY 2026-27 (Apr 2026 - Mar 2027)
    return [(year, m) for m in range(4, 13)] + [(year + 1, m) for m in range(1, 4)]


class FinanceHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        return  # keep console clean

    def _send_json(self, payload, status=200):
        body = json.dumps(payload, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self):
        length = int(self.headers.get("Content-Length", 0))
        if length == 0:
            return {}
        raw = self.rfile.read(length).decode("utf-8")
        return json.loads(raw)

    def _serve_static(self, path):
        if path == "/" or path == "":
            path = "/index.html"
        rel = path.lstrip("/").replace("..", "")
        full = os.path.join(STATIC_DIR, rel)
        if not os.path.isfile(full):
            full = os.path.join(STATIC_DIR, "index.html")
        ctype, _ = mimetypes.guess_type(full)
        with open(full, "rb") as f:
            data = f.read()
        self.send_response(200)
        self.send_header("Content-Type", f"{ctype or 'text/plain'}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if not path.startswith("/api/"):
            return self._serve_static(path)

        conn = get_conn()
        try:
            uid = int(qs.get("user_id", [1])[0])

            if path == "/api/profiles":
                users = rows_to_list(conn.execute("SELECT * FROM users ORDER BY id").fetchall())
                return self._send_json({"profiles": users})

            if path == "/api/meta":
                user = conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
                cats = rows_to_list(conn.execute("SELECT * FROM categories WHERE user_id = ? ORDER BY group_type, name", (uid,)).fetchall())
                accs = rows_to_list(conn.execute("SELECT * FROM accounts WHERE user_id = ? ORDER BY is_asset DESC, name", (uid,)).fetchall())
                return self._send_json({"user": dict(user) if user else None, "categories": cats, "accounts": accs})

            if path == "/api/dashboard/monthly":
                today = datetime.date.today()
                month_key = qs.get("month", [f"{today.year:04d}-{today.month:02d}"])[0]
                yr, mo = map(int, month_key.split("-"))
                start, end = month_range(yr, mo)

                user = dict(conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone())
                cats = rows_to_list(conn.execute("SELECT * FROM categories WHERE user_id = ? ORDER BY group_type, name", (uid,)).fetchall())
                txs = rows_to_list(
                    conn.execute(
                        """SELECT t.*, c.name AS category_name, c.color AS category_color, c.group_type, c.is_transfer,
                                  a.name AS account_name
                           FROM transactions t
                           LEFT JOIN categories c ON t.category_id = c.id
                           LEFT JOIN accounts a ON t.account_id = a.id
                           WHERE t.user_id = ? AND t.date BETWEEN ? AND ?
                           ORDER BY t.date DESC, t.id DESC""",
                        (uid, start, end),
                    ).fetchall()
                )
                budgets_raw = rows_to_list(
                    conn.execute("SELECT * FROM budgets WHERE user_id = ? AND month_key = ?", (uid, month_key)).fetchall()
                )
                budget_map = {b["category_id"]: b["planned_amount"] for b in budgets_raw}

                income_total = 0.0
                expense_total = 0.0
                savings_total = 0.0
                spend_by_cat = {}
                daily_spend = {}
                review_count = 0

                for t in txs:
                    if t["status"] == "review":
                        review_count += 1
                    if t["type"] == "transfer" or t["is_transfer"]:
                        continue
                    if t["type"] == "income":
                        income_total += t["amount"]
                    elif t["type"] == "expense":
                        cid = t["category_id"]
                        spend_by_cat[cid] = spend_by_cat.get(cid, 0.0) + t["amount"]
                        if t["group_type"] == "Savings":
                            savings_total += t["amount"]
                        else:
                            expense_total += t["amount"]
                            day = t["date"][-2:]
                            daily_spend[day] = daily_spend.get(day, 0.0) + t["amount"]

                category_breakdown = []
                for c in cats:
                    if c["group_type"] in ("Income", "Transfer"):
                        continue
                    actual = spend_by_cat.get(c["id"], 0.0)
                    planned = budget_map.get(c["id"], 0.0)
                    if planned == 0 and actual == 0:
                        continue
                    category_breakdown.append({
                        "category_id": c["id"],
                        "name": c["name"],
                        "group_type": c["group_type"],
                        "color": c["color"],
                        "planned": planned,
                        "actual": actual,
                        "remaining": planned - actual,
                        "pct": round((actual / planned) * 100, 1) if planned > 0 else 0,
                    })

                # Bank/cash liquid balance for safe-to-spend calculation
                liquid_balance = conn.execute(
                    "SELECT COALESCE(SUM(balance), 0) FROM accounts WHERE user_id = ? AND is_asset = 1 AND type IN ('Bank', 'Cash', 'Wallet')",
                    (uid,),
                ).fetchone()[0]

                upcoming = rows_to_list(
                    conn.execute(
                        """SELECT r.*, c.name AS category_name, a.name AS account_name
                           FROM recurring_items r
                           LEFT JOIN categories c ON r.category_id = c.id
                           LEFT JOIN accounts a ON r.account_id = a.id
                           WHERE r.user_id = ? AND r.type = 'expense' AND r.frequency = 'monthly'
                           ORDER BY r.due_day""",
                        (uid,),
                    ).fetchall()
                )
                upcoming_remaining = sum(
                    u["amount"] for u in upcoming if u["due_day"] >= today.day
                ) if month_key == f"{today.year:04d}-{today.month:02d}" else 0.0

                planned_savings_remaining = max(0.0, sum(
                    cb["remaining"] for cb in category_breakdown if cb["group_type"] == "Savings"
                ))
                safe_to_spend = max(0.0, liquid_balance - upcoming_remaining - planned_savings_remaining)

                # Cumulative daily trend for chart
                days_in_month = int(end[-2:])
                cumulative = []
                running = 0.0
                for d in range(1, days_in_month + 1):
                    dk = f"{d:02d}"
                    running += daily_spend.get(dk, 0.0)
                    cumulative.append({"day": d, "daily": daily_spend.get(dk, 0.0), "cumulative": running})

                return self._send_json({
                    "month": month_key,
                    "user": user,
                    "summary": {
                        "income_received": income_total,
                        "total_spent": expense_total,
                        "planned_savings": savings_total,
                        "net_cashflow": income_total - expense_total - savings_total,
                        "liquid_balance": liquid_balance,
                        "upcoming_bills": upcoming_remaining,
                        "planned_savings_remaining": planned_savings_remaining,
                        "safe_to_spend": safe_to_spend,
                        "review_count": review_count,
                        "as_of": today.isoformat(),
                    },
                    "categories": category_breakdown,
                    "daily_trend": cumulative,
                    "upcoming_bills": upcoming,
                    "recent_transactions": txs[:12],
                })

            if path == "/api/dashboard/yearly":
                today = datetime.date.today()
                mode = qs.get("mode", ["fy"])[0]
                default_yr = today.year if today.month >= 4 or mode == "cy" else today.year - 1
                year = int(qs.get("year", [default_yr])[0])

                periods = get_period_months(year, mode)
                month_keys = [f"{y:04d}-{m:02d}" for y, m in periods]
                prev_periods = get_period_months(year - 1, mode)
                prev_keys = [f"{y:04d}-{m:02d}" for y, m in prev_periods]

                cats = rows_to_list(
                    conn.execute(
                        "SELECT * FROM categories WHERE user_id = ? AND group_type NOT IN ('Income', 'Transfer') ORDER BY group_type, name",
                        (uid,),
                    ).fetchall()
                )

                placeholders = ",".join("?" for _ in month_keys)
                txs = rows_to_list(
                    conn.execute(
                        f"""SELECT substr(t.date, 1, 7) AS mkey, t.category_id, t.type, t.amount,
                                   c.group_type, c.is_transfer
                            FROM transactions t
                            LEFT JOIN categories c ON t.category_id = c.id
                            WHERE t.user_id = ? AND substr(t.date, 1, 7) IN ({placeholders})""",
                        [uid] + month_keys,
                    ).fetchall()
                )

                prev_placeholders = ",".join("?" for _ in prev_keys)
                prev_txs = rows_to_list(
                    conn.execute(
                        f"""SELECT t.category_id, t.type, t.amount, c.group_type, c.is_transfer
                            FROM transactions t
                            LEFT JOIN categories c ON t.category_id = c.id
                            WHERE t.user_id = ? AND substr(t.date, 1, 7) IN ({prev_placeholders})""",
                        [uid] + prev_keys,
                    ).fetchall()
                )

                monthly_totals = {mk: {"month": mk, "income": 0.0, "expense": 0.0, "savings": 0.0} for mk in month_keys}
                cat_month = {c["id"]: {mk: 0.0 for mk in month_keys} for c in cats}
                months_with_data = set()

                for t in txs:
                    if t["type"] == "transfer" or t["is_transfer"]:
                        continue
                    mk = t["mkey"]
                    months_with_data.add(mk)
                    if t["type"] == "income":
                        monthly_totals[mk]["income"] += t["amount"]
                    elif t["type"] == "expense":
                        if t["category_id"] in cat_month:
                            cat_month[t["category_id"]][mk] += t["amount"]
                        if t["group_type"] == "Savings":
                            monthly_totals[mk]["savings"] += t["amount"]
                        else:
                            monthly_totals[mk]["expense"] += t["amount"]

                prev_cat_totals = {}
                prev_total_exp = 0.0
                for t in prev_txs:
                    if t["type"] == "transfer" or t["is_transfer"] or t["type"] != "expense":
                        continue
                    prev_cat_totals[t["category_id"]] = prev_cat_totals.get(t["category_id"], 0.0) + t["amount"]
                    if t["group_type"] != "Savings":
                        prev_total_exp += t["amount"]

                active_count = max(1, len(months_with_data))
                cat_matrix = []
                for c in cats:
                    values = [cat_month[c["id"]][mk] for mk in month_keys]
                    annual_total = sum(values)
                    if annual_total == 0:
                        continue
                    prev_tot = prev_cat_totals.get(c["id"], 0.0)
                    yoy = round(((annual_total - prev_tot) / prev_tot) * 100, 1) if prev_tot > 0 else None
                    cat_matrix.append({
                        "category_id": c["id"],
                        "name": c["name"],
                        "group_type": c["group_type"],
                        "color": c["color"],
                        "months": values,
                        "annual_total": annual_total,
                        "monthly_avg": round(annual_total / active_count, 0),
                        "prev_total": prev_tot,
                        "yoy_pct": yoy,
                    })

                total_income = sum(m["income"] for m in monthly_totals.values())
                total_expense = sum(m["expense"] for m in monthly_totals.values())
                total_savings = sum(m["savings"] for m in monthly_totals.values())
                label = f"FY {year}-{str(year + 1)[-2:]}" if mode == "fy" else f"CY {year}"

                return self._send_json({
                    "mode": mode,
                    "year": year,
                    "label": label,
                    "months_with_data": len(months_with_data),
                    "is_partial": len(months_with_data) < 12,
                    "month_keys": month_keys,
                    "monthly_totals": [monthly_totals[mk] for mk in month_keys],
                    "summary": {
                        "total_income": total_income,
                        "total_expense": total_expense,
                        "total_savings": total_savings,
                        "net_surplus": total_income - total_expense - total_savings,
                        "savings_rate": round(((total_savings + max(0, total_income - total_expense - total_savings)) / total_income) * 100, 1) if total_income > 0 else 0,
                        "prev_total_expense": prev_total_exp,
                    },
                    "category_matrix": cat_matrix,
                })

            if path == "/api/transactions":
                status_filter = qs.get("status", [""])[0]
                cat_filter = qs.get("category_id", [""])[0]
                acc_filter = qs.get("account_id", [""])[0]
                search = qs.get("q", [""])[0].strip()

                sql = """SELECT t.*, c.name AS category_name, c.color AS category_color, c.group_type,
                                a.name AS account_name
                         FROM transactions t
                         LEFT JOIN categories c ON t.category_id = c.id
                         LEFT JOIN accounts a ON t.account_id = a.id
                         WHERE t.user_id = ?"""
                params = [uid]
                if status_filter:
                    sql += " AND t.status = ?"
                    params.append(status_filter)
                if cat_filter:
                    sql += " AND t.category_id = ?"
                    params.append(int(cat_filter))
                if acc_filter:
                    sql += " AND t.account_id = ?"
                    params.append(int(acc_filter))
                if search:
                    sql += " AND (t.merchant LIKE ? OR t.notes LIKE ? OR t.mode LIKE ?)"
                    like = f"%{search}%"
                    params.extend([like, like, like])
                sql += " ORDER BY t.date DESC, t.id DESC LIMIT 250"
                return self._send_json({"transactions": rows_to_list(conn.execute(sql, params).fetchall())})

            if path == "/api/goals":
                goals = rows_to_list(
                    conn.execute(
                        """SELECT g.*, a.name AS account_name
                           FROM goals g
                           LEFT JOIN accounts a ON g.linked_account_id = a.id
                           WHERE g.user_id = ?
                           ORDER BY CASE g.priority WHEN 'High' THEN 1 WHEN 'Medium' THEN 2 ELSE 3 END, g.target_date""",
                        (uid,),
                    ).fetchall()
                )
                return self._send_json({"goals": goals})

            if path == "/api/scenarios":
                scenarios = rows_to_list(conn.execute("SELECT * FROM scenarios WHERE user_id = ? ORDER BY id DESC", (uid,)).fetchall())
                return self._send_json({"scenarios": scenarios})

            if path == "/api/accounts":
                accounts = rows_to_list(conn.execute("SELECT * FROM accounts WHERE user_id = ? ORDER BY is_asset DESC, type, name", (uid,)).fetchall())
                for a in accounts:
                    a["account_number_masked"] = mask_account(a.get("account_number", ""))

                recurring = rows_to_list(
                    conn.execute(
                        """SELECT r.*, c.name AS category_name, a.name AS account_name
                           FROM recurring_items r
                           LEFT JOIN categories c ON r.category_id = c.id
                           LEFT JOIN accounts a ON r.account_id = a.id
                           WHERE r.user_id = ?
                           ORDER BY r.frequency, r.due_day""",
                        (uid,),
                    ).fetchall()
                )

                # Income vs Expenditure across ALL user accounts (realised / confirmed transactions)
                all_tx = rows_to_list(
                    conn.execute(
                        """SELECT t.type, t.amount, t.status, c.group_type, c.is_transfer
                           FROM transactions t
                           LEFT JOIN categories c ON t.category_id = c.id
                           WHERE t.user_id = ?""",
                        (uid,),
                    ).fetchall()
                )
                total_income = 0.0
                total_expenditure = 0.0
                total_savings = 0.0
                total_transfers = 0.0
                by_group = {"Needs": 0.0, "Wants": 0.0, "Debt": 0.0, "Savings": 0.0, "Income": 0.0, "Transfer": 0.0}

                for t in all_tx:
                    if t["status"] != "confirmed":
                        continue
                    if t["type"] == "transfer" or t["is_transfer"]:
                        total_transfers += t["amount"]
                        by_group["Transfer"] += t["amount"]
                    elif t["type"] == "income":
                        total_income += t["amount"]
                        by_group["Income"] += t["amount"]
                    elif t["type"] == "expense":
                        gt = t["group_type"] or "Wants"
                        if gt == "Savings":
                            total_savings += t["amount"]
                            by_group["Savings"] += t["amount"]
                        else:
                            total_expenditure += t["amount"]
                            by_group[gt if gt in by_group else "Wants"] += t["amount"]

                realised_breakdown = [
                    {"label": "Income (Inflows)", "value": by_group["Income"], "color": "#059669"},
                    {"label": "Needs (Rent/Bills/Groceries)", "value": by_group["Needs"], "color": "#0284c7"},
                    {"label": "Wants (Dining/Shopping)", "value": by_group["Wants"], "color": "#d97706"},
                    {"label": "Debt / EMIs", "value": by_group["Debt"], "color": "#7c3aed"},
                    {"label": "Savings & SIP", "value": by_group["Savings"], "color": "#0f766e"},
                    {"label": "Own Transfers", "value": by_group["Transfer"], "color": "#64748b"},
                ]
                realised_breakdown = [x for x in realised_breakdown if x["value"] > 0]

                assets = sum(a["balance"] for a in accounts if a["is_asset"])
                liabilities = sum(a["balance"] for a in accounts if not a["is_asset"])
                return self._send_json({
                    "accounts": accounts,
                    "recurring": recurring,
                    "summary": {"assets": assets, "liabilities": liabilities, "net_worth": assets - liabilities},
                    "cashflow": {
                        "total_income": total_income,
                        "total_expenditure": total_expenditure,
                        "total_savings": total_savings,
                        "total_transfers": total_transfers,
                        "net_realised": total_income - total_expenditure - total_savings,
                    },
                    "realised_breakdown": realised_breakdown,
                })

            if path == "/api/export":
                payload = {
                    "exported_at": datetime.datetime.now().isoformat(),
                    "user": dict(conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()),
                    "accounts": rows_to_list(conn.execute("SELECT * FROM accounts WHERE user_id = ?", (uid,)).fetchall()),
                    "categories": rows_to_list(conn.execute("SELECT * FROM categories WHERE user_id = ?", (uid,)).fetchall()),
                    "transactions": rows_to_list(conn.execute("SELECT * FROM transactions WHERE user_id = ?", (uid,)).fetchall()),
                    "budgets": rows_to_list(conn.execute("SELECT * FROM budgets WHERE user_id = ?", (uid,)).fetchall()),
                    "recurring_items": rows_to_list(conn.execute("SELECT * FROM recurring_items WHERE user_id = ?", (uid,)).fetchall()),
                    "goals": rows_to_list(conn.execute("SELECT * FROM goals WHERE user_id = ?", (uid,)).fetchall()),
                    "scenarios": rows_to_list(conn.execute("SELECT * FROM scenarios WHERE user_id = ?", (uid,)).fetchall()),
                }
                body = json.dumps(payload, indent=2, default=str).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Disposition", 'attachment; filename="personal_finance_export.json"')
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            return self._send_json({"error": "Not found"}, 404)
        finally:
            conn.close()

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        data = self._read_json()
        conn = get_conn()
        try:
            if path == "/api/auth/send-otp":
                email = (data.get("email") or "").strip().lower()
                phone = (data.get("phone") or "").strip().replace(" ", "").replace("-", "")
                purpose = (data.get("purpose") or "login").strip()
                user_id = int(data["user_id"]) if data.get("user_id") else None

                if not EMAIL_RE.match(email):
                    return self._send_json({"error": "Please enter a valid email address."}, 400)
                if not PHONE_RE.match(phone):
                    return self._send_json({"error": "Please enter a valid 10-digit mobile number (e.g. +919876543210)."}, 400)

                now_dt = datetime.datetime.now()
                exp_dt = (now_dt + datetime.timedelta(minutes=10)).isoformat()
                now_str = now_dt.isoformat()
                email_code = f"{random.randint(100000, 999999)}"
                phone_code = f"{random.randint(100000, 999999)}"

                conn.execute(
                    """INSERT INTO otp_challenges (user_id, channel, target, code, purpose, expires_at, verified, created_at)
                       VALUES (?, 'email', ?, ?, ?, ?, 0, ?)""",
                    (user_id, email, email_code, purpose, exp_dt, now_str),
                )
                conn.execute(
                    """INSERT INTO otp_challenges (user_id, channel, target, code, purpose, expires_at, verified, created_at)
                       VALUES (?, 'phone', ?, ?, ?, ?, 0, ?)""",
                    (user_id, phone, phone_code, purpose, exp_dt, now_str),
                )
                conn.commit()
                return self._send_json({
                    "ok": True,
                    "message": "Separate OTPs generated for email and mobile (local demo mode).",
                    "email_demo_otp": email_code,
                    "phone_demo_otp": phone_code,
                    "expires_in_minutes": 10,
                })

            if path == "/api/auth/verify-otp":
                email = (data.get("email") or "").strip().lower()
                phone = (data.get("phone") or "").strip().replace(" ", "").replace("-", "")
                email_otp = (data.get("email_otp") or "").strip()
                phone_otp = (data.get("phone_otp") or "").strip()
                purpose = (data.get("purpose") or "login").strip()

                now_str = datetime.datetime.now().isoformat()
                ec = conn.execute(
                    """SELECT * FROM otp_challenges
                       WHERE channel='email' AND target=? AND code=? AND purpose=? AND expires_at >= ?
                       ORDER BY id DESC LIMIT 1""",
                    (email, email_otp, purpose, now_str),
                ).fetchone()
                pc = conn.execute(
                    """SELECT * FROM otp_challenges
                       WHERE channel='phone' AND target=? AND code=? AND purpose=? AND expires_at >= ?
                       ORDER BY id DESC LIMIT 1""",
                    (phone, phone_otp, purpose, now_str),
                ).fetchone()

                if not ec or not pc:
                    return self._send_json({
                        "error": "Both Email OTP and Mobile OTP must be valid and unexpired."
                    }, 400)

                conn.execute("UPDATE otp_challenges SET verified = 1 WHERE id IN (?, ?)", (ec["id"], pc["id"]))
                conn.commit()
                return self._send_json({"ok": True, "email_verified": True, "phone_verified": True})

            if path == "/api/profiles":
                email = (data.get("email") or "").strip().lower()
                phone = (data.get("phone") or "").strip().replace(" ", "").replace("-", "")
                email_otp = (data.get("email_otp") or "").strip()
                phone_otp = (data.get("phone_otp") or "").strip()

                if not EMAIL_RE.match(email):
                    return self._send_json({"error": "A valid email address is required."}, 400)
                if not PHONE_RE.match(phone):
                    return self._send_json({"error": "A valid mobile number is required."}, 400)

                now_str = datetime.datetime.now().isoformat()
                ec = conn.execute(
                    """SELECT * FROM otp_challenges
                       WHERE channel='email' AND target=? AND code=? AND purpose='register' AND expires_at >= ?
                       ORDER BY id DESC LIMIT 1""",
                    (email, email_otp, now_str),
                ).fetchone()
                pc = conn.execute(
                    """SELECT * FROM otp_challenges
                       WHERE channel='phone' AND target=? AND code=? AND purpose='register' AND expires_at >= ?
                       ORDER BY id DESC LIMIT 1""",
                    (phone, phone_otp, now_str),
                ).fetchone()
                if not ec or not pc:
                    return self._send_json({"error": "Please verify both Email OTP and Mobile OTP before creating your profile."}, 400)

                conn.execute("UPDATE otp_challenges SET verified = 1 WHERE id IN (?, ?)", (ec["id"], pc["id"]))
                uid = create_user_with_defaults(
                    conn,
                    data.get("name", "New Individual").strip() or "New Individual",
                    email,
                    data.get("city", "Bengaluru").strip(),
                    data.get("monthly_salary", 75000),
                    data.get("payday", 1),
                    phone=phone,
                    email_verified=1,
                    phone_verified=1,
                )
                return self._send_json({"id": uid, "email_verified": True, "phone_verified": True}, 201)

            if path == "/api/transactions":
                cur = conn.execute(
                    """INSERT INTO transactions
                       (user_id, account_id, category_id, date, amount, type, merchant, mode, notes, source, confidence, status)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        int(data["user_id"]),
                        int(data["account_id"]) if data.get("account_id") else None,
                        int(data["category_id"]) if data.get("category_id") else None,
                        data["date"],
                        float(data["amount"]),
                        data.get("type", "expense"),
                        data.get("merchant", "Transaction").strip(),
                        data.get("mode", "UPI"),
                        data.get("notes", ""),
                        data.get("source", "Manual"),
                        float(data.get("confidence", 1.0)),
                        data.get("status", "confirmed"),
                    ),
                )
                conn.commit()
                return self._send_json({"id": cur.lastrowid}, 201)

            if path == "/api/transactions/import":
                uid = int(data["user_id"])
                acc_id = int(data["account_id"]) if data.get("account_id") else None
                csv_text = data.get("csv", "")
                reader = csv.DictReader(io.StringIO(csv_text.strip()))
                imported = 0
                skipped = 0
                for row in reader:
                    dt = (row.get("date") or row.get("Date") or "").strip()
                    amt_str = (row.get("amount") or row.get("Amount") or "0").replace(",", "").strip()
                    merch = (row.get("merchant") or row.get("Description") or row.get("description") or "Imported Txn").strip()
                    ttype = (row.get("type") or row.get("Type") or "expense").strip().lower()
                    mode = (row.get("mode") or row.get("Mode") or "UPI").strip()
                    if not dt or not amt_str:
                        skipped += 1
                        continue
                    amt = abs(float(amt_str))
                    dup = conn.execute(
                        "SELECT id FROM transactions WHERE user_id = ? AND date = ? AND amount = ? AND merchant = ?",
                        (uid, dt, amt, merch),
                    ).fetchone()
                    if dup:
                        skipped += 1
                        continue
                    conn.execute(
                        """INSERT INTO transactions
                           (user_id, account_id, category_id, date, amount, type, merchant, mode, notes, source, confidence, status)
                           VALUES (?, ?, NULL, ?, ?, ?, ?, ?, 'CSV import', 'Imported', 0.65, 'review')""",
                        (uid, acc_id, dt, amt, ttype if ttype in ("income", "expense", "transfer") else "expense", merch, mode),
                    )
                    imported += 1
                conn.commit()
                return self._send_json({"imported": imported, "skipped": skipped}, 201)

            if path == "/api/goals":
                cur = conn.execute(
                    """INSERT INTO goals
                       (user_id, name, template, target_amount, current_saved, target_date, monthly_contribution, priority, linked_account_id)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        int(data["user_id"]),
                        data["name"].strip(),
                        data.get("template", "Custom"),
                        float(data["target_amount"]),
                        float(data.get("current_saved", 0)),
                        data["target_date"],
                        float(data.get("monthly_contribution", 0)),
                        data.get("priority", "Medium"),
                        int(data["linked_account_id"]) if data.get("linked_account_id") else None,
                    ),
                )
                conn.commit()
                return self._send_json({"id": cur.lastrowid}, 201)

            if path == "/api/scenarios":
                cur = conn.execute(
                    """INSERT INTO scenarios
                       (user_id, name, description, spending_delta, contribution_delta, one_time_event_name, one_time_event_amount, one_time_event_date, created_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        int(data["user_id"]),
                        data["name"].strip(),
                        data.get("description", ""),
                        float(data.get("spending_delta", 0)),
                        float(data.get("contribution_delta", 0)),
                        data.get("one_time_event_name", ""),
                        float(data.get("one_time_event_amount", 0)),
                        data.get("one_time_event_date", ""),
                        datetime.date.today().isoformat(),
                    ),
                )
                conn.commit()
                return self._send_json({"id": cur.lastrowid}, 201)

            if path == "/api/accounts":
                ac_num = (data.get("account_number") or "").strip().replace(" ", "")
                ifsc = (data.get("ifsc_code") or "").strip().upper()
                if ifsc and not IFSC_RE.match(ifsc):
                    return self._send_json({"error": "Invalid IFSC code format (expected e.g. HDFC0001234)."}, 400)
                source = "Linked (A/c + IFSC)" if (ac_num and ifsc) else "Manual"
                cur = conn.execute(
                    """INSERT INTO accounts (user_id, name, type, balance, is_asset, source, account_number, ifsc_code, as_of_date)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        int(data["user_id"]),
                        data["name"].strip(),
                        data.get("type", "Bank"),
                        float(data.get("balance", 0)),
                        1 if data.get("is_asset", True) else 0,
                        source,
                        ac_num,
                        ifsc,
                        data.get("as_of_date") or datetime.date.today().isoformat(),
                    ),
                )
                conn.commit()
                return self._send_json({"id": cur.lastrowid, "source": source}, 201)

            if path == "/api/recurring":
                cur = conn.execute(
                    """INSERT INTO recurring_items
                       (user_id, name, category_id, account_id, amount, type, frequency, due_day, status, next_due_date)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        int(data["user_id"]),
                        data["name"].strip(),
                        int(data["category_id"]) if data.get("category_id") else None,
                        int(data["account_id"]) if data.get("account_id") else None,
                        float(data["amount"]),
                        data.get("type", "expense"),
                        data.get("frequency", "monthly"),
                        int(data.get("due_day", 5)),
                        data.get("status", "confirmed"),
                        data.get("next_due_date") or datetime.date.today().isoformat(),
                    ),
                )
                conn.commit()
                return self._send_json({"id": cur.lastrowid}, 201)

            return self._send_json({"error": "Not found"}, 404)
        finally:
            conn.close()

    def do_PUT(self):
        parsed = urlparse(self.path)
        path = parsed.path
        data = self._read_json()
        conn = get_conn()
        try:
            if path == "/api/budgets":
                conn.execute(
                    """INSERT INTO budgets (user_id, category_id, month_key, planned_amount)
                       VALUES (?, ?, ?, ?)
                       ON CONFLICT(user_id, category_id, month_key)
                       DO UPDATE SET planned_amount = excluded.planned_amount""",
                    (int(data["user_id"]), int(data["category_id"]), data["month_key"], float(data["planned_amount"])),
                )
                conn.commit()
                return self._send_json({"ok": True})

            if path.startswith("/api/transactions/"):
                tid = int(path.split("/")[-1])
                conn.execute(
                    """UPDATE transactions
                       SET category_id = COALESCE(?, category_id),
                           status = COALESCE(?, status),
                           confidence = CASE WHEN ? = 'confirmed' THEN 1.0 ELSE confidence END,
                           notes = COALESCE(?, notes)
                       WHERE id = ?""",
                    (
                        int(data["category_id"]) if data.get("category_id") else None,
                        data.get("status"),
                        data.get("status"),
                        data.get("notes"),
                        tid,
                    ),
                )
                conn.commit()
                return self._send_json({"ok": True})

            if path.startswith("/api/accounts/"):
                aid = int(path.split("/")[-1])
                conn.execute(
                    "UPDATE accounts SET balance = ?, as_of_date = ? WHERE id = ?",
                    (float(data["balance"]), data.get("as_of_date") or datetime.date.today().isoformat(), aid),
                )
                conn.commit()
                return self._send_json({"ok": True})

            return self._send_json({"error": "Not found"}, 404)
        finally:
            conn.close()

    def do_DELETE(self):
        parsed = urlparse(self.path)
        path = parsed.path
        conn = get_conn()
        try:
            for prefix, table in (
                ("/api/transactions/", "transactions"),
                ("/api/goals/", "goals"),
                ("/api/scenarios/", "scenarios"),
                ("/api/accounts/", "accounts"),
                ("/api/recurring/", "recurring_items"),
            ):
                if path.startswith(prefix):
                    rid = int(path.split("/")[-1])
                    conn.execute(f"DELETE FROM {table} WHERE id = ?", (rid,))
                    conn.commit()
                    return self._send_json({"ok": True})
            return self._send_json({"error": "Not found"}, 404)
        finally:
            conn.close()


if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer(("127.0.0.1", port), FinanceHandler)
    print(f"Personal Finance Planner running at http://127.0.0.1:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server.")
