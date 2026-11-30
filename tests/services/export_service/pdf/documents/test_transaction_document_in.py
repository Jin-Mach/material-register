from reportlab.lib.styles import ParagraphStyle

from material_register.domain.transaction_item_detail_dataclass import (
    TransactionItemDetail,
)
from material_register.services.export_service.pdf.documents.transaction_document_in import (
    TransactionDocumentIn,
)
from material_register.utils.formatting_utils import format_number_to_locale


def test_items_table_rounds_item_totals(monkeypatch) -> None:
    monkeypatch.setattr(
        "material_register.services.export_service.pdf.documents."
        "transaction_document_in.paragraph_style",
        lambda *_args: ParagraphStyle("test", fontName="Helvetica"),
    )
    item = TransactionItemDetail(
        unit_count=0.2,
        price_per_unit=0.3,
        commodity_name="Steel",
        commodity_suffix="kg",
        category_name="Metal",
    )
    total_price, table = TransactionDocumentIn._create_items_table(
        [item, item],
        {"currencySuffix": "£"},
    )
    assert total_price == 0.2
    expected_line = f"{format_number_to_locale(0.1)} £"
    actual_lines = []
    for row in table._cellvalues[1:]:
        actual_lines.append(row[4].getPlainText())
    assert actual_lines == [expected_line, expected_line]
