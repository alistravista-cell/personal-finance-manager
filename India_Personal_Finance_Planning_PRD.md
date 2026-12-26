# Product Requirements Document
## India-first personal finance planning app

**Status:** Working draft for founder review  
**Version:** 0.3  
**Product:** Working name TBD  
**Market assumption:** India-first consumer product, English-first MVP with Hindi-ready architecture  
**Regulatory note:** This PRD identifies design constraints for product planning. Indian counsel and relevant regulated partners must confirm applicability before launch.

## 1. Product summary

Build a personal finance planning app for salaried individuals in India. It connects salary, everyday spending, upcoming bills, savings goals, and future cash flow. Users should be able to understand where their money went each month, compare spending across a financial year, and see how a practical budget change affects a goal.

The product should fit salaried-user money realities: monthly salary credits, UPI-heavy spending, multiple bank accounts and cards, rent, EMIs, subscriptions, annual insurance premiums, planned family support, bonuses, and goals such as an emergency reserve, a home, travel, or retirement. Users should get value without linking every account or manually classifying every transaction.

The app is a planning and tracking tool in the MVP. It does not execute payments, distribute products, or recommend specific securities. Investment advice and any regulated activity require separate legal review and, where required, an appropriately registered partner or entity.

## 2. Problem statement

Salaried users often have to piece together transaction history, category budgets, annual spending patterns, and goal projections across separate tools. They may see that a category went over budget without seeing its impact on the rest of the month or a savings goal. Manual upkeep and uncertain account connections can make a plan go stale.

## 3. Product goals

1. Give a user a reliable view of current cash flow, upcoming obligations, and a safe-to-spend estimate.
2. Show how day-to-day choices affect selected goals, with understandable assumptions and editable scenarios.
3. Keep the plan useful when data is incomplete, stale, or manually entered.
4. Make monthly and financial-year spending patterns easy to understand and act on.
5. Collect, use, and share financial data only through transparent, purpose-bound, permissioned flows.

### Non-goals for MVP

- Making UPI payments, holding funds, or initiating transfers.
- Providing personalised recommendations to buy, sell, or hold securities or investment products.
- Filing income tax returns or providing definitive tax advice.
- Lending, credit underwriting, insurance distribution, or investment execution.
- Claiming complete account coverage before integrations and data quality are validated.

## 4. Target user and Indian scenarios

| User | Job to be done | Relevant scenarios |
|---|---|---|
| Salaried individual in India | Plan a monthly salary, control category spending, meet obligations, and make steady progress toward goals | Salary on a known date, rent, UPI spends, card bill, EMI, SIP/insurance payment, annual bonus, annual premium, travel or family-support expense |
| Salaried user with limited finance-app experience | Get a useful plan without learning complex budgeting terminology | Quick setup, simple category plan, auto-suggested transaction labels, manual/import option, plain-language monthly review |

The initial beachhead is salaried individuals. Research should validate the first salary band, city mix, language needs, and willingness to pay within this audience.

## 5. Product principles

- **Plan from cash actually available.** Do not treat projected income as received money.
- **Show uncertainty.** Distinguish confirmed transactions, user estimates, and model projections.
- **Explain every insight.** Show inputs and the reason a forecast or prompt changed.
- **Make automation reviewable.** Users can correct categories and rules; corrections improve future classification.
- **Keep setup light.** A user should be able to create a useful plan from a salary amount and a few common obligations.
- **No credential harvesting.** Never ask for bank passwords, UPI PINs, OTPs, or card PINs.
- **Localise the financial calendar.** Support Indian rupees, Indian date formats, Indian financial-year views, and Indian bill/income patterns.

## 6. Core user journeys

### 6.1 First plan without account linking

1. User chooses a simple or detailed setup.
2. Enters monthly take-home salary, payday, essential expenses, debt/EMIs, and one goal; may skip unknown fields.
3. App creates an initial cash-flow calendar and marks assumptions as estimates.
4. User adds a few transactions manually or imports a supported statement file.
5. App provides a next-30-day view and one suggested planning action, with its calculation visible.

### 6.2 Connect data with consent

1. User sees what data categories are requested, why, for what period, and how often.
2. Where eligible and available, an approved Account Aggregator (AA) flow obtains explicit user consent.
3. User can review, renew, pause, or revoke data-sharing consent and see the associated purpose and data recipient.
4. App labels last-sync time and coverage; stale or missing data is never presented as current.

### 6.3 Plan spending against goals

1. User creates a goal (amount, target date, priority, current saved amount, optional recurring contribution).
2. User changes spending, contribution, date, or one-time event in a scenario.
3. Forecast updates cash balances and goal progress together.
4. App explains the impact and lets the user compare scenarios without overwriting the active plan.

## 7. Functional requirements

### 7.1 Accounts, transactions, and data intake

| ID | Requirement | Priority | Acceptance criteria |
|---|---|---|---|
| DATA-01 | Support user-entered accounts, balances, recurring income/expense, assets, and liabilities. | P0 | A user can create and edit an account without connecting a bank; balances carry an “as of” date. |
| DATA-02 | Support statement import for a narrowly defined MVP set of formats, with a preview and duplicate detection. | P0 | Before import, the user can review parsed rows, date, amount, and account; rejected rows are reported. |
| DATA-03 | Offer AA-based account-data linking only through a legally reviewed, eligible integration path. | P1 | Consent purpose, data types, period, frequency/expiry, recipient, status, and revoke path are visible in-app. |
| DATA-04 | Never collect bank login credentials, UPI PIN, OTP, or card PIN. | P0 | No product screen or support flow requests these secrets. |
| DATA-05 | Track source and freshness per account and transaction. | P0 | Every balance or transaction view indicates linked/manual/imported source and last updated date. |
| DATA-06 | Let users edit category, merchant, account, notes, and transaction split; support recurring rules. | P0 | User correction is retained and the next matching transaction follows the chosen rule, with undo. |
| DATA-07 | Categorise common salaried-user transaction patterns, including UPI, IMPS, NEFT/RTGS, card, ATM, cash, EMI, SIP, rent, bills, subscriptions, and transfers. | P0 | Classification uses a confidence threshold; low-confidence items are queued for review rather than silently treated as certain. |
| DATA-08 | Treat transfers between owned accounts separately from income/spending. | P0 | A matched transfer does not inflate income or expenses; user can resolve unmatched transfer candidates. |

### 7.2 Monthly budget and spending dashboard

| ID | Requirement | Priority | Acceptance criteria |
|---|---|---|---|
| BUD-01 | Provide monthly spending plans with category groups, planned amount, actual, and remaining. | P0 | Users can create, edit, and carry forward a plan; app explains treatment of refunds and transfers. |
| BUD-02 | Support flexible budgeting modes: simple category limits and detailed allocate-available-money mode. | P1 | User can switch modes without losing transaction history or goal data. |
| BUD-03 | Provide a monthly dashboard with category-wise spending, budget, remaining amount, and month-to-date trend. | P0 | User can open a category to see transactions; totals exclude internal transfers and identify refunds. |
| BUD-04 | Provide a yearly dashboard by Indian financial year, with category totals by month and year-over-year comparison when prior-year data exists. | P0 | User can compare category spending month by month, see annual total and average, and identify changes without mixing calendar and financial years. |
| BUD-05 | Show category budget vs actual and highlight categories that are likely to exceed the plan before month-end. | P0 | Projection labels the remaining-days assumption and lets the user adjust the budget or dismiss the alert. |
| BUD-06 | Provide recurring bills, subscriptions, EMIs, and annual expense planning. | P0 | User sees expected amount/date and can mark it confirmed, estimated, or changed. |
| BUD-07 | Show a projected “safe to spend” figure for the rest of the month. | P0 | Calculation subtracts known upcoming obligations and planned savings from available funds; inputs and freshness are inspectable. |
| BUD-08 | Include user-controlled reminders for upcoming obligations and monthly review. | P1 | User controls timing and channel and can dismiss or correct a reminder. |

#### Dashboard views

- **Monthly view:** salary received, total spent, planned savings, upcoming bills, remaining safe-to-spend amount, and category-wise budget versus actual.
- **Yearly view:** default to the Indian financial year, with an option for calendar year; show each category’s month-by-month spend, annual total, monthly average, and comparison with the previous equivalent period when data exists.
- **Category drill-down:** select a category to see included transactions, recurring items, refunds, and the month/year trend. Users can correct category assignments from this view.
- **Planning insight:** call out a small number of useful changes, such as a category rising versus the prior period or an annual expense approaching. Explain the comparison and data coverage; do not present a raw increase as a judgement.
- **Incomplete history:** if the user has less than a full month or year of data, label the period as partial and avoid presenting it as a complete-period comparison.

### 7.3 Forecasting and scenarios (PocketSmith-inspired capability)

| ID | Requirement | Priority | Acceptance criteria |
|---|---|---|---|
| FC-01 | Show a daily/weekly/monthly cash-flow calendar and projected account balance for a chosen horizon. | P0 | Forecast includes recurring and one-off events and marks actual vs projected values distinctly. |
| FC-02 | Support multiple forecast scenarios without changing the current plan. | P0 | User can duplicate a scenario, change assumptions, compare outcomes, and discard it. |
| FC-03 | Model one-time events such as fees, travel, vehicle purchase, medical cost, bonus, or home deposit. | P0 | Event can have amount, date/range, certainty, and funding source; forecast reflects it. |
| FC-04 | Support monthly salary, salary credit date, and one-time salary-related income such as bonus or reimbursement. | P0 | Bonus/reimbursement can be marked expected or received; expected amounts are excluded from “available now.” |
| FC-05 | Allow forecasts by financial year (April–March) and calendar year. | P0 | Reports and goal views identify the selected period and do not silently mix conventions. |
| FC-06 | Provide long-range goal projections with explicit user-editable assumptions. | P1 | Projection labels nominal vs inflation-adjusted values and shows assumptions; no guaranteed outcome language. |
| FC-07 | Handle stale, missing, or conflicting inputs with transparent warnings and fallback estimates. | P0 | User sees which forecast elements are incomplete and can continue with manual estimates. |

### 7.4 Goals and the spending-to-goals bridge (Gap 1)

| ID | Requirement | Priority | Acceptance criteria |
|---|---|---|---|
| GOAL-01 | Let users create goals with name, target amount, target date, priority, saved amount, and planned contributions. | P0 | At least one goal can be created during onboarding, and missing optional values do not block setup. |
| GOAL-02 | Link budget categories, accounts, and recurring contributions to a goal while preventing double counting. | P0 | A rupee is not simultaneously counted as available cash, spent, and saved toward a goal. |
| GOAL-03 | Show how a change to recurring spending or saving changes the goal timeline and near-term balance forecast. | P0 | A scenario gives a before/after comparison and identifies the changed inputs. |
| GOAL-04 | Show goal trade-offs, such as changing the target date, contribution, or spending plan. | P1 | Users can compare at least two scenarios side by side, including monthly cash-flow effects. |
| GOAL-05 | Support salaried-user goal templates: emergency fund, annual insurance premium, travel, home/vehicle purchase, family support, debt payoff, and retirement. | P0 | Templates are editable and do not imply that the listed goals fit every user. |
| GOAL-06 | Explain progress in plain language and avoid investment-product recommendations. | P0 | Prompts describe cash-flow actions and disclose assumptions; no securities-specific buy/sell/hold output. |

### 7.5 Low-friction planning and automation (Gap 2)

| ID | Requirement | Priority | Acceptance criteria |
|---|---|---|---|
| AUTO-01 | Offer a quick-start plan that collects only income, essential expenses, debts/EMIs, and one goal. | P0 | A usable 30-day view can be produced in under five minutes in moderated usability testing. |
| AUTO-02 | Use rules and categorisation suggestions to reduce repetitive transaction work. | P0 | Users can accept, edit, or dismiss suggestions; confidence and correction history are respected. |
| AUTO-03 | Ask users to review only low-confidence transactions and material plan changes. | P0 | A review queue prioritises uncertainty and impact, not every transaction equally. |
| AUTO-04 | Permit manual, statement-import, and linked-account workflows to coexist. | P0 | User can change data source or maintain an offline/manual account without restarting setup. |
| AUTO-05 | Provide optional weekly or monthly check-ins summarising exceptions and decisions. | P1 | User controls frequency and can complete or skip; no guilt-oriented language. |
| AUTO-06 | Keep an audit trail of automated changes and allow undo. | P0 | User can identify what changed, why, and reverse it. |
| AUTO-07 | Use accessible plain-language labels and support Hindi localization without changing core calculations. | P1 | Critical money concepts have approved English/Hindi strings and locale-safe number/date formatting. |

### 7.6 Net worth and reporting

| ID | Requirement | Priority | Acceptance criteria |
|---|---|---|---|
| NW-01 | Show a simple net-worth view from user-selected assets and liabilities, including bank balances, loans, and optional EPF/NPS or investments. | P1 | User can exclude an item and see balance dates; manually entered values are labelled with their source/date. |
| NW-02 | Export user data in a common machine-readable format. | P1 | Export includes user-entered and imported data as allowed by source terms and applicable law. |

## 8. India-specific product requirements

- Currency is INR with Indian digit grouping, e.g. ₹1,00,000; allow other currencies for foreign accounts where feasible.
- Support Indian Financial Year (1 April–31 March), calendar year, and custom date ranges.
- Provide categories for UPI/QR, cash, bank transfer, debit/credit card, bill payment, wallet, EMI, rent, groceries, transport, dining, subscriptions, insurance, medical/family support, taxes, and investments as transaction labels.
- Do not assume a UPI payment is discretionary spending; allow split, transfer, and reimbursement classification.
- Account data availability may vary by bank, account type, AA ecosystem participation, and consent flow. Product must not promise universal syncing.
- Include Indian language and low-bandwidth considerations in architecture; validate launch language with salaried users.
- Design for phones first, with a responsive web view for detailed monthly and yearly review.
- Make manual tracking a first-class route for users who do not want or cannot use account linking.

## 9. Regulatory and compliance design constraints

This section is an implementation checklist for legal review, not legal advice.

### 9.1 RBI Account Aggregator ecosystem

The RBI’s 2025 NBFC-AA Directions describe AA as a regulated activity requiring RBI registration to conduct the business of account aggregation, and require explicit consent for retrieval, sharing, or transfer of financial information. They also state that information use or disclosure is limited to what the consent artefact specifies. See [RBI NBFC-AA Directions, 2025](https://www.rbi.org.in/Scripts/BS_ViewMasDirections.aspx?id=12936).

**Product implications:**

- Do not market the app as an AA or conduct AA business unless the company has the required authorisation.
- For the MVP, evaluate a compliant partnership/integration with an authorised AA and the appropriate Financial Information User arrangements. Confirm the exact role and obligations with counsel and the partner.
- Present consent purpose, information type, period, frequency/expiry, recipient, and revocation status clearly; retain a user-accessible consent history where required by the role and integration.
- Do not request or store bank credentials, PINs, or OTPs. Use the AA’s authorised consent and authentication flow.
- Keep data use within the stated purpose. Define retention, deletion, incident handling, and vendor access based on the app’s role and legal review.

### 9.2 Digital Personal Data Protection Act and Rules

India’s Digital Personal Data Protection Act, 2023 and Digital Personal Data Protection Rules, 2025 are relevant to personal-data processing. The Rules’ commencement is phased, so counsel must map the product’s launch timeline and obligations to the provisions in force at that time. See [MeitY DPDP Rules, 2025](https://www.meity.gov.in/documents/act-and-policies/digital-personal-data-protection-rules-2025-gDOxUjMtQWa) and [DPDP Act, 2023](https://www.meity.gov.in/static/uploads/2024/06/2bf1f0e9f04e6fb4f8fef35e82c42aa5.pdf).

**Product implications:**

- Use clear, purpose-specific notices and obtain valid consent where required; avoid bundling optional analytics/marketing consent into core planning access.
- Provide routes to withdraw consent, request applicable rights, correct data, and delete an account, subject to lawful retention requirements.
- Minimise collection; restrict staff and vendor access; maintain a breach response process and documented data inventory.
- Design age/guardian handling and retention rules with counsel before allowing minors to create accounts.
- Review processors, cross-border processing, data retention, security, and any special obligations that apply to the company’s designation or scale.

### 9.3 SEBI investment-advice boundary

SEBI’s Investment Advisers Regulations cover investment advice, including financial planning in the regulatory definition. SEBI’s published regulations are amended over time. See [SEBI Investment Advisers Regulations, current consolidated page](https://www.sebi.gov.in/legal/regulations/feb-2025/securities-and-exchange-board-of-india-investment-advisers-regulations-2013-last-amended-on-february-10-2025-_92319.html) and [SEBI IA FAQs](https://www.sebi.gov.in/sebi_data/attachdocs/1424862077270.pdf).

**Product implications:**

- Keep MVP outputs to budgeting, cash-flow arithmetic, user-defined goal tracking, and educational information unless legal review confirms the intended feature is permitted.
- Do not give personalised security/product recommendations, risk-profile-based portfolios, or prompts that direct investment decisions without the required regulatory pathway.
- Have counsel review goal projections, retirement screens, product links, monetisation, affiliate relationships, and any “recommended” language. A disclaimer alone may not change the regulatory character of a feature.
- If personalised investment advice becomes a product goal, scope an SEBI-compliant operating model and suitability/disclosure/recordkeeping requirements before implementation.

### 9.4 Payments and UPI

NPCI describes UPI AutoPay as a mandate for recurring debits such as bills, EMIs, subscriptions, insurance, and mutual funds. The product should treat UPI as a transaction source and planning context unless it separately pursues a payment role. See [NPCI UPI AutoPay](https://www.npci.org.in/product/autopay).

**Product implications:**

- MVP can identify or manually track recurring UPI-related obligations; do not initiate or modify mandates.
- If a future feature initiates, manages, or presents UPI mandates, obtain payment counsel and authorised PSP/TPAP partner review of NPCI/RBI requirements and flows.
- Never ask for a UPI PIN to connect accounts or create a plan.

### 9.5 Compliance launch gates

1. Legal classification memo for the company’s role: planning app, AA ecosystem participant, data fiduciary, payment participant, distributor, or adviser.
2. Approved architecture and contracts for AA/financial-data integration, if included.
3. DPDP data map, consent/notice copy, rights handling, retention schedule, and incident plan.
4. SEBI review of projections, personalised guidance, product links, and revenue model.
5. Security assessment and vendor review before live financial data is processed.
6. Consumer-facing terms, grievance channel, and clear support/escalation ownership.

## 10. MVP scope and sequencing

### MVP (P0)

- INR and Indian financial-year support.
- Manual accounts, balances, transactions, recurring income/expenses, EMIs, assets, and liabilities.
- CSV/statement import for one or two validated formats.
- Lightweight budget, upcoming obligations, cash-flow calendar, and safe-to-spend estimate.
- Goal setup and “spending change to goal impact” scenario comparison.
- Low-confidence categorisation review, editable recurring rules, and undoable automation.
- Monthly and financial-year dashboards with category-wise actual, budget, trend, and comparisons.
- Data freshness, source labels, export/delete controls, privacy notice, and consent records relevant to implemented integrations.
- No AA linking until partner, role, and legal gates are met.

### Next release (P1)

- AA-based account aggregation through an authorised and legally reviewed path.
- More detailed scenario comparisons and long-range projections.
- Hindi localization and additional Indian language research.
- Optional user-controlled check-ins and reminders.
- Additional statement formats and data-quality coverage.

### Later (P2, separate legal review)

- No additional P2 scope is committed in this PRD. Add features only after validating a need among salaried users and completing the relevant legal review.

## 11. Success metrics

### North-star candidate

**Monthly active planners:** users who review or update a plan and complete at least one meaningful planning action (e.g., adjust a budget, review a flagged item, update a goal scenario) within a month.

### MVP measures

- Activation: percentage of new users who create a usable 30-day plan and at least one goal.
- Time-to-first-plan: median time from signup to a usable first forecast.
- Planning-to-action: percentage of users who make a plan change after viewing a goal impact comparison.
- Review burden: median number of user corrections/reviews needed per 100 imported transactions after the first month.
- Forecast usefulness: percentage of users who report that the cash-flow forecast helped them anticipate an obligation or change a decision.
- Data reliability: percentage of linked/imported balances shown with current freshness metadata; rate of duplicate or misclassified transactions corrected by users.
- Dashboard engagement: share of active users who review the monthly or financial-year dashboard and open at least one category detail.
- Trust: consent completion/withdrawal success, deletion/export completion, support issues involving data access or unclear sharing.
- Retention: week-4 and month-3 active planning, segmented by manual vs connected-data setup and user type.

Do not optimise for the volume of linked accounts or financial products clicked; those may conflict with user trust and planning outcomes.

## 12. Risks and mitigations

| Risk | Mitigation |
|---|---|
| AA connectivity or data coverage is inconsistent | Start with manual/import flows, show coverage and freshness, and validate partner coverage before promising connectivity. |
| Categorisation errors reduce trust | Confidence thresholds, review queue, editable rules, correction history, and undo. |
| Forecasts imply certainty | Show estimates and ranges, expose assumptions, separate actuals from projections, and avoid guaranteed language. |
| App crosses into regulated advice unintentionally | Keep MVP to user-directed cash-flow planning; require legal review for personalised investment or tax features and monetisation. |
| Category totals are misleading because transactions are duplicated or misclassified | Show data coverage, allow edits, exclude matched transfers, and identify low-confidence transactions. |
| Users mistake the app for a bank/payment provider | Plainly identify the app’s role; do not imply custody, payment execution, or comprehensive data coverage. |

## 13. Open product decisions for founder review

These questions determine the product’s positioning and MVP boundary:

1. **What is the initial planning promise?** “Know what is safe to spend this month” or “see where salary went and plan the year”?
2. **How should the app be monetised?** Free core, subscription, employer/financial-wellness offering, or another model? Avoid product commissions unless regulatory review supports the model.
3. **What should the first account-data path be?** Manual + CSV first, or AA integration in the first launch (subject to partner and regulatory gates)?
4. **Which language should the first release support alongside English, if any?** Hindi or another language based on the target cohort?
5. **Should the first release include EPF/NPS and investment balance tracking, or focus on bank accounts, cards, loans, budgets, and goals?**

## 14. Research plan before build commitment

- Interview 8–12 salaried individuals across salary bands, cities, languages, and life stages.
- Test onboarding with a no-link path and an imported statement; measure time, comprehension, and perceived effort.
- Validate the Indian taxonomy against real, consented and appropriately handled sample statements; do not use customer financial data without a lawful basis and safeguards.
- Prototype “what if I change this expense?” and test whether users understand both cash-flow and goal effects.
- Validate AA partner coverage, data types, availability, consent lifecycle, and commercial terms before committing to launch dates.
- Run a legal review of app positioning, wording, data flows, incentives, and any personalised financial output.

## 15. Source notes

Competitor inspiration is based on public product descriptions: [PocketSmith](https://www.pocketsmith.com/) for cash-flow forecasting and calendar-led planning; [Monarch](https://www.monarch.com/for-couples) for account aggregation, budgets, reports, and goal tracking; [YNAB](https://www.ynab.com/features) for category-based planning. The proposed scope keeps the capabilities most relevant to a salaried Indian user and does not copy proprietary implementation or interface design.

Regulatory links are embedded in Section 9. Legal and product requirements must be rechecked against the rules and guidance in force for the actual launch date.
