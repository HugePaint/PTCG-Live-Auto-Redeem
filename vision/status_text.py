def classify_status_text(
    text: str,
    failed_hints: tuple[str, ...],
    duplicate_hints: tuple[str, ...],
) -> str | None:
    normalized = " ".join(text.lower().split())
    if not normalized:
        return None
    for hint in sorted(duplicate_hints, key=len, reverse=True):
        if hint.lower() in normalized:
            return "DUPLICATE"
    for hint in sorted(failed_hints, key=len, reverse=True):
        if hint.lower() in normalized:
            return "FAILED"
    return None
