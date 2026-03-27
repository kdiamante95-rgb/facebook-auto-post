import os
import random
import re
import unicodedata


def _fixed_tags_list() -> list[str]:
    fixed_raw = (os.getenv("FIXED_TAGS") or "").strip()
    if not fixed_raw:
        defaults = ["fagagna", "udine", "pordenone", "friuliveneziagiulia"]
        return [unicodedata.normalize("NFC", "#" + tag).casefold() for tag in defaults]

    parts = fixed_raw.replace(",", " ").split()
    normalized: list[str] = []
    seen_lower: set[str] = set()
    for part in parts:
        tag = part if part.startswith("#") else f"#{part}"
        lowered = unicodedata.normalize("NFC", tag).casefold()
        if lowered in seen_lower:
            continue
        normalized.append(lowered)
        seen_lower.add(lowered)
    return normalized


def _extract_hashtags(text: str) -> list[str]:
    return re.findall(r"#[\w]+", text, flags=re.UNICODE)


def _remove_hashtags(text: str) -> str:
    return re.sub(r"#[\w]+", "", text, flags=re.UNICODE).strip()


def shuffle_hashtags_text(text: str) -> str:
    fixed = _fixed_tags_list()
    base = _remove_hashtags(text)
    tags = _extract_hashtags(text)

    seen_lower: set[str] = set()
    fixed_set = set(fixed)
    variable_tags: list[str] = []
    for tag in tags:
        lowered = unicodedata.normalize("NFC", tag).casefold()
        if lowered in fixed_set or lowered in seen_lower:
            continue
        variable_tags.append(tag)
        seen_lower.add(lowered)

    random.shuffle(variable_tags)
    parts = [base]
    if variable_tags:
        parts.append(" ".join(variable_tags))
    if fixed:
        parts.append(" ".join(fixed))
    return "\n".join(part for part in parts if part).strip()