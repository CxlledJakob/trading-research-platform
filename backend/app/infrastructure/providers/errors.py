"""Provider failures.

Messages must not contain credentials. Callers redact secrets before raising.
"""


class ProviderError(Exception):
    """Raised when a provider response cannot become a bar series."""
