class IngestError(Exception):
    """Base error for ingest domain failures."""


class IngestBusinessError(IngestError):
    """Business-rule validation error for ingest workflows."""


class IngestTechnicalError(IngestError):
    """Technical/integration failure in ingest workflows."""
