"""Préparation des sites de rejeu sur une copie d'un état de test."""

from argparse import ArgumentParser
from math import pi
from pathlib import Path
from shutil import copytree

from intracore.aisle_configuration import AisleFiles
from intracore.aisles import AislePlan
from intracore.digital_twin_demo import demo_scenario
from intracore.domain import (
    SiteDefinition,
    SiteDimensions,
    VehicleCategory,
    VehiclePose,
    VehicleState,
    WarehouseSnapshot,
)
from intracore.layout import (
    AccessSide,
    LayoutElement,
    LayoutFiles,
    LayoutKind,
    SiteLayout,
)
from intracore.pallet_inventory import PalletFiles
from intracore.product_catalog import ProductFiles
from intracore.rack_patterns import RackPatternFiles
from intracore.racks import RackParameters
from intracore.site_management import SnapshotFile
from intracore.store_orders import OrderFiles, SiteOrders
from intracore.traffic_scenarios import (
    TrafficScenario,
    TrafficScenarioFiles,
    TrafficScenarioList,
)

FLEET = "test-flotte-simultanee"
STOP = "test-arret-preventif"


def prepare_traffic_fixtures(repository: SnapshotFile) -> None:
    base = repository.load()
    fleet = SiteDefinition(
        id=FLEET,
        name="Test · Flotte simultanée",
        dimensions=SiteDimensions(length_m=52, width_m=32, height_m=5),
    )
    stop = SiteDefinition(
        id=STOP,
        name="Test · Arrêt avant collision",
        dimensions=SiteDimensions(length_m=50, width_m=28, height_m=5),
    )
    vehicles = tuple(
        VehicleState(
            id=identifier,
            site_id=site_id,
            model_id=f"model-{category.lower()}-demo",
            category=category,
            pose=VehiclePose(x_m=x, y_m=y, heading_rad=heading),
        )
        for site_id, identifier, category, x, y, heading in (
            (FLEET, "flotte-1b-a", VehicleCategory.CATEGORY_1B, 36.5, 27.5, pi / 2),
            (FLEET, "flotte-1b-b", VehicleCategory.CATEGORY_1B, 44.5, 27.5, pi / 2),
            (FLEET, "flotte-5-a", VehicleCategory.CATEGORY_5, 18.5, 27.5, pi / 2),
            (FLEET, "flotte-5-b", VehicleCategory.CATEGORY_5, 26.5, 27.5, pi / 2),
            (STOP, "arret-1b", VehicleCategory.CATEGORY_1B, 28.5, 16.55, pi / 2),
        )
    )
    fleet_racks = tuple(
        element
        for index in range(4)
        for element in (
            LayoutElement(
                id=f"racks-{index + 1}-bas",
                kind=LayoutKind.RACK_AREA,
                x_m=6.5,
                y_m=round(1.1 + 4.3 * index, 3),
                length_m=23.0,
                width_m=0.9,
            ),
            LayoutElement(
                id=f"racks-{index + 1}-haut",
                kind=LayoutKind.RACK_AREA,
                x_m=6.5,
                y_m=round(4.3 + 4.3 * index, 3),
                length_m=23.0,
                width_m=0.9,
            ),
        )
    )
    fleet_rec_lanes = tuple(
        LayoutElement(
            id=f"reception-{index}",
            kind=LayoutKind.DOCK_BAY,
            parent_id="recep",
            access_side=AccessSide.EAST,
            x_m=0.0,
            y_m=y,
            length_m=4.0,
            width_m=4.0,
        )
        for index, y in enumerate((1.0, 5.0, 9.0, 13.0, 17.0), 1)
    )
    fleet_exp_lanes = tuple(
        LayoutElement(
            id=f"depot-{letter}",
            kind=LayoutKind.DOCK_BAY,
            parent_id="exp",
            access_side=AccessSide.WEST,
            x_m=32.0,
            y_m=y,
            length_m=19.0,
            width_m=4.0,
        )
        for letter, y in zip("abcde", (17.0, 13.0, 9.0, 5.0, 1.0), strict=True)
    )
    fleet_charging = (
        LayoutElement(
            id="borne-recharge",
            kind=LayoutKind.CHARGING,
            x_m=14.0,
            y_m=23.5,
            length_m=36.0,
            width_m=7.5,
        ),
        *(
            LayoutElement(
                id=f"charge-{letter}",
                kind=LayoutKind.CHARGING_BAY,
                parent_id="borne-recharge",
                access_side=AccessSide.SOUTH,
                x_m=x,
                y_m=24.5,
                length_m=5.0,
                width_m=6.0,
            )
            for letter, x in (
                ("a", 42.0),
                ("b", 34.0),
                ("c", 24.0),
                ("d", 16.0),
            )
        ),
    )
    stop_racks = tuple(
        element
        for index in range(2)
        for element in (
            LayoutElement(
                id=f"racks-{index + 1}-bas",
                kind=LayoutKind.RACK_AREA,
                x_m=6.5,
                y_m=round(1.1 + 4.3 * index, 3),
                length_m=18.0,
                width_m=0.9,
            ),
            LayoutElement(
                id=f"racks-{index + 1}-haut",
                kind=LayoutKind.RACK_AREA,
                x_m=6.5,
                y_m=round(4.3 + 4.3 * index, 3),
                length_m=18.0,
                width_m=0.9,
            ),
        )
    )
    stop_rec_lanes = tuple(
        LayoutElement(
            id=f"reception-{index}",
            kind=LayoutKind.DOCK_BAY,
            parent_id="recep",
            access_side=AccessSide.EAST,
            x_m=0.0,
            y_m=y,
            length_m=4.0,
            width_m=3.0,
        )
        for index, y in enumerate((1.0, 4.0, 7.0, 10.0), 1)
    )
    stop_exp_lanes = tuple(
        LayoutElement(
            id=f"depot-{letter}",
            kind=LayoutKind.DOCK_BAY,
            parent_id="exp",
            access_side=AccessSide.WEST,
            x_m=29.0,
            y_m=y,
            length_m=19.0,
            width_m=3.0,
        )
        for letter, y in zip("abcd", (10.0, 7.0, 4.0, 1.0), strict=True)
    )
    stop_charging = (
        LayoutElement(
            id="borne-recharge",
            kind=LayoutKind.CHARGING,
            x_m=25.0,
            y_m=13.3,
            length_m=23.0,
            width_m=6.5,
        ),
        *(
            LayoutElement(
                id=f"charge-{letter}",
                kind=LayoutKind.CHARGING_BAY,
                parent_id="borne-recharge",
                access_side=AccessSide.SOUTH,
                x_m=x,
                y_m=13.8,
                length_m=5.0,
                width_m=5.5,
            )
            for letter, x in zip("ab", (26.0, 38.0), strict=True)
        ),
    )

    layout_files = LayoutFiles(repository.path)
    layout_files.save(
        SiteLayout(
            schema_version="1",
            site_id=FLEET,
            elements=(
                LayoutElement(
                    id="recep",
                    kind=LayoutKind.RECEIVING,
                    x_m=0,
                    y_m=1,
                    length_m=4,
                    width_m=20,
                ),
                LayoutElement(
                    id="exp",
                    kind=LayoutKind.DISPATCH,
                    x_m=32,
                    y_m=1,
                    length_m=19,
                    width_m=20,
                ),
                *fleet_racks,
                *fleet_rec_lanes,
                *fleet_exp_lanes,
                *fleet_charging,
            ),
        )
    )
    layout_files.save(
        SiteLayout(
            schema_version="1",
            site_id=STOP,
            elements=(
                LayoutElement(
                    id="recep",
                    kind=LayoutKind.RECEIVING,
                    x_m=0,
                    y_m=1,
                    length_m=4,
                    width_m=12,
                ),
                LayoutElement(
                    id="exp",
                    kind=LayoutKind.DISPATCH,
                    x_m=29,
                    y_m=1,
                    length_m=19,
                    width_m=12,
                ),
                LayoutElement(
                    id="barriere-avant",
                    kind=LayoutKind.OBSTACLE,
                    x_m=23.8,
                    y_m=6.45,
                    length_m=1,
                    width_m=2,
                ),
                *stop_racks,
                *stop_rec_lanes,
                *stop_exp_lanes,
                *stop_charging,
            ),
        )
    )
    rack_files = RackPatternFiles(repository.path)
    fleet_rack_params = RackParameters(
        orientation="x",
        rows=1,
        bays_per_row=9,
        bay_length_m=2.4,
        bay_depth_m=0.9,
        bay_gap_m=0.15,
        row_gap_m=0.0,
        offset_x_m=0.0,
        offset_y_m=0.0,
        level_heights_m=(0.0, 1.4, 2.8),
    )
    rack_files.save(fleet, {zone.id: fleet_rack_params for zone in fleet_racks})
    stop_rack_params = RackParameters(
        orientation="x",
        rows=1,
        bays_per_row=7,
        bay_length_m=2.4,
        bay_depth_m=0.9,
        bay_gap_m=0.15,
        row_gap_m=0.0,
        offset_x_m=0.0,
        offset_y_m=0.0,
        level_heights_m=(0.0, 1.4, 2.8),
    )
    rack_files.save(stop, {zone.id: stop_rack_params for zone in stop_racks})

    aisle_files = AisleFiles(repository.path)
    aisle_files.save(
        AislePlan.model_validate(
            {
                "schema_version": "1",
                "site_id": FLEET,
                "aisles": [
                    {
                        "id": identifier,
                        "kind": kind,
                        "start": {"x_m": x1, "y_m": y1},
                        "end": {"x_m": x2, "y_m": y2},
                        "width_m": 2.0,
                    }
                    for identifier, kind, x1, y1, x2, y2 in (
                        ("axe-reception", "main", 5, 1, 5, 21),
                        ("axe-expedition", "main", 31, 1, 31, 21),
                        ("couloir-1", "internal", 6, 3.15, 30, 3.15),
                        ("couloir-2", "internal", 6, 7.45, 30, 7.45),
                        ("couloir-3", "internal", 6, 11.75, 30, 11.75),
                        ("couloir-4", "internal", 6, 16.05, 30, 16.05),
                    )
                ],
            }
        )
    )
    aisle_files.save(
        AislePlan.model_validate(
            {
                "schema_version": "1",
                "site_id": STOP,
                "aisles": [
                    {
                        "id": identifier,
                        "kind": kind,
                        "start": {"x_m": x1, "y_m": y1},
                        "end": {"x_m": x2, "y_m": y2},
                        "width_m": 2.0,
                    }
                    for identifier, kind, x1, y1, x2, y2 in (
                        ("axe-reception", "main", 5, 1, 5, 13),
                        ("axe-expedition", "main", 28, 1, 28, 13),
                        ("couloir-1", "internal", 6, 3.15, 27, 3.15),
                        ("couloir-2-ouest", "internal", 6, 7.45, 23.7, 7.45),
                        ("couloir-2-est", "internal", 24.9, 7.45, 27, 7.45),
                    )
                ],
            }
        )
    )
    scenario_files = TrafficScenarioFiles(repository.path)
    scenario_files.save(
        TrafficScenarioList(
            site_id=FLEET,
            scenarios=(
                TrafficScenario(id="flotte", label="Flotte simultanée", max_ticks=48),
            ),
        )
    )
    scenario_files.save(
        TrafficScenarioList(
            site_id=STOP,
            scenarios=(
                TrafficScenario(
                    id="arret",
                    label="Arrêt avant collision",
                    max_ticks=48,
                    stop_on_refusal=True,
                ),
            ),
        )
    )
    repository.save(
        WarehouseSnapshot(
            schema_version="1",
            sites=(
                fleet,
                stop,
                *(site for site in base.sites if site.id not in {FLEET, STOP}),
            ),
            vehicles=(
                *vehicles,
                *(v for v in base.vehicles if v.site_id not in {FLEET, STOP}),
            ),
        )
    )


def prepare_maneuver_fixture(repository: SnapshotFile) -> None:
    scenario, _ = demo_scenario()
    site = scenario.site.model_copy(update={"name": "Test · Recharge et quais"})
    layout = scenario.layout
    if layout.outside_site(site) is not None or any(layout.conflicting_pairs()):
        raise ValueError("La géométrie du site de manœuvres est incohérente.")
    LayoutFiles(repository.path).save(layout)
    AisleFiles(repository.path).save(
        AislePlan(
            schema_version="1",
            site_id=site.id,
            aisles=tuple(aisle.definition for aisle in scenario.aisles.aisles),
        )
    )
    RackPatternFiles(repository.path).save(
        site, {pattern.zone_id: pattern.parameters for pattern in scenario.patterns}
    )
    PalletFiles(repository.path).save(scenario.inventory)
    orders = OrderFiles(repository.path)
    orders.add(SiteOrders(site_id=site.id), scenario.order)
    TrafficScenarioFiles(repository.path).save(
        TrafficScenarioList(
            site_id=site.id,
            scenarios=(
                TrafficScenario(
                    id="trafic",
                    label="Circulation flotte",
                    max_ticks=48,
                ),
            ),
        )
    )
    catalog = ProductFiles(repository.path.with_name("products-v1.json"))
    for product in scenario.products.values():
        if catalog.product(product.sku) is None:
            catalog.save(product)
    snapshot = repository.load()
    vehicles = (
        VehicleState(
            id="atelier-1b",
            site_id=site.id,
            model_id="model-1b-demo",
            category=VehicleCategory.CATEGORY_1B,
            pose=VehiclePose(x_m=53.5, y_m=37.0, heading_rad=pi / 2),
        ),
        VehicleState(
            id="atelier-5",
            site_id=site.id,
            model_id="model-5-demo",
            category=VehicleCategory.CATEGORY_5,
            pose=VehiclePose(x_m=43.5, y_m=37.0, heading_rad=pi / 2),
        ),
    )
    sites = tuple(item for item in snapshot.sites if item.id != site.id)
    existing = tuple(
        vehicle for vehicle in snapshot.vehicles if vehicle.site_id != site.id
    )
    repository.save(
        WarehouseSnapshot(
            schema_version="1",
            sites=(*sites[:2], site, *sites[2:]),
            vehicles=(*existing, *vehicles),
        )
    )


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument(
        "--avec-manoeuvres",
        action="store_true",
        help="Ajouter le site de recharge et de quai",
    )
    parser.add_argument(
        "source", type=Path, help="Dossier backend du jeu de données de test"
    )
    parser.add_argument(
        "destination", type=Path, help="Nouveau dossier backend à préparer"
    )
    arguments = parser.parse_args()
    source = arguments.source.resolve()
    destination = arguments.destination.resolve()
    if not (source / "sites-v1.json").is_file() or source in destination.parents:
        parser.error(
            "La source doit contenir sites-v1.json et la destination être séparée."
        )
    if destination.exists():
        parser.error("La destination doit être un nouveau dossier.")
    copytree(source, destination)
    snapshot = destination / "sites-v1.json"
    prepare_traffic_fixtures(SnapshotFile(snapshot, snapshot))
    if arguments.avec_manoeuvres:
        prepare_maneuver_fixture(SnapshotFile(snapshot, snapshot))


if __name__ == "__main__":
    main()
