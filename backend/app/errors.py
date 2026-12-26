class AppError(Exception):
    """An error with a stable machine-readable code and a user-facing message."""

    def __init__(self, code: str, message: str, status_code: int = 400, headers: dict[str, str] | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.headers = headers

    def to_dict(self) -> dict:
        return {"code": self.code, "message": self.message}


class DocumentError(AppError):
    """Raised when a single uploaded file can't be turned into usable text.

    These never abort a batch: the pipeline reports them as per-file `error`
    events and carries on with the remaining files.
    """

    def __init__(self, code: str, message: str):
        super().__init__(code, message, status_code=422)


# Kept for backwards compatibility with code and tests written before DOCX support.
PDFParseError = DocumentError


class EngineUnavailableError(Exception):
    """The configured semantic engine could not be loaded (strict transformer mode)."""
