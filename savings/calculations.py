"""Exact monthly accrual on balances measured in kopecks."""

import re
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction


MAX_MONTHS = 600
FIELD_LABELS = {
    "name": "Название цели",
    "target": "Стоимость цели",
    "initial": "Начальная сумма",
    "contribution": "Ежемесячный взнос",
    "rate": "Годовая ставка",
    "months": "Срок",
}
VALUE_FIELDS = ("target", "initial", "contribution", "rate")
NUMBER = re.compile(r"[0-9]{1,24}(?:[.,][0-9]{1,2})?")


def units(text):
    """Read rubles or percent as an integer number of hundredths."""
    normalized = re.sub(r"[ \u00a0\u202f]", "", str(text).strip())
    if not NUMBER.fullmatch(normalized):
        raise ValueError("Введите неотрицательное число (до двух знаков после запятой).")
    whole, _, fraction = normalized.replace(",", ".").partition(".")
    return int(whole) * 100 + int(fraction.ljust(2, "0"))


def fixed(amount):
    whole, fraction = divmod(amount, 100)
    return f"{whole}.{fraction:02d}"


def format_units(amount):
    whole, fraction = divmod(amount, 100)
    grouped = format(Decimal(whole), ",f").replace(",", "\u202f")
    return f"{grouped},{fraction:02d}"


@dataclass(frozen=True)
class Parameters:
    name: str
    target: int
    initial: int
    contribution: int
    rate: int
    months: int

    def form_values(self):
        return {
            "name": self.name,
            **{field: fixed(getattr(self, field)) for field in VALUE_FIELDS},
            "months": str(self.months),
        }


def validate(values):
    errors = {}
    name = str(values.get("name", "")).strip()
    if not 1 <= len(name) <= 100:
        errors["name"] = "Введите название от 1 до 100 символов."

    amounts = {}
    for field in VALUE_FIELDS:
        try:
            amounts[field] = units(values.get(field, ""))
        except ValueError as error:
            errors[field] = str(error)

    if amounts.get("target") == 0:
        errors["target"] = "Стоимость цели должна быть больше нуля."

    term = str(values.get("months", "")).strip()
    if not re.fullmatch(r"[0-9]{1,3}", term) or not 1 <= int(term) <= MAX_MONTHS:
        errors["months"] = "Введите целое число от 1 до 600."

    if errors:
        return None, errors
    return Parameters(name=name, months=int(term), **amounts), {}


@dataclass(frozen=True)
class Projection:
    balances: tuple[int, ...]
    required: int
    reached: int | None
    status: str

    @property
    def final(self):
        return self.balances[-1]


STATUS_LABELS = {
    "already": "Цель уже достигнута",
    "on_time": "Цель достижима в срок",
    "late": "Цель достижима позже срока",
    "unreachable": "Недостижима за 600 мес.",
}


def round_balance(balance):
    """Round a nonnegative fractional kopeck half up for display."""
    quotient, remainder = divmod(balance.numerator, balance.denominator)
    return quotient + (2 * remainder >= balance.denominator)


def project(parameters):
    months = parameters.months
    # The nominal annual percentage is stored in hundredths of one percent.
    rate = Fraction(parameters.rate, 120_000)
    factor = 1 + rate
    growth = factor ** months
    multiplier = (growth - 1) / rate if rate else months
    needed = max(0, Fraction(parameters.target - parameters.initial * growth, multiplier))
    required = -(-needed.numerator // needed.denominator) if needed else 0

    balance = Fraction(parameters.initial)
    balances = [parameters.initial]
    reached = 0 if balance >= parameters.target else None
    horizon = MAX_MONTHS if rate or parameters.contribution else months
    for month in range(1, horizon + 1):
        balance = balance * factor + parameters.contribution
        if month <= months:
            balances.append(round_balance(balance))
        if reached is None and balance >= parameters.target:
            reached = month
        if month >= months and reached is not None:
            break

    if reached == 0:
        status = "already"
    elif reached is None:
        status = "unreachable"
    elif reached <= months:
        status = "on_time"
    else:
        status = "late"
    return Projection(tuple(balances), required, reached, status)
