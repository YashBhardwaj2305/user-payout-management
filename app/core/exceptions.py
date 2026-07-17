"""Custom application exceptions mapped to HTTP status codes.

Each exception accepts a ``detail`` string that is forwarded verbatim to the
JSON response body as ``{"detail": "..."}`` by the global handlers in
``app.main``.

Exception → HTTP status mapping
--------------------------------
NotFoundError            → 404 Not Found
ConflictError            → 409 Conflict
AppValidationError       → 422 Unprocessable Entity
InsufficientBalanceError → 400 Bad Request
WithdrawalCooldownError  → 429 Too Many Requests
"""


class NotFoundError(Exception):
    """Raised when a requested resource does not exist (HTTP 404)."""

    def __init__(self, detail: str = "Resource not found") -> None:
        self.detail = detail
        super().__init__(detail)


class ConflictError(Exception):
    """Raised when an operation conflicts with the current resource state (HTTP 409)."""

    def __init__(self, detail: str = "Conflict") -> None:
        self.detail = detail
        super().__init__(detail)


class AppValidationError(Exception):
    """Raised when business-rule validation fails (HTTP 422).

    Named ``AppValidationError`` to avoid clashing with Pydantic's own
    ``ValidationError``.
    """

    def __init__(self, detail: str = "Validation error") -> None:
        self.detail = detail
        super().__init__(detail)


class InsufficientBalanceError(Exception):
    """Raised when a withdrawal is attempted with a zero or negative balance (HTTP 400)."""

    def __init__(self, detail: str = "Insufficient balance") -> None:
        self.detail = detail
        super().__init__(detail)


class WithdrawalCooldownError(Exception):
    """Raised when a withdrawal is attempted within the 24-hour cooldown window (HTTP 429)."""

    def __init__(self, detail: str = "Withdrawal cooldown active") -> None:
        self.detail = detail
        super().__init__(detail)
