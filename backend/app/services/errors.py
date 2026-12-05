class ServiceError(Exception):
    """A refusal or failure with a message that is safe to show to the citizen."""

    def __init__(self, message: str, code: str = "refused", status: int = 409):
        super().__init__(message)
        self.message, self.code, self.status = message, code, status
