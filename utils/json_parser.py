import json
import re


def _quote_ends_string(text: str, i: int) -> bool:
    """Whether the quote at index i closes the current JSON string."""
    n = len(text)
    j = i + 1
    while j < n and text[j].isspace():
        j += 1
    if j >= n:
        return True
    c = text[j]
    if c in "}]:":
        return True
    if c != ",":
        return False
    k = j + 1
    while k < n and text[k].isspace():
        k += 1
    if k >= n:
        return True
    c2 = text[k]
    if c2 in "}]{[":
        return True
    if c2 == '"':
        m = k + 1
        esc = False
        while m < n:
            cm = text[m]
            if esc:
                esc = False
                m += 1
                continue
            if cm == "\\":
                esc = True
                m += 1
                continue
            if cm == '"':
                break
            if cm in "\n\r":
                return False
            m += 1
        if m >= n:
            return False
        q = m + 1
        while q < n and text[q].isspace():
            q += 1
        return q < n and text[q] == ":"
    return False


def _repair_loose_json(text: str) -> str:
    """Best-effort repair of common LLM JSON slips (inner quotes, control chars,
    trailing commas, truncated tail)."""
    out = []
    in_str = False
    esc = False
    for i, ch in enumerate(text):
        if in_str:
            if esc:
                out.append(ch)
                esc = False
                continue
            if ch == "\\":
                out.append(ch)
                esc = True
                continue
            if ch == '"':
                if _quote_ends_string(text, i):
                    in_str = False
                    out.append(ch)
                else:
                    out.append('\\"')
                continue
            if ch == "\n":
                out.append("\\n")
                continue
            if ch == "\r":
                out.append("\\r")
                continue
            if ch == "\t":
                out.append("\\t")
                continue
            out.append(ch)
        else:
            if ch == '"':
                in_str = True
            out.append(ch)
    if in_str:
        out.append('"')
    s = "".join(out)
    # Drop trailing commas outside strings.
    cleaned = []
    in_str = False
    esc = False
    n = len(s)
    for i, ch in enumerate(s):
        if in_str:
            cleaned.append(ch)
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
            cleaned.append(ch)
            continue
        if ch == ",":
            j = i + 1
            while j < n and s[j].isspace():
                j += 1
            if j < n and s[j] in "}]":
                continue
        cleaned.append(ch)
    s = "".join(cleaned)
    # Close containers left open by a truncated reply.
    stack = []
    in_str = False
    esc = False
    for ch in s:
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
            continue
        if ch in "{[":
            stack.append(ch)
        elif ch == "}" and stack and stack[-1] == "{":
            stack.pop()
        elif ch == "]" and stack and stack[-1] == "[":
            stack.pop()
    while stack:
        open_ch = stack.pop()
        s = re.sub(r",\s*$", "", s)
        s = re.sub(r":\s*$", "", s)
        s += "}" if open_ch == "{" else "]"
    return s


def _decode_first(text: str):
    decoder = json.JSONDecoder()
    for i, ch in enumerate(text):
        if ch in "[{":
            try:
                value, _ = decoder.raw_decode(text, i)
                return value
            except json.JSONDecodeError:
                continue
    return None


def extract_json(text: str):
    """Extract the first valid JSON array or object from LLM response text."""
    if not isinstance(text, str):
        return text

    # Remove markdown code fences
    text = re.sub(r"```json\s*", "", text)
    text = re.sub(r"```\s*", "", text)

    # Try direct parse first
    stripped = text.strip()
    if stripped.startswith(("[", "{")):
        try:
            return json.loads(stripped)
        except json.JSONDecodeError:
            pass

    # Retry after repairing common LLM JSON slips. Do this before scanning for
    # nested valid values, otherwise an inner object of a malformed top-level
    # payload (e.g. unescaped quotes in a description) would be returned alone.
    repaired = _repair_loose_json(text)
    if repaired.strip().startswith(("[", "{")):
        try:
            return json.loads(repaired.strip())
        except json.JSONDecodeError:
            pass
    value = _decode_first(repaired)
    if value is not None:
        return value

    # Scan original text for the first valid JSON value (prose around payload).
    return _decode_first(text)
