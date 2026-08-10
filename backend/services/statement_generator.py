from collections import defaultdict

from services.balance_engine import BalanceEngine
from services.date_engine import DateEngine
from services.event_engine import EventEngine
from services.transaction_factory import TransactionFactory


class StatementGenerator:
    def __init__(self, db, request, profile_id, bank_id):
        self.db = db
        self.request = request
        self.profile_id = profile_id
        self.bank_id = bank_id
        self.event_engine = EventEngine(db)
        self.factory = TransactionFactory()
        self.balance_engine = BalanceEngine()
        self.date_engine = DateEngine(
            request.start_date.isoformat(),
            request.end_date.isoformat()
        )
        self.transactions = []
        self.summary = defaultdict(float)

    ########################################################

    def generate_dates(self):
        return self.date_engine.generate_dates(
            self.request.total_rows
        )

    ########################################################

    def transaction_type(self, event):
        credit_categories = [
            "Salary",
            "Transfer In",
            "Deposit",
            "Refund",
            "Interest"
        ]

        if event["category"] in credit_categories:
            return "credit"

        return "debit"

    ########################################################

    def generate_events(self):
        return self.event_engine.generate_events(
            profile_id=self.profile_id,
            bank_id=self.bank_id,
            rows=self.request.total_rows
        )

    ########################################################

    def expand_events(self, events, dates):
        output = []

        for index, event in enumerate(events):
            event_transactions = self.factory.create_event(
                event,
                dates[index],
                self.transaction_type(event)
            )

            output.extend(
                event_transactions
            )

        return output

    ########################################################

    def sort_transactions(self, transactions):
        transactions.sort(
            key=lambda x: (
                x["transaction_date"],
                x["previous_reference"] is not None,
                x["transaction_time"]
            )
        )

        return transactions

    ########################################################

    def calculate_balances(self, transactions):
        return self.balance_engine.calculate(
            self.request.opening_balance,
            transactions
        )

    ########################################################

    def calculate_summary(self, transactions):
        self.summary["rows"] = len(
            transactions
        )

        self.summary["credits"] = sum(
            t["credit"]
            for t in transactions
        )

        self.summary["debits"] = sum(
            t["debit"]
            for t in transactions
        )

        self.summary["closing_balance"] = transactions[-1][
            "running_balance"
        ]

        return self.summary

    ########################################################

    def generate(self):
        dates = self.generate_dates()
        events = self.generate_events()
        transactions = self.expand_events(
            events,
            dates
        )
        transactions = self.sort_transactions(
            transactions
        )
        transactions = self.calculate_balances(
            transactions
        )
        summary = self.calculate_summary(
            transactions
        )

        return {
            "transactions": transactions,
            "summary": {
                "rows": summary["rows"],
                "total_credit": round(
                    summary["credits"], 2
                ),
                "total_debit": round(
                    summary["debits"], 2
                ),
                "closing_balance": round(
                    summary["closing_balance"], 2
                )
            }
        }
