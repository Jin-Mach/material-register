from openpyxl import Workbook

from material_register.domain.export_dataclass.transactions_dataclass import (
    TransactionExportItem,
    TransactionsExportDay,
    TransactionsExportTransaction,
)
from material_register.services.export_service.excel.transactions_export.transactions_day_sheet_in import (
    TransactionsDaySheetIn,
)
from material_register.ui.config.ui_constants import PAYMENT_CASH, PAYMENT_TRANSFER


def test_daily_sheet_rounds_item_totals() -> None:
    worksheet = Workbook().active
    item = TransactionExportItem(
        category="A",
        commodity_name="Steel",
        commodity_unit="kg",
        unit_count=0.2,
        price_per_unit=0.3,
    )
    day_data = TransactionsExportDay(
        transaction_date="2026-07-12",
        transactions_list=[
            TransactionsExportTransaction(
                payment_type=PAYMENT_CASH,
                transaction_items=[item, item],
            ),
            TransactionsExportTransaction(
                payment_type=PAYMENT_TRANSFER,
                transaction_items=[item, item],
            ),
        ],
    )
    end_row, transaction_total_cells = (
        TransactionsDaySheetIn._create_transactions_section(
            worksheet,
            row=1,
            last_column=8,
            export_texts={},
            day_data=day_data,
        )
    )
    cash_cell = worksheet.cell(row=100, column=1)
    transfer_cell = worksheet.cell(row=100, column=2)
    total_cell = worksheet.cell(row=100, column=3)
    TransactionsDaySheetIn._set_financial_total_values(
        cash_cell,
        transfer_cell,
        total_cell,
        transaction_total_cells,
    )
    transaction_totals = []
    for _, cell in transaction_total_cells:
        transaction_totals.append(cell.value)
    assert transaction_totals == [0.2, 0.2]
    assert (cash_cell.value, transfer_cell.value, total_cell.value) == (0.2, 0.2, 0.4)
    line_amounts = []
    for row in worksheet.iter_rows(
        min_row=1, max_row=end_row - 1, min_col=8, max_col=8
    ):
        if row[0].value == 0.1:
            line_amounts.append(row[0].value)
    assert line_amounts == [0.1, 0.1, 0.1, 0.1]
