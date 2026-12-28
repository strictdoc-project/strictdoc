import re
from typing import List, Optional

REGEX_NAME_CHARACTERS = r"A-Za-z0-9-_\.() "
REGEX_NAME_PART = rf"[{REGEX_NAME_CHARACTERS}]*"
REGEX_FILENAME = rf"{REGEX_NAME_PART}"
REGEX_FOLDER = rf"{REGEX_NAME_PART}"

REGEX_WILDCARD = REGEX_FILENAME
# "**" matches any sequence of name characters and "/" separators, also an
# empty one. The regex is one character class on purpose. The earlier form
# with nested groups, "(sep)?(name)?((sep)(name))*(sep)?", matched the same
# paths, but it was slow: before the regex engine rejected a path, it tried
# many ways to split the path into names and separators. Most paths match no
# exclude mask, so every mask runs on almost every path. A mask with a leading
# "**", or without a leading "/", took about 90 times longer than other masks.
REGEX_DOUBLE_WILDCARD = rf"[{REGEX_NAME_CHARACTERS}/]*"

REGEX_MASK_VALIDATION = rf"[^(\\|\/)]{REGEX_DOUBLE_WILDCARD}"

DISALLOWED_CHARACTERS = ("..", "{", "}", "?", "+", "!")

# "~"" comes from Windows.
ALLOWED_FIRST_CHARACTERS = ("*", "/", ".", "_", "~", "\\")


def validate_mask(mask: str) -> None:
    if mask == "":
        msg = "Path mask must not be empty."
        raise SyntaxError(msg)

    if not mask[0].isalnum() and mask[0] not in ALLOWED_FIRST_CHARACTERS:
        msg = (
            "Path mask must start with an alphanumeric character or one of "
            f"these characters: {ALLOWED_FIRST_CHARACTERS}. Provided mask: '{mask}'."
        )
        raise SyntaxError(msg)

    if "//" in mask or "\\\\" in mask:
        msg = "Path mask must not contain double slashes."
        raise SyntaxError(msg)

    if "***" in mask:
        msg = "Invalid wildcard: '***'."
        raise SyntaxError(msg)

    for regex_symbol in DISALLOWED_CHARACTERS:
        if regex_symbol in mask:
            msg = (
                f"Path mask must not contain any of the special characters: "
                f"{DISALLOWED_CHARACTERS}."
            )
            raise SyntaxError(msg)


def compile_regex_mask(path_mask: str) -> str:
    regex_mask = path_mask
    # $ can happen on Windows paths, escape it to not be mixed with $-endings.
    regex_mask = regex_mask.replace("$", r"\$")
    regex_mask = regex_mask.replace(".", "\\.")
    regex_mask = regex_mask.replace("**", "XXXX")
    regex_mask = regex_mask.replace("*", REGEX_WILDCARD)
    regex_mask = regex_mask.replace("XXXX", REGEX_DOUBLE_WILDCARD)
    return "^" + regex_mask + "$"


class PathFilter:
    """
    Match relative paths against path masks, for example "docs/**/*.sdoc".

    PathFilter works with POSIX paths: "/" is the only path separator, both in
    the "/" and in the "**" of a mask. A path with backslashes does not match,
    so a caller that can receive such a path converts it to a POSIX path first.
    """

    def __init__(
        self, filtered_paths: List[str], positive_or_negative: bool
    ) -> None:
        self.filtered_paths: List[str] = filtered_paths
        self.positive_or_negative: bool = positive_or_negative

        compiled_masks: List[re.Pattern[str]] = []
        for filtered_path_ in filtered_paths:
            filtered_path = filtered_path_

            validate_mask(filtered_path)

            filtered_path = filtered_path.replace("(", r"\(")
            filtered_path = filtered_path.replace(")", r"\)")

            if filtered_path.startswith("/"):
                filtered_path = filtered_path.lstrip("/")
            else:
                if not filtered_path.startswith("**"):
                    filtered_path = "(**/)?" + filtered_path

            if filtered_path.endswith("/"):
                filtered_path += "**"
            else:
                if not filtered_path.endswith("*"):
                    filtered_path += "(/**)?"

            regex = compile_regex_mask(filtered_path)
            compiled_masks.append(re.compile(regex))

        self.compiled_masks: List[re.Pattern[str]] = compiled_masks

        # All masks as one regex. match() runs on every found file and
        # folder, and most paths match no mask. One regex call that tries
        # each mask in C is faster than a Python loop over the masks.
        self.combined_mask: Optional[re.Pattern[str]] = (
            re.compile(
                "|".join(f"(?:{mask_.pattern})" for mask_ in compiled_masks)
            )
            if len(compiled_masks) > 0
            else None
        )

        # A path matches an anchored mask, for example "/docs/**.sdoc", only if
        # it starts with the text of the mask before its first wildcard, here
        # "docs/". may_match_inside() uses these prefixes to skip folders. A
        # mask that is not anchored, or that uses Windows separators, can
        # match in any folder, so then no folder is skipped (None).
        self.anchored_prefixes: Optional[List[str]] = None
        if len(filtered_paths) > 0 and all(
            path_.startswith("/") and "\\" not in path_
            for path_ in filtered_paths
        ):
            self.anchored_prefixes = [
                path_[1:].split("*", 1)[0] for path_ in filtered_paths
            ]

    def may_match_inside(self, folder_path: str) -> bool:
        """
        Return False only if no path inside the folder can match the filter.

        folder_path is a POSIX path relative to the root, with a trailing "/",
        for example "docs/" or "docs/subfolder/".
        """
        assert folder_path.endswith("/"), folder_path

        if self.anchored_prefixes is None:
            return True

        for prefix_ in self.anchored_prefixes:
            # The folder is on the way to the prefix, or inside it.
            if prefix_.startswith(folder_path) or folder_path.startswith(
                prefix_
            ):
                return True

        return False

    def match(self, found_path: str) -> bool:
        # If this is an empty positive filter, we want to match everything
        # positively. If this is an empty negative filter, we want to match
        # everything negatively.
        if self.combined_mask is None:
            return self.positive_or_negative

        return self.combined_mask.match(found_path) is not None

    def dump(self) -> str:
        return "\n".join(
            str(m_).replace("\\\\", "\\") for m_ in self.compiled_masks
        )
