"""
@relation(SDOC-SRS-33, scope=file)
"""

from typing import TYPE_CHECKING, Any, Dict, List, Optional, Union

from strictdoc.helpers.file_stats import SourceFileStats

if TYPE_CHECKING:
    from strictdoc.formats.sdoc_source_code.models.language_item_marker import (
        LanguageItemMarker,
    )
    from strictdoc.formats.sdoc_source_code.models.line_marker import LineMarker
    from strictdoc.formats.sdoc_source_code.models.range_marker import (
        RangeMarker,
    )


class ParseContext:
    def __init__(
        self, filename: Optional[str], file_stats: SourceFileStats
    ) -> None:
        self.filename: str = filename or "<no filename>"
        self.file_stats: SourceFileStats = file_stats
        self.markers: List[Any] = []
        self.marker_stack: List[
            Union[RangeMarker, LanguageItemMarker, LineMarker]
        ] = []
        self.map_reqs_to_markers: Dict[str, Any] = {}
