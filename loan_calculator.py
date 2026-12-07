from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")
ZERO = Decimal("0.00")


def to_decimal(value: Decimal | int | str, field_name: str = "value") -> Decimal:
    """Convert an exact numeric input to Decimal, rejecting floats."""
    if isinstance(value, float):
        raise TypeError(
            f"{field_name} must be Decimal, int, or str (never float for money/rates)"
        )
    return value if isinstance(value, Decimal) else Decimal(str(value))


def round_money(amount: Decimal) -> Decimal:
    """Round a Decimal amount to 2 decimal places using ROUND_HALF_UP."""
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def add_months(base_date: date, months: int) -> date:
    """Add calendar months, clamping the day to the target month's last day."""
    total_months = (base_date.year * 12 + (base_date.month - 1)) + months
    year, month_zero = divmod(total_months, 12)
    month = month_zero + 1
    day = min(base_date.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


@dataclass
class Installment:
    number: int
    due_date: date
    installment_amount: Decimal
    interest_due: Decimal
    principal_due: Decimal
    ending_balance: Decimal
    interest_paid: Decimal = ZERO
    principal_paid: Decimal = ZERO
    penalty_assessed: Decimal = ZERO
    penalty_paid: Decimal = ZERO
    last_penalty_date: date | None = None

    @property
    def unpaid_interest(self) -> Decimal:
        return self.interest_due - self.interest_paid

    @property
    def unpaid_principal(self) -> Decimal:
        return self.principal_due - self.principal_paid

    @property
    def unpaid_base(self) -> Decimal:
        return self.unpaid_interest + self.unpaid_principal

    @property
    def unpaid_penalty(self) -> Decimal:
        return self.penalty_assessed - self.penalty_paid

    @property
    def is_settled(self) -> bool:
        return self.unpaid_base == ZERO and self.unpaid_penalty == ZERO


@dataclass(frozen=True)
class InstallmentAllocation:
    installment_number: int
    due_date: date
    penalty_days: int
    penalty_base: Decimal
    penalty_assessed: Decimal
    penalty_paid: Decimal
    interest_paid: Decimal
    principal_paid: Decimal
    remaining_unpaid_base: Decimal
    remaining_unpaid_penalty: Decimal

    @property
    def total_paid(self) -> Decimal:
        return self.penalty_paid + self.interest_paid + self.principal_paid


@dataclass(frozen=True)
class PaymentReceipt:
    payment_date: date
    amount: Decimal
    allocations: tuple[InstallmentAllocation, ...]
    unapplied_amount: Decimal

    @property
    def total_applied(self) -> Decimal:
        return self.amount - self.unapplied_amount


@dataclass(frozen=True)
class LoanStatus:
    as_of_date: date
    outstanding_principal: Decimal
    past_due_amount: Decimal
    unpaid_penalty: Decimal


def compute_equal_installment(
    principal: Decimal,
    monthly_rate: Decimal,
    term_months: int,
) -> Decimal:
    """Compute equal monthly installment: P * r / (1 - (1 + r)^-n)."""
    if principal <= ZERO:
        raise ValueError("principal must be positive")
    if monthly_rate < ZERO:
        raise ValueError("monthly_rate cannot be negative")
    if term_months < 1:
        raise ValueError("term_months must be at least 1")

    if monthly_rate == ZERO:
        return round_money(principal / Decimal(term_months))

    denominator = Decimal("1") - (Decimal("1") + monthly_rate) ** (-term_months)
    return round_money(principal * monthly_rate / denominator)


class LoanAccount:
    """Fixed-schedule diminishing-balance loan with payment waterfall and late penalties."""

    def __init__(
        self,
        principal: Decimal | int | str,
        monthly_rate: Decimal | int | str,
        term_months: int,
        release_date: date,
        daily_penalty_rate: Decimal | int | str = Decimal("0.001"),
        grace_period_days: int = 3,
    ) -> None:
        self.principal = round_money(to_decimal(principal, "principal"))
        self.monthly_rate = to_decimal(monthly_rate, "monthly_rate")
        self.term_months = term_months
        self.release_date = release_date
        self.daily_penalty_rate = to_decimal(daily_penalty_rate, "daily_penalty_rate")
        self.grace_period_days = grace_period_days

        if self.principal <= ZERO:
            raise ValueError("principal must be positive")
        if self.monthly_rate < ZERO:
            raise ValueError("monthly_rate cannot be negative")
        if self.term_months < 1:
            raise ValueError("term_months must be at least 1")
        if self.daily_penalty_rate < ZERO:
            raise ValueError("daily_penalty_rate cannot be negative")
        if self.grace_period_days < 0:
            raise ValueError("grace_period_days cannot be negative")

        self.regular_installment = compute_equal_installment(
            self.principal, self.monthly_rate, self.term_months
        )
        self.schedule: list[Installment] = self._build_schedule()
        self.payments: list[PaymentReceipt] = []

    def _build_schedule(self) -> list[Installment]:
        schedule: list[Installment] = []
        remaining = self.principal

        for number in range(1, self.term_months + 1):
            due_date = add_months(self.release_date, number)
            interest = round_money(remaining * self.monthly_rate)

            if number < self.term_months:
                principal_due = self.regular_installment - interest
                installment_amount = self.regular_installment
            else:
                principal_due = remaining
                installment_amount = interest + principal_due

            remaining -= principal_due
            schedule.append(
                Installment(
                    number=number,
                    due_date=due_date,
                    installment_amount=installment_amount,
                    interest_due=interest,
                    principal_due=principal_due,
                    ending_balance=remaining,
                )
            )

        return schedule

    def _assess_penalty(
        self, installment: Installment, payment_date: date
    ) -> tuple[int, Decimal, Decimal]:
        """Accrue any late penalty due on payment_date and return (days, base, new_penalty)."""
        base = installment.unpaid_base
        if base == ZERO or payment_date <= installment.due_date:
            return 0, ZERO, ZERO

        days_since_due = (payment_date - installment.due_date).days
        if days_since_due <= self.grace_period_days:
            return 0, ZERO, ZERO

        if installment.last_penalty_date is None:
            billable_days = days_since_due
        elif payment_date > installment.last_penalty_date:
            billable_days = (payment_date - installment.last_penalty_date).days
        else:
            return 0, ZERO, ZERO

        penalty = round_money(base * self.daily_penalty_rate * Decimal(billable_days))
        installment.penalty_assessed += penalty
        installment.last_penalty_date = payment_date
        return billable_days, base, penalty

    def post_payment(
        self, payment_date: date, amount: Decimal | int | str
    ) -> PaymentReceipt:
        """Apply a payment to due installments (oldest first: penalty -> interest -> principal)."""
        payment_amount = round_money(to_decimal(amount, "amount"))
        if payment_amount <= ZERO:
            raise ValueError("payment amount must be positive")
        if self.payments and payment_date < self.payments[-1].payment_date:
            raise ValueError("payments must be posted in chronological order")

        remaining = payment_amount
        allocations: list[InstallmentAllocation] = []

        for inst in self.schedule:
            if inst.due_date > payment_date or remaining == ZERO:
                break
            if inst.is_settled:
                continue

            penalty_days, penalty_base, new_penalty = self._assess_penalty(
                inst, payment_date
            )

            penalty_payment = min(remaining, inst.unpaid_penalty)
            inst.penalty_paid += penalty_payment
            remaining -= penalty_payment

            interest_payment = min(remaining, inst.unpaid_interest)
            inst.interest_paid += interest_payment
            remaining -= interest_payment

            principal_payment = min(remaining, inst.unpaid_principal)
            inst.principal_paid += principal_payment
            remaining -= principal_payment

            allocations.append(
                InstallmentAllocation(
                    installment_number=inst.number,
                    due_date=inst.due_date,
                    penalty_days=penalty_days,
                    penalty_base=penalty_base,
                    penalty_assessed=new_penalty,
                    penalty_paid=penalty_payment,
                    interest_paid=interest_payment,
                    principal_paid=principal_payment,
                    remaining_unpaid_base=inst.unpaid_base,
                    remaining_unpaid_penalty=inst.unpaid_penalty,
                )
            )

        receipt = PaymentReceipt(
            payment_date=payment_date,
            amount=payment_amount,
            allocations=tuple(allocations),
            unapplied_amount=remaining,
        )
        self.payments.append(receipt)
        return receipt

    def status_as_of(self, as_of_date: date) -> LoanStatus:
        """Return outstanding principal, past-due amount, and unpaid penalty as of a date."""
        outstanding_principal = sum(
            (inst.unpaid_principal for inst in self.schedule), ZERO
        )
        past_due_amount = sum(
            (inst.unpaid_base for inst in self.schedule if inst.due_date < as_of_date),
            ZERO,
        )
        unpaid_penalty = sum((inst.unpaid_penalty for inst in self.schedule), ZERO)

        return LoanStatus(
            as_of_date=as_of_date,
            outstanding_principal=outstanding_principal,
            past_due_amount=past_due_amount,
            unpaid_penalty=unpaid_penalty,
        )
