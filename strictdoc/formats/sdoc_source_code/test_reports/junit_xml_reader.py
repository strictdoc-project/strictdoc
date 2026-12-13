"""
@relation(SDOC-SRS-143, scope=file)
"""

import os
import re
from enum import IntEnum
from pathlib import Path
from typing import Any, ClassVar, Dict, List, Optional, Set, Type

import bs4
from bs4 import BeautifulSoup

from strictdoc.core.file_system.file_tree import File
from strictdoc.core.project_config import ProjectConfig
from strictdoc.formats.sdoc.document_reference import DocumentReference
from strictdoc.formats.sdoc.models.document import SDocDocument
from strictdoc.formats.sdoc.models.document_grammar import DocumentGrammar
from strictdoc.formats.sdoc.models.grammar_element import (
    GrammarElementFieldString,
)
from strictdoc.formats.sdoc.models.node import SDocNode, SDocNodeField
from strictdoc.formats.sdoc.models.reference import (
    FileEntry,
    FileEntryFormat,
    FileReference,
)
from strictdoc.helpers.cast import assert_cast, assert_optional_cast
from strictdoc.helpers.file_system import file_open_read_utf8
from strictdoc.helpers.paths import path_to_posix_path
from strictdoc.helpers.string import is_uppercase_underscore_string


class JUnitXMLDialect(IntEnum):
    LLVM_LIT = 1
    CTEST = 2
    GOOGLE_TEST = 3
    PYTEST = 4
    CARGO_NEXTEST = 5

    @staticmethod
    def create_from_path(file_path: str) -> "JUnitXMLDialect":
        if file_path.endswith(".lit.junit.xml"):
            return JUnitXMLDialect.LLVM_LIT
        if file_path.endswith(".ctest.junit.xml"):
            return JUnitXMLDialect.CTEST
        if file_path.endswith(".gtest.junit.xml"):
            return JUnitXMLDialect.GOOGLE_TEST
        if file_path.endswith(".pytest.junit.xml"):
            return JUnitXMLDialect.PYTEST
        if file_path.endswith(".nextest.junit.xml"):
            return JUnitXMLDialect.CARGO_NEXTEST
        raise NotImplementedError(file_path)


class JUnitXMLReader:
    _SAFE_SDOC_FIELD_NAME_REGEX: re.Pattern[str] = re.compile(r"[^A-Za-z0-9]")
    _TEST_RESULT_RESERVED_FIELD_NAMES: ClassVar[Set[str]] = {
        "UID",
        "TEST_PATH",
        "TEST_FUNCTION",
        "DURATION",
        "STATUS",
        "TITLE",
        "STATEMENT",
    }

    @classmethod
    def read_from_file(
        cls: Type["JUnitXMLReader"],
        doc_file: File,
        project_config: ProjectConfig,
    ) -> SDocDocument:
        with file_open_read_utf8(doc_file.full_path) as file:
            content = file.read()
        return cls.read_from_string(content, doc_file, project_config)

    @classmethod
    def read_from_string(
        cls: Type["JUnitXMLReader"],
        content: str,
        doc_file: File,
        project_config: ProjectConfig,
    ) -> SDocDocument:
        if len(content) == 0:
            msg = "Document is empty, line 1, column 1 (<string>, line 1)"
            raise RuntimeError(msg)
        try:
            soup = BeautifulSoup(content, "xml")

        except Exception as exception:  # pylint: disable=broad-except
            raise RuntimeError(str(exception)) from None

        xml_format = JUnitXMLDialect.create_from_path(doc_file.full_path)

        document = SDocDocument(
            mid=None,
            title="Test report",
            config=None,
            view=None,
            grammar=None,
            section_contents=[],
            autogen=True,
        )
        document.ng_including_document_reference = DocumentReference()
        xml_testsuite_list: List[bs4.element.Tag]

        xml_testsuites: Optional[bs4.element.Tag] = assert_optional_cast(
            soup.find("testsuites", recursive=False), bs4.element.Tag
        )

        # Some tools, e.g., LLVM LIT, produce JUnit XML files with a top-level
        # <testsuites> tag which allows containing multiple <testsuite> tags.
        # Some tools, e.g., Google Test, produce only a single <testsuite>.
        if xml_testsuites is not None:
            assert isinstance(xml_testsuites, bs4.element.Tag)
            xml_testsuite_list = xml_testsuites.find_all(
                "testsuite", recursive=False
            )
        else:
            xml_testsuite: bs4.element.Tag = assert_cast(
                soup.find("testsuite", recursive=False), bs4.element.Tag
            )
            xml_testsuite_list = [xml_testsuite]
        if len(xml_testsuite_list) == 1:
            assert isinstance(xml_testsuite_list[0], bs4.element.Tag)
            document.title = "Test report: " + assert_cast(
                xml_testsuite_list[0]["name"], str
            )

        property_field_names: Dict[str, str] = (
            cls._collect_property_field_names(xml_testsuite_list)
        )
        additional_fields: List[GrammarElementFieldString] = [
            GrammarElementFieldString(
                parent=None,
                title=field_name_,
                human_title=property_name_,
                required="False",
            )
            for property_name_, field_name_ in property_field_names.items()
        ]
        grammar = DocumentGrammar.create_for_test_report(
            document, additional_fields=additional_fields
        )
        document.grammar = grammar
        document.config.requirement_style = "Table"

        for xml_testsuite_ in xml_testsuite_list:
            assert isinstance(xml_testsuite_, bs4.element.Tag)
            title = assert_cast(xml_testsuite_["name"], str)
            total_tests: int = int(str(xml_testsuite_["tests"]))
            total_failures: int = int(str(xml_testsuite_["failures"]))
            # The "skipped" attribute is optional on <testsuite>. cargo-nextest
            # for instance does not emit it.
            total_skipped: int = int(str(xml_testsuite_.get("skipped", "0")))
            total_success: int = total_tests - total_failures - total_skipped

            test_suite_section = SDocNode.create_section(
                parent=document,
                document=document,
                title=title,
            )
            document.section_contents.append(test_suite_section)

            summary_table = f"""\
.. list-table:: Test suite summary
    :widths: 25 10
    :header-rows: 0

    * - **Number of tests:**
      - {total_tests}
    * - **Number of successful tests:**
      - {total_success}
    * - **Number of failed tests:**
      - {total_failures}
    * - **Number of skipped tests:**
      - {total_skipped}
"""

            testcase_node = SDocNode(
                parent=test_suite_section,
                node_type="TEXT",
                fields=[],
                relations=[],
            )
            testcase_node.ng_document_reference = DocumentReference()
            testcase_node.ng_document_reference.set_document(document)
            testcase_node.ng_including_document_reference = DocumentReference()
            testcase_node.set_field_value(
                field_name="STATEMENT",
                form_field_index=0,
                value=SDocNodeField(
                    parent=testcase_node,
                    field_name="STATEMENT",
                    parts=[summary_table],
                    multiline__="True",
                ),
            )
            test_suite_section.section_contents.append(testcase_node)

            #
            # Parse individual <testcase> elements.
            #

            xml_testcase_list: List[Any] = xml_testsuite_.find_all(
                "testcase", recursive=False
            )
            for xml_testcase_ in xml_testcase_list:
                assert isinstance(xml_testcase_, bs4.element.Tag)

                test_case_node_uid: str
                test_case_node_title: str
                test_case_node_status: str = "PASSED"
                test_case_node_test_path: Optional[str] = None
                test_case_node_test_function: Optional[str] = None

                xml_testcase_name: str = assert_cast(xml_testcase_["name"], str)
                xml_testcase_classname: str = assert_cast(
                    xml_testcase_["classname"], str
                )
                xml_testcase_time: str = assert_cast(xml_testcase_["time"], str)
                xml_error_or_none: Optional[bs4.element.Tag] = (
                    assert_optional_cast(
                        xml_testcase_.find("error"), bs4.element.Tag
                    )
                )
                xml_failure_or_none: Optional[bs4.element.Tag] = (
                    assert_optional_cast(
                        xml_testcase_.find("failure"), bs4.element.Tag
                    )
                )
                xml_skipped_or_none: Optional[bs4.element.Tag] = (
                    assert_optional_cast(
                        xml_testcase_.find("skipped"), bs4.element.Tag
                    )
                )

                if xml_error_or_none is not None:
                    msg = (
                        "JUnit XML contains a test that failed due to an error: "
                        f"{xml_testcase_name}"
                    )
                    raise RuntimeError(msg)

                if xml_failure_or_none is not None:
                    test_case_node_status = "FAILED"
                elif xml_skipped_or_none is not None:
                    test_case_node_status = "SKIPPED"

                #
                # Different tools produce different outputs when it comes to how
                # the test names and paths are stored. Each tool's output is
                # handled separately below.
                #
                if xml_format == JUnitXMLDialect.LLVM_LIT:
                    #
                    # Example produced by LLVM LIT:
                    # <testcase classname="StrictDoc integration tests.tests/integration" name="test.ignored.itest" time="5.50"/>
                    #

                    rel_path_to_test_suite = (
                        project_config.test_report_root_dict.get(
                            doc_file.rel_path.relative_path_posix, None
                        )
                    )

                    if rel_path_to_test_suite is None:
                        msg = (
                            "The relative path to the test suite must be "
                            "registered in the strictdoc_config.py config under "
                            "the 'test_report_root_dict' option: "
                            f"{doc_file.rel_path.relative_path_posix}"
                        )
                        raise RuntimeError(msg)

                    # Relative path to test is a combination of the classname and name,
                    # but we must remove the test suite name prefix.
                    rel_path_to_test: str = os.path.join(
                        xml_testcase_classname, xml_testcase_name
                    )
                    _, _, rel_path_to_test = rel_path_to_test.partition(".")

                    rel_path_to_test = os.path.join(
                        rel_path_to_test_suite, rel_path_to_test
                    )
                    rel_path_to_test = path_to_posix_path(rel_path_to_test)

                    assert project_config.source_root_path is not None
                    full_path_to_test = os.path.join(
                        project_config.source_root_path, rel_path_to_test
                    )
                    assert Path(full_path_to_test).is_file(), full_path_to_test

                    test_case_node_uid = rel_path_to_test
                    test_case_node_title = rel_path_to_test
                    test_case_node_duration = xml_testcase_time
                    test_case_node_test_path = rel_path_to_test
                elif xml_format == JUnitXMLDialect.CTEST:
                    test_case_node_uid = xml_testcase_name
                    test_case_node_title = xml_testcase_name
                    test_case_node_duration = xml_testcase_time
                    test_case_node_test_function = "#GTEST#" + xml_testcase_name
                elif xml_format == JUnitXMLDialect.GOOGLE_TEST:
                    google_test_name = (
                        xml_testcase_classname + "." + xml_testcase_name
                    )
                    test_case_node_uid = google_test_name
                    test_case_node_title = google_test_name
                    test_case_node_duration = xml_testcase_time
                    test_case_node_test_function = "#GTEST#" + google_test_name
                elif xml_format == JUnitXMLDialect.CARGO_NEXTEST:
                    # cargo-nextest records no source location, so the
                    # classname and name are forwarded as a "#NEXTEST#" marker
                    # for FileTraceabilityIndex to resolve by forward lookup.
                    # See the cargo-nextest section of the user guide and
                    # convert_nextest_test_to_rust_canonical_paths() for the
                    # JUnit-XML layout and resolution rules.
                    nextest_full_name = (
                        xml_testcase_classname + "::" + xml_testcase_name
                    )
                    test_case_node_uid = nextest_full_name
                    test_case_node_title = nextest_full_name
                    test_case_node_duration = xml_testcase_time
                    test_case_node_test_function = (
                        "#NEXTEST#"
                        + xml_testcase_classname
                        + "|"
                        + xml_testcase_name
                    )
                elif xml_format == JUnitXMLDialect.PYTEST:
                    xml_testcase_path_parts = xml_testcase_classname
                    xml_testcase_class = ""
                    # Heuristic: if last part of the classname attribute starts with "Test" and is
                    # in CamelCase, then we assume it is the test class name:
                    # - Remove it from the path.
                    # - Prepend it to the function name.
                    parts = xml_testcase_classname.split(".")
                    if (
                        parts
                        and parts[-1].startswith("Test")
                        and parts[-1][1:].lower() != parts[-1][1:]
                    ):
                        xml_testcase_path_parts = ".".join(parts[:-1])
                        xml_testcase_class = parts[-1] + "."
                    test_case_node_uid = (
                        xml_testcase_classname + "." + xml_testcase_name
                    )
                    test_case_node_duration = xml_testcase_time
                    test_case_node_test_path = (
                        xml_testcase_path_parts.replace(".", os.path.sep)
                        + ".py"
                    )
                    test_case_node_title = xml_testcase_classname
                    test_case_node_test_function = (
                        xml_testcase_class + xml_testcase_name
                    )
                else:
                    raise NotImplementedError(
                        "Unsupported JUnit XML format"  # noqa: EM101
                    )

                testcase_node = SDocNode(
                    parent=test_suite_section,
                    node_type="TEST_RESULT",
                    fields=[],
                    relations=[],
                )
                testcase_node.ng_document_reference = DocumentReference()
                testcase_node.ng_document_reference.set_document(document)
                testcase_node.ng_including_document_reference = (
                    DocumentReference()
                )
                if xml_skipped_or_none is None:
                    testcase_node.set_field_value(
                        field_name="UID",
                        form_field_index=0,
                        value=SDocNodeField(
                            parent=testcase_node,
                            field_name="UID",
                            parts=[test_case_node_uid],
                            multiline__=None,
                        ),
                    )
                if test_case_node_test_path is not None:
                    testcase_node.set_field_value(
                        field_name="TEST_PATH",
                        form_field_index=0,
                        value=SDocNodeField(
                            parent=testcase_node,
                            field_name="TEST_PATH",
                            parts=[
                                path_to_posix_path(test_case_node_test_path)
                            ],
                            multiline__=None,
                        ),
                    )
                if test_case_node_test_function is not None:
                    testcase_node.set_field_value(
                        field_name="TEST_FUNCTION",
                        form_field_index=0,
                        value=SDocNodeField(
                            parent=testcase_node,
                            field_name="TEST_FUNCTION",
                            parts=[test_case_node_test_function],
                            multiline__=None,
                        ),
                    )
                testcase_node.set_field_value(
                    field_name="DURATION",
                    form_field_index=0,
                    value=SDocNodeField(
                        parent=testcase_node,
                        field_name="DURATION",
                        parts=[test_case_node_duration],
                        multiline__=None,
                    ),
                )
                testcase_node.set_field_value(
                    field_name="STATUS",
                    form_field_index=0,
                    value=SDocNodeField(
                        parent=testcase_node,
                        field_name="STATUS",
                        parts=[test_case_node_status],
                        multiline__=None,
                    ),
                )
                for xml_property_ in cls._get_xml_property_list(xml_testcase_):
                    property_name: str = cls._get_xml_property_attribute(
                        xml_property_, "name"
                    )
                    property_value: str = cls._get_xml_property_attribute(
                        xml_property_, "value"
                    )
                    property_field_name: str = property_field_names[
                        property_name
                    ]
                    testcase_node.set_field_value(
                        field_name=property_field_name,
                        form_field_index=0,
                        value=SDocNodeField(
                            parent=testcase_node,
                            field_name=property_field_name,
                            parts=[property_value],
                            multiline__=None,
                        ),
                    )
                testcase_node.set_field_value(
                    field_name="TITLE",
                    form_field_index=0,
                    value=SDocNodeField(
                        parent=testcase_node,
                        field_name="TITLE",
                        parts=[test_case_node_title],
                        multiline__=None,
                    ),
                )
                if xml_skipped_or_none is None:
                    if test_case_node_test_path is not None:
                        testcase_node.relations.append(
                            FileReference(
                                parent=testcase_node,
                                g_file_entry=FileEntry(
                                    parent=None,
                                    g_file_format=FileEntryFormat.SOURCECODE,
                                    g_file_path=test_case_node_test_path,
                                    g_line_range=None,
                                    element="function",
                                    id=test_case_node_test_function,
                                ),
                            )
                        )
                    elif test_case_node_test_function is not None:
                        testcase_node.relations.append(
                            FileReference(
                                parent=testcase_node,
                                g_file_entry=FileEntry(
                                    parent=None,
                                    g_file_format=FileEntryFormat.SOURCECODE,
                                    g_file_path="#FORWARD#",
                                    g_line_range=None,
                                    element="function",
                                    id=test_case_node_test_function,
                                ),
                            )
                        )
                test_suite_section.section_contents.append(testcase_node)

        return document

    @classmethod
    def _collect_property_field_names(
        cls: Type["JUnitXMLReader"],
        xml_testsuite_list: List[bs4.element.Tag],
    ) -> Dict[str, str]:
        property_field_names: Dict[str, str] = {}
        property_names_by_field_name: Dict[str, str] = {}

        for xml_testsuite_ in xml_testsuite_list:
            xml_testcase_list: List[Any] = xml_testsuite_.find_all(
                "testcase", recursive=False
            )
            for xml_testcase_ in xml_testcase_list:
                assert isinstance(xml_testcase_, bs4.element.Tag)
                property_names_for_testcase: Set[str] = set()
                for xml_property_ in cls._get_xml_property_list(xml_testcase_):
                    property_name: str = cls._get_xml_property_attribute(
                        xml_property_, "name"
                    )
                    if property_name in property_names_for_testcase:
                        msg = (
                            "JUnit testcase contains duplicate property name: "
                            f"{property_name!r}."
                        )
                        raise RuntimeError(msg)
                    property_names_for_testcase.add(property_name)
                    field_name: str = cls._create_sdoc_field_name(property_name)
                    if not is_uppercase_underscore_string(field_name):
                        msg = (
                            "JUnit property name cannot be mapped to a "
                            "StrictDoc field name: "
                            f"{property_name!r}."
                        )
                        raise RuntimeError(msg)
                    if field_name in cls._TEST_RESULT_RESERVED_FIELD_NAMES:
                        msg = (
                            "JUnit property name maps to a reserved "
                            "TEST_RESULT field: "
                            f"{property_name!r} -> {field_name!r}."
                        )
                        raise RuntimeError(msg)
                    existing_property_name: Optional[str] = (
                        property_names_by_field_name.get(field_name)
                    )
                    if (
                        existing_property_name is not None
                        and existing_property_name != property_name
                    ):
                        msg = (
                            "JUnit property names map to the same StrictDoc "
                            "field: "
                            f"{existing_property_name!r}, {property_name!r} "
                            f"-> {field_name!r}."
                        )
                        raise RuntimeError(msg)
                    property_names_by_field_name[field_name] = property_name
                    property_field_names[property_name] = field_name

        return property_field_names

    @staticmethod
    def _get_xml_property_list(
        xml_testcase: bs4.element.Tag,
    ) -> List[bs4.element.Tag]:
        xml_properties_or_none: Optional[bs4.element.Tag] = (
            assert_optional_cast(
                xml_testcase.find("properties", recursive=False),
                bs4.element.Tag,
            )
        )
        if xml_properties_or_none is None:
            return []
        return [
            assert_cast(xml_property_, bs4.element.Tag)
            for xml_property_ in xml_properties_or_none.find_all(
                "property", recursive=False
            )
        ]

    @staticmethod
    def _get_xml_property_attribute(
        xml_property: bs4.element.Tag, attribute_name: str
    ) -> str:
        attribute_value: Any = xml_property.get(attribute_name)
        if attribute_value is None:
            msg = (
                "JUnit property is missing required "
                f"{attribute_name!r} attribute."
            )
            raise RuntimeError(msg)
        if not isinstance(attribute_value, str):
            msg = (
                "JUnit property attribute must be a string: "
                f"{attribute_name!r}."
            )
            # The JUnit reader raises RuntimeError for all invalid input.
            raise RuntimeError(msg)  # noqa: TRY004
        return attribute_value

    @classmethod
    def _create_sdoc_field_name(
        cls: Type["JUnitXMLReader"], property_name: str
    ) -> str:
        return cls._SAFE_SDOC_FIELD_NAME_REGEX.sub("_", property_name).upper()
