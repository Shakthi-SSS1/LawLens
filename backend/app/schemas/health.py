from pydantic import BaseModel


class HealthCheckResponse(BaseModel):
    """Response schema for the API health check endpoint."""

    status: str
    app_name: str
    version: str
    database: str
    ollama: str
    ollama_model: str
