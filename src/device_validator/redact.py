"""Decide what a finding is allowed to show for a value, and hide secrets.

The engine calls summarize() at the moment it creates a finding. So a secret
is never stored inside a finding, and no report can ever print it.
"""

from typing import Any

REDACTED = "***REDACTED***"
MAX_SHOWN = 60  # longer text is cut short

# If any word of any key on the path is one of these, the value is hidden.
SENSITIVE_WORDS = {
    "password", "passwd", "pwd", "secret", "token", "key", "apikey",
    "credential", "credentials", "cert", "certificate", "privatekey",
}

# Characters used by long random tokens (base64 and hex).
TOKEN_CHARS = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/_=-")


def key_words(key: str) -> list[str]:
    """Split a key into lowercase words.

    "apiKey" -> ["api", "key"]      a capital letter after a small one starts a new word
    "API_KEY" -> ["api", "key"]     anything that is not a letter separates words
    "SSLCert" -> ["ssl", "cert"]    the last capital before small letters starts a new word
    """
    words = []
    current = ""
    for char in key:
        if not char.isalpha():
            if current:
                words.append(current)
            current = ""
        elif char.isupper() and current and current[-1].islower():
            words.append(current)
            current = char
        elif char.islower() and len(current) > 1 and current.isupper():
            words.append(current[:-1])
            current = current[-1] + char
        else:
            current += char
    if current:
        words.append(current)
    return [word.lower() for word in words]


def is_sensitive_path(path: tuple) -> bool:
    """True if any key on the path names something secret.

    Keys are compared word by word, so "apiKey" is sensitive, but "keyboard"
    and "monkey" are not (they only contain the letters k-e-y).
    """
    for part in path:
        if isinstance(part, str):
            for word in key_words(part):
                if word in SENSITIVE_WORDS:
                    return True
    return False


def looks_secret(value: Any) -> bool:
    """True if the value itself looks like a secret, whatever its key is called."""
    if not isinstance(value, str):
        return False
    text = value.strip()
    if "-----BEGIN " in text:                      # a private key or certificate (PEM)
        return True
    words = text.split()
    if len(words) >= 2 and words[0].lower() == "bearer":   # an HTTP login token
        return True
    if len(text) >= 32 and all(char in TOKEN_CHARS for char in text):   # a long random token
        return True
    return False


def summarize(path: tuple, value: Any) -> str:
    """The text a finding may show for this value."""
    if is_sensitive_path(path) or looks_secret(value):
        return REDACTED
    # Never print what is inside a mapping or list: it could hold secrets.
    if isinstance(value, dict):
        return f"mapping with {len(value)} key{'' if len(value) == 1 else 's'}"
    if isinstance(value, list):
        return f"list of {len(value)} item{'' if len(value) == 1 else 's'}"
    if isinstance(value, str) and len(value) > MAX_SHOWN:
        return repr(value[:MAX_SHOWN]) + "…"
    # repr() adds quotes to text and escapes control characters, so a value
    # cannot change the terminal's colours.
    return repr(value)
