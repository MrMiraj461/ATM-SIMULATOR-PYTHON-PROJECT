"""SQLite persistence layer for the Automated ATM Transaction Simulator."""

import hashlib
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Dict, Iterator, List, Optional, Tuple

from .cash_dispenser import SUPPORTED_DENOMINATIONS
from .models import Account, Transaction

DEFAULT_INITIAL_INVENTORY: Dict[int, int] = {
    500: 40,   # Rs.20,000
    200: 50,   # Rs.10,000
    100: 100,  # Rs.10,000
    50: 100,   # Rs.5,000
}

SEED_ACCOUNTS = [
    ("ACC1001", "4532000100011001", "Aarav Sharma", "Savings", "1234", 50000.00, 25000.00),
    ("ACC1002", "4532000100011002", "Priya Patel", "Current", "2345", 85000.00, 40000.00),
    ("ACC1003", "4532000100011003", "Rohan Verma", "Savings", "3456", 12500.00, 25000.00),
    ("ACC1004", "4532000100011004", "Sneha Nair", "Savings", "4567", 3200.00, 25000.00),
]


def hash_pin(pin: str, salt: Optional[str] = None) -> str:
    """Hash a 4-digit PIN using salted SHA-256."""
    actual_salt = salt or secrets.token_hex(8)
    digest = hashlib.sha256(f"{actual_salt}:{pin}".encode("utf-8")).hexdigest()
    return f"{actual_salt}${digest}"


def verify_pin_hash(pin: str, stored_hash: str) -> bool:
    """Verify a plaintext PIN against a stored `salt$digest` string."""
    if "$" not in stored_hash:
        return False
    salt, expected_digest = stored_hash.split("$", 1)
    actual_digest = hashlib.sha256(f"{salt}:{pin}".encode("utf-8")).hexdigest()
    return secrets.compare_digest(actual_digest, expected_digest)


def now_timestamp() -> str:
    """Return local timestamp formatted consistently for SQLite queries."""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class ATMDatabase:
    """Manages SQLite storage for accounts, transactions, and ATM cash cassettes."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()
        self._seed_defaults()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS accounts (
                    account_number TEXT PRIMARY KEY,
                    card_number TEXT UNIQUE NOT NULL,
                    holder_name TEXT NOT NULL,
                    account_type TEXT NOT NULL,
                    pin_hash TEXT NOT NULL,
                    balance REAL NOT NULL CHECK (balance >= 0),
                    daily_limit REAL NOT NULL DEFAULT 25000.0,
                    is_blocked INTEGER NOT NULL DEFAULT 0,
                    failed_attempts INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS transactions (
                    tx_id TEXT PRIMARY KEY,
                    account_number TEXT NOT NULL,
                    tx_type TEXT NOT NULL,
                    amount REAL NOT NULL,
                    balance_after REAL NOT NULL,
                    counterparty_account TEXT,
                    description TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (account_number) REFERENCES accounts(account_number)
                );

                CREATE TABLE IF NOT EXISTS atm_inventory (
                    denomination INTEGER PRIMARY KEY,
                    note_count INTEGER NOT NULL CHECK (note_count >= 0)
                );
                """
            )

    def _seed_defaults(self) -> None:
        with self._connect() as conn:
            acc_count = conn.execute("SELECT COUNT(*) FROM accounts").fetchone()[0]
            if acc_count == 0:
                created = now_timestamp()
                for acc_no, card_no, name, acc_type, pin, bal, limit in SEED_ACCOUNTS:
                    conn.execute(
                        """
                        INSERT INTO accounts (
                            account_number, card_number, holder_name, account_type,
                            pin_hash, balance, daily_limit, is_blocked, failed_attempts, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, 0, ?)
                        """,
                        (acc_no, card_no, name, acc_type, hash_pin(pin), bal, limit, created),
                    )
                    conn.execute(
                        """
                        INSERT INTO transactions (
                            tx_id, account_number, tx_type, amount, balance_after,
                            counterparty_account, description, created_at
                        ) VALUES (?, ?, 'OPENING', ?, ?, NULL, ?, ?)
                        """,
                        (
                            f"TXN-{acc_no}-INIT",
                            acc_no,
                            bal,
                            bal,
                            "Initial account opening balance",
                            created,
                        ),
                    )

            inv_count = conn.execute("SELECT COUNT(*) FROM atm_inventory").fetchone()[0]
            if inv_count == 0:
                for denom in SUPPORTED_DENOMINATIONS:
                    conn.execute(
                        "INSERT INTO atm_inventory (denomination, note_count) VALUES (?, ?)",
                        (denom, DEFAULT_INITIAL_INVENTORY.get(denom, 0)),
                    )

    @staticmethod
    def _row_to_account(row: sqlite3.Row) -> Account:
        return Account(
            account_number=row["account_number"],
            card_number=row["card_number"],
            holder_name=row["holder_name"],
            account_type=row["account_type"],
            balance=float(row["balance"]),
            daily_limit=float(row["daily_limit"]),
            is_blocked=bool(row["is_blocked"]),
            failed_attempts=int(row["failed_attempts"]),
            created_at=row["created_at"],
        )

    @staticmethod
    def _row_to_transaction(row: sqlite3.Row) -> Transaction:
        return Transaction(
            tx_id=row["tx_id"],
            account_number=row["account_number"],
            tx_type=row["tx_type"],
            amount=float(row["amount"]),
            balance_after=float(row["balance_after"]),
            counterparty_account=row["counterparty_account"],
            description=row["description"],
            created_at=row["created_at"],
        )

    def get_account_by_card(self, card_number: str) -> Optional[Tuple[Account, str]]:
        """Fetch an account and its stored PIN hash by card number."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM accounts WHERE card_number = ?",
                (card_number.strip(),),
            ).fetchone()
            if row is None:
                return None
            return self._row_to_account(row), row["pin_hash"]

    def get_account_by_number(self, account_number: str) -> Optional[Account]:
        """Fetch an account by account number."""
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM accounts WHERE account_number = ?",
                (account_number.strip().upper(),),
            ).fetchone()
            return self._row_to_account(row) if row else None

    def list_accounts(self) -> List[Account]:
        """Return all customer accounts sorted by account number."""
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM accounts ORDER BY account_number").fetchall()
            return [self._row_to_account(r) for r in rows]

    def create_account(
        self,
        holder_name: str,
        account_type: str,
        pin: str,
        initial_balance: float,
        daily_limit: float = 25000.0,
    ) -> Account:
        """Create a new account with an auto-generated account and card number."""
        with self._connect() as conn:
            count = conn.execute("SELECT COUNT(*) FROM accounts").fetchone()[0]
            seq = 1001 + count
            while True:
                acc_no = f"ACC{seq}"
                card_no = f"453200010001{seq}"
                exists = conn.execute(
                    "SELECT 1 FROM accounts WHERE account_number = ? OR card_number = ?",
                    (acc_no, card_no),
                ).fetchone()
                if not exists:
                    break
                seq += 1

            created = now_timestamp()
            conn.execute(
                """
                INSERT INTO accounts (
                    account_number, card_number, holder_name, account_type,
                    pin_hash, balance, daily_limit, is_blocked, failed_attempts, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, 0, ?)
                """,
                (
                    acc_no,
                    card_no,
                    holder_name.strip(),
                    account_type,
                    hash_pin(pin),
                    round(initial_balance, 2),
                    round(daily_limit, 2),
                    created,
                ),
            )
            conn.execute(
                """
                INSERT INTO transactions (
                    tx_id, account_number, tx_type, amount, balance_after,
                    counterparty_account, description, created_at
                ) VALUES (?, ?, 'OPENING', ?, ?, NULL, ?, ?)
                """,
                (
                    f"TXN-{acc_no}-INIT",
                    acc_no,
                    round(initial_balance, 2),
                    round(initial_balance, 2),
                    "New account opened at ATM admin desk",
                    created,
                ),
            )
            row = conn.execute(
                "SELECT * FROM accounts WHERE account_number = ?",
                (acc_no,),
            ).fetchone()
            return self._row_to_account(row)

    def update_auth_state(self, account_number: str, failed_attempts: int, is_blocked: bool) -> None:
        """Update failed PIN attempts and card block status."""
        with self._connect() as conn:
            conn.execute(
                "UPDATE accounts SET failed_attempts = ?, is_blocked = ? WHERE account_number = ?",
                (failed_attempts, int(is_blocked), account_number),
            )

    def update_pin(self, account_number: str, new_pin: str) -> None:
        """Update the hashed PIN for an account."""
        with self._connect() as conn:
            conn.execute(
                "UPDATE accounts SET pin_hash = ? WHERE account_number = ?",
                (hash_pin(new_pin), account_number),
            )

    def get_inventory(self) -> Dict[int, int]:
        """Return current ATM cash inventory mapped as denomination -> note count."""
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT denomination, note_count FROM atm_inventory ORDER BY denomination DESC"
            ).fetchall()
            return {int(r["denomination"]): int(r["note_count"]) for r in rows}

    def add_inventory(self, notes: Dict[int, int]) -> Dict[int, int]:
        """Add notes to the ATM cassettes and return updated inventory."""
        with self._connect() as conn:
            for denom, count in notes.items():
                if count <= 0:
                    continue
                conn.execute(
                    """
                    INSERT INTO atm_inventory (denomination, note_count) VALUES (?, ?)
                    ON CONFLICT(denomination) DO UPDATE SET note_count = note_count + excluded.note_count
                    """,
                    (denom, count),
                )
        return self.get_inventory()

    def get_today_withdrawn(self, account_number: str, today_prefix: str) -> float:
        """Sum withdrawals made today (YYYY-MM-DD) for daily limit enforcement."""
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT COALESCE(SUM(amount), 0.0) AS total
                FROM transactions
                WHERE account_number = ?
                  AND tx_type = 'WITHDRAW'
                  AND created_at LIKE ?
                """,
                (account_number, f"{today_prefix}%"),
            ).fetchone()
            return float(row["total"])

    def get_transactions(self, account_number: str, limit: int = 10) -> List[Transaction]:
        """Return most recent transactions for an account."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM transactions
                WHERE account_number = ?
                ORDER BY created_at DESC, rowid DESC
                LIMIT ?
                """,
                (account_number, limit),
            ).fetchall()
            return [self._row_to_transaction(r) for r in rows]

    def get_recent_all_transactions(self, limit: int = 20) -> List[Transaction]:
        """Return most recent transactions across all accounts for admin audit."""
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM transactions
                ORDER BY created_at DESC, rowid DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            return [self._row_to_transaction(r) for r in rows]

    def record_withdrawal(
        self,
        account_number: str,
        amount: float,
        notes: Dict[int, int],
        tx_id: str,
        timestamp: str,
    ) -> Tuple[Account, Transaction]:
        """Atomically debit account, deduct dispensed notes, and log transaction."""
        with self._connect() as conn:
            conn.execute(
                "UPDATE accounts SET balance = ROUND(balance - ?, 2) WHERE account_number = ?",
                (amount, account_number),
            )
            for denom, count in notes.items():
                if count > 0:
                    conn.execute(
                        "UPDATE atm_inventory SET note_count = note_count - ? WHERE denomination = ?",
                        (count, denom),
                    )
            row = conn.execute(
                "SELECT * FROM accounts WHERE account_number = ?",
                (account_number,),
            ).fetchone()
            new_balance = float(row["balance"])
            conn.execute(
                """
                INSERT INTO transactions (
                    tx_id, account_number, tx_type, amount, balance_after,
                    counterparty_account, description, created_at
                ) VALUES (?, ?, 'WITHDRAW', ?, ?, NULL, ?, ?)
                """,
                (tx_id, account_number, amount, new_balance, "ATM cash withdrawal", timestamp),
            )
            tx_row = conn.execute("SELECT * FROM transactions WHERE tx_id = ?", (tx_id,)).fetchone()
            return self._row_to_account(row), self._row_to_transaction(tx_row)

    def record_deposit(
        self,
        account_number: str,
        amount: float,
        notes: Optional[Dict[int, int]],
        tx_id: str,
        timestamp: str,
    ) -> Tuple[Account, Transaction]:
        """Atomically credit account, optionally add notes to cassettes, and log transaction."""
        with self._connect() as conn:
            conn.execute(
                "UPDATE accounts SET balance = ROUND(balance + ?, 2) WHERE account_number = ?",
                (amount, account_number),
            )
            if notes:
                for denom, count in notes.items():
                    if count > 0:
                        conn.execute(
                            """
                            INSERT INTO atm_inventory (denomination, note_count) VALUES (?, ?)
                            ON CONFLICT(denomination) DO UPDATE SET note_count = note_count + excluded.note_count
                            """,
                            (denom, count),
                        )
            row = conn.execute(
                "SELECT * FROM accounts WHERE account_number = ?",
                (account_number,),
            ).fetchone()
            new_balance = float(row["balance"])
            desc = "ATM cash deposit" if notes else "ATM direct cash deposit"
            conn.execute(
                """
                INSERT INTO transactions (
                    tx_id, account_number, tx_type, amount, balance_after,
                    counterparty_account, description, created_at
                ) VALUES (?, ?, 'DEPOSIT', ?, ?, NULL, ?, ?)
                """,
                (tx_id, account_number, amount, new_balance, desc, timestamp),
            )
            tx_row = conn.execute("SELECT * FROM transactions WHERE tx_id = ?", (tx_id,)).fetchone()
            return self._row_to_account(row), self._row_to_transaction(tx_row)

    def record_transfer(
        self,
        from_account: str,
        to_account: str,
        amount: float,
        tx_id_out: str,
        tx_id_in: str,
        timestamp: str,
    ) -> Tuple[Account, Transaction]:
        """Atomically transfer funds between two accounts and log both sides."""
        with self._connect() as conn:
            conn.execute(
                "UPDATE accounts SET balance = ROUND(balance - ?, 2) WHERE account_number = ?",
                (amount, from_account),
            )
            conn.execute(
                "UPDATE accounts SET balance = ROUND(balance + ?, 2) WHERE account_number = ?",
                (amount, to_account),
            )

            src_row = conn.execute(
                "SELECT * FROM accounts WHERE account_number = ?",
                (from_account,),
            ).fetchone()
            dst_row = conn.execute(
                "SELECT * FROM accounts WHERE account_number = ?",
                (to_account,),
            ).fetchone()

            src_bal = float(src_row["balance"])
            dst_bal = float(dst_row["balance"])

            conn.execute(
                """
                INSERT INTO transactions (
                    tx_id, account_number, tx_type, amount, balance_after,
                    counterparty_account, description, created_at
                ) VALUES (?, ?, 'TRANSFER_OUT', ?, ?, ?, ?, ?)
                """,
                (
                    tx_id_out,
                    from_account,
                    amount,
                    src_bal,
                    to_account,
                    f"Fund transfer to {to_account}",
                    timestamp,
                ),
            )
            conn.execute(
                """
                INSERT INTO transactions (
                    tx_id, account_number, tx_type, amount, balance_after,
                    counterparty_account, description, created_at
                ) VALUES (?, ?, 'TRANSFER_IN', ?, ?, ?, ?, ?)
                """,
                (
                    tx_id_in,
                    to_account,
                    amount,
                    dst_bal,
                    from_account,
                    f"Fund transfer from {from_account}",
                    timestamp,
                ),
            )
            tx_row = conn.execute(
                "SELECT * FROM transactions WHERE tx_id = ?",
                (tx_id_out,),
            ).fetchone()
            return self._row_to_account(src_row), self._row_to_transaction(tx_row)
