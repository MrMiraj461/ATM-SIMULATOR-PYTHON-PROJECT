"""Tkinter GUI for the Automated ATM Transaction Simulator."""

from pathlib import Path
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Dict, Optional

from atm_simulator import ATMSimulator, ATMError
from atm_simulator.cash_dispenser import CURRENCY_SYMBOL, SUPPORTED_DENOMINATIONS, CashDispenser

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "data" / "atm_data.db"
RECEIPTS_DIR = BASE_DIR / "receipts"

BG_CHASSIS = "#1e293b"
BG_SCREEN = "#0f172a"
BG_CARD = "#1e3a5f"
ACCENT_BLUE = "#38bdf8"
ACCENT_GREEN = "#22c55e"
ACCENT_AMBER = "#f59e0b"
ACCENT_RED = "#ef4444"
TEXT_LIGHT = "#f8fafc"
TEXT_MUTED = "#94a3b8"


class ATMGuiApp(tk.Tk):
    """Realistic ATM desktop simulator using Tkinter."""

    def __init__(self, atm: ATMSimulator) -> None:
        super().__init__()
        self.atm = atm
        self.title("Nexus National Bank - Automated ATM Simulator")
        self.geometry("920x640")
        self.minsize(860, 600)
        self.configure(bg=BG_CHASSIS)

        self.active_entry: Optional[tk.Entry] = None
        self.status_var = tk.StringVar(value="Welcome! Insert card or pick a demo card to begin.")

        self._build_layout()
        self.show_login_screen()

    def _build_layout(self) -> None:
        header = tk.Frame(self, bg="#0b1120", pady=12, padx=20)
        header.pack(fill=tk.X)

        tk.Label(
            header,
            text="NEXUS NATIONAL BANK  |  AUTOMATED ATM SIMULATOR",
            font=("Segoe UI", 14, "bold"),
            fg=ACCENT_BLUE,
            bg="#0b1120",
        ).pack(side=tk.LEFT)

        tk.Label(
            header,
            text=f"Terminal: {self.atm.atm_id}",
            font=("Consolas", 10),
            fg=TEXT_MUTED,
            bg="#0b1120",
        ).pack(side=tk.RIGHT)

        body = tk.Frame(self, bg=BG_CHASSIS, padx=16, pady=14)
        body.pack(fill=tk.BOTH, expand=True)

        # Left ATM Display Screen
        screen_border = tk.Frame(body, bg="#334155", padx=4, pady=4)
        screen_border.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.screen = tk.Frame(screen_border, bg=BG_SCREEN, padx=18, pady=16)
        self.screen.pack(fill=tk.BOTH, expand=True)

        # Right Keypad & Card Slot Panel
        right_panel = tk.Frame(body, bg=BG_CHASSIS, width=250, padx=14)
        right_panel.pack(side=tk.RIGHT, fill=tk.Y)
        right_panel.pack_propagate(False)

        self._build_keypad(right_panel)

        # Bottom Status Bar
        status_bar = tk.Frame(self, bg="#0b1120", pady=6, padx=16)
        status_bar.pack(fill=tk.X, side=tk.BOTTOM)
        tk.Label(
            status_bar,
            textvariable=self.status_var,
            font=("Segoe UI", 9),
            fg=TEXT_LIGHT,
            bg="#0b1120",
            anchor="w",
        ).pack(fill=tk.X)

    def _build_keypad(self, parent: tk.Frame) -> None:
        slot = tk.LabelFrame(
            parent,
            text=" ATM KEYPAD ",
            font=("Segoe UI", 10, "bold"),
            fg=ACCENT_BLUE,
            bg=BG_CHASSIS,
            padx=10,
            pady=10,
        )
        slot.pack(fill=tk.X, pady=(0, 14))

        keys = [
            ("1", "2", "3"),
            ("4", "5", "6"),
            ("7", "8", "9"),
            ("CLR", "0", "DEL"),
        ]
        for r, row in enumerate(keys):
            for c, label in enumerate(row):
                bg = "#475569"
                if label == "CLR":
                    bg = ACCENT_AMBER
                elif label == "DEL":
                    bg = ACCENT_RED
                btn = tk.Button(
                    slot,
                    text=label,
                    width=5,
                    height=2,
                    font=("Consolas", 11, "bold"),
                    bg=bg,
                    fg=TEXT_LIGHT,
                    relief=tk.FLAT,
                    cursor="hand2",
                    command=lambda val=label: self._on_keypad_press(val),
                )
                btn.grid(row=r, column=c, padx=4, pady=4, sticky="nsew")

        for i in range(3):
            slot.columnconfigure(i, weight=1)

        info_box = tk.LabelFrame(
            parent,
            text=" QUICK GUIDE ",
            font=("Segoe UI", 9, "bold"),
            fg=TEXT_MUTED,
            bg=BG_CHASSIS,
            padx=10,
            pady=8,
        )
        info_box.pack(fill=tk.BOTH, expand=True)

        guide_text = (
            "Demo PINs:\n"
            "• ACC1001 : 1234\n"
            "• ACC1002 : 2345\n"
            "• ACC1003 : 3456\n"
            "• ACC1004 : 4567\n\n"
            "Admin PIN : 9999\n\n"
            "Click any input box\n"
            "and type via keyboard\n"
            "or the ATM keypad."
        )
        tk.Label(
            info_box,
            text=guide_text,
            justify=tk.LEFT,
            font=("Consolas", 9),
            fg=TEXT_LIGHT,
            bg=BG_CHASSIS,
            anchor="nw",
        ).pack(fill=tk.BOTH, expand=True)

    def _track_entry(self, entry: tk.Entry) -> tk.Entry:
        entry.bind("<FocusIn>", lambda _e: setattr(self, "active_entry", entry))
        return entry

    def _on_keypad_press(self, key: str) -> None:
        if self.active_entry is None or not self.active_entry.winfo_exists():
            return
        if key == "CLR":
            self.active_entry.delete(0, tk.END)
        elif key == "DEL":
            current = self.active_entry.get()
            self.active_entry.delete(0, tk.END)
            self.active_entry.insert(0, current[:-1])
        else:
            self.active_entry.insert(tk.END, key)

    def _clear_screen(self) -> None:
        self.active_entry = None
        for widget in self.screen.winfo_children():
            widget.destroy()

    def _screen_title(self, title: str, subtitle: str = "") -> None:
        tk.Label(
            self.screen,
            text=title,
            font=("Segoe UI", 16, "bold"),
            fg=ACCENT_BLUE,
            bg=BG_SCREEN,
        ).pack(anchor="w")
        if subtitle:
            tk.Label(
                self.screen,
                text=subtitle,
                font=("Segoe UI", 10),
                fg=TEXT_MUTED,
                bg=BG_SCREEN,
            ).pack(anchor="w", pady=(2, 12))
        else:
            tk.Frame(self.screen, height=10, bg=BG_SCREEN).pack()

    def _make_btn(
        self,
        parent: tk.Widget,
        text: str,
        command,
        bg: str = BG_CARD,
        width: int = 22,
    ) -> tk.Button:
        return tk.Button(
            parent,
            text=text,
            command=command,
            bg=bg,
            fg=TEXT_LIGHT,
            activebackground="#2563eb",
            activeforeground=TEXT_LIGHT,
            font=("Segoe UI", 10, "bold"),
            relief=tk.FLAT,
            padx=12,
            pady=9,
            width=width,
            cursor="hand2",
        )

    def _show_receipt_popup(self, receipt_text: str, receipt_path: Path) -> None:
        popup = tk.Toplevel(self)
        popup.title("ATM Transaction Receipt")
        popup.geometry("460x480")
        popup.configure(bg=BG_SCREEN)

        txt = tk.Text(
            popup,
            font=("Consolas", 10),
            bg="#0b1120",
            fg="#e2e8f0",
            padx=12,
            pady=12,
            relief=tk.FLAT,
        )
        txt.insert("1.0", receipt_text + f"\n\nSaved to:\n{receipt_path}")
        txt.configure(state=tk.DISABLED)
        txt.pack(fill=tk.BOTH, expand=True, padx=14, pady=14)

        self._make_btn(popup, "Close Receipt", popup.destroy, bg="#334155", width=16).pack(
            pady=(0, 12)
        )

    # ------------------------------------------------------------------
    # Screens
    # ------------------------------------------------------------------

    def show_login_screen(self) -> None:
        self._clear_screen()
        self._screen_title(
            "Insert ATM Card",
            "Select a demo card or enter a 16-digit card number and 4-digit PIN.",
        )

        card_frame = tk.Frame(self.screen, bg="#162238", padx=18, pady=18)
        card_frame.pack(fill=tk.X, pady=8)

        accounts = self.atm.admin_list_accounts()
        demo_options = [
            f"{a.card_number}  ({a.holder_name} - {'BLOCKED' if a.is_blocked else a.account_type})"
            for a in accounts
        ]

        tk.Label(
            card_frame,
            text="Quick Pick Demo Card:",
            font=("Segoe UI", 10, "bold"),
            fg=TEXT_LIGHT,
            bg="#162238",
        ).pack(anchor="w")

        combo_var = tk.StringVar()
        combo = ttk.Combobox(
            card_frame,
            textvariable=combo_var,
            values=demo_options,
            state="readonly",
            width=48,
            font=("Consolas", 10),
        )
        combo.pack(fill=tk.X, pady=(4, 12))

        tk.Label(
            card_frame,
            text="Card Number:",
            font=("Segoe UI", 10, "bold"),
            fg=TEXT_LIGHT,
            bg="#162238",
        ).pack(anchor="w")
        card_entry = self._track_entry(
            tk.Entry(card_frame, font=("Consolas", 12), bg="#0b1120", fg=TEXT_LIGHT, insertbackground=TEXT_LIGHT)
        )
        card_entry.pack(fill=tk.X, pady=(4, 12), ipady=5)

        def on_pick(_event=None) -> None:
            selected = combo_var.get().split()[0]
            card_entry.delete(0, tk.END)
            card_entry.insert(0, selected)
            pin_entry.focus_set()

        combo.bind("<<ComboboxSelected>>", on_pick)
        if demo_options:
            combo.current(0)
            card_entry.insert(0, accounts[0].card_number)

        tk.Label(
            card_frame,
            text="4-Digit PIN:",
            font=("Segoe UI", 10, "bold"),
            fg=TEXT_LIGHT,
            bg="#162238",
        ).pack(anchor="w")
        pin_entry = self._track_entry(
            tk.Entry(
                card_frame,
                show="*",
                font=("Consolas", 12),
                bg="#0b1120",
                fg=TEXT_LIGHT,
                insertbackground=TEXT_LIGHT,
            )
        )
        pin_entry.pack(fill=tk.X, pady=(4, 14), ipady=5)
        pin_entry.focus_set()
        self.active_entry = pin_entry

        def attempt_login() -> None:
            try:
                acc = self.atm.authenticate(card_entry.get(), pin_entry.get())
                self.status_var.set(f"Authenticated: {acc.holder_name} ({acc.account_number})")
                self.show_dashboard()
            except ATMError as exc:
                self.status_var.set(f"Login failed: {exc}")
                messagebox.showerror("Authentication Error", str(exc))

        pin_entry.bind("<Return>", lambda _e: attempt_login())

        btn_row = tk.Frame(card_frame, bg="#162238")
        btn_row.pack(fill=tk.X)
        self._make_btn(btn_row, "Login / Insert Card", attempt_login, bg=ACCENT_GREEN, width=20).pack(
            side=tk.LEFT, padx=(0, 10)
        )
        self._make_btn(btn_row, "Admin Console", self.show_admin_login, bg="#475569", width=16).pack(
            side=tk.RIGHT
        )

    def show_dashboard(self) -> None:
        acc = self.atm.current_account
        if acc is None:
            self.show_login_screen()
            return

        self._clear_screen()
        self._screen_title(
            f"Welcome, {acc.holder_name}",
            f"Account: {acc.account_number} ({acc.account_type})   |   Card: {acc.masked_card}",
        )

        bal_card = tk.Frame(self.screen, bg="#162238", padx=16, pady=12)
        bal_card.pack(fill=tk.X, pady=(0, 14))
        tk.Label(
            bal_card,
            text="Available Balance",
            font=("Segoe UI", 10),
            fg=TEXT_MUTED,
            bg="#162238",
        ).pack(anchor="w")
        tk.Label(
            bal_card,
            text=f"{CURRENCY_SYMBOL}{acc.balance:,.2f}",
            font=("Segoe UI", 22, "bold"),
            fg=ACCENT_GREEN,
            bg="#162238",
        ).pack(anchor="w")

        rem_limit = self.atm.get_today_remaining_limit()
        tk.Label(
            bal_card,
            text=f"Daily Limit Remaining Today: {CURRENCY_SYMBOL}{rem_limit:,.2f} / {CURRENCY_SYMBOL}{acc.daily_limit:,.2f}",
            font=("Segoe UI", 9),
            fg=TEXT_MUTED,
            bg="#162238",
        ).pack(anchor="w", pady=(2, 0))

        grid = tk.Frame(self.screen, bg=BG_SCREEN)
        grid.pack(fill=tk.BOTH, expand=True)

        actions = [
            ("Withdraw Cash", self.show_withdraw_screen, BG_CARD),
            ("Deposit Cash", self.show_deposit_screen, BG_CARD),
            ("Fund Transfer", self.show_transfer_screen, BG_CARD),
            ("Mini Statement", self.show_statement_screen, BG_CARD),
            ("Change PIN", self.show_change_pin_screen, BG_CARD),
            ("Eject Card (Logout)", self._logout, ACCENT_RED),
        ]
        for idx, (label, cmd, color) in enumerate(actions):
            r, c = divmod(idx, 2)
            self._make_btn(grid, label, cmd, bg=color, width=24).grid(
                row=r, column=c, padx=6, pady=6, sticky="nsew"
            )

        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

    def _logout(self) -> None:
        self.atm.logout()
        self.status_var.set("Card ejected. Session closed.")
        self.show_login_screen()

    def show_withdraw_screen(self) -> None:
        self._clear_screen()
        self._screen_title(
            "Cash Withdrawal",
            f"Enter amount in multiples of {CURRENCY_SYMBOL}50 or use Fast Cash.",
        )

        fast_frame = tk.Frame(self.screen, bg=BG_SCREEN)
        fast_frame.pack(fill=tk.X, pady=(0, 12))
        for idx, amt in enumerate((500, 1000, 2000, 5000)):
            self._make_btn(
                fast_frame,
                f"Fast {CURRENCY_SYMBOL}{amt}",
                lambda a=amt: self._perform_withdraw(a),
                bg="#1d4ed8",
                width=12,
            ).grid(row=0, column=idx, padx=4, sticky="ew")
            fast_frame.columnconfigure(idx, weight=1)

        box = tk.Frame(self.screen, bg="#162238", padx=16, pady=16)
        box.pack(fill=tk.X, pady=8)
        tk.Label(
            box,
            text=f"Custom Amount ({CURRENCY_SYMBOL}):",
            font=("Segoe UI", 10, "bold"),
            fg=TEXT_LIGHT,
            bg="#162238",
        ).pack(anchor="w")
        amt_entry = self._track_entry(
            tk.Entry(box, font=("Consolas", 13), bg="#0b1120", fg=TEXT_LIGHT, insertbackground=TEXT_LIGHT)
        )
        amt_entry.pack(fill=tk.X, pady=(6, 12), ipady=5)
        amt_entry.focus_set()
        self.active_entry = amt_entry

        def submit_custom() -> None:
            raw = amt_entry.get().strip()
            if not raw.isdigit():
                messagebox.showerror("Invalid Input", "Please enter a valid whole number amount.")
                return
            self._perform_withdraw(int(raw))

        btn_row = tk.Frame(box, bg="#162238")
        btn_row.pack(fill=tk.X)
        self._make_btn(btn_row, "Withdraw", submit_custom, bg=ACCENT_GREEN, width=16).pack(side=tk.LEFT)
        self._make_btn(btn_row, "Back", self.show_dashboard, bg="#475569", width=12).pack(side=tk.RIGHT)

    def _perform_withdraw(self, amount: int) -> None:
        try:
            acc, _tx, notes, receipt_text, receipt_path = self.atm.withdraw(amount)
            self.status_var.set(
                f"Withdrew {CURRENCY_SYMBOL}{amount:,} | Notes: {CashDispenser.format_breakdown(notes)} | Bal: {CURRENCY_SYMBOL}{acc.balance:,.2f}"
            )
            self._show_receipt_popup(receipt_text, receipt_path)
            self.show_dashboard()
        except ATMError as exc:
            self.status_var.set(f"Withdrawal failed: {exc}")
            messagebox.showerror("Withdrawal Error", str(exc))

    def show_deposit_screen(self) -> None:
        self._clear_screen()
        self._screen_title(
            "Cash Deposit",
            "Enter note counts for each denomination to deposit cash into your account.",
        )

        box = tk.Frame(self.screen, bg="#162238", padx=16, pady=14)
        box.pack(fill=tk.X, pady=6)

        entries: Dict[int, tk.Entry] = {}
        for idx, denom in enumerate(SUPPORTED_DENOMINATIONS):
            row = tk.Frame(box, bg="#162238")
            row.pack(fill=tk.X, pady=4)
            tk.Label(
                row,
                text=f"{CURRENCY_SYMBOL}{denom} notes:",
                width=16,
                anchor="w",
                font=("Consolas", 11, "bold"),
                fg=TEXT_LIGHT,
                bg="#162238",
            ).pack(side=tk.LEFT)
            ent = self._track_entry(
                tk.Entry(row, font=("Consolas", 11), bg="#0b1120", fg=TEXT_LIGHT, insertbackground=TEXT_LIGHT)
            )
            ent.insert(0, "0")
            ent.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=4)
            entries[denom] = ent
            if idx == 0:
                ent.focus_set()
                self.active_entry = ent

        def submit_deposit() -> None:
            try:
                notes: Dict[int, int] = {}
                for denom, ent in entries.items():
                    raw = ent.get().strip() or "0"
                    if not raw.isdigit():
                        raise ValueError(f"Invalid note count for {CURRENCY_SYMBOL}{denom}.")
                    notes[denom] = int(raw)
                acc, tx, receipt_text, receipt_path = self.atm.deposit(notes=notes)
                self.status_var.set(
                    f"Deposited {CURRENCY_SYMBOL}{tx.amount:,.2f} | New Balance: {CURRENCY_SYMBOL}{acc.balance:,.2f}"
                )
                self._show_receipt_popup(receipt_text, receipt_path)
                self.show_dashboard()
            except (ATMError, ValueError) as exc:
                self.status_var.set(f"Deposit error: {exc}")
                messagebox.showerror("Deposit Error", str(exc))

        btn_row = tk.Frame(box, bg="#162238")
        btn_row.pack(fill=tk.X, pady=(14, 0))
        self._make_btn(btn_row, "Confirm Deposit", submit_deposit, bg=ACCENT_GREEN, width=18).pack(
            side=tk.LEFT
        )
        self._make_btn(btn_row, "Back", self.show_dashboard, bg="#475569", width=12).pack(side=tk.RIGHT)

    def show_transfer_screen(self) -> None:
        self._clear_screen()
        self._screen_title(
            "Fund Transfer",
            "Transfer money instantly to another bank account (e.g., ACC1002).",
        )

        box = tk.Frame(self.screen, bg="#162238", padx=16, pady=16)
        box.pack(fill=tk.X, pady=8)

        tk.Label(
            box,
            text="Recipient Account Number:",
            font=("Segoe UI", 10, "bold"),
            fg=TEXT_LIGHT,
            bg="#162238",
        ).pack(anchor="w")
        acc_entry = self._track_entry(
            tk.Entry(box, font=("Consolas", 12), bg="#0b1120", fg=TEXT_LIGHT, insertbackground=TEXT_LIGHT)
        )
        acc_entry.pack(fill=tk.X, pady=(4, 12), ipady=5)
        acc_entry.focus_set()
        self.active_entry = acc_entry

        tk.Label(
            box,
            text=f"Amount ({CURRENCY_SYMBOL}):",
            font=("Segoe UI", 10, "bold"),
            fg=TEXT_LIGHT,
            bg="#162238",
        ).pack(anchor="w")
        amt_entry = self._track_entry(
            tk.Entry(box, font=("Consolas", 12), bg="#0b1120", fg=TEXT_LIGHT, insertbackground=TEXT_LIGHT)
        )
        amt_entry.pack(fill=tk.X, pady=(4, 14), ipady=5)

        def submit_transfer() -> None:
            try:
                amount = float(amt_entry.get().strip())
                acc, tx, receipt_text, receipt_path = self.atm.transfer(acc_entry.get(), amount)
                self.status_var.set(
                    f"Transferred {CURRENCY_SYMBOL}{tx.amount:,.2f} to {tx.counterparty_account} | Bal: {CURRENCY_SYMBOL}{acc.balance:,.2f}"
                )
                self._show_receipt_popup(receipt_text, receipt_path)
                self.show_dashboard()
            except (ATMError, ValueError) as exc:
                self.status_var.set(f"Transfer failed: {exc}")
                messagebox.showerror("Transfer Error", str(exc))

        btn_row = tk.Frame(box, bg="#162238")
        btn_row.pack(fill=tk.X)
        self._make_btn(btn_row, "Send Funds", submit_transfer, bg=ACCENT_GREEN, width=16).pack(side=tk.LEFT)
        self._make_btn(btn_row, "Back", self.show_dashboard, bg="#475569", width=12).pack(side=tk.RIGHT)

    def show_statement_screen(self) -> None:
        self._clear_screen()
        self._screen_title("Mini Statement", "Last 10 transactions on your account.")

        cols = ("time", "type", "amount", "balance", "info")
        tree = ttk.Treeview(self.screen, columns=cols, show="headings", height=12)
        tree.heading("time", text="Date/Time")
        tree.heading("type", text="Type")
        tree.heading("amount", text="Amount")
        tree.heading("balance", text="Balance")
        tree.heading("info", text="Details")

        tree.column("time", width=140)
        tree.column("type", width=105)
        tree.column("amount", width=95, anchor="e")
        tree.column("balance", width=100, anchor="e")
        tree.column("info", width=150)

        for tx in self.atm.get_mini_statement(limit=10):
            tree.insert(
                "",
                tk.END,
                values=(
                    tx.created_at,
                    tx.tx_type,
                    f"{tx.amount:,.2f}",
                    f"{tx.balance_after:,.2f}",
                    tx.counterparty_account or tx.description,
                ),
            )
        tree.pack(fill=tk.BOTH, expand=True, pady=(0, 12))

        def export_csv() -> None:
            path = self.atm.export_statement_csv()
            self.status_var.set(f"CSV exported: {path}")
            messagebox.showinfo("Statement Exported", f"Saved CSV statement to:\n{path}")

        btn_row = tk.Frame(self.screen, bg=BG_SCREEN)
        btn_row.pack(fill=tk.X)
        self._make_btn(btn_row, "Export Full CSV", export_csv, bg="#1d4ed8", width=18).pack(side=tk.LEFT)
        self._make_btn(btn_row, "Back", self.show_dashboard, bg="#475569", width=12).pack(side=tk.RIGHT)

    def show_change_pin_screen(self) -> None:
        self._clear_screen()
        self._screen_title("Change ATM PIN", "Enter your current PIN and choose a new 4-digit PIN.")

        box = tk.Frame(self.screen, bg="#162238", padx=16, pady=16)
        box.pack(fill=tk.X, pady=8)

        fields = []
        for idx, label in enumerate(("Current PIN:", "New 4-Digit PIN:", "Confirm New PIN:")):
            tk.Label(
                box, text=label, font=("Segoe UI", 10, "bold"), fg=TEXT_LIGHT, bg="#162238"
            ).pack(anchor="w")
            ent = self._track_entry(
                tk.Entry(box, show="*", font=("Consolas", 12), bg="#0b1120", fg=TEXT_LIGHT, insertbackground=TEXT_LIGHT)
            )
            ent.pack(fill=tk.X, pady=(4, 10), ipady=4)
            fields.append(ent)
            if idx == 0:
                ent.focus_set()
                self.active_entry = ent

        def submit_pin() -> None:
            try:
                self.atm.change_pin(fields[0].get(), fields[1].get(), fields[2].get())
                self.status_var.set("PIN updated successfully.")
                messagebox.showinfo("PIN Changed", "Your ATM PIN has been updated.")
                self.show_dashboard()
            except ATMError as exc:
                messagebox.showerror("PIN Error", str(exc))

        btn_row = tk.Frame(box, bg="#162238")
        btn_row.pack(fill=tk.X, pady=(6, 0))
        self._make_btn(btn_row, "Update PIN", submit_pin, bg=ACCENT_GREEN, width=16).pack(side=tk.LEFT)
        self._make_btn(btn_row, "Back", self.show_dashboard, bg="#475569", width=12).pack(side=tk.RIGHT)

    # ------------------------------------------------------------------
    # Admin Console
    # ------------------------------------------------------------------

    def show_admin_login(self) -> None:
        self._clear_screen()
        self._screen_title("Bank Staff / Admin Login", "Enter Admin PIN (default: 9999).")

        box = tk.Frame(self.screen, bg="#162238", padx=16, pady=16)
        box.pack(fill=tk.X, pady=12)

        pin_entry = self._track_entry(
            tk.Entry(box, show="*", font=("Consolas", 13), bg="#0b1120", fg=TEXT_LIGHT, insertbackground=TEXT_LIGHT)
        )
        pin_entry.pack(fill=tk.X, pady=(4, 14), ipady=5)
        pin_entry.focus_set()
        self.active_entry = pin_entry

        def verify() -> None:
            if self.atm.verify_admin(pin_entry.get()):
                self.status_var.set("Admin console unlocked.")
                self.show_admin_panel()
            else:
                messagebox.showerror("Access Denied", "Incorrect Admin PIN.")

        pin_entry.bind("<Return>", lambda _e: verify())
        btn_row = tk.Frame(box, bg="#162238")
        btn_row.pack(fill=tk.X)
        self._make_btn(btn_row, "Unlock Admin", verify, bg=ACCENT_GREEN, width=16).pack(side=tk.LEFT)
        self._make_btn(btn_row, "Back", self.show_login_screen, bg="#475569", width=12).pack(side=tk.RIGHT)

    def show_admin_panel(self) -> None:
        self._clear_screen()
        inv, total = self.atm.admin_get_inventory()
        self._screen_title(
            "ATM Admin Console",
            f"Total ATM Cash: {CURRENCY_SYMBOL}{total:,.2f}  |  {CashDispenser.format_breakdown(inv)}",
        )

        nb = ttk.Notebook(self.screen)
        nb.pack(fill=tk.BOTH, expand=True, pady=(0, 10))

        # Tab 1: Refill Cash
        tab_refill = tk.Frame(nb, bg="#162238", padx=14, pady=12)
        nb.add(tab_refill, text="Refill Cash")
        refill_entries: Dict[int, tk.Entry] = {}
        for denom in SUPPORTED_DENOMINATIONS:
            row = tk.Frame(tab_refill, bg="#162238")
            row.pack(fill=tk.X, pady=4)
            tk.Label(
                row,
                text=f"Add {CURRENCY_SYMBOL}{denom} notes (Current: {inv.get(denom, 0)}):",
                width=30,
                anchor="w",
                font=("Consolas", 10),
                fg=TEXT_LIGHT,
                bg="#162238",
            ).pack(side=tk.LEFT)
            ent = self._track_entry(
                tk.Entry(row, font=("Consolas", 10), bg="#0b1120", fg=TEXT_LIGHT, insertbackground=TEXT_LIGHT)
            )
            ent.insert(0, "0")
            ent.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=3)
            refill_entries[denom] = ent

        def do_refill() -> None:
            try:
                notes = {d: int(e.get().strip() or "0") for d, e in refill_entries.items()}
                _, new_total = self.atm.admin_refill_cash(notes)
                messagebox.showinfo("Refill Success", f"ATM cash updated: {CURRENCY_SYMBOL}{new_total:,.2f}")
                self.show_admin_panel()
            except (ATMError, ValueError) as exc:
                messagebox.showerror("Refill Error", str(exc))

        self._make_btn(tab_refill, "Refill ATM Cassettes", do_refill, bg=ACCENT_GREEN, width=22).pack(
            pady=12, anchor="w"
        )

        # Tab 2: Accounts & Unblock
        tab_acc = tk.Frame(nb, bg="#162238", padx=12, pady=10)
        nb.add(tab_acc, text="Accounts & Unblock")

        acc_tree = ttk.Treeview(
            tab_acc, columns=("acc", "card", "name", "bal", "status"), show="headings", height=7
        )
        for col, title, w in (
            ("acc", "Acc No", 80),
            ("card", "Card Number", 150),
            ("name", "Holder", 130),
            ("bal", "Balance", 95),
            ("status", "Status", 75),
        ):
            acc_tree.heading(col, text=title)
            acc_tree.column(col, width=w)
        for a in self.atm.admin_list_accounts():
            acc_tree.insert(
                "",
                tk.END,
                values=(
                    a.account_number,
                    a.card_number,
                    a.holder_name,
                    f"{a.balance:,.2f}",
                    "BLOCKED" if a.is_blocked else "ACTIVE",
                ),
            )
        acc_tree.pack(fill=tk.BOTH, expand=True, pady=(0, 8))

        def unblock_selected() -> None:
            sel = acc_tree.selection()
            if not sel:
                messagebox.showwarning("Select Account", "Select an account row to unblock.")
                return
            card_no = str(acc_tree.item(sel[0])["values"][1])
            acc = self.atm.admin_unblock_card(card_no)
            messagebox.showinfo("Card Unblocked", f"Card {acc.card_number} is now ACTIVE.")
            self.show_admin_panel()

        self._make_btn(tab_acc, "Unblock Selected Card", unblock_selected, bg=ACCENT_AMBER, width=22).pack(
            anchor="w"
        )

        # Tab 3: Create Account
        tab_new = tk.Frame(nb, bg="#162238", padx=14, pady=10)
        nb.add(tab_new, text="New Account")

        tk.Label(tab_new, text="Holder Name:", fg=TEXT_LIGHT, bg="#162238").pack(anchor="w")
        name_e = self._track_entry(tk.Entry(tab_new, bg="#0b1120", fg=TEXT_LIGHT, insertbackground=TEXT_LIGHT))
        name_e.pack(fill=tk.X, pady=(2, 8))

        tk.Label(tab_new, text="Account Type:", fg=TEXT_LIGHT, bg="#162238").pack(anchor="w")
        type_cb = ttk.Combobox(tab_new, values=["Savings", "Current"], state="readonly")
        type_cb.current(0)
        type_cb.pack(fill=tk.X, pady=(2, 8))

        tk.Label(tab_new, text="4-Digit PIN:", fg=TEXT_LIGHT, bg="#162238").pack(anchor="w")
        npin_e = self._track_entry(tk.Entry(tab_new, show="*", bg="#0b1120", fg=TEXT_LIGHT, insertbackground=TEXT_LIGHT))
        npin_e.pack(fill=tk.X, pady=(2, 8))

        tk.Label(tab_new, text=f"Opening Balance ({CURRENCY_SYMBOL}):", fg=TEXT_LIGHT, bg="#162238").pack(anchor="w")
        bal_e = self._track_entry(tk.Entry(tab_new, bg="#0b1120", fg=TEXT_LIGHT, insertbackground=TEXT_LIGHT))
        bal_e.insert(0, "5000")
        bal_e.pack(fill=tk.X, pady=(2, 10))

        def create_acc() -> None:
            try:
                acc = self.atm.admin_create_account(
                    name_e.get(), type_cb.get(), npin_e.get(), float(bal_e.get().strip())
                )
                messagebox.showinfo(
                    "Account Created",
                    f"Account: {acc.account_number}\nCard: {acc.card_number}\nBalance: {CURRENCY_SYMBOL}{acc.balance:,.2f}",
                )
                self.show_admin_panel()
            except (ATMError, ValueError) as exc:
                messagebox.showerror("Error", str(exc))

        self._make_btn(tab_new, "Create Account", create_acc, bg=ACCENT_GREEN, width=18).pack(anchor="w")

        self._make_btn(self.screen, "Exit Admin Console", self.show_login_screen, bg="#475569", width=20).pack(
            anchor="e"
        )


def run_gui() -> None:
    """Launch the Tkinter ATM simulator window."""
    atm = ATMSimulator(db_path=DB_PATH, receipts_dir=RECEIPTS_DIR)
    app = ATMGuiApp(atm)
    app.mainloop()


if __name__ == "__main__":
    run_gui()
