# Unit Economics

**All numbers below are planning assumptions, not Meterline/Lecortar actuals.** Meterline is fictional in the assignment, and the repository contains no invoices, paying customers, contract values, sales payroll, churn, or hosting bills. Before using these figures commercially, confirm the revenue-recognition model, capacity margin, and observed funnel.

## Value and gross-margin scenario

Assume a converted customer commits to $30,000 of annual LLM API capacity and Meterline retains a 20% gross margin after supplier capacity cost. That yields $30,000 × 20% = **$6,000 annual gross profit per customer**, or $500/month before sales, support, hosting, and overhead. The $30,000 is capacity billings, not automatically software ARR. If Meterline acts as an agent and recognizes only its retained fee as recurring revenue, $6,000/customer is a possible net annual-revenue assumption; finance must confirm this treatment. If it records the full contract as revenue, ARR and gross-margin arithmetic must be reported separately.

## Funnel assumptions

Use an illustrative `completed report → consultation booked` rate of 10% and `consultation → paying capacity customer` rate of 20%. Combined report-to-customer conversion is `0.10 × 0.20 = 0.02`, or 2%. At 1,000 completed reports, the scenario produces 100 calls and 20 customers. At $6,000 net recurring revenue/customer, that is `20 × $6,000 = $120,000` annual recurring revenue run-rate, if the accounting assumption above is valid.

To reach $1,000,000 net ARR at $6,000/customer requires `ceil($1,000,000 / $6,000) = 167 customers`, representing about `$1,002,000` net ARR. At a 2% conversion rate that requires `167 / 0.02 = 8,350` completed reports and `8,350 × 10% = 835` consultation calls. Across 18 months this is an average of about 464 reports, 46 calls, and 9–10 wins per month. The 30-day plan's first 100 reports is only an initial channel test, not enough to prove this growth path.

## CAC by proposed channel

Assume founder time costs $50/hour and paid-media spend is $0. These are labor-only scenarios:

| Channel from GTM plan | Assumed labor cost | Assumed reports × 2% conversion | Scenario CAC |
|---|---:|---:|---:|
| Technical posts and community replies: 16 hours × $50 | $800 | 400 reports → 8 customers | $100 |
| Newsletter/editor outreach: 8 hours × $50 | $400 | 200 reports → 4 customers | $100 |
| Meterline account-manager invitations: 12 hours × $50 | $600 | 300 reports → 6 customers | $100 |

These CAC estimates exclude support, product engineering, hosting, email, taxes, and any sales commission. At $500 monthly gross profit per customer, a $100 CAC has a modeled 0.2-month gross-profit payback (`$100 / $500`); this optimistic result depends on the assumed 20% margin and conversion. If close rate halves, reports and channel CAC roughly double. Measure real cohort conversion before deciding whether the channel is profitable.

## What must be true

The $1M-in-18-month scenario requires Meterline to offer a real eligible capacity product, sustain an average $30k annual contract, retain 20% gross margin, recognize $6k/customer as recurring net revenue, acquire 167 customers, convert 2% of completed reports, and maintain capacity/supplier terms. It also requires more than 8,350 qualified report completions and an expanding channel beyond the initial 100-user test. None of these conditions has been demonstrated by repository data. If the economics use pass-through revenue instead of net recurring commission, do not call capacity throughput “ARR”; restate the goal in booked capacity, net revenue, or gross profit as appropriate.
