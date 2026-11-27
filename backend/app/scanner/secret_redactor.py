"""Redact before snippets, embedding documents, prompts, or trace payloads are stored."""

import re

KEY_NAME = r"[A-Za-z0-9_]*(?:password|passwd|secret|api[_-]?key|access[_-]?token|private[_-]?key)[A-Za-z0-9_]*"
ASSIGNMENT = re.compile(
    rf'''(?im)(\b(?:{KEY_NAME})\b["']?\s*[:=]\s*["'])([^"'\r\n]{{6,}})(["'])''')
TOKEN = re.compile(r"\b(?:AIza[\w-]{25,}|gh[pousr]_[\w]{20,}|sk-[\w-]{20,}|lsv2_[\w-]{16,}|AKIA[A-Z0-9]{16})\b")
USERINFO = re.compile(r"(\b[a-z][a-z0-9+.-]*://)([^\s/@:]+):([^\s/@]+)@", re.I)
UNQUOTED = re.compile(rf'''(?im)(\b(?:{KEY_NAME})\b\s*[:=]\s*)([^\s"'`,;#]{{6,}})''')
QUERY_SECRET = re.compile(r'''([?&](?:api[_-]?key|token|secret|password)=)([^&#\s"']+)''', re.I)
BEARER = re.compile(r"\bBearer\s+[A-Za-z0-9._-]{12,}", re.I)


def redact(text: str, *, unquoted: bool = False) -> tuple[str, bool]:
    found = bool(TOKEN.search(text))

    def assignment(match):
        nonlocal found
        value = match.group(2)
        if value.startswith(("${", "<", "os.getenv", "process.env")) or value.lower() in {"changeme", "placeholder", "your_api_key"}:
            return match.group(0)
        found = True
        return match.group(1) + "[REDACTED]" + match.group(3)

    def userinfo(match):
        nonlocal found
        if "${" in match.group(0):
            return match.group(0)
        found = True
        return match.group(1) + "[REDACTED]@"

    text = ASSIGNMENT.sub(assignment, text)
    def unquoted_value(match):
        nonlocal found
        if match[2].startswith(("${", "<", "os.getenv", "process.env", "str", "SecretStr", "None")) or match[2] == "[REDACTED]":
            return match[0]
        found = True
        return match[1] + "[REDACTED]"

    if unquoted:
        text = UNQUOTED.sub(unquoted_value, text)
    if QUERY_SECRET.search(text) or BEARER.search(text):
        found = True
    text = QUERY_SECRET.sub(r"\1[REDACTED]", text)
    text = BEARER.sub("Bearer [REDACTED]", text)
    text = TOKEN.sub("[REDACTED]", text)
    text = USERINFO.sub(userinfo, text)
    return text, found
