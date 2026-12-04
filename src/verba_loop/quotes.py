"""Checking that quotes produced by a model actually occur in the text they cite."""


def quote_in(quote: str, text: str) -> bool:
    """Whether a non-empty `quote` occurs in `text`, ignoring differences in whitespace."""
    quote = " ".join(quote.split())
    return bool(quote) and quote in " ".join(text.split())
