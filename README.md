# Automated ATM Transaction Simulator (Python College Project)

A modular, database-backed **Automated ATM Transaction Simulator** built with Python's standard library (`sqlite3`, `tkinter`, `hashlib`, `csv`, `unittest`). Designed as a clean, presentation-ready 2nd-year B.Tech / B.Sc. Computer Science project featuring both a **Tkinter Graphical ATM Interface** and a **Menu-Driven CLI**, backed by a shared object-oriented transaction engine.

## Features

### Customer Banking Features
- **Card & PIN Authentication**: Salted SHA-256 PIN hashing (`salt$digest`) with automatic **card lock after 3 failed PIN attempts**.
- **Balance Inquiry & Daily Limit Tracking**: Real-time balance check and remaining daily withdrawal limit calculation.
- **Cash Withdrawal & Fast Cash**:
  - Fast Cash shortcuts (`Rs.500`, `Rs.1000`, `Rs.2000`, `Rs.5000`) and custom amount entry.
  - **Smart Cash Dispenser**: Greedy denomination selection (`Rs.500`, `Rs.200`, `Rs.100`, `Rs.50`) with a **Bounded Knapsack DP fallback** when greedy selection cannot form the requested amount from remaining cassettes.
- **Cash Deposit**: Denomination-wise note deposit (replenishing ATM cash cassettes) or direct amount deposit (CLI).
- **Inter-Account Fund Transfer**: Atomic debit/credit between bank accounts with validation against self-transfer and insufficient funds.
- **Mini Statement & CSV Export**: View recent transactions or export full history to `receipts/statement_<ACC>_<timestamp>.csv`.
- **PIN Change**: Verify current PIN and securely update to a new 4-digit PIN.
- **Formatted Receipts**: Automatically displays and saves `.txt` receipts in the `receipts/` folder.

### Admin / Bank Staff Console
- View live ATM cash cassette stock and total available cash.
- Refill ATM currency cassettes by denomination.
- Unblock locked customer cards.
- Open new customer bank accounts with auto-generated account and 16-digit card numbers.
- View all registered accounts and recent ATM audit logs.

## Project Structure

```text
Autometed ATM Transaction simulator/
├── atm_simulator/
│   ├── __init__.py          # Package exports
│   ├── models.py            # Dataclasses (Account, Transaction) & custom exceptions
│   ├── database.py          # SQLite schema, seeding, atomic DB operations, SHA-256 PIN hashing
│   ├── cash_dispenser.py    # Greedy + Bounded DP cash denomination solver
│   ├── receipt.py           # Receipt formatting & text file persistence
│   └── atm_engine.py        # ATMSimulator controller for customer & admin workflows
├── tests/
│   ├── __init__.py
│   └── test_atm.py          # Unit tests (9 test cases)
├── main.py                  # Interactive launcher (--gui / --cli)
├── gui.py                   # Tkinter ATM desktop GUI with keypad
├── cli.py                   # Menu-driven terminal interface
├── requirements.txt         # Standard library only (Python 3.10+)
├── README.md                # Quick-start guide
└── PROJECT_REPORT.md        # College project report & viva Q&A
```

## How to Run

No external dependencies are required (`pip install` is not needed).

### 1. Launch via Main Menu
```powershell
python main.py
```
Or launch directly in a specific mode:
```powershell
python main.py --gui
python main.py --cli
```

### 2. Run Unit Tests
```powershell
python -m unittest discover -s tests -v
```

## Demo Credentials (Auto-Seeded on First Run)

| Account No | Card Number | Holder Name | Type | Opening Balance | Daily Limit | PIN |
| :--- | :--- | :--- | :--- | ---: | ---: | :---: |
| `ACC1001` | `4532000100011001` | Aarav Sharma | Savings | Rs.50,000.00 | Rs.25,000.00 | `1234` |
| `ACC1002` | `4532000100011002` | Priya Patel | Current | Rs.85,000.00 | Rs.40,000.00 | `2345` |
| `ACC1003` | `4532000100011003` | Rohan Verma | Savings | Rs.12,500.00 | Rs.25,000.00 | `3456` |
| `ACC1004` | `4532000100011004` | Sneha Nair | Savings | Rs.3,200.00 | Rs.25,000.00 | `4567` |

- **Admin / Bank Staff PIN**: `9999`
- **Initial ATM Cash Stock**: `Rs.45,000` (`Rs.500 x 40`, `Rs.200 x 50`, `Rs.100 x 100`, `Rs.50 x 100`)
