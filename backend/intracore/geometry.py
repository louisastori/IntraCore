"""Références vers les objets impliqués dans une erreur de placement."""

from typing import Literal

from pydantic import BaseModel, ConfigDict

from intracore.domain import Identifier

type GeometryKind = Literal["zone", "bay", "aisle"]


class GeometryReference(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: GeometryKind
    id: Identifier


class PlacementError(ValueError):
    def __init__(self, message: str, *references: GeometryReference) -> None:
        super().__init__(message)
        self.references = references
