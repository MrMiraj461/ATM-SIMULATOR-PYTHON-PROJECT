"""Menu-driven Command Line Interface for the Automated ATM Transaction Simulator."""

from getpass import getpass
from pathlib import Path
from typing import Dict

from atm_simulator import ATMSimulator, ATMError
from atm_simulator.cash_dispenser import CURRENCY_SYMBOL, SUPPORTED_DENOMINATIONS, CashDispenser

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "data" / "atm_data.db"
RECEIPTS_DIR = BASE_DIR / "receipts"


def read_pin(prompt: str = "Enter 4-digit PIN: ") -> str:
    """Read PIN securely when running in an interactive TTY, else fallback to input."""
    try:
        return getpass(prompt).strip()
    except Exception:
        return input(prompt).strip()


def read_int(prompt: str) -> int:
    """Read an integer from stdin, raising ValueError with a friendly message if invalid."""
    raw = input(prompt).strip()
    if not raw or not raw.lstrip("-").isdigit():
        raise ValueError("Please enter a valid whole number.")
    return int(raw)


def read_float(prompt: str) -> float:
    """Read a floating-point amount from stdin."""
    raw = input(prompt).strip()
    try:
        return float(raw)
    except ValueError as exc:
        raise ValueError("Please enter a valid numeric amount.") from exc


def print_header(title: str) -> None:
    print("\n" + "=" * 54)
    print(f"  {title}")
    print("=" * 54)


def show_demo_cards(atm: ATMSimulator) -> None:
    print_header("DEMO CUSTOMER CARDS (FOR TESTING)")
    print("Default Demo PINs: ACC1001->1234, ACC1002->2345, ACC1003->3456, ACC1004->4567")
    print("Admin Staff PIN  : 9999\n")
    print(f"{'Account':<10} {'Card Number':<18} {'Holder':<16} {'Type':<9} {'Status'}")
    print("-" * 64)
    for acc in atm.admin_list_accounts():
        status = "BLOCKED" if acc.is_blocked else "ACTIVE"
        print(
            f"{acc.account_number:<10} {acc.card_number:<18} "
            f"{acc.holder_name:<16} {acc.account_type:<9} {status}"
        )


def handle_customer_session(atm: ATMSimulator) -> None:
    while atm.current_account is not None:
        acc = atm.current_account
        print_header(f"WELCOME, {acc.holder_name.upper()} ({acc.account_number})")
        print(f"Card: {acc.masked_card}  |  Type: {acc.account_type}")
        print(f"Available Balance : {CURRENCY_SYMBOL}{acc.balance:,.2f}")
        print("-" * 54)
        print("1. Balance Inquiry & Daily Limit")
        print("2. Cash Withdrawal")
        print("3. Fast Cash (Rs.500 / 1000 / 2000 / 5000)")
        print("4. Cash Deposit")
        print("5. Fund Transfer")
        print("6. Mini Statement (Recent Transactions)")
        print("7. Export Full Statement (CSV)")
        print("8. Change PIN")
        print("9. Eject Card (Logout)")

        choice = input("\nSelect option (1-9): ").strip()

        try:
            if choice == "1":
                refreshed = atm.check_balance()
                rem_limit = atm.get_today_remaining_limit()
                print_header("BALANCE INQUIRY")
                print(f"Account Number       : {refreshed.account_number}")
                print(f"Account Holder       : {refreshed.holder_name}")
                print(f"Available Balance    : {CURRENCY_SYMBOL}{refreshed.balance:,.2f}")
                print(f"Daily Limit          : {CURRENCY_SYMBOL}{refreshed.daily_limit:,.2f}")
                print(f"Remaining Today      : {CURRENCY_SYMBOL}{rem_limit:,.2f}")

            elif choice == "2":
                print(f"\nSupported Notes: {', '.join(f'{CURRENCY_SYMBOL}{d}' for d in SUPPORTED_DENOMINATIONS)}")
                amount = read_int(f"Enter withdrawal amount ({CURRENCY_SYMBOL}): ")
                _, _, notes, receipt_text, receipt_path = atm.withdraw(amount)
                print("\nWithdrawal successful! Dispensed notes:")
                print(f"  {CashDispenser.format_breakdown(notes)}")
                print("\n" + receipt_text)
                print(f"Receipt saved to: {receipt_path}")

            elif choice == "3":
                fast_options = {"1": 500, "2": 1000, "3": 2000, "4": 5000}
                print("\nFast Cash Options:")
                for key, val in fast_options.items():
                    print(f"  {key}. {CURRENCY_SYMBOL}{val}")
                pick = input("Choose option (1-4): ").strip()
                if pick not in fast_options:
                    print("Invalid Fast Cash option.")
                    continue
                _, _, notes, receipt_text, receipt_path = atm.withdraw(fast_options[pick])
                print(f"\nDispensed: {CashDispenser.format_breakdown(notes)}")
                print("\n" + receipt_text)
                print(f"Receipt saved to: {receipt_path}")

            elif choice == "4":
                print("\nDeposit Mode:")
                print("  1. Enter note counts by denomination (updates ATM cash cassette)")
                print("  2. Enter total deposit amount directly")
                mode = input("Select (1-2): ").strip()
                if mode == "1":
                    notes: Dict[int, int] = {}
                    for denom in SUPPORTED_DENOMINATIONS:
                        count = read_int(f"  Number of {CURRENCY_SYMBOL}{denom} notes (0 if none): ")
                        notes[denom] = count
                    _, _, receipt_text, receipt_path = atm.deposit(notes=notes)
                elif mode == "2":
                    amount = read_float(f"Enter deposit amount ({CURRENCY_SYMBOL}): ")
                    _, _, receipt_text, receipt_path = atm.deposit(amount=amount)
                else:
                    print("Invalid deposit mode.")
                    continue
                print("\nDeposit successful!")
                print("\n" + receipt_text)
                print(f"Receipt saved to: {receipt_path}")

            elif choice == "5":
                target_acc = input("Enter recipient account number (e.g., ACC1002): ").strip()
                amount = read_float(f"Enter transfer amount ({CURRENCY_SYMBOL}): ")
                _, _, receipt_text, receipt_path = atm.transfer(target_acc, amount)
                print("\nFund transfer successful!")
                print("\n" + receipt_text)
                print(f"Receipt saved to: {receipt_path}")

            elif choice == "6":
                txs = atm.get_mini_statement(limit=8)
                print_header("MINI STATEMENT (LAST 8 TRANSACTIONS)")
                if not txs:
                    print("No transactions found.")
                else:
                    print(f"{'Date/Time':<20} {'Type':<13} {'Amount':>11} {'Balance':>12}  {'Info'}")
                    print("-" * 74)
                    for tx in txs:
                        info = tx.counterparty_account or tx.description[:22]
                        print(
                            f"{tx.created_at:<20} {tx.tx_type:<13} "
                            f"{tx.amount:>11,.2f} {tx.balance_after:>12,.2f}  {info}"
                        )

            elif choice == "7":
                csv_path = atm.export_statement_csv()
                print(f"\nStatement exported successfully to:\n  {csv_path}")

            elif choice == "8":
                old_pin = read_pin("Enter current 4-digit PIN: ")
                new_pin = read_pin("Enter new 4-digit PIN: ")
                confirm_pin = read_pin("Confirm new 4-digit PIN: ")
                atm.change_pin(old_pin, new_pin, confirm_pin)
                print("\nPIN updated successfully! Please use your new PIN on next login.")

            elif choice == "9":
                atm.logout()
                print("\nCard ejected. Thank you for using Nexus National Bank ATM!")
                break

            else:
                print("Invalid choice. Please select between 1 and 9.")

        except (ATMError, ValueError) as exc:
            print(f"\n[ERROR] {exc}")


def handle_admin_menu(atm: ATMSimulator) -> None:
    pin = read_pin("Enter Admin PIN: ")
    if not atm.verify_admin(pin):
        print("\n[ERROR] Invalid Admin PIN.")
        return

    while True:
        print_header("ATM ADMIN / BANK STAFF CONSOLE")
        print("1. View ATM Cash Cassette Inventory")
        print("2. Refill ATM Cash Cassettes")
        print("3. Unblock Customer Card")
        print("4. Create New Customer Account")
        print("5. View All Customer Accounts")
        print("6. View Recent ATM Audit Transactions")
        print("7. Back to Main Menu")

        choice = input("\nSelect admin option (1-7): ").strip()
        try:
            if choice == "1":
                inv, total = atm.admin_get_inventory()
                print_header("ATM CASH CASSETTE INVENTORY")
                for denom in SUPPORTED_DENOMINATIONS:
                    cnt = inv.get(denom, 0)
                    print(f"  {CURRENCY_SYMBOL}{denom:<4} x {cnt:<5} = {CURRENCY_SYMBOL}{denom * cnt:,.2f}")
                print("-" * 36)
                print(f"  Total Cash in ATM : {CURRENCY_SYMBOL}{total:,.2f}")

            elif choice == "2":
                notes: Dict[int, int] = {}
                print("\nEnter number of notes to add to each cassette:")
                for denom in SUPPORTED_DENOMINATIONS:
                    notes[denom] = read_int(f"  Add {CURRENCY_SYMBOL}{denom} notes: ")
                inv, total = atm.admin_refill_cash(notes)
                print(f"\nRefill complete! New total ATM cash: {CURRENCY_SYMBOL}{total:,.2f}")
                print(f"Current stock: {CashDispenser.format_breakdown(inv)}")

            elif choice == "3":
                card_no = input("Enter blocked card number to unblock: ").strip()
                acc = atm.admin_unblock_card(card_no)
                print(f"\nCard {acc.masked_card} ({acc.holder_name}) is now ACTIVE.")

            elif choice == "4":
                name = input("Customer full name: ").strip()
                acc_type = input("Account type (Savings/Current): ").strip().title()
                new_pin = read_pin("Set 4-digit ATM PIN: ")
                opening_bal = read_float(f"Initial deposit ({CURRENCY_SYMBOL}): ")
                acc = atm.admin_create_account(name, acc_type, new_pin, opening_bal)
                print("\nAccount created successfully!")
                print(f"  Account No : {acc.account_number}")
                print(f"  Card No    : {acc.card_number}")
                print(f"  Balance    : {CURRENCY_SYMBOL}{acc.balance:,.2f}")

            elif choice == "5":
                print_header("ALL REGISTERED ACCOUNTS")
                print(f"{'Acc No':<9} {'Card No':<18} {'Holder':<16} {'Type':<8} {'Balance':>12} {'Status'}")
                print("-" * 74)
                for acc in atm.admin_list_accounts():
                    status = "BLOCKED" if acc.is_blocked else "ACTIVE"
                    print(
                        f"{acc.account_number:<9} {acc.card_number:<18} {acc.holder_name:<16} "
                        f"{acc.account_type:<8} {acc.balance:>12,.2f} {status}"
                    )

            elif choice == "6":
                txs = atm.admin_recent_transactions(limit=15)
                print_header("RECENT ATM SYSTEM TRANSACTIONS")
                print(f"{'Date/Time':<20} {'Account':<9} {'Type':<13} {'Amount':>11}  {'Description'}")
                print("-" * 76)
                for tx in txs:
                    print(
                        f"{tx.created_at:<20} {tx.account_number:<9} {tx.tx_type:<13} "
                        f"{tx.amount:>11,.2f}  {tx.description}"
                    )

            elif choice == "7":
                break
            else:
                print("Invalid admin option.")
        except (ATMError, ValueError) as exc:
            print(f"\n[ERROR] {exc}")


def run_cli() -> None:
    """Run the interactive CLI ATM simulator loop."""
    atm = ATMSimulator(db_path=DB_PATH, receipts_dir=RECEIPTS_DIR)
    while True:
        print_header("NEXUS NATIONAL BANK - AUTOMATED ATM SIMULATOR")
        print("1. Insert ATM Card (Customer Login)")
        print("2. View Demo Card Numbers & PINs")
        print("3. Admin / Bank Staff Console")
        print("4. Exit Simulator")

        choice = input("\nSelect option (1-4): ").strip()
        if choice == "1":
            card_no = input("Enter 16-digit Card Number: ").strip()
            pin = read_pin("Enter 4-digit PIN: ")
            try:
                atm.authenticate(card_no, pin)
                handle_customer_session(atm)
            except ATMError as exc:
                print(f"\n[ACCESS DENIED] {exc}")
        elif choice == "2":
            show_demo_cards(atm)
        elif choice == "3":
            handle_admin_menu(atm)
        elif choice == "4":
            print("\nExiting ATM Simulator. Goodbye!")
            break
        else:
            print("Invalid selection. Please enter 1, 2, 3, or 4.")


if __name__ == "__main__":
    run_cli()
