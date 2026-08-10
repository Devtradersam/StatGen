import random
from datetime import datetime
from datetime import timedelta


class DateEngine:
    def __init__(self, start_date, end_date):
        self.start = datetime.strptime(start_date, "%Y-%m-%d")
        self.end = datetime.strptime(end_date, "%Y-%m-%d")

    def random_date(self):
        days = (self.end - self.start).days

        return self.start + timedelta(days=random.randint(0, days))

    def generate_dates(self, rows):
        dates = []

        for _ in range(rows):
            dates.append(self.random_date())

        dates.sort()

        return [d.strftime("%Y-%m-%d %H:%M:%S") for d in dates]
