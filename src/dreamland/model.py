"""The base of dreamland's records, and of the errors that it expects."""

from pydantic import BaseModel, ConfigDict


class Model(BaseModel):
    """A record that nobody changes and that has no extra field."""

    model_config = ConfigDict(frozen=True, extra="forbid")


class KnownError(Exception):
    """An error whose text tells the user of the command all they need."""
