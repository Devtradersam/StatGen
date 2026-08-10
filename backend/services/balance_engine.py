class BalanceEngine:
    @staticmethod
    def calculate(opening_balance, transactions):
        balance = opening_balance
        output = []

        for txn in transactions:
            balance += txn["credit"]
            balance -= txn["debit"]
            txn["running_balance"] = round(balance, 2)
            output.append(txn)

        return output
