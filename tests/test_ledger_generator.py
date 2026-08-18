import sys
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace


sys.path.append(str(Path(__file__).resolve().parents[1] / "backend"))

from services.ledger_generator import LedgerGenerator
from services.ledger_exporter import LedgerExporter
from services.price_engine import PriceEngine


class LedgerOrderingTests(unittest.TestCase):
    def test_date_pool_starts_on_a_weekday_and_contains_no_weekends(self):
        request = SimpleNamespace(
            start_date=date(2026, 8, 1),  # Saturday
            end_date=date(2026, 8, 31),
            max_date_gap=4,
            seed="weekday-pool-test",
        )

        dates = LedgerGenerator(request)._dates()

        self.assertEqual(dates[0], date(2026, 8, 3))
        self.assertTrue(all(day.weekday() < 5 for day in dates))
        self.assertTrue(all((later - earlier).days <= 4 for earlier, later in zip(dates, dates[1:])))

    def test_scheduled_dates_do_not_add_rows_between_selected_months(self):
        request = SimpleNamespace(
            start_date=date(2026, 1, 1),
            end_date=date(2026, 3, 31),
            max_date_gap=4,
            seed="scheduled-gap-test",
        )
        generator = LedgerGenerator(request)
        generator._available_business_days = [
            date(2026, 1, 2), date(2026, 1, 6), date(2026, 1, 9),
            date(2026, 2, 2), date(2026, 2, 6), date(2026, 2, 10),
            date(2026, 2, 13), date(2026, 2, 17), date(2026, 2, 20),
            date(2026, 2, 24), date(2026, 2, 27), date(2026, 3, 3),
            date(2026, 3, 6), date(2026, 3, 10), date(2026, 3, 13),
        ]
        rule = SimpleNamespace(months=[1, 3], occurrences_per_month=1)

        dates = generator._scheduled_dates(rule)

        self.assertEqual(len(dates), 2)
        self.assertTrue(all(day.weekday() < 5 for day in dates))
        self.assertFalse(any(day.month == 2 for day in dates))

    def test_total_primary_rows_includes_scheduled_entries_and_salary(self):
        request = SimpleNamespace(
            start_date=date(2026, 1, 1),
            end_date=date(2026, 1, 31),
            total_rows=3,
            inflow_count=1,
            outflow_count=1,
            salary_enabled=True,
            salary_day=20,
            salary_description="January salary",
            sms_enabled=False,
            stamp_duty_enabled=False,
            transfer_charge_enabled=False,
            opening_balance=0,
            seed="row-total-test",
            name_origin="mixed",
            amount_mode="round",
            inflow_rules=[SimpleNamespace(narration="Ft from {name}", amount=10_000, months=[2], occurrences_per_month=1)],
            outflow_rules=[SimpleNamespace(narration="Ft to {name}", amount=5_000, months=[2], occurrences_per_month=1)],
        )

        result = LedgerGenerator(request).generate()

        self.assertEqual(len(result["transactions"]), 3)
        self.assertEqual(sum(row["previous_reference"] is None for row in result["transactions"]), 3)
        self.assertIn("Salary - January salary", [row["narration"] for row in result["transactions"]])

    def test_total_rows_includes_linked_charge_rows_and_reuses_reference_number(self):
        request = SimpleNamespace(
            start_date=date(2026, 1, 1), end_date=date(2026, 1, 31), opening_balance=0,
            total_rows=10, inflow_count=6, outflow_count=4, salary_enabled=False,
            seed="exact-row-test", name_origin="mixed", amount_mode="round",
            sms_enabled=True, stamp_duty_enabled=True, transfer_charge_enabled=False,
            inflow_rules=[SimpleNamespace(narration="Ft from {name}", amount=10_000, months=[2], occurrences_per_month=1)],
            outflow_rules=[SimpleNamespace(narration="Ft to {name}", amount=5_000, months=[2], occurrences_per_month=1)],
        )

        rows = LedgerGenerator(request).generate()["transactions"]

        self.assertEqual(len(rows), 10)
        for row in rows:
            if row["previous_reference"]:
                self.assertEqual(row["reference"].rsplit("/", 1)[-1], row["previous_reference"].rsplit("/", 1)[-1])

    def test_salary_receives_stamp_duty_and_sms_charges(self):
        request = SimpleNamespace(
            seed="salary-charge-test", name_origin="mixed", amount_mode="round",
            salary_description="IBEDC", sms_enabled=True, stamp_duty_enabled=True,
            transfer_charge_enabled=False,
        )

        rows = LedgerGenerator(request)._event(date(2026, 2, 3), "credit", True)

        self.assertEqual(rows[0]["narration"], "Salary - IBEDC")
        self.assertEqual([row["narration"] for row in rows[1:]], [
            "Stamp Duty Charge",
            f"Charges On SMS Alert For : {rows[0]['reference']}",
        ])

    def test_named_transfers_create_the_required_charges(self):
        request = SimpleNamespace(
            seed="charge-test",
            name_origin="mixed",
            amount_mode="round",
            inflow_rules=[SimpleNamespace(narration="Ft from {name}", minimum=10_000, maximum=10_000)],
            outflow_rules=[SimpleNamespace(narration="Ft to {name}", minimum=10_000, maximum=10_000)],
            sms_enabled=True,
            stamp_duty_enabled=True,
            transfer_charge_enabled=False,
        )
        generator = LedgerGenerator(request)

        from_rows = generator._event(date(2026, 2, 3), "credit", False)
        to_rows = generator._event(date(2026, 2, 3), "debit", False)

        self.assertTrue(from_rows[0]["narration"].startswith("Ft from "))
        self.assertEqual(
            [row["narration"] for row in from_rows[1:]],
            ["Stamp Duty Charge", f"Charges On SMS Alert For : {from_rows[0]['reference']}"],
        )
        self.assertTrue(to_rows[0]["narration"].startswith("Ft to "))
        self.assertEqual(
            [row["narration"] for row in to_rows[1:]],
            [f"Charges On SMS Alert For : {to_rows[0]['reference']}"],
        )

    def test_linked_charges_follow_their_transfer_in_required_order(self):
        generator = LedgerGenerator(SimpleNamespace(seed="ordering-test"))
        rows = [
            {"transaction_date": "2026-02-03", "transaction_time": "10:00:00", "reference": "TRF001/1", "previous_reference": None, "narration": "Ft to ADEWALE"},
            {"transaction_date": "2026-02-03", "transaction_time": "08:00:00", "reference": "SMS001/2", "previous_reference": "TRF001/1", "narration": "Charges On SMS Alert For : TRF001/1"},
            {"transaction_date": "2026-02-03", "transaction_time": "11:00:00", "reference": "MCR001/3", "previous_reference": None, "narration": "Ft from OBINNA"},
            {"transaction_date": "2026-02-03", "transaction_time": "07:00:00", "reference": "SMS001/4", "previous_reference": "MCR001/3", "narration": "Charges On SMS Alert For : MCR001/3"},
            {"transaction_date": "2026-02-03", "transaction_time": "21:00:00", "reference": "SDC001/5", "previous_reference": "MCR001/3", "narration": "Stamp Duty Charge"},
        ]

        generator._sort_rows(rows)

        self.assertEqual(
            [row["narration"] for row in rows],
            [
                "Ft to ADEWALE",
                "Charges On SMS Alert For : TRF001/1",
                "Ft from OBINNA",
                "Stamp Duty Charge",
                "Charges On SMS Alert For : MCR001/3",
            ],
        )

    def test_month_ending_balance_target_is_applied(self):
        request = SimpleNamespace(
            start_date=date(2026, 1, 1), end_date=date(2026, 2, 28), opening_balance=100,
            total_rows=4, inflow_count=2, outflow_count=2, salary_enabled=False,
            seed="ending-balance-test", name_origin="mixed", amount_mode="round",
            sms_enabled=False, stamp_duty_enabled=False, transfer_charge_enabled=False,
            monthly_ending_balances=[SimpleNamespace(year=2026, month=1, amount=750.25)],
            inflow_rules=[SimpleNamespace(narration="Ft from {name}", amount=10_000, months=[3], occurrences_per_month=1)],
            outflow_rules=[SimpleNamespace(narration="Ft to {name}", amount=5_000, months=[3], occurrences_per_month=1)],
        )

        rows = LedgerGenerator(request).generate()["transactions"]

        january_rows = [row for row in rows if row["transaction_date"].startswith("2026-01")]
        self.assertEqual(january_rows[-1]["running_balance"], 750.25)
        self.assertTrue(january_rows[-1]["show_ending_balance"])

    def test_month_ending_balance_adjusts_primary_not_its_final_charge(self):
        generator = LedgerGenerator(SimpleNamespace(seed="month-end-charge-test", opening_balance=100, monthly_ending_balances=[
            SimpleNamespace(year=2026, month=2, amount=750.25),
        ]))
        rows = [
            {"transaction_date": "2026-02-25", "credit": 10, "debit": 0, "record_level": "PRIMARY"},
            {"transaction_date": "2026-02-25", "credit": 0, "debit": 5, "record_level": "SECONDARY"},
        ]

        generator._recalculate_balances(rows)
        generator._apply_ending_balance_targets(rows)

        self.assertEqual(rows[0]["credit"], 655.25)
        self.assertTrue(rows[0]["is_ending_balance_target"])
        self.assertEqual(rows[1]["debit"], 5)
        self.assertNotIn("is_ending_balance_target", rows[1])
        self.assertEqual(rows[-1]["running_balance"], 750.25)

    def test_price_engine_has_a_fallback_without_price_data(self):
        product = PriceEngine(None).get_product("building")

        self.assertEqual(product["product_name"], "Dangote Cement")
        self.assertGreaterEqual(product["price"], product["min_price"])
        self.assertLessEqual(product["price"], product["max_price"])

    def test_export_adds_a_final_optional_ending_balance_column(self):
        request = SimpleNamespace(customer_name="Test Customer", account_number="4040", product="CURRENT")
        transactions = [{
            "transaction_date": "2026-01-02", "posting_date": "2026-01-02", "transaction_time": "10:00:00",
            "narration": "Test", "reference": "MCR001/1", "debit": 0, "credit": 10.50,
            "previous_reference": None, "maker": "TEST", "batch_number": 1, "record_level": "PRIMARY",
            "account_level": "LEVEL1", "ledger": "LEDGER1", "running_balance": 110.75,
            "show_ending_balance": True,
        }]

        from openpyxl import load_workbook

        workbook = load_workbook(LedgerExporter().export(request, transactions))
        row = next(workbook.active.iter_rows())
        self.assertEqual(len(row), 23)
        self.assertEqual(row[-1].value, 110.75)
        self.assertEqual(row[-1].number_format, "0.00")
        self.assertEqual(row[4].number_format, "dd/mm/yyyy")
        self.assertEqual(row[16].number_format, "dd/mm/yyyy")

    def test_export_hides_ending_balance_for_charge_rows(self):
        request = SimpleNamespace(customer_name="Test Customer", account_number="4040", product="CURRENT")
        charge = {
            "transaction_date": "2026-01-02", "posting_date": "2026-01-02", "transaction_time": "10:00:00",
            "narration": "Charges On SMS Alert For : MCR001/1", "reference": "SMS001/1", "debit": 5, "credit": 0,
            "previous_reference": "MCR001/1", "maker": "SYSTEM", "batch_number": 1, "record_level": "SECONDARY",
            "account_level": "LEVEL1", "ledger": "LEDGER1", "running_balance": 105.75,
            "show_ending_balance": True,
        }

        from openpyxl import load_workbook

        workbook = load_workbook(LedgerExporter().export(request, [charge]))
        row = next(workbook.active.iter_rows())
        self.assertIsNone(row[-1].value)
