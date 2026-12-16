"""Core ATM transaction engine coordinating validation, cash dispensing, and persistence."""

import csv
import secrets
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .cash_dispenser import CURRENCY_SYMBOL, SUPPORTED_DENOMINATIONS, CashDispenser
from .database import ATMDatabase, now_timestamp, verify_pin_hash
from .models import (
    ATMError,
    Account,
    AuthenticationError,
    CardBlockedError,
    DailyLimitError,
    InsufficientFundsError,
    InvalidAmountError,
    Transaction,
)
from .receipt import format_receipt, save_receipt

MAX_PIN_ATTEMPTS = 3
MAX_SINGLE_DEPOSIT = 100000.0


class ATMSimulator:
    """High-level controller for customer and admin ATM operations."""

    def __init__(
        self,
        db_path: Path,
        receipts_dir: Path,
        admin_pin: str = "9999",
        atm_id: str = "ATM-BLR-001",
    ) -> None:
        self.db = ATMDatabase(db_path)
        self.receipts_dir = Path(receipts_dir)
        self.dispenser = CashDispenser()
        self.admin_pin = admin_pin
        self.atm_id = atm_id
        self._active_account_number: Optional[str] = None

    @staticmethod
    def _generate_tx_id(prefix: str = "TXN") -> str:
        stamp = datetime.now().strftime("%Y%m%d%H%M%S")
        suffix = secrets.token_hex(2).upper()
        return f"{prefix}-{stamp}-{suffix}"

    @staticmethod
    def _validate_pin_format(pin: str) -> None:
        if not pin.isdigit() or len(pin) != 4:
            raise AuthenticationError("PIN must be exactly 4 numeric digits.")

    def _require_session(self) -> Account:
        if not self._active_account_number:
            raise AuthenticationError("No active ATM session. Please insert your card and enter PIN.")
        account = self.db.get_account_by_number(self._active_account_number)
        if account is None:
            self._active_account_number = None
            raise AuthenticationError("Active account no longer exists.")
        if account.is_blocked:
            self._active_account_number = None
            raise CardBlockedError("This card has been blocked. Please contact bank admin.")
        return account

    @property
    def current_account(self) -> Optional[Account]:
        """Return the refreshed active customer account, or None if logged out."""
        if not self._active_account_number:
            return None
        return self.db.get_account_by_number(self._active_account_number)

    def authenticate(self, card_number: str, pin: str) -> Account:
        """Validate card number and PIN, blocking the card after 3 consecutive failures."""
        cleaned_card = card_number.replace("-", "").replace(" ", "").strip()
        if not cleaned_card:
            raise AuthenticationError("Card number cannot be empty.")
        self._validate_pin_format(pin)

        record = self.db.get_account_by_card(cleaned_card)
        if record is None:
            raise AuthenticationError("Card not recognized. Please check the card number.")

        account, pin_hash = record
        if account.is_blocked:
            raise CardBlockedError(
                "This card is blocked due to multiple invalid PIN attempts. Contact Admin to unblock."
            )

        if not verify_pin_hash(pin, pin_hash):
            attempts = account.failed_attempts + 1
            blocked = attempts >= MAX_PIN_ATTEMPTS
            self.db.update_auth_state(account.account_number, attempts, blocked)
            if blocked:
                raise CardBlockedError(
                    "Incorrect PIN 3 times. Card is now BLOCKED for security."
                )
            remaining = MAX_PIN_ATTEMPTS - attempts
            raise AuthenticationError(
                f"Incorrect PIN. {remaining} attempt{'s' if remaining != 1 else ''} remaining."
            )

        if account.failed_attempts != 0:
            self.db.update_auth_state(account.account_number, 0, False)

        self._active_account_number = account.account_number
        refreshed = self.db.get_account_by_number(account.account_number)
        assert refreshed is not None
        return refreshed

    def logout(self) -> None:
        """End the active customer session."""
        self._active_account_number = None

    def check_balance(self) -> Account:
        """Return latest account details for balance inquiry."""
        return self._require_session()

    def get_today_remaining_limit(self) -> float:
        """Return how much the active customer can still withdraw today."""
        account = self._require_session()
        today = datetime.now().strftime("%Y-%m-%d")
        used = self.db.get_today_withdrawn(account.account_number, today)
        return max(0.0, round(account.daily_limit - used, 2))

    def withdraw(self, amount: int) -> Tuple[Account, Transaction, Dict[int, int], str, Path]:
        """Withdraw cash from active account after balance, limit, and cassette checks."""
        account = self._require_session()

        if isinstance(amount, bool) or not isinstance(amount, int) or amount <= 0:
            raise InvalidAmountError("Withdrawal amount must be a positive whole number.")

        if amount % self.dispenser.min_denomination != 0:
            raise InvalidAmountError(
                f"Amount must be a multiple of {CURRENCY_SYMBOL}{self.dispenser.min_denomination}."
            )

        if amount > account.balance:
            raise InsufficientFundsError(
                f"Insufficient balance. Available balance is {CURRENCY_SYMBOL}{account.balance:,.2f}."
            )

        today = datetime.now().strftime("%Y-%m-%d")
        used_today = self.db.get_today_withdrawn(account.account_number, today)
        if used_today + amount > account.daily_limit:
            remaining = max(0.0, account.daily_limit - used_today)
            raise DailyLimitError(
                f"Daily withdrawal limit ({CURRENCY_SYMBOL}{account.daily_limit:,.2f}) exceeded. "
                f"Remaining limit today: {CURRENCY_SYMBOL}{remaining:,.2f}."
            )

        inventory = self.db.get_inventory()
        notes = self.dispenser.calculate_notes(amount, inventory)

        tx_id = self._generate_tx_id("WDR")
        timestamp = now_timestamp()
        updated_account, tx = self.db.record_withdrawal(
            account.account_number, float(amount), notes, tx_id, timestamp
        )
        receipt_text = format_receipt(updated_account, tx, notes=notes, atm_id=self.atm_id)
        receipt_path = save_receipt(receipt_text, tx.tx_id, self.receipts_dir)
        return updated_account, tx, notes, receipt_text, receipt_path

    def deposit(
        self,
        amount: float = 0.0,
        notes: Optional[Dict[int, int]] = None,
    ) -> Tuple[Account, Transaction, str, Path]:
        """Deposit cash into the active account, optionally updating note cassettes."""
        account = self._require_session()

        normalized_notes: Optional[Dict[int, int]] = None
        if notes is not None:
            normalized_notes = {}
            for denom, count in notes.items():
                if denom not in SUPPORTED_DENOMINATIONS:
                    raise InvalidAmountError(f"Unsupported denomination: {CURRENCY_SYMBOL}{denom}.")
                if count < 0:
                    raise InvalidAmountError("Note count cannot be negative.")
                if count > 0:
                    normalized_notes[denom] = int(count)
            deposit_amount = float(CashDispenser.total_cash(normalized_notes))
            if deposit_amount <= 0:
                raise InvalidAmountError("Please enter at least one valid currency note to deposit.")
        else:
            if amount <= 0:
                raise InvalidAmountError("Deposit amount must be greater than zero.")
            deposit_amount = round(float(amount), 2)

        if deposit_amount > MAX_SINGLE_DEPOSIT:
            raise InvalidAmountError(
                f"Maximum single ATM deposit is {CURRENCY_SYMBOL}{MAX_SINGLE_DEPOSIT:,.2f}."
            )

        tx_id = self._generate_tx_id("DEP")
        timestamp = now_timestamp()
        updated_account, tx = self.db.record_deposit(
            account.account_number, deposit_amount, normalized_notes, tx_id, timestamp
        )
        receipt_text = format_receipt(
            updated_account, tx, notes=normalized_notes, atm_id=self.atm_id
        )
        receipt_path = save_receipt(receipt_text, tx.tx_id, self.receipts_dir)
        return updated_account, tx, receipt_text, receipt_path

    def transfer(
        self, to_account_number: str, amount: float
    ) -> Tuple[Account, Transaction, str, Path]:
        """Transfer funds from the active account to another valid account."""
        account = self._require_session()
        target_acc_no = to_account_number.strip().upper()

        if not target_acc_no:
            raise ATMError("Recipient account number cannot be empty.")
        if target_acc_no == account.account_number:
            raise ATMError("Cannot transfer funds to your own active account.")
        if amount <= 0:
            raise InvalidAmountError("Transfer amount must be greater than zero.")

        transfer_amount = round(float(amount), 2)
        if transfer_amount > account.balance:
            raise InsufficientFundsError(
                f"Insufficient balance. Available balance is {CURRENCY_SYMBOL}{account.balance:,.2f}."
            )

        recipient = self.db.get_account_by_number(target_acc_no)
        if recipient is None:
            raise ATMError(f"Recipient account '{target_acc_no}' not found.")

        tx_id_out = self._generate_tx_id("TRF")
        tx_id_in = self._generate_tx_id("CR")
        timestamp = now_timestamp()
        updated_account, tx = self.db.record_transfer(
            account.account_number,
            recipient.account_number,
            transfer_amount,
            tx_id_out,
            tx_id_in,
            timestamp,
        )
        receipt_text = format_receipt(updated_account, tx, atm_id=self.atm_id)
        receipt_path = save_receipt(receipt_text, tx.tx_id, self.receipts_dir)
        return updated_account, tx, receipt_text, receipt_path

    def get_mini_statement(self, limit: int = 8) -> List[Transaction]:
        """Return recent transactions for the active account."""
        account = self._require_session()
        return self.db.get_transactions(account.account_number, limit=limit)

    def export_statement_csv(self, output_dir: Optional[Path] = None) -> Path:
        """Export full transaction history of active account to a CSV file."""
        account = self._require_session()
        target_dir = Path(output_dir) if output_dir else self.receipts_dir
        target_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        file_path = target_dir / f"statement_{account.account_number}_{stamp}.csv"

        transactions = self.db.get_transactions(account.account_number, limit=500)
        with file_path.open("w", newline="", encoding="utf-8") as fp:
            writer = csv.writer(fp)
            writer.writerow(
                [
                    "Transaction ID",
                    "Date/Time",
                    "Type",
                    "Amount",
                    "Balance After",
                    "Counterparty",
                    "Description",
                ]
            )
            for tx in transactions:
                writer.writerow(
                    [
                        tx.tx_id,
                        tx.created_at,
                        tx.tx_type,
                        f"{tx.amount:.2f}",
                        f"{tx.balance_after:.2f}",
                        tx.counterparty_account or "-",
                        tx.description,
                    ]
                )
        return file_path

    def change_pin(self, old_pin: str, new_pin: str, confirm_pin: str) -> None:
        """Verify old PIN and update the active card's PIN."""
        account = self._require_session()
        self._validate_pin_format(old_pin)
        self._validate_pin_format(new_pin)

        if new_pin != confirm_pin:
            raise AuthenticationError("New PIN and confirmation PIN do not match.")
        if new_pin == old_pin:
            raise AuthenticationError("New PIN must be different from your current PIN.")

        record = self.db.get_account_by_card(account.card_number)
        if record is None or not verify_pin_hash(old_pin, record[1]):
            raise AuthenticationError("Current PIN is incorrect.")

        self.db.update_pin(account.account_number, new_pin)

    # ------------------------------------------------------------------
    # Admin / Bank Staff Operations
    # ------------------------------------------------------------------

    def verify_admin(self, pin: str) -> bool:
        """Authenticate an ATM administrator."""
        return secrets.compare_digest(pin.strip(), self.admin_pin)

    def admin_get_inventory(self) -> Tuple[Dict[int, int], int]:
        """Return ATM note counts and total cash available."""
        inv = self.db.get_inventory()
        return inv, CashDispenser.total_cash(inv)

    def admin_refill_cash(self, notes: Dict[int, int]) -> Tuple[Dict[int, int], int]:
        """Add currency notes to ATM cassettes."""
        cleaned: Dict[int, int] = {}
        for denom, count in notes.items():
            if denom not in SUPPORTED_DENOMINATIONS:
                raise InvalidAmountError(f"Unsupported denomination: {CURRENCY_SYMBOL}{denom}.")
            if count < 0:
                raise InvalidAmountError("Refill note count cannot be negative.")
            if count > 0:
                cleaned[denom] = int(count)
        if not cleaned:
            raise InvalidAmountError("Enter at least one note to refill.")
        updated = self.db.add_inventory(cleaned)
        return updated, CashDispenser.total_cash(updated)

    def admin_unblock_card(self, card_number: str) -> Account:
        """Reset failed attempts and unblock a locked customer card."""
        cleaned = card_number.replace("-", "").replace(" ", "").strip()
        record = self.db.get_account_by_card(cleaned)
        if record is None:
            raise ATMError("Card number not found.")
        account = record[0]
        self.db.update_auth_state(account.account_number, 0, False)
        refreshed = self.db.get_account_by_number(account.account_number)
        assert refreshed is not None
        return refreshed

    def admin_create_account(
        self,
        holder_name: str,
        account_type: str,
        pin: str,
        initial_balance: float,
        daily_limit: float = 25000.0,
    ) -> Account:
        """Create a new customer bank account and linked ATM card."""
        if not holder_name.strip():
            raise ATMError("Account holder name cannot be empty.")
        if account_type not in ("Savings", "Current"):
            raise ATMError("Account type must be 'Savings' or 'Current'.")
        self._validate_pin_format(pin)
        if initial_balance < 0:
            raise InvalidAmountError("Initial balance cannot be negative.")
        if daily_limit <= 0:
            raise InvalidAmountError("Daily limit must be positive.")
        return self.db.create_account(
            holder_name=holder_name,
            account_type=account_type,
            pin=pin,
            initial_balance=initial_balance,
            daily_limit=daily_limit,
        )

    def admin_list_accounts(self) -> List[Account]:
        """Return all registered accounts."""
        return self.db.list_accounts()

    def admin_recent_transactions(self, limit: int = 20) -> List[Transaction]:
        """Return latest transactions across the ATM system."""
        return self.db.get_recent_all_transactions(limit=limit)
