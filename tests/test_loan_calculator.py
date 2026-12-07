from __future__ import annotations

from datetime import date
from decimal import Decimal
import unittest

from loan_calculator import LoanAccount, compute_equal_installment


def make_default_loan() -> LoanAccount:
    return LoanAccount(
        principal=Decimal("100000.00"),
        monthly_rate=Decimal("0.02"),
        term_months=12,
        release_date=date(2027, 1, 15),
        daily_penalty_rate=Decimal("0.001"),
        grace_period_days=3,
    )


class LoanCalculatorTests(unittest.TestCase):
    def test_equal_installment_amount(self) -> None:
        installment = compute_equal_installment(
            principal=Decimal("100000.00"),
            monthly_rate=Decimal("0.02"),
            term_months=12,
        )
        self.assertEqual(installment, Decimal("9455.96"))

    def test_schedule_ends_with_zero_balance(self) -> None:
        loan = make_default_loan()

        self.assertEqual(len(loan.schedule), 12)
        self.assertEqual(loan.schedule[0].due_date, date(2027, 2, 15))
        self.assertEqual(loan.schedule[-1].due_date, date(2028, 1, 15))
        self.assertEqual(loan.schedule[-1].installment_amount, Decimal("9455.97"))
        self.assertEqual(loan.schedule[-1].ending_balance, Decimal("0.00"))
        self.assertEqual(
            sum((inst.principal_due for inst in loan.schedule), Decimal("0.00")),
            Decimal("100000.00"),
        )

    def test_grace_period_boundary(self) -> None:
        # Day 3 after due date: still within grace period -> no penalty
        loan_day3 = make_default_loan()
        receipt_day3 = loan_day3.post_payment(date(2027, 2, 18), Decimal("9455.96"))
        alloc_day3 = receipt_day3.allocations[0]
        self.assertEqual(alloc_day3.penalty_days, 0)
        self.assertEqual(alloc_day3.penalty_paid, Decimal("0.00"))
        self.assertEqual(alloc_day3.remaining_unpaid_base, Decimal("0.00"))

        # Day 4 after due date: penalty counts from due date itself (4 days)
        # 9455.96 * 0.001 * 4 = 37.82384 -> 37.82
        loan_day4 = make_default_loan()
        receipt_day4 = loan_day4.post_payment(date(2027, 2, 19), Decimal("9493.78"))
        alloc_day4 = receipt_day4.allocations[0]
        self.assertEqual(alloc_day4.penalty_days, 4)
        self.assertEqual(alloc_day4.penalty_base, Decimal("9455.96"))
        self.assertEqual(alloc_day4.penalty_paid, Decimal("37.82"))
        self.assertEqual(alloc_day4.remaining_unpaid_base, Decimal("0.00"))

    def test_partial_payment_and_april_25_waterfall(self) -> None:
        loan = make_default_loan()

        # Payment 1: Feb 15 full installment
        r1 = loan.post_payment(date(2027, 2, 15), loan.regular_installment)
        self.assertEqual(len(r1.allocations), 1)
        self.assertEqual(r1.allocations[0].interest_paid, Decimal("2000.00"))
        self.assertEqual(r1.allocations[0].principal_paid, Decimal("7455.96"))

        # Payment 2: Mar 15 partial payment
        r2 = loan.post_payment(date(2027, 3, 15), Decimal("5000.00"))
        self.assertEqual(len(r2.allocations), 1)
        self.assertEqual(r2.allocations[0].interest_paid, Decimal("1850.88"))
        self.assertEqual(r2.allocations[0].principal_paid, Decimal("3149.12"))
        self.assertEqual(r2.allocations[0].remaining_unpaid_base, Decimal("4455.96"))

        # Payment 3: Apr 25 late payment covering Inst #2 remainder + part of Inst #3
        r3 = loan.post_payment(date(2027, 4, 25), Decimal("12000.00"))
        self.assertEqual(len(r3.allocations), 2)
        self.assertEqual(r3.unapplied_amount, Decimal("0.00"))

        inst2_alloc, inst3_alloc = r3.allocations
        self.assertEqual(inst2_alloc.installment_number, 2)
        self.assertEqual(inst2_alloc.penalty_days, 41)
        self.assertEqual(inst2_alloc.penalty_base, Decimal("4455.96"))
        self.assertEqual(inst2_alloc.penalty_paid, Decimal("182.69"))
        self.assertEqual(inst2_alloc.interest_paid, Decimal("0.00"))
        self.assertEqual(inst2_alloc.principal_paid, Decimal("4455.96"))
        self.assertEqual(inst2_alloc.remaining_unpaid_base, Decimal("0.00"))

        self.assertEqual(inst3_alloc.installment_number, 3)
        self.assertEqual(inst3_alloc.penalty_days, 10)
        self.assertEqual(inst3_alloc.penalty_base, Decimal("9455.96"))
        self.assertEqual(inst3_alloc.penalty_paid, Decimal("94.56"))
        self.assertEqual(inst3_alloc.interest_paid, Decimal("1698.78"))
        self.assertEqual(inst3_alloc.principal_paid, Decimal("5568.01"))
        self.assertEqual(inst3_alloc.remaining_unpaid_base, Decimal("2189.17"))

        status = loan.status_as_of(date(2027, 4, 25))
        self.assertEqual(status.outstanding_principal, Decimal("79370.95"))
        self.assertEqual(status.past_due_amount, Decimal("2189.17"))
        self.assertEqual(status.unpaid_penalty, Decimal("0.00"))

    def test_payment_applies_only_to_due_installments(self) -> None:
        loan = make_default_loan()
        receipt = loan.post_payment(date(2027, 2, 15), Decimal("15000.00"))

        self.assertEqual(len(receipt.allocations), 1)
        self.assertEqual(receipt.total_applied, Decimal("9455.96"))
        self.assertEqual(receipt.unapplied_amount, Decimal("5544.04"))
        self.assertEqual(loan.schedule[1].principal_paid, Decimal("0.00"))

    def test_small_late_payment_tracks_unpaid_penalty(self) -> None:
        loan = make_default_loan()
        # 10 days late on Inst #1 -> penalty = 9455.96 * 0.001 * 10 = 94.56
        receipt = loan.post_payment(date(2027, 2, 25), Decimal("50.00"))

        alloc = receipt.allocations[0]
        self.assertEqual(alloc.penalty_assessed, Decimal("94.56"))
        self.assertEqual(alloc.penalty_paid, Decimal("50.00"))
        self.assertEqual(alloc.interest_paid, Decimal("0.00"))
        self.assertEqual(alloc.principal_paid, Decimal("0.00"))
        self.assertEqual(alloc.remaining_unpaid_penalty, Decimal("44.56"))

        status = loan.status_as_of(date(2027, 2, 25))
        self.assertEqual(status.unpaid_penalty, Decimal("44.56"))

    def test_rejects_float_inputs_and_out_of_order_payments(self) -> None:
        with self.assertRaises(TypeError):
            LoanAccount(
                principal=100000.0,  # type: ignore[arg-type]
                monthly_rate=Decimal("0.02"),
                term_months=12,
                release_date=date(2027, 1, 15),
            )

        loan = make_default_loan()
        with self.assertRaises(TypeError):
            loan.post_payment(date(2027, 2, 15), 5000.0)  # type: ignore[arg-type]

        loan.post_payment(date(2027, 3, 15), Decimal("5000.00"))
        with self.assertRaises(ValueError):
            loan.post_payment(date(2027, 2, 15), Decimal("1000.00"))


if __name__ == "__main__":
    unittest.main()
