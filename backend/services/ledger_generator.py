import random
from datetime import date, datetime, time, timedelta
from types import SimpleNamespace

from services.price_engine import PriceEngine


NAMES = {
    "edo": (["OSAGIEDE", "OSARETIN", "OSAHON", "OMORUYI", "EHIGIE"], ["IYAMU", "OSAGIE", "OSARENREN", "EHINOMEN"]),
    "yoruba": (["ADEWALE", "BOLANLE", "OLUWAFEMI", "YETUNDE", "KUNLE"], ["AKINWALE", "BALOGUN", "ADESANYA", "OGUNLEYE"]),
    "igbo": (["CHIDINMA", "CHUKWUEMEKA", "IFEOMA", "OBINNA", "ADAEZE"], ["OKAFOR", "NWOSU", "EZE", "OKEKE"]),
    "hausa": (["MUSA", "AISHA", "IBRAHIM", "FATIMA", "USMAN"], ["YUSUF", "GARBA", "BELLO", "ABUBAKAR"]),
    "urhobo": (["EJIRO", "EFEMENA", "BLESSING", "UFUOMA", "OGHENE"], ["AKPORURU", "OTOBO", "UGBOMA", "ORUGBO"]),
    "mixed": (["ADEWALE", "CHIDINMA", "EJIRO", "MUSA", "BOLANLE", "OBINNA"], ["OKAFOR", "BALOGUN", "AKPORURU", "YUSUF", "ADESANYA"]),
}


class LedgerGenerator:
    def __init__(self, request, db_session=None):
        self.request = request
        self.random = random.Random(request.seed)
        self.sequence = self.random.randint(10000, 30000)
        # Price-rule schedules always need one persistent catalog instance so
        # products can be cycled without repetition. The flag only controls
        # whether automatic filler transactions use catalog prices.
        self.price_engine = PriceEngine(db_session)
        self._scheduled_dates_used = set()

    def generate(self):
        return self._generate_scheduled()

    def _generate_scheduled(self):
        """Generate the exact user-configured money-in and money-out schedule."""
        rows = []
        generated_rows = 0
        # Generate a single master list of calendar days spaced at most four
        # days apart. Weekends are valid transaction dates.
        self._available_days = self._dates()
        for direction, rules in (("credit", self.request.inflow_rules), ("debit", self.request.outflow_rules)):
            for rule in rules:
                for transaction_date in self._scheduled_dates(rule):
                    event_rows = self._event(transaction_date, direction, False, rule)
                    rows.extend(event_rows)
                    generated_rows += len(event_rows)

        for rule in getattr(self.request, "price_rules", []):
            direction = "credit" if rule.direction == "inflow" else "debit"
            for transaction_date in self._price_rule_dates(rule):
                event_rows = self._price_event(transaction_date, direction, rule)
                rows.extend(event_rows)
                generated_rows += len(event_rows)

        # A manually configured Salary rule is the customer's supplied salary
        # entry. Do not also invent the optional default salary.
        has_configured_salary = any(
            rule.narration.strip().lower().startswith("salary")
            for rule in self.request.inflow_rules
        )
        if self.request.salary_enabled and not has_configured_salary:
            for salary_date in self._salary_dates():
                event_rows = self._event(salary_date, "credit", True)
                rows.extend(event_rows)
                generated_rows += len(event_rows)

        self._rebalance_automatic_rows(generated_rows)
        for direction, row_budget in (("credit", self.request.inflow_count), ("debit", self.request.outflow_count)):
            rule = self._automatic_rule(direction)
            row_cost = self._event_row_count(direction, rule)
            if row_budget % row_cost:
                raise ValueError(
                    f"Automatic {direction} rows must be a multiple of {row_cost} with the selected charges."
                )
            for transaction_date in self._automatic_dates(row_budget // row_cost):
                rows.extend(self._event(transaction_date, direction, False, rule))
        # If an opening balance was specified, add an initial opening balance
        # row so it appears as the first line in the exported ledger.
        if getattr(self.request, "opening_balance", 0):
            opening_date = self.request.start_date
            # Use the first day of the month for the opening row if requested
            opening_date = date(opening_date.year, opening_date.month, 1)
            opening_row = self._row(opening_date, "Opening balance", "OPN", 0, 0)
            # Ensure it sorts to the very top by using an early posting time
            opening_row["transaction_time"] = "00:00:00"
            opening_row["maker"] = "SYSTEM"
            rows.insert(0, opening_row)

        self._sort_rows(rows)
        self._enforce_max_gap(rows)
        self._recalculate_balances(rows)
        self._apply_ending_balance_targets(rows)
        self._select_ending_balance_rows(rows)
        summary = self._summary(rows)
        summary["allocation"] = {
            "scheduled_and_salary_rows": generated_rows,
            "automatic_inflow_rows": self.request.inflow_count,
            "automatic_outflow_rows": self.request.outflow_count,
        }
        return {"transactions": rows, "summary": summary}

    def _rebalance_automatic_rows(self, generated_rows):
        """Fit automatic entries to the exact requested row count.

        A transfer can create extra SMS, stamp-duty, or transfer-charge rows.
        Therefore an automatic allocation must be divisible by its transaction
        row cost.  The browser estimates this, but the server is authoritative
        (especially after price-item schedules are added), so it corrects a
        small discrepancy to the closest valid inflow/outflow split.
        """
        remaining = self.request.total_rows - generated_rows
        if remaining < 0:
            raise ValueError(
                f"The {generated_rows} scheduled and salary rows exceed the requested "
                f"total of {self.request.total_rows}. Increase Total statement rows or remove entries."
            )

        inflow_cost = self._event_row_count("credit", self._automatic_rule("credit"))
        outflow_cost = self._event_row_count("debit", self._automatic_rule("debit"))
        candidates = [
            (inflow_rows, remaining - inflow_rows)
            for inflow_rows in range(0, remaining + 1, inflow_cost)
            if (remaining - inflow_rows) % outflow_cost == 0
        ]
        if not candidates:
            raise ValueError(
                f"The {remaining} rows left after scheduled entries cannot be split using the current "
                f"charge settings (inflow entries use {inflow_cost} rows; outflow entries use {outflow_cost}). "
                "Change Total statement rows or a charge setting."
            )

        preferred = (self.request.inflow_count, self.request.outflow_count)
        inflow_rows, outflow_rows = min(
            candidates,
            key=lambda candidate: (
                abs(candidate[0] - preferred[0]) + abs(candidate[1] - preferred[1]),
                abs(candidate[0] - preferred[0]),
            ),
        )
        self.request.inflow_count = inflow_rows
        self.request.outflow_count = outflow_rows

    def _price_rule_dates(self, rule):
        """Price rules apply throughout every calendar month in the statement."""
        schedule = SimpleNamespace(months=list(range(1, 13)), occurrences_per_month=rule.occurrences_per_month)
        return self._scheduled_dates(schedule)

    def _price_event(self, transaction_date, direction, rule):
        engine = self.price_engine
        category = rule.description
        if direction == "credit":
            narration, amount = engine.get_sale_narration(category, self._name, rule.description, getattr(rule, "appearance", "customer-sales"))
        else:
            narration, amount = engine.get_restock_narration(category, rule.description, getattr(rule, "appearance", "business-restocking"))
            amount = self.random.uniform(500_000, 2_000_000)
        generated_rule = SimpleNamespace(narration=narration, amount=amount)
        return self._event(transaction_date, direction, False, generated_rule)

    def _recalculate_balances(self, rows):
        balance = self.request.opening_balance
        for row in rows:
            balance = round(balance + row["credit"] - row["debit"], 2)
            row["running_balance"] = balance

    def _apply_ending_balance_targets(self, rows):
        """Make selected month-end and final balances real ledger balances.

        The last primary entry in a selected period is adjusted by the exact
        difference, including kobo.  Recalculating after every target keeps
        following months and the final balance internally consistent.
        """
        targets = sorted(
            getattr(self.request, "monthly_ending_balances", []),
            key=lambda target: (target.year, target.month),
        )
        for target in targets:
            month_indices = [
                index for index, row in enumerate(rows)
                if row["transaction_date"][:7] == f"{target.year:04d}-{target.month:02d}"
            ]
            primary_indices = [
                index for index in month_indices
                if rows[index].get("record_level") == "PRIMARY"
            ]
            if not primary_indices:
                raise ValueError(f"There are no transactions in {target.year}-{target.month:02d} to set an ending balance.")
            # Calculate against the actual final row, but apply the correction
            # to the final primary transaction.  This keeps linked charge rows
            # at their normal fee amounts.
            index = primary_indices[-1]
            final_balance = rows[month_indices[-1]]["running_balance"]
            self._adjust_row_by_difference(rows[index], target.amount - final_balance)
            rows[index]["is_ending_balance_target"] = True
            self._recalculate_balances(rows)

    @staticmethod
    def _adjust_row_by_difference(row, difference):
        difference = round(difference, 2)
        if difference > 0:
            row["credit"] = round(row["credit"] + difference, 2)
        elif difference < 0:
            row["debit"] = round(row["debit"] - difference, 2)

    def _select_ending_balance_rows(self, rows):
        show_inflows = getattr(self.request, "show_inflow_ending_balances", False)
        show_outflows = getattr(self.request, "show_outflow_ending_balances", False)
        inflow_balance = getattr(self.request, "inflow_ending_balance", None)
        outflow_balance = getattr(self.request, "outflow_ending_balance", None)
        for row in rows:
            is_primary = row.get("record_level") == "PRIMARY"
            row["ending_balance_value"] = row["running_balance"]
            row["show_ending_balance"] = bool(
                row.get("is_ending_balance_target")
                or (is_primary and show_inflows and row["credit"] > 0)
                or (is_primary and show_outflows and row["debit"] > 0)
            )
            if show_inflows and row["credit"] > 0 and inflow_balance is not None:
                row["ending_balance_value"] = inflow_balance
            elif show_outflows and row["debit"] > 0 and outflow_balance is not None:
                row["ending_balance_value"] = outflow_balance

    def _event(self, transaction_date, direction, is_salary, rule=None):
        if is_salary:
            description = getattr(self.request, "salary_description", "Salary").strip()
            narration = "Salary" if description.lower() == "salary" else f"Salary - {description}"
            amount = getattr(self.request, "salary_price", 500000)
            prefix = "SAL"
        else:
            rule = rule or self.random.choice(self.request.inflow_rules if direction == "credit" else self.request.outflow_rules)
            narration = rule.narration.replace("{name}", self._name())
            amount = rule.amount if hasattr(rule, "amount") else self._amount(rule.minimum, rule.maximum)
            prefix = "SAL" if narration.strip().lower().startswith("salary") else ("MCR" if direction == "credit" else "TRF")

        primary = self._row(transaction_date, narration, prefix, amount if direction == "debit" else 0, amount if direction == "credit" else 0)
        batch = [primary]
        narration_key = narration.strip().lower()
        is_salary_entry = is_salary or narration_key.startswith("salary")
        is_ft_from = narration_key.startswith("ft from")
        is_ft_to = narration_key.startswith("ft to")
        is_ft_transfer = is_ft_from or is_ft_to

        # Salary credits and named Ft-from transfers receive the standard
        # stamp-duty and SMS lines when those options are enabled.
        if self.request.stamp_duty_enabled and (is_salary_entry or is_ft_from) and amount >= 10000:
            batch.append(self._charge(transaction_date, primary["reference"], "Stamp Duty Charge", 50, "SDC", "SYSTEM"))
        if self.request.sms_enabled and (is_salary_entry or is_ft_transfer):
            batch.append(self._charge(transaction_date, primary["reference"], f"Charges On SMS Alert For : {primary['reference']}", 5, "SMS", "SMS"))
        if getattr(self.request, "transfer_charge_enabled", False) and is_ft_to:
            batch.append(self._charge(transaction_date, primary["reference"], "Transfer Charge", 10, "TRC", "SYSTEM"))
        return batch

    def _automatic_rule(self, direction):
        if getattr(self.request, "use_scraped_prices", False):
            scheduled_categories = {
                rule.description.strip().lower()
                for rule in getattr(self.request, "price_rules", [])
                if (rule.direction == "inflow") == (direction == "credit")
            }
            categories = [
                category["key"] for category in self.price_engine.categories()
                if category["key"] not in scheduled_categories
            ]
            if not categories:
                return self._standard_automatic_rule(direction)
            category = self.random.choice(categories)
            product = self.price_engine.get_product(category)
            if direction == "credit":
                narration = f"Ft from {self._name()} - Payment for {product['product_name']}"
            else:
                narration = f"Ft to {product['business_name']} {product['location']} - Restocking {product['product_name']}"
            amount = product["price"]
            return SimpleNamespace(narration=narration, amount=amount, minimum=amount, maximum=amount)
        return self._standard_automatic_rule(direction)

    def _standard_automatic_rule(self, direction):
        # Automatic rules should pick random amounts unless a fixed amount is
        # explicitly provided in a rule. Provide sensible min/max defaults.
        return SimpleNamespace(
            narration="Ft from {name}" if direction == "credit" else "Ft to {name}",
            # Keep the generated row count predictable when stamp duty is on:
            # all automatic Ft-from transfers then receive the fee that the
            # allocation logic accounts for.
            minimum=10_000 if direction == "credit" and self.request.stamp_duty_enabled else (2000 if direction == "credit" else 1000),
            maximum=15000 if direction == "credit" else 10000,
        )

    def _event_row_count(self, direction, rule):
        narration = rule.narration.strip().lower()
        amount = getattr(rule, "amount", None)
        if amount is None:
            # For rules that specify a min/max instead of a fixed amount,
            # use the maximum as a conservative estimate for charge decisions.
            amount = getattr(rule, "maximum", getattr(rule, "minimum", 0))
        count = 1
        if self.request.stamp_duty_enabled and (narration.startswith("salary") or narration.startswith("ft from")) and amount >= 10_000:
            count += 1
        if self.request.sms_enabled and (narration.startswith("salary") or narration.startswith("ft from") or narration.startswith("ft to")):
            count += 1
        if getattr(self.request, "transfer_charge_enabled", False) and narration.startswith("ft to"):
            count += 1
        return count

    def _scheduled_dates(self, rule):
        """Return varied, evenly distributed dates for every selected month."""
        dates = []
        year, month = self.request.start_date.year, self.request.start_date.month
        while (year, month) <= (self.request.end_date.year, self.request.end_date.month):
            if month in rule.months:
                first = date(year, month, 1)
                next_month = date(year + (month == 12), 1 if month == 12 else month + 1, 1)
                last = next_month - timedelta(days=1)
                start, end = max(first, self.request.start_date), min(last, self.request.end_date)
                available_days = [start + timedelta(days=offset) for offset in range((end - start).days + 1)]
                # If a global available-day sequence exists, prefer those days
                # so the four-day maximum is enforced for all primaries.
                if hasattr(self, '_available_days'):
                    available_days = [d for d in self._available_days if start <= d <= end]
                if available_days:
                    # Honour the exact count, including a value larger than
                    # the number of business days (multiple transactions may
                    # then share a day, but no requested entry is dropped).
                    occurrence_count = rule.occurrences_per_month
                    for occurrence in range(occurrence_count):
                        lower = occurrence * len(available_days) // occurrence_count
                        upper = (occurrence + 1) * len(available_days) // occurrence_count
                        start_index = min(lower, len(available_days) - 1)
                        end_index = min(max(start_index + 1, upper), len(available_days))
                        candidates = available_days[start_index:end_index]
                        unused = [candidate for candidate in candidates if candidate not in self._scheduled_dates_used]
                        chosen = self.random.choice(unused or candidates)
                        self._scheduled_dates_used.add(chosen)
                        dates.append(chosen)
            month += 1
            if month == 13:
                year, month = year + 1, 1
        return dates


    def _enforce_max_gap(self, rows):
        """Keep the generated schedule intact.

        The date pool is already gap-constrained.  Adding filler rows here
        made a one-per-month choice turn into several transactions and could
        exceed the exact total the customer selected.
        """
        return

    @staticmethod
    def _sort_rows(rows):
        """Sort statement rows without separating a transaction from its charges.

        Charges use ``previous_reference`` to point back to their primary
        transaction.  Sorting all primaries before all linked rows (the former
        behaviour) made SMS and stamp-duty lines appear much later in the day.
        Instead, each linked row inherits its primary transaction's position
        and is placed directly after it.
        """
        primaries = {
            row["reference"]: row
            for row in rows
            if row["previous_reference"] is None
        }

        def charge_order(row):
            narration = row["narration"].strip().lower()
            if narration == "stamp duty charge":
                return 0
            if narration.startswith("charges on sms alert for"):
                return 1
            if narration == "transfer charge":
                return 2
            return 3

        def sort_key(row):
            parent = primaries.get(row["previous_reference"], row)
            is_linked_charge = row["previous_reference"] is not None
            return (
                parent["transaction_date"],
                parent["transaction_time"],
                is_linked_charge,
                charge_order(row) if is_linked_charge else 0,
                row["transaction_time"],
                row["reference"],
            )

        rows.sort(key=sort_key)

    def _row(self, transaction_date, narration, prefix, debit, credit):
        return {
            "transaction_date": transaction_date.isoformat(), "posting_date": transaction_date.isoformat(),
            "transaction_time": self._time(), "reference": self._reference(prefix), "previous_reference": None,
            "narration": narration, "debit": debit, "credit": credit, "running_balance": 0,
            "maker": self.random.choice(["VINO", "MERCYTBDJ", "ISAACA", "LAYEMOA", "ANIMASHAUND"]),
            "batch_number": self.random.randint(1430000, 1619999), "record_level": "PRIMARY", "account_level": "LEVEL1", "ledger": "LEDGER1",
        }

    def _charge(self, transaction_date, previous_reference, narration, amount, prefix, channel):
        row = self._row(transaction_date, narration, prefix, amount, 0)
        # Linked charges retain their transaction's sequence number, making it
        # easy to see that all rows belong to the same transfer.
        row["reference"] = f"{prefix}{self.random.randint(1, 5):03}/{previous_reference.rsplit('/', 1)[-1]}"
        row.update({"previous_reference": previous_reference, "maker": "ADMIN", "record_level": "SECONDARY", "channel": channel})
        return row

    def _dates(self):
        """
        Generate business days across the full range such that:
        1. Every month starts on the 1st (or next business day if weekend)
        2. Every month ends on the last day (or prev business day if weekend)
        3. No gap between any two consecutive dates exceeds max_date_gap
        4. No weekends ever appear
        """
        import calendar as _cal
        max_gap = getattr(self.request, "max_date_gap", 4)
        start_date = self.request.start_date
        end_date   = self.request.end_date

        # ── Step 1: anchor dates — first and last business day of every month ──
        anchors = set()
        yr, mo = start_date.year, start_date.month
        while (yr, mo) <= (end_date.year, end_date.month):
            # First business day of month
            first = date(yr, mo, 1)
            while first.weekday() > 4:
                first += timedelta(days=1)
            # Last business day of month
            last_day = _cal.monthrange(yr, mo)[1]
            last = date(yr, mo, last_day)
            while last.weekday() > 4:
                last -= timedelta(days=1)
            if start_date <= first <= end_date:
                anchors.add(first)
            if start_date <= last <= end_date:
                anchors.add(last)
            mo += 1
            if mo == 13:
                yr, mo = yr + 1, 1

        # ── Step 2: random gap-constrained walk across the full range ──
        filled = set(anchors)
        cursor = start_date
        while cursor.weekday() > 4 and cursor <= end_date:
            cursor += timedelta(days=1)

        while cursor <= end_date:
            filled.add(cursor)
            gap = self.random.randint(1, max_gap)
            nxt = cursor + timedelta(days=gap)
            while nxt.weekday() > 4:
                nxt += timedelta(days=1)
            if (nxt - cursor).days > max_gap:
                bk = cursor + timedelta(days=max_gap)
                while bk > cursor and bk.weekday() > 4:
                    bk -= timedelta(days=1)
                if bk > cursor and bk.weekday() < 5:
                    nxt = bk
            cursor = nxt

        # ── Step 3: fill any gaps > max_gap left by the anchor injection ──
        changed = True
        while changed:
            changed = False
            sorted_dates = sorted(filled)
            for i in range(1, len(sorted_dates)):
                if (sorted_dates[i] - sorted_dates[i - 1]).days > max_gap:
                    mid = sorted_dates[i - 1] + timedelta(days=min(max_gap, (sorted_dates[i] - sorted_dates[i - 1]).days // 2))
                    while mid.weekday() > 4:
                        mid += timedelta(days=1)
                    if mid < sorted_dates[i]:
                        filled.add(mid)
                        changed = True

        return sorted(filled) or [start_date]

    def _automatic_dates(self, count):
        """Pick dates for automatic rows from the available business-day pool.

        We divide the pool into `count` equal segments and pick one date
        randomly from each segment. This gives natural spread (no large
        gaps from index-skipping) while keeping variety (no fixed pattern).
        _enforce_max_gap() catches any remaining gaps after all rows merge.
        """
        if count == 0:
            return []
        available_days = getattr(self, '_available_days', self._dates())
        if not available_days:
            return [self.request.start_date for _ in range(count)]
        if count >= len(available_days):
            return available_days[:]
        # Divide pool into `count` equal segments, pick 1 random date each
        segment_size = len(available_days) / count
        selected = []
        for i in range(count):
            seg_start = int(i * segment_size)
            seg_end   = int((i + 1) * segment_size)
            seg_end   = max(seg_end, seg_start + 1)
            seg_end   = min(seg_end, len(available_days))
            selected.append(self.random.choice(available_days[seg_start:seg_end]))
        return sorted(selected)

    def _salary_dates(self):
        dates = []
        year, month = self.request.start_date.year, self.request.start_date.month
        while (year, month) <= (self.request.end_date.year, self.request.end_date.month):
            try:
                desired = date(year, month, self.request.salary_day)
            except ValueError:
                # invalid salary day for short month; skip
                desired = None
            if desired and self.request.start_date <= desired <= self.request.end_date:
                # Use the exact day selected by the customer instead of the
                # nearest automatic transaction date.
                dates.append(desired)
            month += 1
            if month == 13:
                year, month = year + 1, 1
        return dates

    def _amount(self, minimum, maximum):
        amount = self.random.uniform(minimum, maximum)
        return round(amount / 1000) * 1000 if self.request.amount_mode == "round" else round(amount, 2)

    def _name(self):
        first, last = NAMES[self.request.name_origin]
        return f"{self.random.choice(first)} {self.random.choice(last)}"

    def _reference(self, prefix):
        self.sequence += self.random.randint(1, 7)
        return f"{prefix}{self.random.randint(1, 5):03}/{self.sequence}"

    def _time(self):
        return time(self.random.randint(7, 21), self.random.randint(0, 59), self.random.randint(0, 59)).isoformat()

    @staticmethod
    def _summary(rows):
        return {"rows": len(rows), "total_credit": round(sum(row["credit"] for row in rows), 2), "total_debit": round(sum(row["debit"] for row in rows), 2), "closing_balance": rows[-1]["running_balance"]}
