import json
import re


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

    # Scan for the first position that starts a valid JSON value. This handles
    # prose around the payload and avoids matching nested arrays inside an object.
    decoder = json.JSONDecoder()
    for i, ch in enumerate(text):
        if ch in "[{":
            try:
                value, _ = decoder.raw_decode(text, i)
                return value
            except json.JSONDecodeError:
                continue

    return None
