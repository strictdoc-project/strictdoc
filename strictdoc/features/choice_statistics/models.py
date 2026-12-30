"""
Data model of the choice statistics screen.

@relation(SDOC-SRS-219, scope=file)
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class ChoiceStatisticsRow:
    """
    The counts of one field for the nodes of one document.
    """

    document_title: str
    document_link: Optional[str]
    option_counts: Dict[str, int] = field(default_factory=dict)
    not_set_count: int = 0

    def get_option_count(self, option: str) -> int:
        return self.option_counts.get(option, 0)

    def get_total_count(self) -> int:
        return sum(self.option_counts.values()) + self.not_set_count

    def add_value(self, value: Optional[str]) -> None:
        if value is None:
            self.not_set_count += 1
            return
        self.option_counts[value] = self.option_counts.get(value, 0) + 1


@dataclass
class ChoiceFieldStatistics:
    """
    The statistics of all SingleChoice fields with the same field name.

    The grammars of several documents can define a field with the same name,
    for example STATUS, with different options. The options of this object
    are the union of all these options in the order of their first
    appearance.
    """

    field_name: str
    field_human_title: str
    options: List[str] = field(default_factory=list)
    element_tags: List[str] = field(default_factory=list)
    rows: List[ChoiceStatisticsRow] = field(default_factory=list)

    def add_options(self, options: List[str]) -> None:
        for option_ in options:
            if option_ not in self.options:
                self.options.append(option_)

    def add_element_tag(self, element_tag: str) -> None:
        if element_tag not in self.element_tags:
            self.element_tags.append(element_tag)

    def get_option_total_count(self, option: str) -> int:
        return sum(row_.get_option_count(option) for row_ in self.rows)

    def get_option_total_counts(self) -> Dict[str, int]:
        return {
            option_: self.get_option_total_count(option_)
            for option_ in self.options
        }

    def get_not_set_total_count(self) -> int:
        return sum(row_.not_set_count for row_ in self.rows)

    def get_total_count(self) -> int:
        return sum(row_.get_total_count() for row_ in self.rows)

    def has_not_set_values(self) -> bool:
        return self.get_not_set_total_count() > 0
