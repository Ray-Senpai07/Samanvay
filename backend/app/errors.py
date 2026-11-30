class ServiceError(Exception):
    """Raised by service code; main.py turns it into an HTTP error response."""

    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail
