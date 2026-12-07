from __future__ import annotations

from datetime import date
from decimal import Decimal

from loan_calculator import LoanAccount, LoanStatus, PaymentReceipt, ZERO


def fmt(amount: Decimal) -> str:
    return f"{amount:,.2f}"


def format_schedule(loan: LoanAccount) -> str:
    lines = [
        "1. FULL AMORTIZATION SCHEDULE",
        f"   Principal: PHP {fmt(loan.principal)} | Rate: {loan.monthly_rate * 100:.0f}%/mo "
        f"| Term: {loan.term_months} months | Release: {loan.release_date.isoformat()}",
        "",
        f"{'Inst':>4}  {'Due Date':<10}  {'Installment':>12}  {'Interest':>10}  "
        f"{'Principal':>11}  {'Balance':>12}",
        "-" * 69,
    ]

    total_installment = ZERO
    total_interest = ZERO
    total_principal = ZERO

    for inst in loan.schedule:
        total_installment += inst.installment_amount
        total_interest += inst.interest_due
        total_principal += inst.principal_due
        lines.append(
            f"{inst.number:>4}  {inst.due_date.isoformat():<10}  "
            f"{fmt(inst.installment_amount):>12}  {fmt(inst.interest_due):>10}  "
            f"{fmt(inst.principal_due):>11}  {fmt(inst.ending_balance):>12}"
        )

    lines.extend(
        [
            "-" * 69,
            f"{'Total':<16}  {fmt(total_installment):>12}  {fmt(total_interest):>10}  "
            f"{fmt(total_principal):>11}  {fmt(loan.schedule[-1].ending_balance):>12}",
        ]
    )
    return "\n".join(lines)


def format_payments(receipts: list[PaymentReceipt]) -> str:
    lines = ["2. PAYMENT ALLOCATION BREAKDOWN"]

    for idx, receipt in enumerate(receipts, start=1):
        lines.append("")
        lines.append(
            f"Payment #{idx} | Date: {receipt.payment_date.isoformat()} | "
            f"Amount: PHP {fmt(receipt.amount)}"
        )
        lines.append(
            f"  {'Inst':>4}  {'Due Date':<10}  {'Days':>4}  {'Pen. Base':>10}  "
            f"{'Penalty':>9}  {'Interest':>10}  {'Principal':>10}  "
            f"{'Applied':>10}  {'Unpaid':>10}"
        )
        lines.append("  " + "-" * 93)

        for alloc in receipt.allocations:
            base_str = fmt(alloc.penalty_base) if alloc.penalty_days > 0 else "-"
            days_str = str(alloc.penalty_days) if alloc.penalty_days > 0 else "0"
            lines.append(
                f"  {alloc.installment_number:>4}  {alloc.due_date.isoformat():<10}  "
                f"{days_str:>4}  {base_str:>10}  {fmt(alloc.penalty_paid):>9}  "
                f"{fmt(alloc.interest_paid):>10}  {fmt(alloc.principal_paid):>10}  "
                f"{fmt(alloc.total_paid):>10}  {fmt(alloc.remaining_unpaid_base):>10}"
            )

        if receipt.unapplied_amount > ZERO:
            lines.append(f"  Unapplied excess: PHP {fmt(receipt.unapplied_amount)}")

    return "\n".join(lines)


def format_status(status: LoanStatus) -> str:
    lines = [
        f"3. LOAN STATUS AS OF {status.as_of_date.isoformat()}",
        f"   Outstanding principal balance: PHP {fmt(status.outstanding_principal)}",
        f"   Past-due amount:               PHP {fmt(status.past_due_amount)}",
        f"   Unpaid penalty:                PHP {fmt(status.unpaid_penalty)}",
    ]
    return "\n".join(lines)


def run_exercise() -> str:
    loan = LoanAccount(
        principal=Decimal("100000.00"),
        monthly_rate=Decimal("0.02"),
        term_months=12,
        release_date=date(2027, 1, 15),
        daily_penalty_rate=Decimal("0.001"),
        grace_period_days=3,
    )

    receipts = [
        loan.post_payment(date(2027, 2, 15), loan.regular_installment),
        loan.post_payment(date(2027, 3, 15), Decimal("5000.00")),
        loan.post_payment(date(2027, 4, 25), Decimal("12000.00")),
    ]
    status = loan.status_as_of(date(2027, 4, 25))

    return "\n\n".join(
        [
            format_schedule(loan),
            format_payments(receipts),
            format_status(status),
        ]
    )


if __name__ == "__main__":
    print(run_exercise())
