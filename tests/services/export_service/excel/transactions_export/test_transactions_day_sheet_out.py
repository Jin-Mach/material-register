from openpyxl import Workbook

from material_register.domain.export_dataclass.transactions_dataclass import (
    TransactionExportItem,
    TransactionsExportDay,
    TransactionsExportTransaction,
)
from material_register.services.export_service.excel.transactions_export.transactions_day_sheet_out import (
    TransactionsDaySheetOut,
)


def test_create_count_section_groups_totals_by_category_and_unit() -> None:
    workbook = Workbook()
    worksheet = workbook.active
    day_data = TransactionsExportDay(
        transaction_date="2026-07-12",
        transactions_list=[
            TransactionsExportTransaction(
                transaction_items=[
                    TransactionExportItem(
                        category="A",
                        unit_count=5,
                        commodity_unit="kg",
                    ),
                    TransactionExportItem(
                        category="A",
                        unit_count=3,
                        commodity_unit="pcs",
                    ),
                    TransactionExportItem(
                        category="A",
                        unit_count=2,
                        commodity_unit="kg",
                    ),
                ],
            ),
        ],
    )
    section_end_row = TransactionsDaySheetOut._create_count_section(
        worksheet,
        row=1,
        last_column=6,
        export_texts={},
        day_data=day_data,
    )
    totals = []
    for row in range(2, section_end_row):
        category_cell = worksheet.cell(row=row, column=4)
        if category_cell.value is None:
            continue
        quantity_cell = worksheet.cell(row=row, column=6)

        totals.append(
            (
                category_cell.value,
                quantity_cell.value,
                quantity_cell.number_format,
            )
        )
    assert totals == [
        ("A", 7, '#,##0.0 "kg";[Red]#,##0.0 "kg"'),
        ("A", 3, '#,##0.0 "pcs";[Red]#,##0.0 "pcs"'),
    ]
