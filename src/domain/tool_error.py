"""What a public tool raises when the visitor has to change something. field names the input."""


class ToolError(ValueError):
    def __init__(self, message: str, field: str = "body", code: str = "VALIDATION_ERROR") -> None:
        super().__init__(message)
        self.message, self.field, self.code = message, field, code
