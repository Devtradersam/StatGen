import random


FIRST_NAMES = [
    "CHIDINMA", "CHUKWUEMEKA", "IFEOMA", "OBINNA", "ADA EZE", "KELECHI",
    "CHIAMAKA", "CHIBUEZE", "MERCY", "GRACE", "DANIEL", "FAVOUR",
]
LAST_NAMES = [
    "OKAFOR", "NWOSU", "EZE", "ONUOHA", "ANYANWU", "OKORIE", "NWANKWO",
    "CHUKWU", "UGOCHUKWU", "EZEH", "ATUMAH", "OGUEJIOFOR",
]


class TransactionFactory:
    def build_reference(self, prefix="TRF"):
        return f"{prefix}{random.randint(1, 5):03}/{random.randint(10000, 99999)}"

    def build_time(self):
        return f"{random.randint(6, 21):02}:{random.randint(0, 59):02}:{random.randint(0, 59):02}"

    def counterparty(self):
        return f"{random.choice(FIRST_NAMES)} {random.choice(LAST_NAMES)}"

    def narration_for(self, event, transaction_type):
        narration = event["narration"]
        category = event["category"]

        if "{counterparty}" in narration:
            narration = narration.format(counterparty=self.counterparty())
        elif category == "Transfer In":
            narration = f"Ft from {self.counterparty()}"
        elif category == "Transfer Out":
            narration = f"Ft to {self.counterparty()}"
        elif category == "Cash Withdrawal":
            narration = f"A Withdrawal of {event['amount']:,.0f} Naira - Cash. Teller No: {random.randint(1000, 9999):08}"

        return narration

    def base_transaction(self, event, amount, transaction_date, transaction_type):
        prefix = "MCR" if transaction_type == "credit" else "TRF"

        return {
            "transaction_date": transaction_date,
            "posting_date": transaction_date,
            "transaction_time": self.build_time(),
            "reference": self.build_reference(prefix),
            "previous_reference": None,
            "narration": self.narration_for(event, transaction_type),
            "credit": amount if transaction_type == "credit" else 0,
            "debit": amount if transaction_type == "debit" else 0,
            "running_balance": 0,
            "branch": "HEAD OFFICE",
            "ledger": "LEDGER1",
            "product": "CURRENT",
            "maker": random.choice(["VINO", "MERCYTBDJ", "ISAACA", "LAYEMOA", "ADMIN"]),
            "checker": "SYSTEM",
            "batch_number": random.randint(1400000, 1619999),
            "category": event["category"],
            "channel": event["channel"],
            "remarks": "",
            "status": "SUCCESS",
            "record_level": "PRIMARY",
            "account_level": "LEVEL1",
        }

    def charge_transaction(self, *, transaction_date, reference, narration, amount, channel, prefix):
        return {
            "transaction_date": transaction_date,
            "posting_date": transaction_date,
            "transaction_time": self.build_time(),
            "reference": self.build_reference(prefix),
            "previous_reference": reference,
            "narration": narration,
            "credit": 0,
            "debit": amount,
            "running_balance": 0,
            "branch": "ADMIN",
            "ledger": "LEDGER1",
            "product": "CURRENT",
            "maker": "ADMIN",
            "checker": "SYSTEM",
            "batch_number": random.randint(1400000, 1619999),
            "category": "Charge",
            "channel": channel,
            "remarks": "",
            "status": "SUCCESS",
            "record_level": "SECONDARY",
            "account_level": "LEVEL1",
        }

    def create_event(self, event, transaction_date, transaction_type):
        amount = event["amount"]
        bank = event["bank"]
        primary = self.base_transaction(event, amount, transaction_date, transaction_type)
        transactions = [primary]

        if event["creates_stamp"] and amount >= 10000:
            transactions.append(self.charge_transaction(
                transaction_date=transaction_date,
                reference=primary["reference"],
                narration="Stamp Duty Charge",
                amount=bank.stamp_duty,
                channel="SYSTEM",
                prefix="SDC",
            ))

        if event["creates_sms"]:
            transactions.append(self.charge_transaction(
                transaction_date=transaction_date,
                reference=primary["reference"],
                narration=f"Charges On SMS Alert For : {primary['reference']}",
                amount=bank.sms_charge,
                channel="SMS",
                prefix="SMS",
            ))

        if event["creates_transfer_charge"]:
            transactions.append(self.charge_transaction(
                transaction_date=transaction_date,
                reference=primary["reference"],
                narration="Transfer Charge",
                amount=bank.transfer_charge,
                channel="SYSTEM",
                prefix="TRC",
            ))

        return transactions
