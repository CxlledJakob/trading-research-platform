"""Storage failures that are not domain-rule violations."""


class StorageError(Exception):
    """Raised when data cannot be stored or an existing file is inconsistent."""
