from models.bank import Bank
from models.event import Event
from models.profile import Profile


DEFAULT_EVENTS = [
    ("Transfer In", "Transfer In", "Ft from {counterparty}", "Transfer", 10000, 300000, 28, True, True, False),
    ("Transfer Out", "Transfer Out", "Ft to {counterparty}", "Transfer", 2000, 100000, 38, True, False, False),
    ("Salary", "Salary", "Salary", "Salary", 250000, 900000, 5, True, True, False),
    ("Cash Withdrawal", "Cash Withdrawal", "Cash Withdrawal", "ATM", 5000, 50000, 8, True, False, False),
    ("POS Purchase", "POS Purchase", "POS Purchase", "POS", 1000, 75000, 13, True, False, False),
    ("Utility", "Utility", "Utility Payment", "USSD", 1000, 30000, 8, True, False, False),
]


def ensure_default_data(db, bank_name, bank_code, profile_name):
    bank = db.query(Bank).filter(Bank.bank_name == bank_name).first()
    if not bank:
        bank = Bank(bank_name=bank_name, bank_code=bank_code, statement_type="COOP REGX")
        db.add(bank)

    profile = db.query(Profile).filter(Profile.profile_name == profile_name).first()
    if not profile:
        profile = Profile(profile_name=profile_name, account_type="Current", active=True)
        db.add(profile)

    db.flush()

    if not db.query(Event).filter(Event.enabled.is_(True)).first():
        for name, category, narration, channel, minimum, maximum, probability, sms, stamp, transfer_charge in DEFAULT_EVENTS:
            db.add(Event(
                event_name=name,
                category=category,
                narration=narration,
                channel=channel,
                minimum=minimum,
                maximum=maximum,
                probability=probability,
                creates_sms=sms,
                creates_stamp=stamp,
                creates_transfer_charge=transfer_charge,
                creates_maintenance=False,
                creates_vat=False,
                enabled=True,
            ))

    db.commit()
    db.refresh(bank)
    db.refresh(profile)
    return bank, profile
