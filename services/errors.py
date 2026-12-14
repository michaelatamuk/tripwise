"""Domain errors mapped to HTTP/SSE error codes."""
from __future__ import annotations

from typing import Any


class TripWiseError(Exception):
    status_code = 400
    code = "bad_request"

    def __init__(self, message: str = "", *, code: str | None = None,
                 status_code: int | None = None, details: dict[str, Any] | None = None):
        super().__init__(message or self.code)
        self.message = message or self.code
        if code:
            self.code = code
        if status_code:
            self.status_code = status_code
        self.details = details or {}


class NotFoundError(TripWiseError):
    status_code = 404
    code = "not_found"


class StaleRevisionError(TripWiseError):
    status_code = 409
    code = "stale_revision"


class NothingToUndoError(TripWiseError):
    status_code = 409
    code = "nothing_to_undo"


class LockedConflictError(TripWiseError):
    status_code = 409
    code = "locked_conflict"


class PatchError(TripWiseError):
    status_code = 422
    code = "invalid_patch"
