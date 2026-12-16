"""Comprehensive unit tests for the Automated ATM Transaction Simulator."""

from pathlib import Path
import tempfile
import unittest

from atm_simulator import (
    ATMCashError,
    ATMSimulator,
    AuthenticationError,
    CardBlockedError,
    DailyLimitError,
    InsufficientFundsError,
    InvalidAmountError,
)
from atm_simulator.cash_dispenser import CashDispenser


class TestCashDispenser(unittest.TestCase):
    def setUp(self) -> None:
        self.dispenser = CashDispenser()

    def test_greedy_dispense(self) -> None:
        inventory = {500: 10, 200: 10, 100: 10, 50: 10}
        notes = self.dispenser.calculate_notes(1850, inventory)
        self.assertEqual(notes, {500: 3, 200: 1, 100: 1, 50: 1})

    def test_bounded_dp_fallback_when_greedy_fails(self) -> None:
        # 600 with only 500 and 200 notes: greedy picks 500 (leaves 100 -> fails),
        # DP must backtrack and pick 3 x 200.
        inventory = {500: 5, 200: 5, 100: 0, 50: 0}
        notes = self.dispenser.calculate_notes(600, inventory)
        self.assertEqual(notes, {200: 3})

    def test_invalid_multiple_rejected(self) -> None:
        inventory = {500: 10, 200: 10, 100: 10, 50: 10}
        with self.assertRaises(InvalidAmountError):
            self.dispenser.calculate_notes(125, inventory)


class TestATMSimulator(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        base = Path(self.temp_dir.name)
        self.atm = ATMSimulator(
            db_path=base / "test_atm.db",
            receipts_dir=base / "receipts",
        )

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_authentication_and_card_block_after_three_failures(self) -> None:
        card = "4532000100011001"
        for _ in range(2):
            with self.assertRaises(AuthenticationError):
                self.atm.authenticate(card, "0000")

        with self.assertRaises(CardBlockedError):
            self.atm.authenticate(card, "0000")

        # Even valid PIN fails while blocked
        with self.assertRaises(CardBlockedError):
            self.atm.authenticate(card, "1234")

        # Admin unblocks card
        unblocked = self.atm.admin_unblock_card(card)
        self.assertFalse(unblocked.is_blocked)
        acc = self.atm.authenticate(card, "1234")
        self.assertEqual(acc.account_number, "ACC1001")

    def test_withdraw_updates_balance_inventory_and_receipt(self) -> None:
        self.atm.authenticate("4532000100011001", "1234")
        _, before_total = self.atm.admin_get_inventory()

        acc, tx, notes, receipt_text, receipt_path = self.atm.withdraw(1500)
        self.assertEqual(acc.balance, 48500.0)
        self.assertEqual(tx.tx_type, "WITHDRAW")
        self.assertEqual(sum(d * c for d, c in notes.items()), 1500)
        self.assertTrue(receipt_path.exists())
        self.assertIn("ACC1001", receipt_text)

        _, after_total = self.atm.admin_get_inventory()
        self.assertEqual(after_total, before_total - 1500)

    def test_daily_limit_and_insufficient_funds(self) -> None:
        # ACC1001 has 50,000 balance and 25,000 daily limit
        self.atm.authenticate("4532000100011001", "1234")
        self.atm.withdraw(20000)
        with self.assertRaises(DailyLimitError):
            self.atm.withdraw(6000)

        # ACC1004 has 3,200 balance
        self.atm.logout()
        self.atm.authenticate("4532000100011004", "4567")
        with self.assertRaises(InsufficientFundsError):
            self.atm.withdraw(5000)

    def test_deposit_and_transfer_and_csv_export(self) -> None:
        self.atm.authenticate("4532000100011003", "3456")  # balance 12,500
        acc, _, _, _ = self.atm.deposit(notes={500: 4, 100: 5})  # +2,500 -> 15,000
        self.assertEqual(acc.balance, 15000.0)

        acc_after, _, _, _ = self.atm.transfer("ACC1004", 2000.0)
        self.assertEqual(acc_after.balance, 13000.0)

        csv_path = self.atm.export_statement_csv()
        self.assertTrue(csv_path.exists())
        csv_content = csv_path.read_text(encoding="utf-8")
        self.assertIn("TRANSFER_OUT", csv_content)
        self.assertIn("DEPOSIT", csv_content)

    def test_change_pin_and_relogin(self) -> None:
        self.atm.authenticate("4532000100011002", "2345")
        self.atm.change_pin("2345", "7890", "7890")
        self.atm.logout()

        with self.assertRaises(AuthenticationError):
            self.atm.authenticate("4532000100011002", "2345")

        acc = self.atm.authenticate("4532000100011002", "7890")
        self.assertEqual(acc.account_number, "ACC1002")

    def test_admin_create_account_and_refill_and_atm_cash_error(self) -> None:
        new_acc = self.atm.admin_create_account("Kiran Rao", "Savings", "5678", 30000.0, daily_limit=100000.0)
        self.atm.authenticate(new_acc.card_number, "5678")

        # Initial ATM cash is 45,000 -> withdrawing 45,000 works or 50,000 raises ATMCashError
        # Wait: balance is 30,000, deposit 30,000 directly first
        self.atm.deposit(amount=30000.0)
        with self.assertRaises(ATMCashError):
            self.atm.withdraw(50000)

        _, new_total = self.atm.admin_refill_cash({500: 20})  # +10,000 -> 55,000
        self.assertEqual(new_total, 55000)
        acc, _, _, _, _ = self.atm.withdraw(50000)
        self.assertEqual(acc.balance, 10000.0)


if __name__ == "__main__":
    unittest.main()
