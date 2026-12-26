"""Domain exception classes and FastAPI exception handlers."""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse


class MoodAIError(Exception):
    """Base exception for MoodAI domain errors."""

    def __init__(self, message: str, code: str = "moodai_error", status_code: int = 500):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code


class ConfigurationError(MoodAIError):
    """Raised when a required AI provider API key or dependency is missing."""

    def __init__(self, message: str, code: str = "configuration_error"):
        super().__init__(message, code=code, status_code=status.HTTP_503_SERVICE_UNAVAILABLE)


class NotFoundError(MoodAIError):
    """Raised when a requested resource does not exist."""

    def __init__(self, message: str, code: str = "not_found"):
        super().__init__(message, code=code, status_code=status.HTTP_404_NOT_FOUND)


class AudioProcessingError(MoodAIError):
    """Raised when incoming audio cannot be decoded or processed."""

    def __init__(self, message: str, code: str = "audio_processing_error"):
        super().__init__(message, code=code, status_code=status.HTTP_422_UNPROCESSABLE_ENTITY)


class ProviderError(MoodAIError):
    """Raised when an external AI provider returns an error."""

    def __init__(self, message: str, code: str = "provider_error", status_code: int = 502):
        super().__init__(message, code=code, status_code=status_code)


def register_exception_handlers(app: FastAPI) -> None:
    """Attach structured JSON exception handlers to the FastAPI app."""

    @app.exception_handler(MoodAIError)
    async def moodai_error_handler(_request: Request, exc: MoodAIError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                }
            },
        )
