"""Modèles communs des sites et de la flotte."""

import json
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Identifier = Annotated[str, Field(strict=True, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")]
DisplayName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
PositiveMeters = Annotated[float, Field(strict=True, gt=0, allow_inf_nan=False)]
FiniteNumber = Annotated[float, Field(strict=True, allow_inf_nan=False)]
PositiveQuantity = Annotated[int, Field(gt=0, strict=True)]


class _DomainModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class SiteDimensions(_DomainModel):
    length_m: PositiveMeters
    width_m: PositiveMeters
    height_m: PositiveMeters


class SiteDefinition(_DomainModel):
    id: Identifier
    name: DisplayName
    dimensions: SiteDimensions


class VehicleCategory(StrEnum):
    CATEGORY_1B = "1B"
    CATEGORY_5 = "5"


class VehiclePose(_DomainModel):
    x_m: FiniteNumber
    y_m: FiniteNumber
    heading_rad: FiniteNumber


class VehicleState(_DomainModel):
    id: Identifier
    site_id: Identifier
    model_id: Identifier
    category: VehicleCategory
    pose: VehiclePose


class WarehouseSnapshot(_DomainModel):
    schema_version: Literal["1"]
    sites: tuple[SiteDefinition, ...]
    vehicles: tuple[VehicleState, ...]

    @model_validator(mode="after")
    def validate_references(self) -> Self:
        site_ids: set[str] = set()
        for site in self.sites:
            if site.id in site_ids:
                raise ValueError(f"duplicate site id: {site.id}")
            site_ids.add(site.id)

        vehicle_ids: set[str] = set()
        for vehicle in self.vehicles:
            if vehicle.id in vehicle_ids:
                raise ValueError(f"duplicate vehicle id: {vehicle.id}")
            if vehicle.site_id not in site_ids:
                raise ValueError(
                    f"unknown site for vehicle {vehicle.id}: {vehicle.site_id}"
                )
            vehicle_ids.add(vehicle.id)

        return self


def warehouse_snapshot_json_schema() -> dict[str, object]:
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "urn:intracore:warehouse-snapshot:1",
        **WarehouseSnapshot.model_json_schema(),
    }


if __name__ == "__main__":
    print(json.dumps(warehouse_snapshot_json_schema(), indent=2))
