from datetime import datetime
from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Alignment


class LedgerExporter:
    """Exports the headerless ledger, with an optional ending-balance column."""

    def export(self, request, transactions):
        workbook = Workbook()
        worksheet = workbook.active
        worksheet.title = "Sheet1"

        for transaction in transactions:
            transaction_date = self._date(transaction["transaction_date"])
            posting_date = self._date(transaction["posting_date"])
            worksheet.append([
                request.customer_name,
                self._account_number(request.account_number),
                request.product,
                transaction_date.year,
                transaction_date,
                transaction["narration"],
                transaction["reference"],
                transaction["debit"],
                transaction["credit"],
                0,
                0,
                0,
                transaction["previous_reference"],
                transaction["maker"],
                self._time(transaction["transaction_time"]),
                transaction["batch_number"],
                posting_date,
                transaction["record_level"],
                transaction["account_level"],
                None,
                None,
                transaction["ledger"],
                transaction.get("ending_balance_value", transaction["running_balance"])
                if transaction.get("show_ending_balance") and transaction.get("record_level") != "SECONDARY"
                else None,
            ])

        for row in worksheet.iter_rows():
            row[4].number_format = "dd/mm/yyyy"
            row[16].number_format = "dd/mm/yyyy"
            row[14].number_format = "hh:mm:ss"
            row[7].number_format = "0.00"
            row[8].number_format = "0.00"
            row[22].number_format = "0.00"
            for cell in row:
                cell.alignment = Alignment(vertical="center")

        widths = [30, 14, 16, 8, 14, 52, 20, 14, 14, 12, 12, 12, 20, 16, 12, 14, 14, 14, 12, 12, 12, 14, 16]
        for index, width in enumerate(widths, start=1):
            worksheet.column_dimensions[chr(64 + index)].width = width

        output = BytesIO()
        workbook.save(output)
        output.seek(0)
        return output

    @staticmethod
    def _date(value):
        if isinstance(value, datetime):
            return value
        return datetime.strptime(value[:10], "%Y-%m-%d")

    @staticmethod
    def _time(value):
        if hasattr(value, "hour"):
            return value
        return datetime.strptime(value, "%H:%M:%S").time()

    @staticmethod
    def _account_number(value):
        return int(value) if value.isdigit() else value
