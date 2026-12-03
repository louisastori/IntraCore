"""Création guidée et implantation fictive de départ."""

from dataclasses import dataclass
from hashlib import sha256
from http import HTTPStatus
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from intracore.aisle_configuration import AisleFiles
from intracore.aisles import (
    AisleDefinition,
    AisleNetwork,
    AislePlan,
    Point,
    build_network,
)
from intracore.domain import (
    DisplayName,
    Identifier,
    SiteDefinition,
    SiteDimensions,
    WarehouseSnapshot,
)
from intracore.geometry import PlacementError
from intracore.layout import LayoutElement, LayoutFiles, LayoutKind, SiteLayout
from intracore.rack_patterns import RackPatternFiles
from intracore.racks import RackParameters, RackPattern, calculate_racks
from intracore.site_management import SnapshotFile
from intracore.transport import SnapshotStore

MIN_LENGTH_M = 20.0
MIN_WIDTH_M = 8.0
MIN_HEIGHT_M = 3.0


class GuidedSiteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    creation_key: Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]{11,95}$")]
    name: DisplayName
    dimensions: SiteDimensions
    template: Literal["warehouse", "blank"]

    def site(self) -> SiteDefinition:
        key = sha256(self.creation_key.encode("ascii")).hexdigest()
        return SiteDefinition(
            id=f"site-{key[:24]}", name=self.name, dimensions=self.dimensions
        )


class GuidedSitePreview(BaseModel):
    site: SiteDefinition
    layout: SiteLayout
    racks: tuple[RackPattern, ...]
    aisles: AisleNetwork


class GuidedSiteResult(BaseModel):
    site_id: Identifier
    snapshot: WarehouseSnapshot


@dataclass(frozen=True)
class StarterPlan:
    layout: SiteLayout
    rack_settings: dict[str, RackParameters]
    aisles: AislePlan

    def preview(self, site: SiteDefinition) -> GuidedSitePreview:
        patterns = calculate_racks(site, self.layout, self.rack_settings)
        network = build_network(site, self.aisles, self.layout, patterns)
        return GuidedSitePreview(
            site=site, layout=self.layout, racks=patterns, aisles=network
        )


def _warehouse_plan(site: SiteDefinition) -> StarterPlan:
    dims = site.dimensions
    if (
        dims.length_m < MIN_LENGTH_M
        or dims.width_m < MIN_WIDTH_M
        or dims.height_m < MIN_HEIGHT_M
    ):
        raise HTTPException(
            HTTPStatus.CONFLICT,
            "Le plan type demande au moins 20 m de longueur, 8 m de largeur et 3 m de hauteur. "
            "Choisis Plan vierge pour garder tes dimensions.",
        )

    dock_length = dims.length_m * 0.1
    dispatch_start = dims.length_m - dock_length
    left_axis, right_axis = dock_length + 1.5, dispatch_start - 1.5
    storage_start, storage_end = left_axis + 1.3, right_axis - 1.3
    row_length = storage_end - storage_start
    bands = max(1, int(min(7, (dims.width_m - 1.9) / 4.1)))

    zones = [
        LayoutElement(
            id="reception",
            kind=LayoutKind.RECEIVING,
            x_m=0,
            y_m=1,
            length_m=dock_length,
            width_m=dims.width_m - 2,
        ),
        LayoutElement(
            id="expedition",
            kind=LayoutKind.DISPATCH,
            x_m=dispatch_start,
            y_m=1,
            length_m=dock_length,
            width_m=dims.width_m - 2,
        ),
        LayoutElement(
            id="filmage",
            kind=LayoutKind.WRAPPING,
            x_m=dispatch_start + 0.2,
            y_m=dims.width_m / 2 - 0.4,
            length_m=0.8,
            width_m=0.8,
        ),
    ]
    aisles = [
        AisleDefinition(
            id=identifier,
            kind="main",
            start=Point(x_m=x, y_m=1),
            end=Point(x_m=x, y_m=dims.width_m - 1),
            width_m=2,
        )
        for identifier, x in (
            ("axe-reception", left_axis),
            ("axe-expedition", right_axis),
        )
    ]
    rack = RackParameters(
        orientation="x",
        rows=1,
        bays_per_row=int(min(100, row_length / 2.5)),
        bay_length_m=2.4,
        bay_depth_m=0.9,
        bay_gap_m=0.1,
        row_gap_m=0,
        offset_x_m=0,
        offset_y_m=0,
        level_heights_m=(0, 1.4, 2.8),
    )
    settings = {}
    for band in range(bands):
        base_y = round(1.1 + 4.1 * band, 3)
        band_num = band + 1
        bas_id = f"stock-{band_num}-bas"
        haut_id = f"stock-{band_num}-haut"
        zones.append(
            LayoutElement(
                id=bas_id,
                kind=LayoutKind.RACK_AREA,
                x_m=storage_start,
                y_m=base_y,
                length_m=row_length,
                width_m=0.9,
            )
        )
        zones.append(
            LayoutElement(
                id=haut_id,
                kind=LayoutKind.RACK_AREA,
                x_m=storage_start,
                y_m=round(base_y + 3.0, 3),
                length_m=row_length,
                width_m=0.9,
            )
        )
        aisles.append(
            AisleDefinition(
                id=f"allee-{band_num}",
                kind="internal",
                start=Point(x_m=left_axis + 1, y_m=round(base_y + 1.95, 3)),
                end=Point(x_m=right_axis - 1, y_m=round(base_y + 1.95, 3)),
                width_m=1.8,
            )
        )
        settings[bas_id] = rack
        settings[haut_id] = rack
    return StarterPlan(
        layout=SiteLayout(schema_version="1", site_id=site.id, elements=tuple(zones)),
        rack_settings=settings,
        aisles=AislePlan(schema_version="1", site_id=site.id, aisles=tuple(aisles)),
    )


def _prepare(request: GuidedSiteRequest) -> tuple[StarterPlan, GuidedSitePreview]:
    site = request.site()
    if request.template == "blank":
        plan = StarterPlan(
            layout=SiteLayout(schema_version="1", site_id=site.id, elements=()),
            rack_settings={},
            aisles=AislePlan(schema_version="1", site_id=site.id, aisles=()),
        )
    else:
        plan = _warehouse_plan(site)
    try:
        return plan, plan.preview(site)
    except PlacementError as error:
        raise HTTPException(HTTPStatus.CONFLICT, str(error)) from error


def guided_site_router(
    store: SnapshotStore,
    snapshots: SnapshotFile,
    layouts: LayoutFiles,
    racks: RackPatternFiles,
    aisles: AisleFiles,
) -> APIRouter:
    router = APIRouter(prefix="/api/v1/sites/guided")

    @router.post("/preview")
    async def preview(request: GuidedSiteRequest) -> GuidedSitePreview:
        return _prepare(request)[1]

    @router.post("", status_code=HTTPStatus.CREATED)
    async def create(request: GuidedSiteRequest) -> GuidedSiteResult:
        site = request.site()

        def append(current: WarehouseSnapshot) -> WarehouseSnapshot:
            previous = next(
                (entry for entry in current.sites if entry.id == site.id), None
            )
            if previous is not None:
                return current
            plan, _ = _prepare(request)
            updated = current.model_copy(update={"sites": (*current.sites, site)})
            try:
                # The snapshot is the publication point. A retry can overwrite the
                # geometry of an unpublished site using the same creation key.
                layouts.save(plan.layout)
                racks.save(site, plan.rack_settings)
                aisles.save(plan.aisles)
                snapshots.save(updated)
            except OSError as error:
                raise HTTPException(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    "Impossible d’enregistrer le site.",
                ) from error
            return updated

        return GuidedSiteResult(site_id=site.id, snapshot=await store.update(append))

    return router
