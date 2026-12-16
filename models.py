"""Data models and custom exceptions for the Automated ATM Transaction Simulator."""

from dataclasses import dataclass
from typing import Optional


class ATMError(Exception):
    """Base exception for all ATM simulator errors."""


class AuthenticationError(ATMError):
    """Raised when card lookup or PIN authentication fails."""


class CardBlockedError(ATMError):
    """Raised when an operation is attempted on a blocked card."""


class InvalidAmountError(ATMError):
    """Raised when a transaction amount is invalid or non-dispensable."""


class InsufficientFundsError(ATMError):
    """Raised when the account balance is too low for the requested operation."""


class DailyLimitError(ATMError):
    """Raised when a withdrawal exceeds the daily withdrawal limit."""


class ATMCashError(ATMError):
    """Raised when the ATM does not have enough notes to dispense an amount."""


@dataclass
class Account:
    """Represents a bank customer account linked to an ATM card."""

    account_number: str
    card_number: str
    holder_name: str
    account_type: str
    balance: float
    daily_limit: float
    is_blocked: bool = False
    failed_attempts: int = 0
    created_at: str = ""

    @property
    def masked_card(self) -> str:
        """Return card number with middle digits masked for display/receipts."""
        if len(self.card_number) < 8:
            return self.card_number
        return f"{self.card_number[:4]}-XXXX-XXXX-{self.card_number[-4:]}"


@dataclass
class Transaction:
    """Represents a single ATM transaction record."""

    tx_id: str
    account_number: str
    tx_type: str
    amount: float
    balance_after: float
    description: str
    created_at: str
    counterparty_account: Optional[str] = None
