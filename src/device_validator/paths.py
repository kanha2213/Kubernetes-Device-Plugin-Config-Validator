"""Field paths: tuples inside the program, readable text on screen.

Inside the program a path is a tuple, for example ("spec", "devices", 0, "name").
On screen the same path is shown as the text  spec.devices[0].name

Why a tuple and not just the text? Kubernetes keys often contain dots, like
"intel.com/gpu". The text "labels.intel.com/gpu" would be ambiguous (is it one
key or three?), but the tuple ("labels", "intel.com/gpu") is exact.
"""

import json
import string

# Characters allowed in a key that can be written after a dot (spec.max_count).
FIRST_CHARS = string.ascii_letters + "_"
NAME_CHARS = string.ascii_letters + string.digits + "_-"


class Wildcard:
    """In a rule's target, * means "any key" or "any list index"."""

    def __repr__(self):
        return "*"


# One shared wildcard object. It is a special object, not the text "*", so a
# real key that happens to be named "*" is never mistaken for the wildcard.
WILDCARD = Wildcard()


def is_simple_key(key: str) -> bool:
    """True for keys such as "spec" or "max_count" that can follow a dot."""
    if key == "" or key[0] not in FIRST_CHARS:
        return False
    for char in key:
        if char not in NAME_CHARS:
            return False
    return True


def format_path(path: tuple) -> str:
    """Turn ("spec", "devices", 0) into the text spec.devices[0].

    Keys that are not simple names are quoted: labels["intel.com/gpu"].
    The empty path (the top of the document) is shown as (root).
    """
    if not path:
        return "(root)"
    text = ""
    for part in path:
        if part is WILDCARD:
            text += "[*]"
        elif isinstance(part, int):
            text += f"[{part}]"
        elif is_simple_key(part):
            if text:
                text += "."
            text += part
        else:
            # json.dumps adds the quotes and escapes odd characters, so a strange
            # key cannot mess up the terminal output.
            text += "[" + json.dumps(part, ensure_ascii=False) + "]"
    return text


def parse_pattern(text: str) -> tuple:
    """Turn a rule target such as "spec.devices[*].memory.limit" into a tuple.

    This is the opposite of format_path. It reads the text from left to right,
    one piece at a time:
        name     a key, written after a dot (except at the very start)
        *        any key
        [3]      a list index
        [*]      any list index
        ["a.b"]  a key with unusual characters, in quotes
    Anything else raises ValueError.
    """
    if text in ("", "(root)"):
        return ()

    def bad():
        return ValueError(f"invalid path pattern: {text!r}")

    parts = []
    i = 0
    while i < len(text):
        if text.startswith('["', i):
            # A quoted key: ["intel.com/gpu"]
            end = text.find('"]', i + 2)
            if end == -1:
                raise bad()
            try:
                parts.append(json.loads(text[i + 1:end + 1]))  # removes the quotes
            except ValueError:
                raise bad()
            i = end + 2

        elif text[i] == "[":
            # A list index: [3] or [*]
            end = text.find("]", i)
            if end == -1:
                raise bad()
            inside = text[i + 1:end]
            if inside == "*":
                parts.append(WILDCARD)
            elif inside.isdigit():
                parts.append(int(inside))
            else:
                raise bad()
            i = end + 1

        else:
            # A name. Every name except the first must come after a dot.
            if parts:
                if text[i] != ".":
                    raise bad()
                i += 1
            start = i
            while i < len(text) and (text[i] in NAME_CHARS or text[i] == "*"):
                i += 1
            name = text[start:i]
            if name == "*":
                parts.append(WILDCARD)
            elif is_simple_key(name):
                parts.append(name)
            else:
                raise bad()

    return tuple(parts)


def matches(pattern: tuple, path: tuple) -> bool:
    """True if the path fits the pattern, comparing one part at a time.

    matches(("spec", "devices", WILDCARD), ("spec", "devices", 0))  ->  True
    """
    if len(pattern) != len(path):
        return False
    for want, have in zip(pattern, path):
        if want is WILDCARD:
            continue
        # Compare types too, so the list index 0 never matches the key "0".
        if type(want) is not type(have) or want != have:
            return False
    return True
