"""
@relation(SDOC-SRS-146, scope=file)
"""

import pytest

from strictdoc.formats.sdoc_source_code.models.source_file_info import (
    SourceFileTraceabilityInfo,
)
from strictdoc.formats.sdoc_source_code.reader_c import (
    SourceFileTraceabilityReader_C,
)


def test_00_empty_file() -> None:
    input_string = b""""""

    reader = SourceFileTraceabilityReader_C()

    info = reader.read(input_string, file_path="NOT_RELEVANT")

    assert isinstance(info, SourceFileTraceabilityInfo)
    assert len(info.markers) == 0


def test_01_single_string() -> None:
    input_string = b"""\
// Unimportant comment.
"""

    reader = SourceFileTraceabilityReader_C()

    info = reader.read(input_string, file_path="NOT_RELEVANT")

    assert isinstance(info, SourceFileTraceabilityInfo)
    assert len(info.functions) == 0
    assert len(info.markers) == 0


def test_02_functions() -> None:
    input_string = b"""\
#include <stdio.h>

/**
 * Some text.
 *
 * @relation(REQ-1, scope=function)
 */
void hello_world(void) {
    print("hello world\\n");
}

/**
 * Some text.
 *
 * @relation(REQ-2, scope=function)
 */
void hello_world_2(void) {
    print("hello world\\n");
}
"""

    reader = SourceFileTraceabilityReader_C()

    info: SourceFileTraceabilityInfo = reader.read(
        input_string, file_path="foo.cpp"
    )

    assert isinstance(info, SourceFileTraceabilityInfo)
    assert len(info.markers) == 2
    assert info.markers[0].ng_source_line_begin == 6
    assert info.markers[0].ng_range_line_begin == 3
    assert info.markers[0].ng_range_line_end == 10
    assert info.markers[0].reqs_objs[0].ng_source_line == 6
    assert info.markers[0].reqs_objs[0].ng_source_column == 14

    assert info.markers[1].ng_source_line_begin == 15
    assert info.markers[1].ng_range_line_begin == 12
    assert info.markers[1].ng_range_line_end == 19
    assert info.markers[1].reqs_objs[0].ng_source_line == 15
    assert info.markers[1].reqs_objs[0].ng_source_column == 14


def test_03_functions_multiline() -> None:
    input_string = b"""\
#include <stdio.h>

/**
 * Some text.
 *
 * @relation(
 *   REQ-1, scope=function
 * )
 */
void hello_world(void) {
    print("hello world\\n");
}

/**
 * Some text.
 *
 * @relation(REQ-2,
 * scope=function)
 */
void hello_world_2(void) {
    print("hello world\\n");
}
"""

    reader = SourceFileTraceabilityReader_C()

    info: SourceFileTraceabilityInfo = reader.read(
        input_string, file_path="foo.cpp"
    )

    assert isinstance(info, SourceFileTraceabilityInfo)
    assert len(info.markers) == 2
    assert info.markers[0].ng_source_line_begin == 6
    assert info.markers[0].ng_range_line_begin == 3
    assert info.markers[0].ng_range_line_end == 12
    assert info.markers[0].reqs_objs[0].ng_source_line == 7
    assert info.markers[0].reqs_objs[0].ng_source_column == 6

    assert info.markers[1].ng_source_line_begin == 17
    assert info.markers[1].ng_range_line_begin == 14
    assert info.markers[1].ng_range_line_end == 22
    assert info.markers[1].reqs_objs[0].ng_source_line == 17
    assert info.markers[1].reqs_objs[0].ng_source_column == 14


def test_04_multiline_markers_with_underscores() -> None:
    """
    Bug: requirements UID not detected in source code when there's an EOL #2130.

    https://github.com/strictdoc-project/strictdoc/issues/2130
    """

    input_string = b"""\
#include <stdio.h>

/**
 * @brief some text
 * @return some text.
 * @param[in] void
 * @param[out] void
 * @param[in, out] void
 * @pre
 * @post
 * @relation{INT_STP_016_0000, INT_STP_016_0001, INT_STP_016_0002,
 * scope=function}
 * @note Reference:
 */
stilib_result_t stilib_smu_start_state_check(void);
"""

    reader = SourceFileTraceabilityReader_C()

    info: SourceFileTraceabilityInfo = reader.read(
        input_string, file_path="foo.c"
    )

    assert isinstance(info, SourceFileTraceabilityInfo)
    assert len(info.markers) == 1
    assert info.markers[0].reqs == [
        "INT_STP_016_0000",
        "INT_STP_016_0001",
        "INT_STP_016_0002",
    ]

    assert info.markers[0].ng_source_line_begin == 11
    assert info.markers[0].ng_range_line_begin == 3
    assert info.markers[0].ng_range_line_end == 15
    assert info.markers[0].reqs_objs[0].ng_source_line == 11
    assert info.markers[0].reqs_objs[0].ng_source_column == 14
    assert info.markers[0].reqs_objs[1].ng_source_line == 11
    assert info.markers[0].reqs_objs[1].ng_source_column == 32
    assert info.markers[0].reqs_objs[2].ng_source_line == 11
    assert info.markers[0].reqs_objs[2].ng_source_column == 50


def test_20_node_fields() -> None:
    input_string = b"""\
#include <stdio.h>

/**
 * Some text.
 *
 * INTENTION: This
 *            is
 *            the
 *            intention.
 *
 * @relation(REQ-1, scope=function)
 */
void hello_world(void) {
    print("hello world\\n");
}
"""

    reader = SourceFileTraceabilityReader_C()

    info: SourceFileTraceabilityInfo = reader.read(
        input_string, file_path="foo.c"
    )

    assert isinstance(info, SourceFileTraceabilityInfo)
    assert len(info.markers) == 1
    assert info.markers[0].ng_source_line_begin == 11
    assert info.markers[0].ng_range_line_begin == 3
    assert info.markers[0].ng_range_line_end == 15
    assert info.markers[0].reqs_objs[0].ng_source_line == 11
    assert info.markers[0].reqs_objs[0].ng_source_column == 14


def test_90_edge_case_capitalized_field_with_colon_and_colon() -> None:
    """
    Ensure that there is no missing grammar token for a case reported by a user.

    Previously, StrictDoc would raise an exception related to Lark not finding
    a grammar token when parsing "L:LABEL: ..." kind of string (see below).
    This test makes sure that the parser works with no issues.

    https://github.com/strictdoc-project/strictdoc/issues/2342
    """

    input_string = b"""\
EFI_DEVICE_PATH *FileDevicePathFromConfig(EFI_HANDLE device,
					  CHAR16 *payloadpath)
{
    UINTN prefixlen = 0;
	   EFI_DEVICE_PATH *devpath = NULL;

	   LABELMODE lm = NOLABEL;
	   /* Check if payload path contains a
     * L:LABEL: item to specify a FAT partition or a
	    * C:LABEL: to specify a custom labeled FAT partition */
    if (StrnCmp(payloadpath, L"L:", 2) == 0) {
        lm = DOSFSLABEL;
    } else if (StrnCmp(payloadpath, L"C:", 2) == 0) {
		      lm = CUSTOMLABEL;
	   }
	   // ... truncated ...
}
"""

    reader = SourceFileTraceabilityReader_C()

    info: SourceFileTraceabilityInfo = reader.read(
        input_string, file_path="foo.c"
    )

    assert isinstance(info, SourceFileTraceabilityInfo)
    assert len(info.markers) == 0


def test_91_edge_case_capitalized_field_with_relation_marker() -> None:
    """
    Ensures that "@relation:" is not treated as an incomplete StrictDoc marker.

    Reduced fragment from this source file:
    https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tree/drivers/cpufreq/cpufreq-nforce2.c#n241

    https://github.com/strictdoc-project/strictdoc/issues/2342
    """

    input_string = b"""\
/**
 * nforce2_target - set a new CPUFreq policy
 * @policy: new policy
 * @target_freq: the target frequency
 * @relation: how that frequency relates to achieved frequency
 *  (CPUFREQ_RELATION_L or CPUFREQ_RELATION_H)
 *
 * Sets a new CPUFreq policy.
 */
static int nforce2_target(struct cpufreq_policy *policy,
			  unsigned int target_freq, unsigned int relation)
{
}
"""

    reader = SourceFileTraceabilityReader_C()

    info: SourceFileTraceabilityInfo = reader.read(
        input_string, file_path="foo.c"
    )

    assert isinstance(info, SourceFileTraceabilityInfo)
    assert len(info.markers) == 0


def test_92_edge_case_capitalized_letters() -> None:
    """
    Ensure that a field-like fragment with capital letters parses.

    Fragments such as "IP_VS_SCTP_S_COOKIE_REPLIED: C:COOKIE-ECHO" must not
    trigger parsing errors.

    Reduced fragment from this source file:
    https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tree/net/netfilter/ipvs/ip_vs_proto_sctp.c#n247

    https://github.com/strictdoc-project/strictdoc/issues/2342
    """

    input_string = b"""\
/*
 * IP_VS_SCTP_S_COOKIE_REPLIED: C:COOKIE-ECHO sent, wait for S:COOKIE-ACK
 */
void foobar(void) {}
"""

    reader = SourceFileTraceabilityReader_C()

    info: SourceFileTraceabilityInfo = reader.read(
        input_string, file_path="foo.c"
    )

    assert isinstance(info, SourceFileTraceabilityInfo)
    assert len(info.markers) == 0


def test_93_edge_case_capitalized_letters() -> None:
    """
    Ensure that fragments like "A: VMRUN:" do not trigger parsing errors.

    Reduced fragment from this source file:
    https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tree/arch/x86/kvm/svm/sev.c#n4532

    https://github.com/strictdoc-project/strictdoc/issues/2342
    """

    input_string = b"""\
void sev_es_prepare_switch_to_guest(struct vcpu_svm *svm, struct sev_es_save_area *hostsa)
{
    struct kvm *kvm = svm->vcpu.kvm;

    /*
     * All host state for SEV-ES guests is categorized into three swap types
     * based on how it is handled by hardware during a world switch:
     *
     * A: VMRUN:   Host state saved in host save area
     */
}
"""

    reader = SourceFileTraceabilityReader_C()

    info: SourceFileTraceabilityInfo = reader.read(
        input_string, file_path="foo.c"
    )

    assert isinstance(info, SourceFileTraceabilityInfo)
    assert len(info.markers) == 0


def test_94_edge_case_field_name_then_newline_then_field_value() -> None:
    r"""
    Ensure that a field name followed by a newline parses.

    Fragments with <field name>\n<field value...> must not trigger parsing
    errors.

    Reduced fragment from this source file:
    https://git.kernel.org/pub/scm/linux/kernel/git/torvalds/linux.git/tree/drivers/video/fbdev/i810/i810_gtf.c#n115

    https://github.com/strictdoc-project/strictdoc/issues/2342
    """

    input_string = b"""\
/**
 * i810fb_encode_registers - encode @var to hardware register values
 * @var: pointer to var structure
 * @par: pointer to hardware par structure
 *
 * DESCRIPTION:
 * Timing values in @var will be converted to appropriate
 * register values of @par.
 */
void foobar(void) {}
"""

    reader = SourceFileTraceabilityReader_C()

    info: SourceFileTraceabilityInfo = reader.read(
        input_string, file_path="foo.c"
    )

    assert isinstance(info, SourceFileTraceabilityInfo)
    assert len(info.markers) == 0
    assert len(info.source_nodes) == 1


def test_95_namespace_with_function() -> None:
    r"""
    Ensure that namespace is parsed correctly for free functions.
    """
    input_string = b"""\
namespace math {

int add(int a, int b) {
    return a + b;
}
}
"""
    reader = SourceFileTraceabilityReader_C()

    info: SourceFileTraceabilityInfo = reader.read(
        input_string, file_path="foo.cpp"
    )

    assert isinstance(info, SourceFileTraceabilityInfo)
    assert len(info.markers) == 0
    assert len(info.functions) == 1
    assert len(info.source_nodes) == 0

    assert info.functions[0].name == "math::add(int a, int b)"


def test_96_namespace_with_class_function() -> None:
    r"""
    Ensure that namespace is parsed correctly for class member functions.
    """
    input_string = b"""\
namespace math {

class Adder {
public:
int add(int a, int b) {
    return a + b;
}
};
}
"""
    reader = SourceFileTraceabilityReader_C()

    info: SourceFileTraceabilityInfo = reader.read(
        input_string, file_path="foo.cpp"
    )

    assert isinstance(info, SourceFileTraceabilityInfo)
    assert len(info.markers) == 0
    assert len(info.functions) == 1
    assert len(info.source_nodes) == 0

    assert info.functions[0].name == "math::Adder::add(int a, int b)"


def test_97_multiline_function() -> None:
    r"""
    Ensure that functions defined on multiple lines are parsed correctly.

    Linting tools can split a function over multiple lines. The saved name
    should not have any extra spaces, or newline characters.

    """
    input_string = b"""\
int add(int a,
    int b) {
    return a + b;
}
"""
    reader = SourceFileTraceabilityReader_C()

    info: SourceFileTraceabilityInfo = reader.read(
        input_string, file_path="foo.c"
    )

    assert isinstance(info, SourceFileTraceabilityInfo)
    assert len(info.markers) == 0
    assert len(info.functions) == 1
    assert len(info.source_nodes) == 0

    assert info.functions[0].name == "add(int a, int b)"


def test_100_known_c_macro_zephyr_test() -> None:
    """
    Ensure that Zephyr's function-like test macro is recognized.

    The reader recognizes the macro as a function with its full macro
    invocation as the display name.
    """

    input_string = b"""\
ZTEST_USER(semaphore, test_k_sem_correct_count_limit)
{
  // Some code here...
}
"""
    reader = SourceFileTraceabilityReader_C()

    info: SourceFileTraceabilityInfo = reader.read(
        input_string, file_path="foo.cpp"
    )

    assert isinstance(info, SourceFileTraceabilityInfo)
    assert len(info.markers) == 0
    assert len(info.functions) == 1
    assert len(info.source_nodes) == 0

    assert (
        info.functions[0].name
        == "ZTEST_USER(semaphore, test_k_sem_correct_count_limit)"
    )
    assert (
        info.functions[0].display_name
        == "ZTEST_USER(semaphore, test_k_sem_correct_count_limit)"
    )


def test_101_known_c_macro_zephyr_test_with_comment() -> None:
    """
    Ensure that Zephyr's function-like test macro is recognized.

    The reader recognizes the macro as a function with its full macro
    invocation as the display name.
    """

    input_string = b"""\
/*
 * Copyright (c) 2016, 2020 Intel Corporation
 *
 * SPDX-License-Identifier: Apache-2.0
 */


/**
 * @brief Test the max value a semaphore can be given and taken
 * @details
 * - Reset an initialized semaphore's count to zero.
 * - Give the semaphore by a thread and verify the semaphore's count is
 *   as expected.
 * - Verify the max count a semaphore can reach.
 * - Take the semaphore by a thread and verify the semaphore's count is
 *   as expected.
 * - Verify the max times a semaphore can be taken.
 * @ingroup kernel_semaphore_tests
 * @see k_sem_count_get(), k_sem_give()
 */
ZTEST_USER(semaphore, test_k_sem_correct_count_limit)
{

	/* reset an initialized semaphore's count to zero */
	k_sem_reset(&simple_sem);
	expect_k_sem_count_get(&simple_sem, 0U, "k_sem_reset failed: %u != %u");

	/* Give the semaphore by a thread and verify the semaphore's
	 * count is as expected
	 */
	for (int i = 1; i <= SEM_MAX_VAL; i++) {
		k_sem_give(&simple_sem);
		expect_k_sem_count_get_nomsg(&simple_sem, i);
	}

	/* Verify the max count a semaphore can reach
	 * continue to run k_sem_give,
	 * the count of simple_sem will not increase anymore
	 */
	for (int i = 0; i < 5; i++) {
		k_sem_give(&simple_sem);
		expect_k_sem_count_get_nomsg(&simple_sem, SEM_MAX_VAL);
	}

	/* Take the semaphore by a thread and verify the semaphore's
	 * count is as expected
	 */
	for (int i = SEM_MAX_VAL - 1; i >= 0; i--) {
		expect_k_sem_take_nomsg(&simple_sem, K_NO_WAIT, 0);
		expect_k_sem_count_get_nomsg(&simple_sem, i);
	}

	/* Verify the max times a semaphore can be taken
	 * continue to run k_sem_take, simple_sem can not be taken and
	 * it's count will be zero
	 */
	for (int i = 0; i < 5; i++) {
		expect_k_sem_take_nomsg(&simple_sem, K_NO_WAIT, -EBUSY);

		expect_k_sem_count_get_nomsg(&simple_sem, 0U);
	}
}
"""
    reader = SourceFileTraceabilityReader_C()

    info: SourceFileTraceabilityInfo = reader.read(
        input_string, file_path="foo.cpp"
    )

    assert isinstance(info, SourceFileTraceabilityInfo)
    assert len(info.markers) == 0
    assert len(info.functions) == 1
    assert len(info.source_nodes) == 1

    assert (
        info.functions[0].name
        == "ZTEST_USER(semaphore, test_k_sem_correct_count_limit)"
    )
    assert (
        info.functions[0].display_name
        == "ZTEST_USER(semaphore, test_k_sem_correct_count_limit)"
    )


def test_102_known_c_macro_linux_syscall_define() -> None:
    input_string = b"""\
SYSCALL_DEFINE2(clock_gettime, const clockid_t, which_clock,
                struct __kernel_timespec __user *, tp)
{
    // ...
    return error;
}
"""
    reader = SourceFileTraceabilityReader_C()

    info: SourceFileTraceabilityInfo = reader.read(
        input_string, file_path="foo.cpp"
    )

    assert isinstance(info, SourceFileTraceabilityInfo)
    assert len(info.markers) == 0
    assert len(info.functions) == 1
    assert len(info.source_nodes) == 0

    expected_function_name = (
        "SYSCALL_DEFINE2(clock_gettime, "
        "const clockid_t, which_clock, struct __kernel_timespec __user *, tp"
        ")"
    )

    assert info.functions[0].name == expected_function_name
    assert info.functions[0].display_name == expected_function_name


def test_103_error_recovery_linux_define_per_cpu_macro() -> None:
    """
    Ensure that the C reader recovers from a DEFINE_PER_CPU macro.

    Ensure this snippet derived from Linux kernel/softirq.c doesn't drive the
    C reader into NotImplementedError. DEFINE_PER_CPU expectedly confuses the
    parser. The rest of the snippet is special context that triggered undefined
    behavior manifesting as NotImplemented error in StrictDoc <= 0.22.0a1.
    """
    input_string = b"""\
static DEFINE_PER_CPU(struct softirq_ctrl, softirq_ctrl) = {
\t.lock\t= INIT_LOCAL_LOCK(softirq_ctrl.lock),
};

struct lockdep_map bh_lock_map = {
\t.name\t\t\t= "local_bh",
};

static void handle_softirqs()
{
\tfoo("\\n", bar());
\tif (pending) { }
}
"""

    reader = SourceFileTraceabilityReader_C()

    info: SourceFileTraceabilityInfo = reader.read(
        input_string, file_path="foo.c"
    )

    assert isinstance(info, SourceFileTraceabilityInfo)
    assert len(info.markers) == 0
    assert len(info.functions) == 1
    assert len(info.source_nodes) == 0

    assert info.functions[0].name == "handle_softirqs()"
    assert info.functions[0].display_name == "handle_softirqs"


def test_104_function_with_pointer_return_type() -> None:
    """
    Ensure that functions with pointer return types are detected.

    https://github.com/strictdoc-project/strictdoc/issues/3119
    """

    input_string = b"""\
SomeType *some_function(void)
{
    return NULL;
}

SomeType **some_function_double_pointer(void)
{
    return NULL;
}

SomeType *some_function_declaration(void);
"""

    reader = SourceFileTraceabilityReader_C()

    info: SourceFileTraceabilityInfo = reader.read(
        input_string, file_path="foo.c"
    )

    assert isinstance(info, SourceFileTraceabilityInfo)
    assert len(info.functions) == 3

    assert info.functions[0].display_name == "some_function"
    assert info.functions[1].display_name == "some_function_double_pointer"
    assert info.functions[2].display_name == "some_function_declaration"


def test_105_function_with_attribute_macro_prefix() -> None:
    """
    Ensure that the reader detects functions with a macro prefix.

    The macro prefix is attribute-like, for example "MY_ATTR void g(void)".

    https://github.com/strictdoc-project/strictdoc/issues/3239
    """

    input_string = b"""\
#define MY_ATTR
/** @relation(REQ-A, scope=function) */
int f(int a) { return a; }
/** @relation(REQ-B, scope=function) */
MY_ATTR void g(void) { }
/** @relation(REQ-C, scope=function) */
static MY_ATTR void h(void) { }
/** @relation(REQ-D, scope=function) */
MY_ATTR const uint8_t * k(void) { return 0; }
"""

    reader = SourceFileTraceabilityReader_C()

    for file_path_ in ("foo.c", "foo.cpp"):
        info: SourceFileTraceabilityInfo = reader.read(
            input_string, file_path=file_path_
        )

        assert isinstance(info, SourceFileTraceabilityInfo)
        assert [marker_.reqs for marker_ in info.markers] == [
            ["REQ-A"],
            ["REQ-B"],
            ["REQ-C"],
            ["REQ-D"],
        ]
        assert [function_.display_name for function_ in info.functions] == [
            "f",
            "g",
            "h",
            "k",
        ]
        assert info.markers[1].ng_range_line_begin == 4
        assert info.markers[1].ng_range_line_end == 5


def test_106_function_with_misparsed_macro_prefix() -> None:
    """
    Ensure that the reader detects functions after misparsed macros.

    Tree-sitter can put the macros before a function into separate sibling
    nodes.

    https://github.com/strictdoc-project/strictdoc/issues/3239
    """

    input_string = b"""\
/** @relation(REQ-A, scope=function) */
MY_ATTR struct foo a(void) { }
/** @relation(REQ-B, scope=function) */
A1 A2 void b(void) { }
/** @relation(REQ-C, scope=function) */
A1 A2 A3 void c(void) { }
/** @relation(REQ-D, scope=function) */
MY_ATTR(".text") void d(void) { }
/** @relation(REQ-E, scope=function) */
MY_ATTR(".text")
void e(void) { }
/** @relation(REQ-F, scope=function) */
A1 A2 void f(void);
"""

    reader = SourceFileTraceabilityReader_C()

    info: SourceFileTraceabilityInfo = reader.read(
        input_string, file_path="foo.c"
    )

    assert isinstance(info, SourceFileTraceabilityInfo)
    assert [marker_.reqs for marker_ in info.markers] == [
        ["REQ-A"],
        ["REQ-B"],
        ["REQ-C"],
        ["REQ-D"],
        ["REQ-E"],
        ["REQ-F"],
    ]
    assert [
        (function_.display_name, function_.line_begin, function_.line_end)
        for function_ in info.functions
    ] == [
        ("a", 1, 2),
        ("b", 3, 4),
        ("c", 5, 6),
        ("d", 7, 8),
        ("e", 9, 11),
        ("f", 12, 13),
    ]

    # The function code includes the macro prefix.
    function_e = info.functions[4]
    assert function_e.code_byte_range is not None
    assert (
        input_string[
            function_e.code_byte_range.start : function_e.code_byte_range.end
        ]
        == b'MY_ATTR(".text")\nvoid e(void) { }'
    )


def test_107_warning_for_scope_function_marker_without_function(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """
    Ensure that the reader warns about a function marker without a function.

    The marker is a scope=function marker.

    The C++ grammar cannot recover from 'static MY_ATTR(".text")': it reads
    the rest of the line as an unterminated string, so no function node exists.

    https://github.com/strictdoc-project/strictdoc/issues/3239
    """

    input_string = b"""\
/** @relation(REQ-A, scope=function) */
static MY_ATTR(".text") void a(void) { }
"""

    reader = SourceFileTraceabilityReader_C()

    info: SourceFileTraceabilityInfo = reader.read(
        input_string, file_path="foo.cpp"
    )

    assert isinstance(info, SourceFileTraceabilityInfo)
    assert len(info.markers) == 0
    assert capsys.readouterr().out == (
        "warning: C/C++ source reader: foo.cpp:1: "
        "skipping a scope=function marker for REQ-A: "
        "no function found directly below the comment.\n"
    )


def test_108_no_warning_for_scope_function_marker_with_function(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """
    Ensure that the reader prints no warning for valid function markers.

    Each scope=function marker has a function definition or declaration
    below it.
    """

    input_string = b"""\
/** @relation(REQ-A, scope=function) */
void a(void) { }

/** @relation(REQ-B, scope=function) */
void b(void);
"""

    reader = SourceFileTraceabilityReader_C()

    info: SourceFileTraceabilityInfo = reader.read(
        input_string, file_path="foo.c"
    )

    assert isinstance(info, SourceFileTraceabilityInfo)
    assert len(info.markers) == 2
    assert capsys.readouterr().out == ""
