from __future__ import annotations

from decimal import Decimal, ROUND_HALF_EVEN, getcontext

getcontext().prec = 28


class Money:
    __slots__ = ("amount",)

    def __init__(self, value: str | int | float | Decimal = 0):
        if isinstance(value, Money):
            self.amount = value.amount
        else:
            self.amount = Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN)

    def __add__(self, other: "Money") -> "Money":
        return Money(self.amount + other.amount)

    def __sub__(self, other: "Money") -> "Money":
        return Money(self.amount - other.amount)

    def __mul__(self, other: int | float | Decimal) -> "Money":
        return Money(self.amount * Decimal(str(other)))

    def __truediv__(self, other: int | float | Decimal) -> "Money":
        return Money(self.amount / Decimal(str(other)))

    def times(self, other: int | float | Decimal) -> "Money":
        return self.__mul__(other)

    def divByInt(self, value: int) -> "Money":
        return Money(self.amount / Decimal(value))

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Money):
            return False
        return self.amount == other.amount

    def __lt__(self, other: "Money") -> bool:
        return self.amount < other.amount

    def __le__(self, other: "Money") -> bool:
        return self.amount <= other.amount

    def __gt__(self, other: "Money") -> bool:
        return self.amount > other.amount

    def __ge__(self, other: "Money") -> bool:
        return self.amount >= other.amount

    def __repr__(self) -> str:
        return f"Money({self.amount})"

    def __str__(self) -> str:
        return f"{self.amount:.2f}"

    @classmethod
    def zero(cls) -> "Money":
        return cls(0)

    def is_positive(self) -> bool:
        return self.amount > 0

    def is_negative(self) -> bool:
        return self.amount < 0

    def is_zero(self) -> bool:
        return self.amount == 0

    def plus(self, other: "Money") -> "Money":
        return self + other

    def minus(self, other: "Money") -> "Money":
        return self - other

    def div_by_int(self, value: int) -> "Money":
        return Money(self.amount / Decimal(value))
