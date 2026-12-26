// RupeePlan — Local Personal Finance Planner Frontend
const state = {
  userId: 1,
  profiles: [],
  categories: [],
  accounts: [],
  currentTab: "monthly",
  month: new Date().toISOString().slice(0, 7),
  yearMode: "fy",
  year: new Date().getMonth() >= 3 ? new Date().getFullYear() : new Date().getFullYear() - 1,
  monthlySummary: null,
  goals: [],
};

const fmtINR = (val) => {
  const num = Number(val || 0);
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(num);
};

const MONTH_SHORT = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
const fmtMonthKey = (mk) => {
  const [y, m] = mk.split("-");
  return `${MONTH_SHORT[Number(m) - 1]} ${y.slice(2)}`;
};

function showToast(msg) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(showToast._t);
  showToast._t = setTimeout(() => el.classList.add("hidden"), 2800);
}

async function api(url, opts = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...opts,
  });
  if (!res.ok) throw new Error(`API error ${res.status}`);
  return res.json();
}

function openModal(title, html) {
  document.getElementById("modal-title").textContent = title;
  document.getElementById("modal-body").innerHTML = html;
  document.getElementById("modal-backdrop").classList.remove("hidden");
}
function closeModal() {
  document.getElementById("modal-backdrop").classList.add("hidden");
}

function escapeHtml(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

// ---------- Navigation & Init ----------
async function init() {
  document.getElementById("month-picker").value = state.month;
  populateYearPicker();

  // Event bindings
  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });
  document.getElementById("modal-close").addEventListener("click", closeModal);
  document.getElementById("modal-backdrop").addEventListener("click", (e) => {
    if (e.target.id === "modal-backdrop") closeModal();
  });

  document.getElementById("profile-select").addEventListener("change", async (e) => {
    state.userId = Number(e.target.value);
    await loadMeta();
    await refreshCurrentTab();
  });
  document.getElementById("btn-new-profile").addEventListener("click", showNewProfileModal);
  document.getElementById("btn-otp-auth").addEventListener("click", showOtpLoginModal);
  document.getElementById("btn-export").addEventListener("click", () => {
    window.location.href = `/api/export?user_id=${state.userId}`;
  });
  document.getElementById("btn-quick-add").addEventListener("click", showAddTxModal);
  document.getElementById("btn-add-tx-tab").addEventListener("click", showAddTxModal);
  document.getElementById("btn-see-all-tx").addEventListener("click", () => switchTab("transactions"));
  document.getElementById("btn-safe-info").addEventListener("click", showSafeToSpendModal);
  document.getElementById("btn-open-import").addEventListener("click", showCsvImportModal);
  document.getElementById("btn-add-goal").addEventListener("click", showAddGoalModal);
  document.getElementById("btn-add-scenario").addEventListener("click", showAddScenarioModal);
  document.getElementById("btn-add-account").addEventListener("click", showAddAccountModal);

  document.getElementById("month-picker").addEventListener("change", (e) => {
    state.month = e.target.value;
    loadMonthly();
  });

  document.querySelectorAll(".seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".seg-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      state.yearMode = btn.dataset.ymode;
      populateYearPicker();
      loadYearly();
    });
  });
  document.getElementById("year-picker").addEventListener("change", (e) => {
    state.year = Number(e.target.value);
    loadYearly();
  });

  ["tx-search", "tx-cat-filter", "tx-status-filter"].forEach((id) => {
    document.getElementById(id).addEventListener("input", () => loadTransactions());
  });

  await loadProfiles();
  await loadMeta();
  await loadMonthly();
}

function populateYearPicker() {
  const sel = document.getElementById("year-picker");
  const cur = new Date().getFullYear();
  sel.innerHTML = "";
  for (let y = cur; y >= cur - 2; y--) {
    const opt = document.createElement("option");
    opt.value = y;
    opt.textContent = state.yearMode === "fy" ? `FY ${y}-${String(y + 1).slice(-2)}` : `Calendar Year ${y}`;
    if (y === state.year) opt.selected = true;
    sel.appendChild(opt);
  }
}

async function loadProfiles() {
  const data = await api("/api/profiles");
  state.profiles = data.profiles;
  const sel = document.getElementById("profile-select");
  sel.innerHTML = state.profiles
    .map((p) => `<option value="${p.id}" ${p.id === state.userId ? "selected" : ""}>${escapeHtml(p.name)} (${escapeHtml(p.city)})</option>`)
    .join("");
}

async function loadMeta() {
  const data = await api(`/api/meta?user_id=${state.userId}`);
  state.categories = data.categories;
  state.accounts = data.accounts;
  const catFilter = document.getElementById("tx-cat-filter");
  catFilter.innerHTML = `<option value="">All Categories</option>` +
    state.categories.map((c) => `<option value="${c.id}">${escapeHtml(c.name)}</option>`).join("");
}

function switchTab(tab) {
  state.currentTab = tab;
  document.querySelectorAll(".nav-item").forEach((b) => b.classList.toggle("active", b.dataset.tab === tab));
  document.querySelectorAll(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${tab}`));
  const titles = {
    monthly: "Monthly Dashboard",
    yearly: "Yearly Dashboard",
    transactions: "Transactions & Review Queue",
    goals: "Goals & Scenario Planner",
    accounts: "Accounts, Net Worth & Bills",
  };
  document.getElementById("page-title").textContent = titles[tab] || "RupeePlan";
  refreshCurrentTab();
}

async function refreshCurrentTab() {
  if (state.currentTab === "monthly") return loadMonthly();
  if (state.currentTab === "yearly") return loadYearly();
  if (state.currentTab === "transactions") return loadTransactions();
  if (state.currentTab === "goals") return loadGoals();
  if (state.currentTab === "accounts") return loadAccounts();
}

// ---------- MONTHLY DASHBOARD ----------
async function loadMonthly() {
  const data = await api(`/api/dashboard/monthly?user_id=${state.userId}&month=${state.month}`);
  state.monthlySummary = data.summary;
  const s = data.summary;

  document.getElementById("kpi-safe").textContent = fmtINR(s.safe_to_spend);
  document.getElementById("kpi-income").textContent = fmtINR(s.income_received);
  document.getElementById("kpi-spent").textContent = fmtINR(s.total_spent);
  document.getElementById("kpi-savings").textContent = fmtINR(s.planned_savings);
  document.getElementById("kpi-net-foot").textContent = `Net cashflow: ${fmtINR(s.net_cashflow)}`;
  document.getElementById("monthly-freshness").textContent = `As of ${s.as_of} · Local SQLite DB`;

  const badge = document.getElementById("review-badge");
  if (s.review_count > 0) {
    badge.textContent = s.review_count;
    badge.classList.remove("hidden");
  } else {
    badge.classList.add("hidden");
  }

  // Categories
  const catWrap = document.getElementById("monthly-categories");
  if (data.categories.length === 0) {
    catWrap.innerHTML = `<p class="text-muted">No budget or spending records for this month yet.</p>`;
  } else {
    catWrap.innerHTML = data.categories.map((c) => {
      const over = c.planned > 0 && c.actual > c.planned;
      const fillPct = c.planned > 0 ? Math.min(100, (c.actual / c.planned) * 100) : 100;
      const barColor = over ? "#e11d48" : c.pct >= 85 ? "#d97706" : c.color;
      return `
        <div class="budget-row" onclick="showBudgetModal(${c.category_id}, '${escapeHtml(c.name)}', ${c.planned}, ${c.actual})">
          <div class="budget-top">
            <div class="budget-name">
              <span class="dot" style="background:${c.color}"></span>
              <span>${escapeHtml(c.name)}</span>
              ${over ? `<span class="badge badge-rose">Over</span>` : ""}
            </div>
            <div class="budget-nums"><strong>${fmtINR(c.actual)}</strong> / ${fmtINR(c.planned)}</div>
          </div>
          <div class="progress-track">
            <div class="progress-fill" style="width:${fillPct}%; background:${barColor}"></div>
          </div>
        </div>`;
    }).join("");
  }

  // Trend chart & Monthly Spends vs Savings Pie Chart
  renderLineChart("monthly-trend-chart", data.daily_trend);
  const monthlyPieSlices = [
    { label: "Total Spends", value: s.total_spent, color: "#d97706" },
    { label: "Planned Savings (SIP)", value: s.planned_savings, color: "#0f766e" },
    { label: "Net Surplus", value: Math.max(0, s.net_cashflow), color: "#059669" },
  ].filter((x) => x.value > 0);
  renderPieChart("monthly-pie-chart", monthlyPieSlices, "Outflow Mix");

  // Upcoming bills
  const upWrap = document.getElementById("monthly-upcoming");
  document.getElementById("upcoming-total-badge").textContent = fmtINR(
    data.upcoming_bills.reduce((acc, r) => acc + r.amount, 0)
  );
  upWrap.innerHTML = data.upcoming_bills.map((u) => `
    <div class="list-item">
      <div>
        <div class="list-item-title">${escapeHtml(u.name)}</div>
        <div class="list-item-meta">Due day ${u.due_day} · ${escapeHtml(u.account_name || "Account")} · <span class="badge ${u.status === "confirmed" ? "badge-green" : "badge-amber"}">${u.status}</span></div>
      </div>
      <div class="list-item-amt">${fmtINR(u.amount)}</div>
    </div>`).join("") || `<p class="text-muted">No recurring monthly obligations yet.</p>`;

  // Recent tx
  const tbody = document.getElementById("monthly-recent-tx");
  tbody.innerHTML = data.recent_transactions.map((t) => `
    <tr>
      <td>${t.date}</td>
      <td><strong>${escapeHtml(t.merchant)}</strong> ${t.status === "review" ? `<span class="badge badge-amber">Review</span>` : ""}</td>
      <td><span class="badge badge-neutral">${escapeHtml(t.category_name || "Uncategorised")}</span></td>
      <td>${escapeHtml(t.mode)}</td>
      <td class="text-muted">${escapeHtml(t.account_name || "—")}</td>
      <td class="text-right ${t.type === "income" ? "text-green" : ""}">${t.type === "income" ? "+" : ""}${fmtINR(t.amount)}</td>
    </tr>`).join("") || `<tr><td colspan="6" class="text-muted">No transactions in this month.</td></tr>`;
}

function renderLineChart(elId, points) {
  const el = document.getElementById(elId);
  if (!points || points.length === 0) {
    el.innerHTML = `<p class="text-muted">No spending trend data yet.</p>`;
    return;
  }
  const w = 520, h = 190, padL = 52, padR = 16, padT = 16, padB = 28;
  const maxY = Math.max(1000, ...points.map((p) => p.cumulative));
  const xStep = (w - padL - padR) / Math.max(1, points.length - 1);
  const toX = (i) => padL + i * xStep;
  const toY = (v) => h - padB - (v / maxY) * (h - padT - padB);

  const linePath = points.map((p, i) => `${i === 0 ? "M" : "L"}${toX(i).toFixed(1)},${toY(p.cumulative).toFixed(1)}`).join(" ");
  const areaPath = `${linePath} L${toX(points.length - 1).toFixed(1)},${h - padB} L${padL},${h - padB} Z`;

  el.innerHTML = `
    <svg viewBox="0 0 ${w} ${h}" role="img" aria-label="Month to date cumulative spending chart">
      <line x1="${padL}" y1="${padT}" x2="${w - padR}" y2="${padT}" stroke="#e2e8f0" stroke-dasharray="3,3"/>
      <line x1="${padL}" y1="${(padT + h - padB) / 2}" x2="${w - padR}" y2="${(padT + h - padB) / 2}" stroke="#e2e8f0" stroke-dasharray="3,3"/>
      <line x1="${padL}" y1="${h - padB}" x2="${w - padR}" y2="${h - padB}" stroke="#cbd5e1"/>
      <path d="${areaPath}" fill="rgba(15,118,110,0.12)"/>
      <path d="${linePath}" fill="none" stroke="#0f766e" stroke-width="2.5" stroke-linejoin="round"/>
      <text x="${padL - 8}" y="${padT + 4}" text-anchor="end" font-size="10" fill="#64748b">${fmtINR(maxY)}</text>
      <text x="${padL - 8}" y="${h - padB + 4}" text-anchor="end" font-size="10" fill="#64748b">₹0</text>
      <text x="${padL}" y="${h - 8}" font-size="10" fill="#64748b">Day 1</text>
      <text x="${w - padR}" y="${h - 8}" text-anchor="end" font-size="10" fill="#64748b">Day ${points.length}</text>
    </svg>`;
}

// ---------- YEARLY DASHBOARD ----------
async function loadYearly() {
  const data = await api(`/api/dashboard/yearly?user_id=${state.userId}&year=${state.year}&mode=${state.yearMode}`);
  const s = data.summary;

  document.getElementById("ykpi-income").textContent = fmtINR(s.total_income);
  document.getElementById("ykpi-expense").textContent = fmtINR(s.total_expense);
  document.getElementById("ykpi-savings").textContent = fmtINR(s.total_savings);
  document.getElementById("ykpi-rate").textContent = `${s.savings_rate}%`;
  document.getElementById("ykpi-label").textContent = data.label;
  document.getElementById("ykpi-surplus").textContent = `Net surplus: ${fmtINR(s.net_surplus)}`;
  document.getElementById("yearly-partial-tag").textContent = data.is_partial
    ? `Partial year · ${data.months_with_data}/12 months have data`
    : `Complete year · 12/12 months`;

  if (s.prev_total_expense > 0) {
    const diff = ((s.total_expense - s.prev_total_expense) / s.prev_total_expense) * 100;
    document.getElementById("ykpi-yoy").textContent = `${diff >= 0 ? "+" : ""}${diff.toFixed(1)}% vs prior year`;
  } else {
    document.getElementById("ykpi-yoy").textContent = "Excluding transfers & SIPs";
  }

  renderYearlyBarChart("yearly-bar-chart", data.monthly_totals);

  const yearlyPieSlices = [
    { label: "Annual Spending", value: s.total_expense, color: "#d97706" },
    { label: "Savings & SIP", value: s.total_savings, color: "#0f766e" },
    { label: "Net Surplus", value: Math.max(0, s.net_surplus), color: "#059669" },
  ].filter((x) => x.value > 0);
  renderPieChart("yearly-pie-chart", yearlyPieSlices, "Annual Mix");

  // Matrix table
  const table = document.getElementById("yearly-matrix-table");
  const headCols = data.month_keys.map((mk) => `<th class="text-right">${fmtMonthKey(mk)}</th>`).join("");
  const rowsHtml = data.category_matrix.map((c) => {
    const cells = c.months.map((v) => `<td class="matrix-cell-num ${v === 0 ? "text-muted" : ""}">${v === 0 ? "—" : Math.round(v).toLocaleString("en-IN")}</td>`).join("");
    const yoyTag = c.yoy_pct === null ? "—" : `<span class="badge ${c.yoy_pct > 5 ? "badge-rose" : "badge-green"}">${c.yoy_pct > 0 ? "+" : ""}${c.yoy_pct}%</span>`;
    return `
      <tr>
        <td><span class="dot" style="display:inline-block;margin-right:6px;background:${c.color}"></span><strong>${escapeHtml(c.name)}</strong></td>
        ${cells}
        <td class="matrix-cell-num"><strong>${fmtINR(c.annual_total)}</strong></td>
        <td class="matrix-cell-num text-muted">${fmtINR(c.monthly_avg)}</td>
        <td class="text-right">${yoyTag}</td>
      </tr>`;
  }).join("");

  table.innerHTML = `
    <thead>
      <tr>
        <th>Category</th>
        ${headCols}
        <th class="text-right">Total</th>
        <th class="text-right">Monthly Avg</th>
        <th class="text-right">YoY</th>
      </tr>
    </thead>
    <tbody>${rowsHtml || `<tr><td colspan="16" class="text-muted">No category data for this period.</td></tr>`}</tbody>`;
}

function renderYearlyBarChart(elId, monthly) {
  const el = document.getElementById(elId);
  const w = 860, h = 240, padL = 58, padR = 16, padT = 18, padB = 34;
  const maxY = Math.max(10000, ...monthly.map((m) => Math.max(m.income, m.expense + m.savings)));
  const slotW = (w - padL - padR) / monthly.length;
  const barW = Math.min(20, slotW * 0.34);

  const bars = monthly.map((m, i) => {
    const cx = padL + i * slotW + slotW / 2;
    const hInc = (m.income / maxY) * (h - padT - padB);
    const hOut = ((m.expense + m.savings) / maxY) * (h - padT - padB);
    return `
      <rect x="${cx - barW - 1}" y="${h - padB - hInc}" width="${barW}" height="${hInc}" rx="3" fill="#059669" opacity="0.85"/>
      <rect x="${cx + 1}" y="${h - padB - hOut}" width="${barW}" height="${hOut}" rx="3" fill="#0f766e" opacity="0.85"/>
      <text x="${cx}" y="${h - 12}" text-anchor="middle" font-size="10" fill="#64748b">${fmtMonthKey(m.month)}</text>`;
  }).join("");

  el.innerHTML = `
    <svg viewBox="0 0 ${w} ${h}" role="img" aria-label="Monthly income vs spending bar chart">
      <line x1="${padL}" y1="${padT}" x2="${w - padR}" y2="${padT}" stroke="#e2e8f0" stroke-dasharray="3,3"/>
      <line x1="${padL}" y1="${h - padB}" x2="${w - padR}" y2="${h - padB}" stroke="#cbd5e1"/>
      <text x="${padL - 8}" y="${padT + 4}" text-anchor="end" font-size="10" fill="#64748b">${fmtINR(maxY)}</text>
      <text x="${padL - 8}" y="${h - padB + 4}" text-anchor="end" font-size="10" fill="#64748b">₹0</text>
      ${bars}
    </svg>`;
}

// ---------- TRANSACTIONS ----------
async function loadTransactions() {
  const q = encodeURIComponent(document.getElementById("tx-search").value.trim());
  const cat = document.getElementById("tx-cat-filter").value;
  const st = document.getElementById("tx-status-filter").value;
  const data = await api(`/api/transactions?user_id=${state.userId}&q=${q}&category_id=${cat}&status=${st}`);

  const tbody = document.getElementById("tx-table-body");
  tbody.innerHTML = data.transactions.map((t) => `
    <tr>
      <td>${t.date}</td>
      <td><strong>${escapeHtml(t.merchant)}</strong><div class="list-item-meta">${escapeHtml(t.notes || "")}</div></td>
      <td><span class="badge badge-neutral">${escapeHtml(t.category_name || "Uncategorised")}</span></td>
      <td>${escapeHtml(t.mode)}</td>
      <td class="text-muted">${escapeHtml(t.account_name || "—")}</td>
      <td>
        <span class="badge ${t.status === "review" ? "badge-amber" : "badge-green"}">${t.status === "review" ? `Review (${Math.round(t.confidence * 100)}%)` : "Confirmed"}</span>
        <div class="list-item-meta">${escapeHtml(t.source)}</div>
      </td>
      <td class="text-right ${t.type === "income" ? "text-green" : ""}">${t.type === "income" ? "+" : ""}${fmtINR(t.amount)}</td>
      <td>
        ${t.status === "review" ? `<button class="btn btn-ghost btn-sm" onclick="confirmTx(${t.id})">Confirm</button>` : ""}
        <button class="btn btn-danger btn-sm" onclick="deleteTx(${t.id})">Del</button>
      </td>
    </tr>`).join("") || `<tr><td colspan="8" class="text-muted">No matching transactions.</td></tr>`;
}

async function confirmTx(id) {
  await api(`/api/transactions/${id}`, { method: "PUT", body: JSON.stringify({ status: "confirmed" }) });
  showToast("Transaction confirmed.");
  loadTransactions();
  loadMonthly();
}
async function deleteTx(id) {
  await api(`/api/transactions/${id}`, { method: "DELETE" });
  showToast("Transaction deleted.");
  loadTransactions();
}

// ---------- GOALS & SCENARIOS ----------
async function loadGoals() {
  const [gData, sData] = await Promise.all([
    api(`/api/goals?user_id=${state.userId}`),
    api(`/api/scenarios?user_id=${state.userId}`),
  ]);
  state.goals = gData.goals;

  const gWrap = document.getElementById("goals-grid");
  gWrap.innerHTML = gData.goals.map((g) => {
    const pct = g.target_amount > 0 ? Math.min(100, Math.round((g.current_saved / g.target_amount) * 100)) : 0;
    const rem = Math.max(0, g.target_amount - g.current_saved);
    const monthsLeft = g.monthly_contribution > 0 ? Math.ceil(rem / g.monthly_contribution) : "—";
    return `
      <div class="goal-card">
        <div class="goal-top">
          <div>
            <div class="goal-title">${escapeHtml(g.name)}</div>
            <div class="list-item-meta">${escapeHtml(g.template)} · Target ${g.target_date}</div>
          </div>
          <span class="badge ${g.priority === "High" ? "badge-rose" : "badge-teal"}">${g.priority}</span>
        </div>
        <div class="goal-amounts"><strong>${fmtINR(g.current_saved)}</strong> <span class="text-muted">of ${fmtINR(g.target_amount)} (${pct}%)</span></div>
        <div class="progress-track"><div class="progress-fill" style="width:${pct}%; background:#0f766e"></div></div>
        <div class="goal-meta">
          <span>Monthly: ${fmtINR(g.monthly_contribution)}</span>
          <span>Est. ${monthsLeft} mo left</span>
        </div>
        <div style="display:flex;justify-content:flex-end;">
          <button class="btn btn-danger btn-sm" onclick="deleteGoal(${g.id})">Remove</button>
        </div>
      </div>`;
  }).join("") || `<p class="text-muted">No goals yet. Add your first goal above.</p>`;

  const sWrap = document.getElementById("scenarios-list");
  sWrap.innerHTML = sData.scenarios.map((sc) => {
    const primaryGoal = gData.goals[0];
    let impactHtml = "";
    if (primaryGoal && primaryGoal.monthly_contribution > 0) {
      const rem = Math.max(0, primaryGoal.target_amount - primaryGoal.current_saved);
      const baseMo = Math.ceil(rem / primaryGoal.monthly_contribution);
      const newRem = Math.max(0, rem - (sc.one_time_event_amount || 0));
      const newContrib = Math.max(100, primaryGoal.monthly_contribution + (sc.contribution_delta || 0));
      const newMo = Math.ceil(newRem / newContrib);
      const savedMo = baseMo - newMo;
      impactHtml = `
        <div class="scenario-impact">
          <strong>Impact on ${escapeHtml(primaryGoal.name)}:</strong><br/>
          Current timeline: <b>${baseMo} mo</b> → Scenario: <b>${newMo} mo</b>
          ${savedMo > 0 ? `<span class="badge badge-green">${savedMo} mo faster</span>` : ""}
        </div>`;
    }
    return `
      <div class="scenario-card">
        <div class="scenario-title">${escapeHtml(sc.name)}</div>
        <p class="scenario-desc">${escapeHtml(sc.description || "")}</p>
        ${impactHtml}
        <div style="margin-top:10px;display:flex;justify-content:flex-end;">
          <button class="btn btn-danger btn-sm" onclick="deleteScenario(${sc.id})">Discard</button>
        </div>
      </div>`;
  }).join("") || `<p class="text-muted">No scenarios saved yet.</p>`;
}

async function deleteGoal(id) {
  await api(`/api/goals/${id}`, { method: "DELETE" });
  showToast("Goal removed.");
  loadGoals();
}
async function deleteScenario(id) {
  await api(`/api/scenarios/${id}`, { method: "DELETE" });
  showToast("Scenario discarded.");
  loadGoals();
}

// ---------- ACCOUNTS & BILLS ----------
async function loadAccounts() {
  const data = await api(`/api/accounts?user_id=${state.userId}`);
  document.getElementById("nw-assets").textContent = fmtINR(data.summary.assets);
  document.getElementById("nw-liabilities").textContent = fmtINR(data.summary.liabilities);
  document.getElementById("nw-total").textContent = fmtINR(data.summary.net_worth);

  // Income vs Expenditure summary across ALL accounts
  const cf = data.cashflow || { total_income: 0, total_expenditure: 0, total_savings: 0, total_transfers: 0, net_realised: 0 };
  document.getElementById("accounts-cashflow-summary").innerHTML = `
    <div class="list-item"><span>Total Income (Realised)</span><strong class="text-green">${fmtINR(cf.total_income)}</strong></div>
    <div class="list-item"><span>Total Expenditure (Needs, Wants, EMI)</span><strong class="text-rose">−${fmtINR(cf.total_expenditure)}</strong></div>
    <div class="list-item"><span>Savings &amp; SIP Allocations</span><strong class="text-teal">${fmtINR(cf.total_savings)}</strong></div>
    <div class="list-item"><span>Own-Account Transfers (Excluded)</span><strong class="text-muted">${fmtINR(cf.total_transfers)}</strong></div>
    <div class="list-item" style="background:var(--teal-soft);border-color:var(--teal)"><strong>Net Realised Surplus</strong><strong class="text-teal">${fmtINR(cf.net_realised)}</strong></div>
  `;

  renderPieChart("accounts-pie-chart", data.realised_breakdown || [], "Realised");

  document.getElementById("accounts-list").innerHTML = data.accounts.map((a) => {
    const bankMeta = a.account_number_masked
      ? ` · A/c ${escapeHtml(a.account_number_masked)}${a.ifsc_code ? ` · IFSC ${escapeHtml(a.ifsc_code)}` : ""}`
      : "";
    return `
    <div class="list-item">
      <div>
        <div class="list-item-title">${escapeHtml(a.name)}</div>
        <div class="list-item-meta">${escapeHtml(a.type)}${bankMeta} · ${escapeHtml(a.source)} · As of ${a.as_of_date}</div>
      </div>
      <div class="list-item-amt ${a.is_asset ? "text-green" : "text-rose"}">${a.is_asset ? "" : "−"}${fmtINR(a.balance)}</div>
    </div>`;
  }).join("");

  document.getElementById("recurring-list").innerHTML = data.recurring.map((r) => `
    <div class="list-item">
      <div>
        <div class="list-item-title">${escapeHtml(r.name)}</div>
        <div class="list-item-meta">${r.frequency} · Day ${r.due_day} · <span class="badge ${r.status === "confirmed" ? "badge-green" : "badge-amber"}">${r.status}</span></div>
      </div>
      <div class="list-item-amt">${fmtINR(r.amount)}</div>
    </div>`).join("");
}

function renderPieChart(elId, slices, centerTitle) {
  const el = document.getElementById(elId);
  if (!el) return;
  const total = slices.reduce((sum, s) => sum + Number(s.value || 0), 0);
  if (total <= 0) {
    el.innerHTML = `<p class="text-muted">No realised data yet to display chart.</p>`;
    return;
  }
  const r = 64, cx = 90, cy = 90, circ = 2 * Math.PI * r;
  let offset = 0;
  const arcs = slices.map((s) => {
    const frac = s.value / total;
    const dash = frac * circ;
    const arc = `<circle cx="${cx}" cy="${cy}" r="${r}" fill="transparent" stroke="${s.color}" stroke-width="26" stroke-dasharray="${dash.toFixed(2)} ${circ.toFixed(2)}" stroke-dashoffset="${(-offset).toFixed(2)}" transform="rotate(-90 ${cx} ${cy})" />`;
    offset += dash;
    return arc;
  }).join("");

  const legend = slices.map((s) => {
    const pct = ((s.value / total) * 100).toFixed(1);
    return `
      <div class="pie-legend-item">
        <div class="pie-legend-left">
          <span class="dot" style="background:${s.color}"></span>
          <span class="pie-legend-label" title="${escapeHtml(s.label)}">${escapeHtml(s.label)}</span>
        </div>
        <div class="pie-legend-val">${pct}% · ${fmtINR(s.value)}</div>
      </div>`;
  }).join("");

  el.innerHTML = `
    <div class="pie-svg-wrap">
      <svg viewBox="0 0 180 180" role="img" aria-label="${escapeHtml(centerTitle)} percentage pie chart">
        ${arcs}
        <text x="${cx}" y="${cy - 4}" text-anchor="middle" font-size="11" fill="#64748b" font-weight="600">${escapeHtml(centerTitle)}</text>
        <text x="${cx}" y="${cy + 14}" text-anchor="middle" font-size="13" fill="#0f172a" font-weight="700">${fmtINR(total)}</text>
      </svg>
    </div>
    <div class="pie-legend">${legend}</div>`;
}

// ---------- MODALS ----------
function showSafeToSpendModal() {
  const s = state.monthlySummary;
  if (!s) return;
  openModal("Safe-to-Spend Calculation", `
    <p class="text-muted">Plan from cash actually available. Expected future income (like unreceived bonuses) is excluded.</p>
    <div class="compact-list">
      <div class="list-item"><span>Liquid Bank / Cash Balance</span><strong>${fmtINR(s.liquid_balance)}</strong></div>
      <div class="list-item"><span>− Remaining Upcoming Bills</span><strong class="text-rose">−${fmtINR(s.upcoming_bills)}</strong></div>
      <div class="list-item"><span>− Remaining Planned Savings (SIP)</span><strong class="text-teal">−${fmtINR(s.planned_savings_remaining)}</strong></div>
      <div class="list-item" style="background:var(--teal-soft);border-color:var(--teal)"><strong>Safe to Spend This Month</strong><strong class="text-teal">${fmtINR(s.safe_to_spend)}</strong></div>
    </div>
    <p class="list-item-meta" style="margin-top:12px">Source: Local SQLite database · Updated ${s.as_of}</p>
  `);
}

async function submitJson(url, method, payload, errElId, btn, busyText) {
  const errEl = document.getElementById(errElId);
  if (errEl) errEl.classList.add("hidden");
  const origText = btn ? btn.textContent : "";
  if (btn) { btn.disabled = true; btn.textContent = busyText; }
  try {
    const res = await fetch(url, {
      method,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const raw = await res.text();
    let body = {};
    try { body = JSON.parse(raw); } catch (_) { body = { error: raw || `HTTP ${res.status}` }; }
    if (!res.ok) {
      if (errEl) {
        errEl.textContent = body.error || `Request failed (HTTP ${res.status}).`;
        errEl.classList.remove("hidden");
      }
      return null;
    }
    return body;
  } catch (err) {
    if (errEl) {
      errEl.textContent = `Network error: ${err.message}`;
      errEl.classList.remove("hidden");
    }
    return null;
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = origText; }
  }
}

function showBudgetModal(catId, name, planned, actual) {
  openModal(`Edit Budget — ${name}`, `
    <p class="text-muted">Actual spent in <strong>${state.month}</strong>: <strong>${fmtINR(actual)}</strong></p>
    <div id="bf-err" class="error-banner hidden"></div>
    <form id="budget-form">
      <div class="form-field">
        <label>Monthly Planned Budget (₹)</label>
        <input type="number" id="bf-amount" value="${planned}" min="0" step="0.01" required />
      </div>
      <div class="form-actions">
        <button type="button" class="btn btn-outline" onclick="closeModal()">Cancel</button>
        <button type="submit" class="btn btn-primary" id="bf-submit">Save Budget</button>
      </div>
    </form>`);
  document.getElementById("budget-form").onsubmit = async (e) => {
    e.preventDefault();
    const ok = await submitJson("/api/budgets", "PUT", {
      user_id: state.userId,
      category_id: catId,
      month_key: state.month,
      planned_amount: Number(document.getElementById("bf-amount").value),
    }, "bf-err", document.getElementById("bf-submit"), "Saving...");
    if (!ok) return;
    closeModal();
    showToast(`Budget updated for ${name}.`);
    loadMonthly();
  };
}

function showAddTxModal() {
  const catOpts = state.categories.map((c) => `<option value="${c.id}">${escapeHtml(c.name)}</option>`).join("");
  const accOpts = state.accounts.map((a) => `<option value="${a.id}">${escapeHtml(a.name)}</option>`).join("");
  const today = new Date().toISOString().slice(0, 10);
  openModal("Add Transaction", `
    <div id="tx-err" class="error-banner hidden"></div>
    <form id="tx-form">
      <div class="form-grid">
        <div class="form-field"><label>Date</label><input type="date" id="txf-date" value="${today}" required /></div>
        <div class="form-field"><label>Type</label><select id="txf-type"><option value="expense">Expense</option><option value="income">Income</option><option value="transfer">Own Transfer</option></select></div>
      </div>
      <div class="form-grid">
        <div class="form-field"><label>Amount (₹)</label><input type="number" id="txf-amount" min="0.01" step="0.01" placeholder="e.g. 500" required /></div>
        <div class="form-field"><label>Payment Mode</label><select id="txf-mode"><option>UPI</option><option>Card</option><option>NEFT</option><option>IMPS</option><option>AutoPay</option><option>Cash</option></select></div>
      </div>
      <div class="form-field"><label>Merchant / Description</label><input type="text" id="txf-merchant" placeholder="e.g. Swiggy, Rent, Salary" required /></div>
      <div class="form-grid">
        <div class="form-field"><label>Category</label><select id="txf-cat">${catOpts}</select></div>
        <div class="form-field"><label>Account</label><select id="txf-acc">${accOpts}</select></div>
      </div>
      <div class="form-actions">
        <button type="button" class="btn btn-outline" onclick="closeModal()">Cancel</button>
        <button type="submit" class="btn btn-primary" id="txf-submit">Save Transaction</button>
      </div>
    </form>`);
  document.getElementById("tx-form").onsubmit = async (e) => {
    e.preventDefault();
    const ok = await submitJson("/api/transactions", "POST", {
      user_id: state.userId,
      date: document.getElementById("txf-date").value,
      type: document.getElementById("txf-type").value,
      amount: Number(document.getElementById("txf-amount").value),
      mode: document.getElementById("txf-mode").value,
      merchant: document.getElementById("txf-merchant").value.trim(),
      category_id: document.getElementById("txf-cat").value ? Number(document.getElementById("txf-cat").value) : null,
      account_id: document.getElementById("txf-acc").value ? Number(document.getElementById("txf-acc").value) : null,
    }, "tx-err", document.getElementById("txf-submit"), "Saving...");
    if (!ok) return;
    closeModal();
    showToast("Transaction saved to database.");
    refreshCurrentTab();
  };
}

function showCsvImportModal() {
  const accOpts = state.accounts.map((a) => `<option value="${a.id}">${escapeHtml(a.name)}</option>`).join("");
  openModal("Import Statement CSV", `
    <p class="text-muted">Paste CSV rows with header: <code>date,amount,merchant,type,mode</code>. Duplicates are skipped automatically and imported items go to the Review Queue.</p>
    <div id="csv-err" class="error-banner hidden"></div>
    <form id="csv-form">
      <div class="form-field"><label>Target Account</label><select id="csv-acc">${accOpts}</select></div>
      <div class="form-field"><label>CSV Content</label><textarea id="csv-text" rows="6" placeholder="date,amount,merchant,type,mode&#10;2026-12-20,650,BigBasket,expense,UPI&#10;2026-12-21,1200,Metro Card,expense,UPI" required></textarea></div>
      <div class="form-actions">
        <button type="button" class="btn btn-outline" onclick="closeModal()">Cancel</button>
        <button type="submit" class="btn btn-primary" id="csv-submit">Import Rows</button>
      </div>
    </form>`);
  document.getElementById("csv-form").onsubmit = async (e) => {
    e.preventDefault();
    const res = await submitJson("/api/transactions/import", "POST", {
      user_id: state.userId,
      account_id: document.getElementById("csv-acc").value ? Number(document.getElementById("csv-acc").value) : null,
      csv: document.getElementById("csv-text").value,
    }, "csv-err", document.getElementById("csv-submit"), "Importing...");
    if (!res) return;
    closeModal();
    showToast(`Imported ${res.imported} row(s), skipped ${res.skipped} duplicate(s).`);
    loadTransactions();
    loadMonthly();
  };
}

function showAddGoalModal() {
  openModal("Create Financial Goal", `
    <div id="gf-err" class="error-banner hidden"></div>
    <form id="goal-form">
      <div class="form-field"><label>Goal Name</label><input type="text" id="gf-name" placeholder="e.g. New Laptop" required /></div>
      <div class="form-grid">
        <div class="form-field"><label>Template</label><select id="gf-tpl"><option>Emergency Fund</option><option>Annual Insurance</option><option>Travel</option><option>Home Purchase</option><option>Debt Payoff</option><option>Retirement</option><option>Custom</option></select></div>
        <div class="form-field"><label>Priority</label><select id="gf-pri"><option>High</option><option selected>Medium</option><option>Low</option></select></div>
      </div>
      <div class="form-grid">
        <div class="form-field"><label>Target Amount (₹)</label><input type="number" id="gf-target" min="100" step="0.01" required /></div>
        <div class="form-field"><label>Saved Already (₹)</label><input type="number" id="gf-saved" value="0" min="0" step="0.01" /></div>
      </div>
      <div class="form-grid">
        <div class="form-field"><label>Monthly Contribution (₹)</label><input type="number" id="gf-monthly" value="5000" min="0" step="0.01" /></div>
        <div class="form-field"><label>Target Date</label><input type="date" id="gf-date" value="2027-12-31" required /></div>
      </div>
      <div class="form-actions">
        <button type="button" class="btn btn-outline" onclick="closeModal()">Cancel</button>
        <button type="submit" class="btn btn-primary" id="gf-submit">Save Goal</button>
      </div>
    </form>`);
  document.getElementById("goal-form").onsubmit = async (e) => {
    e.preventDefault();
    const ok = await submitJson("/api/goals", "POST", {
      user_id: state.userId,
      name: document.getElementById("gf-name").value.trim(),
      template: document.getElementById("gf-tpl").value,
      priority: document.getElementById("gf-pri").value,
      target_amount: Number(document.getElementById("gf-target").value),
      current_saved: Number(document.getElementById("gf-saved").value),
      monthly_contribution: Number(document.getElementById("gf-monthly").value),
      target_date: document.getElementById("gf-date").value,
    }, "gf-err", document.getElementById("gf-submit"), "Saving...");
    if (!ok) return;
    closeModal();
    showToast("Goal created.");
    loadGoals();
  };
}

function showAddScenarioModal() {
  openModal("New What-If Scenario", `
    <div id="sc-err" class="error-banner hidden"></div>
    <form id="sc-form">
      <div class="form-field"><label>Scenario Name</label><input type="text" id="scf-name" placeholder="e.g. Save ₹3,000 more/month" required /></div>
      <div class="form-field"><label>Description</label><input type="text" id="scf-desc" placeholder="Cut dining & shopping slightly" /></div>
      <div class="form-grid">
        <div class="form-field"><label>Extra Monthly Contribution (₹)</label><input type="number" id="scf-contrib" value="3000" step="0.01" /></div>
        <div class="form-field"><label>One-Time Boost (₹, optional)</label><input type="number" id="scf-one" value="0" step="0.01" /></div>
      </div>
      <div class="form-actions">
        <button type="button" class="btn btn-outline" onclick="closeModal()">Cancel</button>
        <button type="submit" class="btn btn-primary" id="scf-submit">Save Scenario</button>
      </div>
    </form>`);
  document.getElementById("sc-form").onsubmit = async (e) => {
    e.preventDefault();
    const ok = await submitJson("/api/scenarios", "POST", {
      user_id: state.userId,
      name: document.getElementById("scf-name").value.trim(),
      description: document.getElementById("scf-desc").value.trim(),
      contribution_delta: Number(document.getElementById("scf-contrib").value),
      one_time_event_amount: Number(document.getElementById("scf-one").value),
    }, "sc-err", document.getElementById("scf-submit"), "Saving...");
    if (!ok) return;
    closeModal();
    showToast("Scenario saved.");
    loadGoals();
  };
}

function showAddAccountModal() {
  openModal("Link Bank Account / Add Account", `
    <p class="text-muted">Link a bank account using its Account Number and IFSC code. Never enter bank passwords, UPI PINs, or ATM PINs.</p>
    <div id="acc-err" class="error-banner hidden"></div>
    <form id="acc-form">
      <div class="form-field"><label>Account Name</label><input type="text" id="af-name" placeholder="e.g. SBI Savings" required /></div>
      <div class="form-grid">
        <div class="form-field"><label>Type</label><select id="af-type"><option>Bank</option><option>Investment</option><option>Cash</option><option>Wallet</option><option>Card</option><option>Loan</option></select></div>
        <div class="form-field"><label>Kind</label><select id="af-kind"><option value="1">Asset (you own)</option><option value="0">Liability (you owe)</option></select></div>
      </div>
      <div class="form-grid">
        <div class="form-field"><label>Account Number (A/c #)</label><input type="text" id="af-acnum" placeholder="e.g. 50100234891234" /></div>
        <div class="form-field"><label>IFSC Code</label><input type="text" id="af-ifsc" placeholder="e.g. SBIN0001234" style="text-transform:uppercase" /></div>
      </div>
      <div class="form-field"><label>Current Balance (₹)</label><input type="number" id="af-bal" value="0" step="0.01" required /></div>
      <div class="form-actions">
        <button type="button" class="btn btn-outline" onclick="closeModal()">Cancel</button>
        <button type="submit" class="btn btn-primary" id="af-submit">Link &amp; Save Account</button>
      </div>
    </form>`);
  document.getElementById("acc-form").onsubmit = async (e) => {
    e.preventDefault();
    const body = await submitJson("/api/accounts", "POST", {
      user_id: state.userId,
      name: document.getElementById("af-name").value.trim(),
      type: document.getElementById("af-type").value,
      is_asset: document.getElementById("af-kind").value === "1",
      account_number: document.getElementById("af-acnum").value.trim(),
      ifsc_code: document.getElementById("af-ifsc").value.trim().toUpperCase(),
      balance: Number(document.getElementById("af-bal").value),
    }, "acc-err", document.getElementById("af-submit"), "Saving...");
    if (!body) return;
    closeModal();
    showToast(`Account saved (${body.source}).`);
    await loadMeta();
    loadAccounts();
  };
}

function showNewProfileModal() {
  openModal("Create New Individual Profile (2-OTP Verification)", `
    <p class="text-muted">A valid Email ID and Mobile Number are mandatory. Both are verified using two separate 6-digit OTPs.</p>
    <div id="prof-err" class="error-banner hidden"></div>
    <form id="prof-form">
      <div class="form-field"><label>Full Name</label><input type="text" id="pf-name" placeholder="e.g. Rohan Verma" required /></div>
      <div class="form-grid">
        <div class="form-field"><label>City</label><input type="text" id="pf-city" value="Mumbai" /></div>
        <div class="form-field"><label>Monthly Salary (₹)</label><input type="number" id="pf-sal" value="95000" min="0" /></div>
      </div>
      <div class="form-grid">
        <div class="form-field"><label>Email ID (required)</label><input type="email" id="pf-email" placeholder="rohan@example.in" required /></div>
        <div class="form-field"><label>Mobile Number (required)</label><input type="tel" id="pf-phone" placeholder="+919876543210" required /></div>
      </div>
      <div style="margin-bottom:10px">
        <button type="button" class="btn btn-outline btn-sm" id="btn-send-reg-otp">Send Email &amp; Mobile OTPs</button>
      </div>
      <div id="reg-otp-demo" class="otp-demo-box hidden"></div>
      <div id="reg-otp-fields" class="form-grid hidden">
        <div class="form-field"><label>Email OTP</label><input type="text" id="pf-email-otp" maxlength="6" placeholder="6-digit Email OTP" /></div>
        <div class="form-field"><label>Mobile OTP</label><input type="text" id="pf-phone-otp" maxlength="6" placeholder="6-digit Mobile OTP" /></div>
      </div>
      <div class="form-actions">
        <button type="button" class="btn btn-outline" onclick="closeModal()">Cancel</button>
        <button type="submit" class="btn btn-primary" id="btn-create-prof" disabled>Verify OTPs &amp; Create</button>
      </div>
    </form>`);

  document.getElementById("btn-send-reg-otp").onclick = async () => {
    const errEl = document.getElementById("prof-err");
    errEl.classList.add("hidden");
    const email = document.getElementById("pf-email").value.trim();
    const phone = document.getElementById("pf-phone").value.trim();
    const res = await fetch("/api/auth/send-otp", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ email, phone, purpose: "register" }),
    });
    const body = await res.json();
    if (!res.ok) {
      errEl.textContent = body.error || "Could not send OTPs.";
      errEl.classList.remove("hidden");
      return;
    }
    const demo = document.getElementById("reg-otp-demo");
    demo.innerHTML = `Local demo OTPs (valid 10 min):<br/>Email OTP: <code>${body.email_demo_otp}</code> &nbsp;|&nbsp; Mobile OTP: <code>${body.phone_demo_otp}</code>`;
    demo.classList.remove("hidden");
    document.getElementById("reg-otp-fields").classList.remove("hidden");
    document.getElementById("btn-create-prof").disabled = false;
    showToast("OTPs sent to email and mobile.");
  };

  document.getElementById("prof-form").onsubmit = async (e) => {
    e.preventDefault();
    const errEl = document.getElementById("prof-err");
    errEl.classList.add("hidden");
    const res = await fetch("/api/profiles", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name: document.getElementById("pf-name").value,
        city: document.getElementById("pf-city").value,
        monthly_salary: Number(document.getElementById("pf-sal").value),
        email: document.getElementById("pf-email").value,
        phone: document.getElementById("pf-phone").value,
        email_otp: document.getElementById("pf-email-otp").value,
        phone_otp: document.getElementById("pf-phone-otp").value,
        payday: 1,
      }),
    });
    const body = await res.json();
    if (!res.ok) {
      errEl.textContent = body.error || "OTP verification failed.";
      errEl.classList.remove("hidden");
      return;
    }
    state.userId = body.id;
    closeModal();
    await loadProfiles();
    await loadMeta();
    await refreshCurrentTab();
    showToast("Verified & new individual profile created.");
  };
}

function showOtpLoginModal() {
  const cur = state.profiles.find((p) => p.id === state.userId) || {};
  openModal("Authenticate Entry — Dual OTP Sign-In", `
    <p class="text-muted">Verify access to <strong>${escapeHtml(cur.name || "your profile")}</strong> using separate OTPs sent to both your mobile number and email ID.</p>
    <div id="login-err" class="error-banner hidden"></div>
    <form id="otp-login-form">
      <div class="form-grid">
        <div class="form-field"><label>Email ID</label><input type="email" id="lf-email" value="${escapeHtml(cur.email || "")}" required /></div>
        <div class="form-field"><label>Mobile Number</label><input type="tel" id="lf-phone" value="${escapeHtml(cur.phone || "")}" required /></div>
      </div>
      <div style="margin-bottom:10px">
        <button type="button" class="btn btn-outline btn-sm" id="btn-send-login-otp">Send Both OTPs</button>
      </div>
      <div id="login-otp-demo" class="otp-demo-box hidden"></div>
      <div id="login-otp-fields" class="form-grid hidden">
        <div class="form-field"><label>Email OTP</label><input type="text" id="lf-email-otp" maxlength="6" placeholder="6-digit Email OTP" required /></div>
        <div class="form-field"><label>Mobile OTP</label><input type="text" id="lf-phone-otp" maxlength="6" placeholder="6-digit Mobile OTP" required /></div>
      </div>
      <div class="form-actions">
        <button type="button" class="btn btn-outline" onclick="closeModal()">Cancel</button>
        <button type="submit" class="btn btn-primary" id="btn-verify-login" disabled>Verify &amp; Enter App</button>
      </div>
    </form>`);

  const sendLoginBtn = document.getElementById("btn-send-login-otp");
  const verifyLoginBtn = document.getElementById("btn-verify-login");
  const loginForm = document.getElementById("otp-login-form");

  sendLoginBtn.onclick = async () => {
    const errEl = document.getElementById("login-err");
    errEl.classList.add("hidden");
    const email = document.getElementById("lf-email").value.trim();
    const phone = document.getElementById("lf-phone").value.trim().replace(/[\s-]/g, "");
    if (!email || !phone) {
      errEl.textContent = "Please enter both your email ID and mobile number.";
      errEl.classList.remove("hidden");
      return;
    }
    sendLoginBtn.disabled = true;
    sendLoginBtn.textContent = "Sending OTPs...";
    try {
      const res = await fetch("/api/auth/send-otp", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          user_id: state.userId,
          email,
          phone,
          purpose: "login",
        }),
      });
      const raw = await res.text();
      let body = {};
      try { body = JSON.parse(raw); } catch (_) { body = { error: raw || `HTTP ${res.status}` }; }
      if (!res.ok) {
        errEl.textContent = body.error || `Could not send OTPs (HTTP ${res.status}).`;
        errEl.classList.remove("hidden");
        return;
      }
      const demo = document.getElementById("login-otp-demo");
      demo.innerHTML = `Local demo OTPs (valid 10 min):<br/>Email OTP: <code>${body.email_demo_otp}</code> &nbsp;|&nbsp; Mobile OTP: <code>${body.phone_demo_otp}</code>`;
      demo.classList.remove("hidden");
      document.getElementById("login-otp-fields").classList.remove("hidden");
      verifyLoginBtn.disabled = false;
      showToast("OTPs sent to email and mobile.");
    } catch (err) {
      errEl.textContent = `Network error while sending OTPs: ${err.message}`;
      errEl.classList.remove("hidden");
    } finally {
      sendLoginBtn.disabled = false;
      sendLoginBtn.textContent = "Send Both OTPs";
    }
  };

  loginForm.onsubmit = async (e) => {
    e.preventDefault();
    const errEl = document.getElementById("login-err");
    errEl.classList.add("hidden");
    const email = document.getElementById("lf-email").value.trim();
    const phone = document.getElementById("lf-phone").value.trim().replace(/[\s-]/g, "");
    const emailOtp = document.getElementById("lf-email-otp").value.trim();
    const phoneOtp = document.getElementById("lf-phone-otp").value.trim();
    if (!emailOtp || !phoneOtp) {
      errEl.textContent = "Please enter both the 6-digit Email OTP and Mobile OTP.";
      errEl.classList.remove("hidden");
      return;
    }
    verifyLoginBtn.disabled = true;
    verifyLoginBtn.textContent = "Verifying...";
    try {
      const res = await fetch("/api/auth/verify-otp", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, phone, email_otp: emailOtp, phone_otp: phoneOtp, purpose: "login" }),
      });
      const raw = await res.text();
      let body = {};
      try { body = JSON.parse(raw); } catch (_) { body = { error: raw || `HTTP ${res.status}` }; }
      if (!res.ok) {
        errEl.textContent = body.error || `Invalid OTPs (HTTP ${res.status}).`;
        errEl.classList.remove("hidden");
        return;
      }
      closeModal();
      showToast("Dual OTP authentication successful.");
    } catch (err) {
      errEl.textContent = `Network error while verifying OTPs: ${err.message}`;
      errEl.classList.remove("hidden");
    } finally {
      verifyLoginBtn.disabled = false;
      verifyLoginBtn.textContent = "Verify & Enter App";
    }
  };
}

document.addEventListener("DOMContentLoaded", init);
