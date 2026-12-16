"""Receipt generation and formatting for ATM transactions."""

from pathlib import Path
from typing import Dict, Optional

from .cash_dispenser import CURRENCY_SYMBOL, CashDispenser
from .models import Account, Transaction


def format_receipt(
    account: Account,
    transaction: Transaction,
    notes: Optional[Dict[int, int]] = None,
    atm_id: str = "ATM-BLR-001",
) -> str:
    """Build a human-readable ATM transaction receipt string."""
    divider = "=" * 44
    thin_line = "-" * 44
    lines = [
        divider,
        "        NEXUS NATIONAL BANK - ATM",
        f"             Terminal: {atm_id}",
        divider,
        f"Date/Time   : {transaction.created_at}",
        f"Txn ID      : {transaction.tx_id}",
        f"Card No     : {account.masked_card}",
        f"Account     : {account.account_number} ({account.account_type})",
        f"Holder      : {account.holder_name}",
        thin_line,
        f"Txn Type    : {transaction.tx_type}",
        f"Amount      : {CURRENCY_SYMBOL}{transaction.amount:,.2f}",
    ]

    if transaction.counterparty_account:
        lines.append(f"To/From Acc : {transaction.counterparty_account}")

    if notes:
        lines.append(f"Cash Notes  : {CashDispenser.format_breakdown(notes)}")

    lines.extend(
        [
            f"Avail Bal   : {CURRENCY_SYMBOL}{transaction.balance_after:,.2f}",
            f"Remarks     : {transaction.description}",
            divider,
            "    Thank you for banking with us!",
            "   Please collect your card and cash.",
            divider,
        ]
    )
    return "\n".join(lines)


def save_receipt(receipt_text: str, tx_id: str, receipts_dir: Path) -> Path:
    """Persist receipt text to a `.txt` file inside `receipts_dir`."""
    receipts_dir.mkdir(parents=True, exist_ok=True)
    file_path = receipts_dir / f"receipt_{tx_id}.txt"
    file_path.write_text(receipt_text + "\n", encoding="utf-8")
    return file_path
