"""Cash denomination calculation and inventory helpers for the ATM dispenser."""

from math import gcd
from typing import Dict, Tuple

from .models import ATMCashError, InvalidAmountError

SUPPORTED_DENOMINATIONS: Tuple[int, ...] = (500, 200, 100, 50)
CURRENCY_SYMBOL = "Rs."


class CashDispenser:
    """Calculates optimal note combinations from finite ATM cash cassettes."""

    def __init__(self, denominations: Tuple[int, ...] = SUPPORTED_DENOMINATIONS) -> None:
        self.denominations = tuple(sorted(denominations, reverse=True))
        self.min_denomination = self.denominations[-1]

    @staticmethod
    def total_cash(inventory: Dict[int, int]) -> int:
        """Return total monetary value available in the given inventory."""
        return sum(denom * count for denom, count in inventory.items())

    @staticmethod
    def format_breakdown(notes: Dict[int, int], currency: str = CURRENCY_SYMBOL) -> str:
        """Format a denomination dictionary into a readable string."""
        parts = [
            f"{currency}{denom} x {count}"
            for denom, count in sorted(notes.items(), reverse=True)
            if count > 0
        ]
        return ", ".join(parts) if parts else "None"

    def calculate_notes(self, amount: int, inventory: Dict[int, int]) -> Dict[int, int]:
        """Return a mapping of denomination -> note count that sums to `amount`.

        Tries a greedy pass first for speed, then falls back to bounded dynamic
        programming so amounts like Rs.600 still succeed if Rs.100 notes are empty
        but Rs.200 notes are available.
        """
        if not isinstance(amount, int) or amount <= 0:
            raise InvalidAmountError("Withdrawal amount must be a positive whole number.")

        if amount % self.min_denomination != 0:
            raise InvalidAmountError(
                f"Amount must be a multiple of {CURRENCY_SYMBOL}{self.min_denomination}."
            )

        if self.total_cash(inventory) < amount:
            raise ATMCashError("ATM does not have sufficient total cash for this withdrawal.")

        greedy_result = self._try_greedy(amount, inventory)
        if greedy_result is not None:
            return greedy_result

        dp_result = self._bounded_dp(amount, inventory)
        if dp_result is not None:
            return dp_result

        raise ATMCashError(
            "ATM cannot dispense the exact amount with the currently available note denominations."
        )

    def _try_greedy(self, amount: int, inventory: Dict[int, int]) -> Dict[int, int] | None:
        """Attempt greedy denomination selection from highest to lowest note."""
        remaining = amount
        selected: Dict[int, int] = {}

        for denom in self.denominations:
            available = max(0, inventory.get(denom, 0))
            take = min(remaining // denom, available)
            if take > 0:
                selected[denom] = take
                remaining -= denom * take

        return selected if remaining == 0 else None

    def _bounded_dp(self, amount: int, inventory: Dict[int, int]) -> Dict[int, int] | None:
        """Find minimum-note combination using binary-split bounded knapsack DP."""
        unit = self.denominations[0]
        for denom in self.denominations[1:]:
            unit = gcd(unit, denom)

        target = amount // unit
        # dp[s] = (min_notes, counts_tuple) for reaching sum s * unit
        dp: list[tuple[int, tuple[int, ...]] | None] = [None] * (target + 1)
        dp[0] = (0, (0,) * len(self.denominations))

        for idx, denom in enumerate(self.denominations):
            available = max(0, inventory.get(denom, 0))
            if available == 0:
                continue

            step_unit = denom // unit
            max_usable = min(available, target // step_unit)
            if max_usable <= 0:
                continue

            # Binary splitting converts bounded items into O(log N) 0/1 bundles.
            k = 1
            remaining_count = max_usable
            bundles: list[int] = []
            while remaining_count > 0:
                take = min(k, remaining_count)
                bundles.append(take)
                remaining_count -= take
                k *= 2

            for bundle_count in bundles:
                weight = bundle_count * step_unit
                for s in range(target, weight - 1, -1):
                    prev = dp[s - weight]
                    if prev is None:
                        continue
                    candidate_notes = prev[0] + bundle_count
                    current = dp[s]
                    if current is None or candidate_notes < current[0]:
                        new_counts = list(prev[1])
                        new_counts[idx] += bundle_count
                        dp[s] = (candidate_notes, tuple(new_counts))

        best = dp[target]
        if best is None:
            return None

        return {
            denom: count
            for denom, count in zip(self.denominations, best[1])
            if count > 0
        }
