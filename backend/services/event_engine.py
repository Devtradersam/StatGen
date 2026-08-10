import random

from models.bank import Bank
from models.event import Event
from models.merchant import Merchant
from models.profile import Profile


class EventEngine:
    def __init__(self, db):
        self.db = db

    ##################################################

    def load_profile(self, profile_id):
        return self.db.query(Profile).filter(
            Profile.id == profile_id
        ).first()

    ##################################################

    def load_bank(self, bank_id):
        return self.db.query(Bank).filter(
            Bank.id == bank_id
        ).first()

    ##################################################

    def load_events(self):
        return self.db.query(Event).filter(
            Event.enabled == True
        ).all()

    ##################################################

    def load_merchants(self):
        return self.db.query(Merchant).filter(
            Merchant.enabled == True
        ).all()

    ##################################################

    def choose_event(self, profile):
        events = self.load_events()

        weighted = []

        for event in events:
            weighted.extend([event] * max(event.probability or 0, 0))

        if not weighted:
            raise ValueError("No enabled events with a positive probability are configured.")

        return random.choice(weighted)

    ##################################################

    def choose_merchant(self, category):
        merchants = self.load_merchants()

        matches = [
            merchant
            for merchant in merchants
            if merchant.category == category
        ]

        if len(matches) == 0:
            return None

        return random.choice(matches)

    ##################################################

    def generate_amount(self, event):
        return round(
            random.uniform(
                event.minimum,
                event.maximum
            ),
            2
        )

    ##################################################

    def build_transaction(self, profile, bank, event):
        merchant = self.choose_merchant(
            event.category
        )

        amount = self.generate_amount(
            event
        )

        narration = event.narration

        if merchant:
            narration = merchant.merchant_name

        return {
            "event": event,
            "merchant": merchant,
            "bank": bank,
            "profile": profile,
            "amount": amount,
            "narration": narration,
            "category": event.category,
            "channel": event.channel,
            "creates_sms": event.creates_sms,
            "creates_stamp": event.creates_stamp,
            "creates_transfer_charge": (
                event.creates_transfer_charge
            ),
            "creates_maintenance": (
                event.creates_maintenance
            ),
            "creates_vat": event.creates_vat,
        }

    ##################################################

    def build_event(self, profile_id, bank_id):
        profile = self.load_profile(
            profile_id
        )

        bank = self.load_bank(
            bank_id
        )

        event = self.choose_event(
            profile
        )

        return self.build_transaction(
            profile,
            bank,
            event
        )

    ##################################################

    def generate_events(self, profile_id, bank_id, rows):
        output = []

        for _ in range(rows):
            output.append(
                self.build_event(
                    profile_id,
                    bank_id
                )
            )

        return output
