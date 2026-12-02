"""Profils de véhicules et provenance de leurs caractéristiques."""

from http import HTTPStatus
from pathlib import Path
from typing import Annotated, Literal, Self

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, StrictBool, model_validator

from intracore.domain import DisplayName, Identifier, VehicleCategory

Positive = Annotated[float, Field(strict=True, gt=0, allow_inf_nan=False)]
NonNegative = Annotated[float, Field(strict=True, ge=0, allow_inf_nan=False)]
PageNumber = Annotated[int, Field(strict=True, gt=0)]


class _CatalogModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class SpecSource(_CatalogModel):
    id: Identifier
    title: DisplayName
    revision: DisplayName
    url: HttpUrl
    pages: Annotated[tuple[PageNumber, ...], Field(min_length=1)]
    configuration: DisplayName


class Measurement(_CatalogModel):
    value: Positive
    source_id: Identifier


class OffsetMeasurement(_CatalogModel):
    value: NonNegative
    source_id: Identifier


class NominalSpecification(_CatalogModel):
    length_m: Measurement | None = None
    width_m: Measurement | None = None
    wheelbase_m: Measurement | None = None
    turning_radius_m: Measurement | None = None
    front_overhang_m: OffsetMeasurement | None = None
    rear_overhang_m: OffsetMeasurement | None = None
    lift_height_m: Measurement | None = None
    capacity_kg: Measurement | None = None
    mass_kg: Measurement | None = None


class DrivingLimits(_CatalogModel):
    speed_m_s: Measurement | None = None
    turning_radius_m: Measurement | None = None


class VehicleProfile(_CatalogModel):
    id: Identifier
    aliases: tuple[Identifier, ...] = ()
    manufacturer: DisplayName
    designation: DisplayName
    variant: DisplayName
    role: VehicleCategory
    provisional: StrictBool
    sources: Annotated[tuple[SpecSource, ...], Field(min_length=1)]
    nominal: NominalSpecification = Field(default_factory=NominalSpecification)
    laden: DrivingLimits = Field(default_factory=DrivingLimits)
    unladen: DrivingLimits = Field(default_factory=DrivingLimits)

    @model_validator(mode="after")
    def sourced_measurements(self) -> Self:
        source_ids = {source.id for source in self.sources}
        if len(source_ids) != len(self.sources):
            raise ValueError("Les identifiants de source doivent être uniques.")
        for group in (self.nominal, self.laden, self.unladen):
            for name, measure in group:
                if measure is not None and measure.source_id not in source_ids:
                    raise ValueError(f"Source inconnue pour la mesure {name}.")
        return self


class VehicleCatalog(_CatalogModel):
    schema_version: Literal["1"]
    profiles: tuple[VehicleProfile, ...]

    @model_validator(mode="after")
    def unique_ids(self) -> Self:
        identifiers = [
            key for profile in self.profiles for key in (profile.id, *profile.aliases)
        ]
        if len(set(identifiers)) != len(identifiers):
            raise ValueError(
                "Les identifiants et alias des profils doivent être uniques."
            )
        return self

    def find(self, model_id: str) -> VehicleProfile | None:
        return next(
            (
                profile
                for profile in self.profiles
                if model_id == profile.id or model_id in profile.aliases
            ),
            None,
        )


class CatalogError(ValueError):
    """Les données de référence ou l’extension ne peuvent pas être chargées."""


class CatalogFiles:
    def __init__(self, base: Path, extension: Path) -> None:
        self.base = base
        self.extension = extension

    @classmethod
    def local(cls, site_file: Path, base: Path | None = None) -> Self:
        reference = (
            Path(__file__).resolve().parents[2]
            / "configuration/vehicles/jungheinrich/models-v1.json"
        )
        return cls(
            base if base is not None else reference,
            site_file.with_name("vehicle-models-v1.json"),
        )

    def load(self) -> VehicleCatalog:
        try:
            base = VehicleCatalog.model_validate_json(
                self.base.read_text(encoding="utf-8")
            )
            try:
                extension = self.extension.read_text(encoding="utf-8")
            except FileNotFoundError:
                return base
            local = VehicleCatalog.model_validate_json(extension)
            return VehicleCatalog(
                schema_version="1", profiles=(*base.profiles, *local.profiles)
            )
        except (OSError, ValueError) as error:
            raise CatalogError(str(error)) from error


def catalog_router(files: CatalogFiles) -> APIRouter:
    router = APIRouter(prefix="/api/v1/vehicle-models")

    def read_catalog() -> VehicleCatalog:
        try:
            return files.load()
        except CatalogError as error:
            raise HTTPException(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                "Le catalogue des chariots est illisible ou contient des données invalides.",
            ) from error

    @router.get("", response_model_exclude_none=True)
    async def list_models() -> VehicleCatalog:
        return read_catalog()

    @router.get("/{model_id}", response_model_exclude_none=True)
    async def get_model(model_id: str) -> VehicleProfile:
        profile = read_catalog().find(model_id)
        if profile is None:
            raise HTTPException(HTTPStatus.NOT_FOUND, "Fiche du chariot indisponible.")
        return profile

    return router
