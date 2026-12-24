"""A stand-in agent so you can try `factrelay run` with no model. Replace it with yours."""


def handoff(source: str) -> str:
    """Passes the source through untouched, so every fact is kept."""
    return source
