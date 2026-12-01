"""
@relation(SDOC-SRS-219, scope=file)
"""

from strictdoc.features.choice_statistics.models import (
    ChoiceFieldStatistics,
    ChoiceStatisticsRow,
)
from strictdoc.features.choice_statistics.view_object import (
    ChoiceStatisticsViewObject,
)


def test_row_counts_values_and_missing_values() -> None:
    row = ChoiceStatisticsRow(document_title="Document", document_link=None)
    row.add_value("Proposed")
    row.add_value("Proposed")
    row.add_value("Agreed")
    row.add_value(None)

    assert row.get_option_count("Proposed") == 2
    assert row.get_option_count("Agreed") == 1
    assert row.get_option_count("Verified") == 0
    assert row.not_set_count == 1
    assert row.get_total_count() == 4


def test_field_statistics_merges_options_and_sums_rows() -> None:
    field_statistics = ChoiceFieldStatistics(
        field_name="STATUS", field_human_title="STATUS"
    )
    field_statistics.add_options(["Proposed", "Agreed"])
    field_statistics.add_options(["Agreed", "Verified"])
    field_statistics.add_element_tag("REQUIREMENT")
    field_statistics.add_element_tag("REQUIREMENT")

    first_row = ChoiceStatisticsRow(document_title="A", document_link=None)
    first_row.add_value("Proposed")
    first_row.add_value("Verified")
    second_row = ChoiceStatisticsRow(document_title="B", document_link=None)
    second_row.add_value("Proposed")
    field_statistics.rows.extend([first_row, second_row])

    assert field_statistics.options == ["Proposed", "Agreed", "Verified"]
    assert field_statistics.element_tags == ["REQUIREMENT"]
    assert field_statistics.get_option_total_counts() == {
        "Proposed": 2,
        "Agreed": 0,
        "Verified": 1,
    }
    assert field_statistics.get_total_count() == 3
    assert not field_statistics.has_not_set_values()

    second_row.add_value(None)
    assert field_statistics.has_not_set_values()
    assert field_statistics.get_not_set_total_count() == 1


def test_percentage_is_rounded_to_one_decimal() -> None:
    assert ChoiceStatisticsViewObject.get_percentage(2, 3) == "66.7"
    assert ChoiceStatisticsViewObject.get_percentage(1, 2) == "50"
    assert ChoiceStatisticsViewObject.get_percentage(0, 0) == "0"
    assert ChoiceStatisticsViewObject.get_color_index(9) == 1
