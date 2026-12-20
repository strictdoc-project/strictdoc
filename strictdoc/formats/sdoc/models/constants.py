"""
@relation(SDOC-SRS-18, scope=file)
"""

from typing import Any, List

from strictdoc.formats.sdoc.models.anchor import Anchor
from strictdoc.formats.sdoc.models.document import SDocDocument
from strictdoc.formats.sdoc.models.document_config import (
    DocumentConfig,
    DocumentCustomMetadata,
    DocumentCustomMetadataKeyValuePair,
)
from strictdoc.formats.sdoc.models.document_from_file import DocumentFromFile
from strictdoc.formats.sdoc.models.document_grammar import (
    DocumentGrammar,
)
from strictdoc.formats.sdoc.models.document_view import (
    DocumentView,
    ViewElement,
    ViewElementField,
    ViewElementHiddenTag,
    ViewElementTags,
)
from strictdoc.formats.sdoc.models.grammar_element import (
    GrammarElement,
    GrammarElementFieldMultipleChoice,
    GrammarElementFieldSingleChoice,
    GrammarElementFieldString,
    GrammarElementFieldTag,
    GrammarElementRelationChild,
    GrammarElementRelationFile,
    GrammarElementRelationParent,
)
from strictdoc.formats.sdoc.models.inline_link import InlineLink
from strictdoc.formats.sdoc.models.node import (
    SDocCompositeNode,
    SDocNode,
    SDocNodeField,
)
from strictdoc.formats.sdoc.models.reference import (
    ChildReqReference,
    FileEntry,
    FileReference,
    ParentReqReference,
    Reference,
)

# The UID of a node in SDoc: the UID field, the values of LINK and ANCHOR,
# and the ID of a view.
# @relation(SDOC-SRS-22, scope=line)
REGEX_UID = r"([\w]+[\w()\-\/.: ]*)"

# The UID of a node in a relation marker in source code. It is narrower than
# REGEX_UID: it allows only ASCII letters, digits, "_", "/", "." and "-", so
# that a UID ends at the comma, space or bracket that follows it in a marker.
# @relation(SDOC-SRS-33, scope=line)
REGEX_REQ = r"(?!scope=)(?!role=)[A-Za-z][A-Za-z0-9_\/\.\-]+"

SECTION_MODELS = [
    DocumentFromFile,
    SDocNode,
    SDocNodeField,
    SDocCompositeNode,
    Reference,
    ParentReqReference,
    ChildReqReference,
    FileReference,
    InlineLink,
    Anchor,
    FileEntry,
]

GRAMMAR_MODELS: List[Any] = [
    DocumentGrammar,
    GrammarElement,
    GrammarElementFieldString,
    GrammarElementFieldSingleChoice,
    GrammarElementFieldMultipleChoice,
    GrammarElementFieldTag,
    GrammarElementRelationParent,
    GrammarElementRelationChild,
    GrammarElementRelationFile,
]

DOCUMENT_MODELS: List[Any] = [
    DocumentConfig,
    DocumentCustomMetadata,
    DocumentCustomMetadataKeyValuePair,
    SDocDocument,
    DocumentView,
    ViewElement,
    ViewElementField,
    ViewElementTags,
    ViewElementHiddenTag,
]
DOCUMENT_MODELS.extend(GRAMMAR_MODELS)
DOCUMENT_MODELS.extend(SECTION_MODELS)
