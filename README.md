# Loan Schedule and Payments Calculator

A Python 3.10+ fixed-schedule loan calculator that generates an equal-installment amortization schedule, posts payments using a strict waterfall, and computes late penalties with a grace period.

Uses only the Python standard library (`decimal`, `dataclasses`, `datetime`, `unittest`) — no third-party dependencies required.

## How to Run

**Run the loan schedule & payment scenario:**
```bash
python3 main.py
```

**Run the automated test suite:**
```bash
python3 -m unittest discover -s tests -v
```

## Assumptions & Design Notes

- **Exact decimal arithmetic:** All money and rate calculations use `decimal.Decimal` rounded to 2 decimal places with `ROUND_HALF_UP`. Passing `float` values raises `TypeError`.
- **Fixed schedule & final installment:** The amortization schedule is generated once and does not change after partial or late payments. Installments 1–11 use the rounded equal installment (`9,455.96`), while installment 12 pays off the exact remaining principal (`9,270.56` + `185.41` interest = `9,455.97`) so the ending balance is `0.00`.
- **Penalty & grace period:** Late penalty is `0.1%` per calendar day on an installment's unpaid `interest + principal`, assessed on the payment date. Payments `<= 3` days after the due date incur `0.00` penalty; after day 3, penalty counts from the due date itself. If an installment receives subsequent late payments on later dates, only the incremental days since the last assessment are billed on the remaining unpaid base to prevent double-charging.
- **Payment waterfall & excess:** Payments are applied in chronological order to installments with `due_date <= payment_date` (oldest first), allocating **penalty → interest → principal**. Any amount exceeding currently due obligations is recorded as `unapplied_amount` rather than applied to future installments.
- **Status reporting:** `outstanding_principal` is the sum of unpaid principal across all installments in the schedule; `past_due_amount` is the sum of unpaid `interest + principal` for installments with `due_date < as_of_date`; `unpaid_penalty` is any assessed penalty not yet covered by payments.

## Time Spent

~50 minutes (implementation, edge-case checks, unit tests, and documentation).

## Program Output

```text
1. FULL AMORTIZATION SCHEDULE
   Principal: PHP 100,000.00 | Rate: 2%/mo | Term: 12 months | Release: 2027-01-15

Inst  Due Date     Installment    Interest    Principal       Balance
---------------------------------------------------------------------
   1  2027-02-15      9,455.96    2,000.00     7,455.96     92,544.04
   2  2027-03-15      9,455.96    1,850.88     7,605.08     84,938.96
   3  2027-04-15      9,455.96    1,698.78     7,757.18     77,181.78
   4  2027-05-15      9,455.96    1,543.64     7,912.32     69,269.46
   5  2027-06-15      9,455.96    1,385.39     8,070.57     61,198.89
   6  2027-07-15      9,455.96    1,223.98     8,231.98     52,966.91
   7  2027-08-15      9,455.96    1,059.34     8,396.62     44,570.29
   8  2027-09-15      9,455.96      891.41     8,564.55     36,005.74
   9  2027-10-15      9,455.96      720.11     8,735.85     27,269.89
  10  2027-11-15      9,455.96      545.40     8,910.56     18,359.33
  11  2027-12-15      9,455.96      367.19     9,088.77      9,270.56
  12  2028-01-15      9,455.97      185.41     9,270.56          0.00
---------------------------------------------------------------------
Total               113,471.53   13,471.53   100,000.00          0.00

2. PAYMENT ALLOCATION BREAKDOWN

Payment #1 | Date: 2027-02-15 | Amount: PHP 9,455.96
  Inst  Due Date    Days   Pen. Base    Penalty    Interest   Principal     Applied      Unpaid
  ---------------------------------------------------------------------------------------------
     1  2027-02-15     0           -       0.00    2,000.00    7,455.96    9,455.96        0.00

Payment #2 | Date: 2027-03-15 | Amount: PHP 5,000.00
  Inst  Due Date    Days   Pen. Base    Penalty    Interest   Principal     Applied      Unpaid
  ---------------------------------------------------------------------------------------------
     2  2027-03-15     0           -       0.00    1,850.88    3,149.12    5,000.00    4,455.96

Payment #3 | Date: 2027-04-25 | Amount: PHP 12,000.00
  Inst  Due Date    Days   Pen. Base    Penalty    Interest   Principal     Applied      Unpaid
  ---------------------------------------------------------------------------------------------
     2  2027-03-15    41    4,455.96     182.69        0.00    4,455.96    4,638.65        0.00
     3  2027-04-15    10    9,455.96      94.56    1,698.78    5,568.01    7,361.35    2,189.17

3. LOAN STATUS AS OF 2027-04-25
   Outstanding principal balance: PHP 79,370.95
   Past-due amount:               PHP 2,189.17
   Unpaid penalty:                PHP 0.00
```
