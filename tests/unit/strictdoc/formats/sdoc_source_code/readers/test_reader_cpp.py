"""
@relation(SDOC-SRS-146, scope=file)
"""

from typing import TYPE_CHECKING

from strictdoc.formats.sdoc_source_code.models.source_file_info import (
    SourceFileTraceabilityInfo,
)
from strictdoc.formats.sdoc_source_code.reader_c import (
    SourceFileTraceabilityReader_C,
)

if TYPE_CHECKING:
    from strictdoc.formats.sdoc_source_code.models.language import LanguageItem
    from strictdoc.formats.sdoc_source_code.models.language_item_marker import (
        LanguageItemMarker,
    )


def test_01_class_function_declaration() -> None:
    input_string = b"""\
class Foo
{
  public:
    /**
     * @relation(REQ-1, scope=function)
     */
    bool CanSend(const CanFrame &frame);
};
"""

    reader = SourceFileTraceabilityReader_C()

    info = reader.read(input_string, file_path="NOT_RELEVANT")

    assert isinstance(info, SourceFileTraceabilityInfo)
    assert len(info.functions) == 1
    assert len(info.markers) == 1

    function: LanguageItem = info.functions[0]
    assert function.name == "Foo::CanSend(const CanFrame &frame)"
    assert function.display_name == "Foo::CanSend"
    assert function.line_begin == 4
    assert function.line_end == 7

    marker: LanguageItemMarker = info.markers[0]
    assert marker.ng_range_line_begin == 4
    assert marker.ng_range_line_end == 7


def test_02_nested_class_function_declaration() -> None:
    input_string = b"""\
class Foo {
class Bar {
  public:
    /**
     * @relation(REQ-1, scope=function)
     */
    bool CanSend(const CanFrame &frame);
};
};
"""

    reader = SourceFileTraceabilityReader_C()

    info = reader.read(input_string, file_path="NOT_RELEVANT")

    assert isinstance(info, SourceFileTraceabilityInfo)
    assert len(info.functions) == 1
    assert len(info.markers) == 1

    function: LanguageItem = info.functions[0]
    assert function.name == "Foo::Bar::CanSend(const CanFrame &frame)"
    assert function.display_name == "Foo::Bar::CanSend"
    assert function.line_begin == 4
    assert function.line_end == 7

    marker: LanguageItemMarker = info.markers[0]
    assert marker.ng_range_line_begin == 4
    assert marker.ng_range_line_end == 7


def test_11_class_function_definition() -> None:
    input_string = b"""\
/**
 * @relation(REQ-1, scope=function)
 */
bool Foo::Bar::CanSend(const CanFrame &frame) {
    return true;
}
"""

    reader = SourceFileTraceabilityReader_C()

    info = reader.read(input_string, file_path="NOT_RELEVANT")

    assert isinstance(info, SourceFileTraceabilityInfo)
    assert len(info.functions) == 1
    assert len(info.markers) == 1

    function: LanguageItem = info.functions[0]
    assert function.name == "Foo::Bar::CanSend(const CanFrame &frame)"
    assert function.display_name == "Foo::Bar::CanSend"
    assert function.line_begin == 1
    assert function.line_end == 6

    marker: LanguageItemMarker = info.markers[0]
    assert marker.ng_range_line_begin == 1
    assert marker.ng_range_line_end == 6


def test_12_class_function_declaration_returning_reference() -> None:
    input_string = b"""\
class TrkVertex
{
   public:
    double x_ = 0;  //!< mm, x axis pointing right
    double y_ = 0;  //!< mm, y axis pointing up

    /**
     * @relation(REQ-1, scope=function)
     */
    TrkVertex& operator-=(const TrkVertex& c);
};
"""

    reader = SourceFileTraceabilityReader_C()

    info = reader.read(input_string, file_path="NOT_RELEVANT")

    assert isinstance(info, SourceFileTraceabilityInfo)
    assert len(info.functions) == 1
    assert len(info.markers) == 1

    function: LanguageItem = info.functions[0]
    assert function.name == "TrkVertex::operator-=(const TrkVertex& c)"
    assert function.display_name == "TrkVertex::operator-="
    assert function.line_begin == 7
    assert function.line_end == 10

    marker: LanguageItemMarker = info.markers[0]
    assert marker.ng_range_line_begin == 7
    assert marker.ng_range_line_end == 10


def test_20_constructor_and_destructor_declarations() -> None:
    input_string = b"""\
class TrkVertex
{
   public:
   /**
     * @relation(REQ-1, scope=function)
     */
    TrkVertex();

    /**
     * @relation(REQ-1, scope=function)
     */
    TrkVertex(double x, double y);

    /**
     * @relation(REQ-1, scope=function)
     */
    ~TrkVertex();
};
"""

    reader = SourceFileTraceabilityReader_C()

    info = reader.read(input_string, file_path="NOT_RELEVANT")

    assert isinstance(info, SourceFileTraceabilityInfo)
    assert len(info.functions) == 3
    assert len(info.markers) == 3

    function_1: LanguageItem = info.functions[0]
    assert function_1.name == "TrkVertex::TrkVertex()"
    assert function_1.display_name == "TrkVertex::TrkVertex"
    assert function_1.line_begin == 4
    assert function_1.line_end == 7

    function_2: LanguageItem = info.functions[1]
    assert function_2.name == "TrkVertex::TrkVertex(double x, double y)"
    assert function_2.display_name == "TrkVertex::TrkVertex"
    assert function_2.line_begin == 9
    assert function_2.line_end == 12

    function_3: LanguageItem = info.functions[2]
    assert function_3.name == "TrkVertex::~TrkVertex()"
    assert function_3.display_name == "TrkVertex::~TrkVertex"
    assert function_3.line_begin == 14
    assert function_3.line_end == 17

    marker_1: LanguageItemMarker = info.markers[0]
    assert marker_1.ng_range_line_begin == 4
    assert marker_1.ng_range_line_end == 7

    marker_2: LanguageItemMarker = info.markers[1]
    assert marker_2.ng_range_line_begin == 9
    assert marker_2.ng_range_line_end == 12

    marker_3: LanguageItemMarker = info.markers[2]
    assert marker_3.ng_range_line_begin == 14
    assert marker_3.ng_range_line_end == 17


def test_21_constructor_and_destructor_definitions() -> None:
    input_string = b"""\
class TrkVertex
{
   public:
   /**
     * @relation(REQ-1, scope=function)
     */
    TrkVertex() {}

    /**
     * @relation(REQ-1, scope=function)
     */
    TrkVertex(double x, double y) {}

    /**
     * @relation(REQ-1, scope=function)
     */
    ~TrkVertex() {}
};
"""

    reader = SourceFileTraceabilityReader_C()

    info = reader.read(input_string, file_path="NOT_RELEVANT")

    assert isinstance(info, SourceFileTraceabilityInfo)
    assert len(info.functions) == 3
    assert len(info.markers) == 3

    function_1: LanguageItem = info.functions[0]
    assert function_1.name == "TrkVertex::TrkVertex()"
    assert function_1.display_name == "TrkVertex::TrkVertex"
    assert function_1.line_begin == 4
    assert function_1.line_end == 7

    function_2: LanguageItem = info.functions[1]
    assert function_2.name == "TrkVertex::TrkVertex(double x, double y)"
    assert function_2.display_name == "TrkVertex::TrkVertex"
    assert function_2.line_begin == 9
    assert function_2.line_end == 12

    function_3: LanguageItem = info.functions[2]
    assert function_3.name == "TrkVertex::~TrkVertex()"
    assert function_3.display_name == "TrkVertex::~TrkVertex"
    assert function_3.line_begin == 14
    assert function_3.line_end == 17

    marker_1: LanguageItemMarker = info.markers[0]
    assert marker_1.ng_range_line_begin == 4
    assert marker_1.ng_range_line_end == 7

    marker_2: LanguageItemMarker = info.markers[1]
    assert marker_2.ng_range_line_begin == 9
    assert marker_2.ng_range_line_end == 12

    marker_3: LanguageItemMarker = info.markers[2]
    assert marker_3.ng_range_line_begin == 14
    assert marker_3.ng_range_line_end == 17


def test_22_definition_with_reference() -> None:
    """
    The function returning reference is mostly tested here.

    All other members are just for some context around the function.
    """
    input_string = b"""\
class Foo
{
    int a_, b_;

   public:
    Foo() {}
    Foo(int a, int b) : a_(a), b_(b) {}

    /**
     * @relation(REQ-1, scope=function)
     */
    Foo& operator+(const Foo& c);
};

Foo& Foo::operator+(const Foo& c) { return *this; }
"""

    reader = SourceFileTraceabilityReader_C()

    info = reader.read(input_string, file_path="NOT_RELEVANT")

    assert isinstance(info, SourceFileTraceabilityInfo)
    assert len(info.functions) == 4
    assert len(info.markers) == 1

    function_1: LanguageItem = info.functions[0]
    assert function_1.name == "Foo::Foo()"
    assert function_1.display_name == "Foo::Foo"
    assert function_1.line_begin == 6
    assert function_1.line_end == 6

    function_2: LanguageItem = info.functions[1]
    assert function_2.name == "Foo::Foo(int a, int b)"
    assert function_2.display_name == "Foo::Foo"
    assert function_2.line_begin == 7
    assert function_2.line_end == 7

    function_3: LanguageItem = info.functions[2]
    assert function_3.name == "Foo::operator+(const Foo& c)"
    assert function_3.display_name == "Foo::operator+"
    assert function_3.line_begin == 9
    assert function_3.line_end == 12

    marker_1: LanguageItemMarker = info.markers[0]
    assert marker_1.ng_range_line_begin == 9
    assert marker_1.ng_range_line_end == 12


def test_30_google_benchmark_f_macro_definition() -> None:
    """
    Ensure that Google Benchmark fixture macros parse without crashing.

    https://github.com/strictdoc-project/strictdoc/issues/2882
    """

    input_string = b"""\
#include <benchmark/benchmark.h>

class TestBench : public benchmark::Fixture {};

BENCHMARK_F(TestBench, initMatrix)(benchmark::State& st) {
  for (auto _ : st) {
    (void)_;
  }
}
"""

    reader = SourceFileTraceabilityReader_C()

    info = reader.read(input_string, file_path="NOT_RELEVANT")

    assert isinstance(info, SourceFileTraceabilityInfo)
    assert len(info.functions) == 1
    assert len(info.markers) == 0

    function: LanguageItem = info.functions[0]
    assert (
        function.name
        == "BENCHMARK_F(TestBench, initMatrix)(benchmark::State& st)"
    )
    assert (
        function.display_name
        == "BENCHMARK_F(TestBench, initMatrix)(benchmark::State& st)"
    )
    assert function.line_begin == 5
    assert function.line_end == 9


def test_31_google_benchmark_define_f_macro_definition() -> None:
    """
    Ensure that Google Benchmark fixture definition macros parse without crashing.

    https://github.com/strictdoc-project/strictdoc/issues/2882
    """

    input_string = b"""\
#include <benchmark/benchmark.h>

class TestBench : public benchmark::Fixture {};

BENCHMARK_DEFINE_F(TestBench, initMatrix)(benchmark::State& st) {
  for (auto _ : st) {
    (void)_;
  }
}
"""

    reader = SourceFileTraceabilityReader_C()

    info = reader.read(input_string, file_path="NOT_RELEVANT")

    assert isinstance(info, SourceFileTraceabilityInfo)
    assert len(info.functions) == 1
    assert len(info.markers) == 0

    function: LanguageItem = info.functions[0]
    assert (
        function.name
        == "BENCHMARK_DEFINE_F(TestBench, initMatrix)(benchmark::State& st)"
    )
    assert (
        function.display_name
        == "BENCHMARK_DEFINE_F(TestBench, initMatrix)(benchmark::State& st)"
    )
    assert function.line_begin == 5
    assert function.line_end == 9
