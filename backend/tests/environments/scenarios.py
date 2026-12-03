"""Modèle pur et déterministe des environnements de test IntraCore."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

from intracore.aisles import AisleDefinition, AislePlan, Point
from intracore.domain import (
    SiteDefinition,
    SiteDimensions,
    VehicleCategory,
    VehiclePose,
    VehicleState,
)
from intracore.layout import AccessSide, LayoutElement, LayoutKind, SiteLayout
from intracore.maneuvers import access_heading
from intracore.pallet_inventory import Pallet, PalletInventory, RackLocation
from intracore.product_catalog import Product
from intracore.rack_storage import rack_slots
from intracore.racks import RackParameters, RackPattern, calculate_racks
from intracore.store_orders import OrderLine, StoreOrder

SEED = 20261203
SCHEMA_DEFAULT = "intracore_essais"

type SiteTemplate = Literal["complet", "vierge", "incomplet", "erreurs"]
type OrderState = Literal["a_preparer", "en_preparation", "expediee", "annulee"]
type PalletState = Literal["en_reception", "en_rack", "videe"]
type MovementOp = Literal[
    "reception",
    "rangement_reserve",
    "reapprovisionnement_n0",
    "prelevement",
    "retrait_palette_vide",
]

_FAMILIES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Épicerie", ("Pâtes", "Riz", "Céréales", "Farine")),
    ("Boissons", ("Eau minérale", "Jus de fruits", "Thé froid", "Sirop")),
    ("Hygiène", ("Savon", "Shampoing", "Dentifrice", "Lingettes")),
    ("Entretien", ("Lessive", "Éponge", "Nettoyant", "Sac poubelle")),
    ("Conserves", ("Soupe", "Légumes", "Sauce tomate", "Fruits")),
    ("Papeterie", ("Cahier", "Bloc-notes", "Crayons", "Enveloppes")),
    ("Maison", ("Gobelets", "Torchon", "Ustensile", "Boîte de rangement")),
    ("Animalerie", ("Croquettes", "Litière", "Friandises", "Accessoire")),
)
_FORMATS: tuple[str, ...] = (
    "format compact",
    "format standard",
    "format familial",
    "lot magasin",
)
_TOP_LOADS: tuple[float | None, ...] = (None, 0.0, 8.0, 15.0, 25.0, 45.0, 70.0)
_SECTORS: tuple[str, ...] = ("Nord", "Sud", "Est", "Ouest", "Centre")


@dataclass(frozen=True)
class ProductEntry:
    product: Product
    family: str


@dataclass(frozen=True)
class StoreData:
    numeric_id: int
    site_id: str
    name: str
    sector: str


@dataclass(frozen=True)
class PalletRecord:
    numeric_id: int
    pallet: Pallet
    initial_quantity: int
    received_at: datetime
    initial_location: RackLocation | None
    current_location: RackLocation | None
    state: PalletState


@dataclass(frozen=True)
class PickDetail:
    line_numeric_id: int
    sku: str
    quantity: int
    pallet_numeric_id: int
    picked_at: datetime


@dataclass(frozen=True)
class OrderRecord:
    numeric_id: int
    order: StoreOrder
    store_id: int
    received_at: datetime
    state: OrderState
    line_numeric_ids: dict[str, int]
    picks: tuple[PickDetail, ...]
    filmed_at: datetime | None
    shipped_at: datetime | None
    shipping_ref: str | None


@dataclass(frozen=True)
class MovementRecord:
    numeric_id: int
    pallet_numeric_id: int
    site_id: str
    sku: str
    performed_at: datetime
    operation: MovementOp
    delta_units: int
    from_location: RackLocation | None
    to_location: RackLocation | None
    vehicle_id: str | None
    line_numeric_id: int | None


@dataclass(frozen=True)
class SiteScenario:
    site: SiteDefinition
    template: SiteTemplate
    layout: SiteLayout
    rack_settings: dict[str, RackParameters]
    patterns: tuple[RackPattern, ...]
    aisle_plan: AislePlan
    vehicles: tuple[VehicleState, ...]
    assignments: dict[str, str]
    bay_band_map: dict[str, int]
    pallets: tuple[PalletRecord, ...]
    stores: tuple[StoreData, ...]
    orders: tuple[OrderRecord, ...]
    movements: tuple[MovementRecord, ...]
    expected_diagnostics: tuple[str, ...]
    edge_cases: tuple[str, ...]

    @property
    def inventory(self) -> PalletInventory:
        return PalletInventory(
            site_id=self.site.id,
            pallets=tuple(record.pallet for record in self.pallets),
            assignments=dict(self.assignments),
            locations={
                record.pallet.id: record.current_location
                for record in self.pallets
                if record.current_location is not None
            },
        )


@dataclass(frozen=True)
class EnvironmentDataset:
    products: tuple[ProductEntry, ...]
    sites: tuple[SiteScenario, ...]


@dataclass(frozen=True)
class _SiteSpec:
    site_id: str
    name: str
    length_m: float
    width_m: float
    height_m: float
    template: SiteTemplate
    bands: int
    levels: tuple[float, ...]
    sku_range: tuple[int, int] | None
    count_1b: int
    count_5: int
    city: str
    store_count: int
    expected_diagnostics: tuple[str, ...]
    edge_cases: tuple[str, ...]
    dock_rec_m: float = 3.6
    dock_exp_m: float = 19.0
    work_width_m: float = 18.0
    dock_lanes: int = 0
    dock_lane_width_m: float = 4.0
    charging_bays: int = 0


@dataclass
class _MutablePallet:
    numeric_id: int
    pallet_id: str
    sku: str
    initial_quantity: int
    quantity: int
    length_m: float
    width_m: float
    height_m: float
    received_at: datetime
    initial_location: RackLocation | None
    current_location: RackLocation | None
    state: PalletState


@dataclass
class _PendingOrder:
    numeric_id: int
    order_id: str
    store_id: int
    store_name: str
    received_at: datetime
    state: OrderState
    lines: tuple[OrderLine, ...]
    partial_first_line_only: bool = False


@dataclass
class _Counters:
    pallet: int = 1
    store: int = 1
    order: int = 1
    line: int = 1
    movement: int = 1

    def next_pallet(self) -> int:
        value = self.pallet
        self.pallet += 1
        return value

    def next_store(self) -> int:
        value = self.store
        self.store += 1
        return value

    def next_order(self) -> int:
        value = self.order
        self.order += 1
        return value

    def next_line(self) -> int:
        value = self.line
        self.line += 1
        return value

    def next_movement(self) -> int:
        value = self.movement
        self.movement += 1
        return value


_SITE_SPECS: tuple[_SiteSpec, ...] = (
    _SiteSpec(
        site_id="test-mini",
        name="Test · Petit site",
        length_m=47.0,
        width_m=23.2,
        height_m=4.5,
        template="complet",
        bands=1,
        levels=(0.0, 1.5),
        sku_range=(1, 6),
        count_1b=1,
        count_5=1,
        city="Lille",
        store_count=3,
        expected_diagnostics=(),
        edge_cases=("Petit entrepôt minimal à 1 allée interne et 6 références",),
        dock_rec_m=3.0,
        dock_exp_m=19.0,
        work_width_m=13.2,
        dock_lanes=3,
        dock_lane_width_m=3.3,
        charging_bays=2,
    ),
    _SiteSpec(
        site_id="test-standard",
        name="Test · Site standard",
        length_m=72.0,
        width_m=41.0,
        height_m=8.0,
        template="complet",
        bands=7,
        levels=(0.0, 1.5, 3.0),
        sku_range=(1, 40),
        count_1b=2,
        count_5=1,
        city="Lyon",
        store_count=8,
        expected_diagnostics=(),
        edge_cases=("Site moyen à 7 allées double face et flotte mixte 2×1B / 1×5",),
        dock_rec_m=3.6,
        dock_exp_m=19.0,
        work_width_m=30.0,
        dock_lanes=5,
        dock_lane_width_m=5.0,
        charging_bays=3,
    ),
    _SiteSpec(
        site_id="test-grand",
        name="Test · Grand volume",
        length_m=156.0,
        width_m=92.0,
        height_m=10.0,
        template="complet",
        bands=19,
        levels=(0.0, 1.5, 3.0, 4.5),
        sku_range=(1, 400),
        count_1b=6,
        count_5=3,
        city="Paris",
        store_count=30,
        expected_diagnostics=(),
        edge_cases=(
            "Montée en charge : 1 748 travées double face, 6 992 emplacements, 400 SKU, 300 commandes",
            "Flotte étendue de 6 chariots 1B et 3 chariots 5",
        ),
        dock_rec_m=4.0,
        dock_exp_m=30.0,
        work_width_m=79.2,
        dock_lanes=10,
        dock_lane_width_m=7.2,
        charging_bays=9,
    ),
    _SiteSpec(
        site_id="test-stock",
        name="Test · Limites de stock",
        length_m=72.0,
        width_m=29.0,
        height_m=8.0,
        template="complet",
        bands=4,
        levels=(0.0, 1.5, 3.0),
        sku_range=(41, 52),
        count_1b=1,
        count_5=1,
        city="Nantes",
        store_count=4,
        expected_diagnostics=(),
        edge_cases=(
            "TST-00041 : N0 vide avec réserve disponible (réapprovisionnement ready)",
            "TST-00042 : travée affectée sans aucune palette (shortage)",
            "TST-00043 et TST-00044 : N0 presque vides (quantités 1 et 2)",
            "TST-00045 : réserve saturée (3 travées pleines + 4 palettes en réception)",
            "TST-00046 : N0 vide avec stock uniquement en réception (shortage)",
            "Dernier quart de stock-4-haut laissé non affecté",
        ),
        dock_rec_m=3.6,
        dock_exp_m=19.0,
        work_width_m=18.0,
        dock_lanes=4,
        dock_lane_width_m=4.0,
        charging_bays=2,
    ),
    _SiteSpec(
        site_id="test-commandes",
        name="Test · Commandes limites",
        length_m=72.0,
        width_m=29.0,
        height_m=8.0,
        template="complet",
        bands=4,
        levels=(0.0, 1.5, 3.0),
        sku_range=(53, 82),
        count_1b=2,
        count_5=1,
        city="Bordeaux",
        store_count=21,
        expected_diagnostics=(),
        edge_cases=(
            "Commande massive de 30 lignes (quantités 500 à 2 000)",
            "Contention : 10 commandes monolignes sur TST-00053",
            "Magasin Hyper 01 concentrant 15 commandes",
            "États mixtes : a_preparer, en_preparation partielle, expediee et annulee",
            "Rejets API vérifiés (SKU inconnu, doublon, quantité 0, lignes vides, ID dupliqué)",
        ),
        dock_rec_m=3.6,
        dock_exp_m=19.0,
        work_width_m=18.0,
        dock_lanes=4,
        dock_lane_width_m=4.0,
        charging_bays=3,
    ),
    _SiteSpec(
        site_id="test-vierge",
        name="Test · Plan vierge",
        length_m=40.0,
        width_m=20.0,
        height_m=6.0,
        template="vierge",
        bands=0,
        levels=(),
        sku_range=None,
        count_1b=1,
        count_5=0,
        city="Rennes",
        store_count=1,
        expected_diagnostics=(
            "missing_dispatch",
            "missing_main_aisle",
            "missing_racks",
            "missing_receiving",
        ),
        edge_cases=(
            "Plan vierge sans zone, sans rack et sans allée",
            "Commande a_preparer sur un site sans stock",
        ),
    ),
    _SiteSpec(
        site_id="test-incomplet",
        name="Test · Plan incomplet",
        length_m=60.0,
        width_m=20.0,
        height_m=8.0,
        template="incomplet",
        bands=4,
        levels=(0.0, 1.5),
        sku_range=(83, 90),
        count_1b=1,
        count_5=1,
        city="Nice",
        store_count=2,
        expected_diagnostics=(
            "disconnected_aisles",
            "missing_dispatch",
            "missing_main_aisle",
            "unlinked_zone",
        ),
        edge_cases=(
            "Plan incomplet : réception + racks + allées internes sans expédition ni axes principaux",
            "Avertissements de validation sans erreur bloquante",
        ),
    ),
    _SiteSpec(
        site_id="test-erreurs",
        name="Test · Plan en erreur",
        length_m=40.0,
        width_m=20.0,
        height_m=6.0,
        template="erreurs",
        bands=0,
        levels=(),
        sku_range=None,
        count_1b=1,
        count_5=0,
        city="Metz",
        store_count=0,
        expected_diagnostics=(
            "missing_main_aisle",
            "missing_racks",
            "overlapping_zones",
            "zone_outside_site",
        ),
        edge_cases=(
            "Backend uniquement : zones chevauchantes et obstacle hors gabarit du bâtiment",
        ),
    ),
)


def _generate_products(rng: random.Random) -> tuple[ProductEntry, ...]:
    entries: list[ProductEntry] = []
    for index in range(1, 401):
        family, words = _FAMILIES[(index - 1) % len(_FAMILIES)]
        word = words[(index - 1) % len(words)]
        fmt = _FORMATS[(index - 1) % len(_FORMATS)]
        product = Product(
            sku=f"TST-{index:05d}",
            name=f"{word} {index:04d} – {fmt}",
            length_m=round(rng.uniform(0.08, 0.32), 3),
            width_m=round(rng.uniform(0.08, 0.32), 3),
            height_m=round(rng.uniform(0.08, 0.32), 3),
            mass_kg=round(rng.uniform(0.2, 7.0), 3),
            orientation="upright" if rng.random() < 0.75 else "any",
            max_top_load_kg=rng.choice(_TOP_LOADS),
        )
        entries.append(ProductEntry(product=product, family=family))
    return tuple(entries)


def _build_geometry(
    spec: _SiteSpec, site: SiteDefinition
) -> tuple[
    SiteLayout,
    dict[str, RackParameters],
    tuple[RackPattern, ...],
    AislePlan,
    dict[str, int],
]:
    if spec.template == "vierge":
        return (
            SiteLayout(schema_version="1", site_id=site.id, elements=()),
            {},
            (),
            AislePlan(schema_version="1", site_id=site.id, aisles=()),
            {},
        )

    if spec.template == "erreurs":
        layout = SiteLayout(
            schema_version="1",
            site_id=site.id,
            elements=(
                LayoutElement(
                    id="reception",
                    kind=LayoutKind.RECEIVING,
                    x_m=0.0,
                    y_m=1.0,
                    length_m=4.0,
                    width_m=18.0,
                ),
                LayoutElement(
                    id="expedition",
                    kind=LayoutKind.DISPATCH,
                    x_m=2.0,
                    y_m=1.0,
                    length_m=4.0,
                    width_m=18.0,
                ),
                LayoutElement(
                    id="obstacle-hors-site",
                    kind=LayoutKind.OBSTACLE,
                    x_m=38.0,
                    y_m=5.0,
                    length_m=5.0,
                    width_m=2.0,
                ),
            ),
        )
        return (
            layout,
            {},
            (),
            AislePlan(schema_version="1", site_id=site.id, aisles=()),
            {},
        )

    if spec.template == "incomplet":
        length_m = spec.length_m
        width_m = spec.width_m
        dock = round(length_m * 0.1, 3)
        zones: list[LayoutElement] = [
            LayoutElement(
                id="reception",
                kind=LayoutKind.RECEIVING,
                x_m=0.0,
                y_m=1.0,
                length_m=dock,
                width_m=round(width_m - 2.0, 3),
            )
        ]
        aisles: list[AisleDefinition] = []
        row_start = round(dock + 2.3, 3)
        row_length = round(length_m - 2.0 * dock - 4.6, 3)
        aisle_start = round(dock + 2.0, 3)
        aisle_end = round(length_m - dock - 2.0, 3)
    else:
        dock_rec = spec.dock_rec_m
        dock_exp = spec.dock_exp_m
        work_y0 = 1.0
        work_w = spec.work_width_m
        work_y1 = round(work_y0 + work_w, 3)
        exp_x = round(spec.length_m - dock_exp - 1.0, 3)
        axe_rec_x = round(dock_rec + 1.0, 3)
        axe_exp_x = round(exp_x - 1.0, 3)
        aisle_start = round(dock_rec + 2.0, 3)
        aisle_end = round(exp_x - 2.0, 3)
        row_start = round(aisle_start + 0.3, 3)
        row_length = round(aisle_end - aisle_start - 0.6, 3)

        zones = [
            LayoutElement(
                id="reception",
                kind=LayoutKind.RECEIVING,
                x_m=0.0,
                y_m=work_y0,
                length_m=dock_rec,
                width_m=work_w,
            ),
            LayoutElement(
                id="expedition",
                kind=LayoutKind.DISPATCH,
                x_m=exp_x,
                y_m=work_y0,
                length_m=dock_exp,
                width_m=work_w,
            ),
        ]

        if spec.dock_lanes > 0:
            rec_lane_w = round(work_w / spec.dock_lanes, 3)
            for idx in range(spec.dock_lanes):
                y_val = round(work_y0 + idx * rec_lane_w, 3)
                zones.append(
                    LayoutElement(
                        id=f"reception-{idx + 1}",
                        kind=LayoutKind.DOCK_BAY,
                        parent_id="reception",
                        access_side=AccessSide.EAST,
                        x_m=0.0,
                        y_m=y_val,
                        length_m=dock_rec,
                        width_m=rec_lane_w,
                    )
                )

            # Une ligne dédiée à la filmeuse alignée sur le même gabarit que les lignes du quai
            total_exp_slots = spec.dock_lanes + 1
            exp_lane_w = round(work_w / total_exp_slots, 3)
            slot_ys = [
                round(work_y0 + i * exp_lane_w, 3) for i in range(total_exp_slots)
            ]
            filmage_slot = (
                2
                if total_exp_slots == 6
                else (total_exp_slots // 2 if total_exp_slots >= 5 else 1)
            )
            zones.append(
                LayoutElement(
                    id="filmage",
                    kind=LayoutKind.WRAPPING,
                    x_m=round(exp_x + 0.08, 3),
                    y_m=slot_ys[filmage_slot],
                    length_m=round(dock_exp - 0.08, 3),
                    width_m=exp_lane_w,
                )
            )
            depot_slots = [i for i in range(total_exp_slots) if i != filmage_slot]
            preferred_slot = (
                depot_slots[-1] if len(depot_slots) <= 3 else depot_slots[-2]
            )
            ordered_ys = [
                slot_ys[preferred_slot],
                *(
                    slot_ys[slot]
                    for slot in reversed(depot_slots)
                    if slot != preferred_slot
                ),
            ]
            for idx, y_val in enumerate(ordered_ys):
                suffix = chr(ord("a") + idx)
                zones.append(
                    LayoutElement(
                        id=f"depot-{suffix}",
                        kind=LayoutKind.DOCK_BAY,
                        parent_id="expedition",
                        access_side=AccessSide.WEST,
                        x_m=exp_x,
                        y_m=y_val,
                        length_m=dock_exp,
                        width_m=exp_lane_w,
                    )
                )
        else:
            zones.append(
                LayoutElement(
                    id="filmage",
                    kind=LayoutKind.WRAPPING,
                    x_m=round(exp_x + 0.2, 3),
                    y_m=6.5,
                    length_m=0.85,
                    width_m=0.9,
                )
            )

        if spec.charging_bays > 0:
            bay_count = spec.charging_bays
            bay_len = 4.0 if bay_count >= 4 else 5.0
            bay_gap = 0.5 if bay_count >= 4 else 1.5
            bay_w = 5.5 if spec.width_m <= 24.0 else 6.0
            corridor = 3.0 if bay_count >= 6 else (1.5 if spec.bands >= 7 else 1.0)
            charge_y = round(work_y1 + corridor, 3)
            charge_h = round(bay_w + 1.5, 3)
            total_bays_len = round(bay_count * bay_len + (bay_count - 1) * bay_gap, 3)
            charge_len = round(max(dock_exp, total_bays_len + 2.0), 3)
            charge_x = round(exp_x + dock_exp - charge_len, 3)
            zones.append(
                LayoutElement(
                    id="borne-recharge",
                    kind=LayoutKind.CHARGING,
                    x_m=charge_x,
                    y_m=charge_y,
                    length_m=charge_len,
                    width_m=charge_h,
                )
            )
            first_bay_x = round(charge_x + (charge_len - total_bays_len) / 2.0, 3)
            bay_xs = [
                round(first_bay_x + idx * (bay_len + bay_gap), 3)
                for idx in range(bay_count)
            ]
            for idx, bay_x in enumerate(reversed(bay_xs)):
                suffix = chr(ord("a") + idx)
                zones.append(
                    LayoutElement(
                        id=f"charge-{suffix}",
                        kind=LayoutKind.CHARGING_BAY,
                        parent_id="borne-recharge",
                        access_side=AccessSide.SOUTH,
                        x_m=bay_x,
                        y_m=round(charge_y + 1.0, 3),
                        length_m=bay_len,
                        width_m=bay_w,
                    )
                )

        aisles = [
            AisleDefinition(
                id="axe-reception",
                kind="main",
                start=Point(x_m=axe_rec_x, y_m=work_y0),
                end=Point(x_m=axe_rec_x, y_m=work_y1),
                width_m=2.0,
            ),
            AisleDefinition(
                id="axe-expedition",
                kind="main",
                start=Point(x_m=axe_exp_x, y_m=work_y0),
                end=Point(x_m=axe_exp_x, y_m=work_y1),
                width_m=2.0,
            ),
        ]
    bays_per_row = int(row_length / 2.5)
    rack_params = RackParameters(
        orientation="x",
        rows=1,
        bays_per_row=bays_per_row,
        bay_length_m=2.4,
        bay_depth_m=0.9,
        bay_gap_m=0.1,
        row_gap_m=0.0,
        offset_x_m=0.0,
        offset_y_m=0.0,
        level_heights_m=spec.levels,
    )
    rack_settings: dict[str, RackParameters] = {}
    for band in range(spec.bands):
        base_y = round(1.1 + 4.1 * band, 3)
        band_num = band + 1
        bas_id = f"stock-{band_num}-bas"
        haut_id = f"stock-{band_num}-haut"
        zones.append(
            LayoutElement(
                id=bas_id,
                kind=LayoutKind.RACK_AREA,
                x_m=row_start,
                y_m=base_y,
                length_m=row_length,
                width_m=0.9,
            )
        )
        zones.append(
            LayoutElement(
                id=haut_id,
                kind=LayoutKind.RACK_AREA,
                x_m=row_start,
                y_m=round(base_y + 3.0, 3),
                length_m=row_length,
                width_m=0.9,
            )
        )
        aisles.append(
            AisleDefinition(
                id=f"allee-{band_num}",
                kind="internal",
                start=Point(x_m=aisle_start, y_m=round(base_y + 1.95, 3)),
                end=Point(x_m=aisle_end, y_m=round(base_y + 1.95, 3)),
                width_m=1.8,
            )
        )
        rack_settings[bas_id] = rack_params
        rack_settings[haut_id] = rack_params

    layout = SiteLayout(schema_version="1", site_id=site.id, elements=tuple(zones))
    patterns = calculate_racks(site, layout, rack_settings)
    aisle_plan = AislePlan(schema_version="1", site_id=site.id, aisles=tuple(aisles))
    bay_band_map: dict[str, int] = {}
    for pattern in patterns:
        band_number = int(pattern.zone_id.split("-")[1])
        for bay in pattern.bays:
            bay_band_map[bay.id] = band_number
    return layout, rack_settings, patterns, aisle_plan, bay_band_map


def _build_vehicles(
    spec: _SiteSpec, aisle_plan: AislePlan, layout: SiteLayout
) -> tuple[VehicleState, ...]:
    vehicles: list[VehicleState] = []
    charging_bays = sorted(
        (
            element
            for element in layout.elements
            if element.kind == LayoutKind.CHARGING_BAY
        ),
        key=lambda element: (element.x_m, element.id),
    )
    if len(charging_bays) >= spec.count_1b + spec.count_5:
        # Placer les chariots 5 dans les places les plus à gauche (tête de file vers les axes)
        # et les chariots 1B dans les places suivantes, tous stationnés nez vers le fond.
        for idx in range(1, spec.count_1b + 1):
            bay = charging_bays[spec.count_5 + idx - 1]
            vehicles.append(
                VehicleState(
                    id=f"{spec.site_id}-1b-{idx:02d}",
                    site_id=spec.site_id,
                    model_id="jungheinrich-ece-225",
                    category=VehicleCategory.CATEGORY_1B,
                    pose=VehiclePose(
                        x_m=round(bay.x_m + bay.length_m / 2.0, 3),
                        y_m=round(bay.y_m + bay.width_m / 2.0, 3),
                        heading_rad=access_heading(bay),
                    ),
                )
            )
        for idx in range(1, spec.count_5 + 1):
            bay = charging_bays[idx - 1]
            vehicles.append(
                VehicleState(
                    id=f"{spec.site_id}-5-{idx:02d}",
                    site_id=spec.site_id,
                    model_id="jungheinrich-etv-216",
                    category=VehicleCategory.CATEGORY_5,
                    pose=VehiclePose(
                        x_m=round(bay.x_m + bay.length_m / 2.0, 3),
                        y_m=round(bay.y_m + bay.width_m / 2.0, 3),
                        heading_rad=access_heading(bay),
                    ),
                )
            )
        return tuple(vehicles)

    internal = sorted(
        (aisle for aisle in aisle_plan.aisles if aisle.kind == "internal"),
        key=lambda aisle: (round(aisle.start.y_m, 3), aisle.id),
    )
    # Répartir les chariots 1B sur des allées de sens serpentin alternés (+X sur rang pair, -X sur rang impair),
    # espacées d'au moins 3 rangées (9 m) lorsque la géométrie le permet.
    selected_rows: list[tuple[int, AisleDefinition]] = []
    if internal:
        step = 3 if len(internal) >= 4 else 1
        candidate_indices = list(range(0, len(internal), step))
        selected_rows = [(row_idx, internal[row_idx]) for row_idx in candidate_indices]
    main_axis_id = "axe-expedition" if spec.site_id == "test-grand" else "axe-reception"
    main_axis = next(
        (aisle for aisle in aisle_plan.aisles if aisle.id == main_axis_id),
        None,
    )
    forklift_x = (
        main_axis.start.x_m
        if main_axis is not None
        else round(spec.length_m * 0.1 + 1.0, 3)
    )

    for idx in range(1, spec.count_1b + 1):
        if selected_rows:
            row_idx, aisle = selected_rows[(idx - 1) % len(selected_rows)]
            lap = (idx - 1) // len(selected_rows)
            eastbound = row_idx % 2 == 0
            aisle_len = aisle.end.x_m - aisle.start.x_m
            if eastbound:
                if aisle_len > 40.0 and spec.template == "complet":
                    x_pos = round(aisle.end.x_m - 22.0 - 3.5 * lap, 3)
                else:
                    x_pos = round(aisle.start.x_m + 1.5 + 3.5 * lap, 3)
                heading = 0.0
            else:
                if aisle_len > 40.0 and spec.template == "complet":
                    x_pos = round(aisle.start.x_m + 22.0 + 3.5 * lap, 3)
                else:
                    x_pos = round(aisle.end.x_m - 1.5 - 3.5 * lap, 3)
                heading = math.pi
            pose = VehiclePose(
                x_m=x_pos,
                y_m=round(aisle.start.y_m, 3),
                heading_rad=heading,
            )
        else:
            pose = VehiclePose(
                x_m=round(2.0 + 2.0 * (idx - 1), 3),
                y_m=2.0,
                heading_rad=0.0,
            )
        vehicles.append(
            VehicleState(
                id=f"{spec.site_id}-1b-{idx:02d}",
                site_id=spec.site_id,
                model_id="jungheinrich-ece-225",
                category=VehicleCategory.CATEGORY_1B,
                pose=pose,
            )
        )

    for idx in range(1, spec.count_5 + 1):
        vehicles.append(
            VehicleState(
                id=f"{spec.site_id}-5-{idx:02d}",
                site_id=spec.site_id,
                model_id="jungheinrich-etv-216",
                category=VehicleCategory.CATEGORY_5,
                pose=VehiclePose(
                    x_m=round(forklift_x, 3),
                    y_m=round(2.5 + 3.5 * (idx - 1), 3),
                    heading_rad=math.pi / 2.0,
                ),
            )
        )
    return tuple(vehicles)


def _sku_list(spec: _SiteSpec) -> tuple[str, ...]:
    if spec.sku_range is None:
        return ()
    start, end = spec.sku_range
    return tuple(f"TST-{num:05d}" for num in range(start, end + 1))


def _create_pallet(
    counters: _Counters,
    rng: random.Random,
    sku: str,
    quantity: int,
    received_at: datetime,
    location: RackLocation | None,
) -> _MutablePallet:
    num = counters.next_pallet()
    return _MutablePallet(
        numeric_id=num,
        pallet_id=f"pal-{num:06d}",
        sku=sku,
        initial_quantity=quantity,
        quantity=quantity,
        length_m=1.2,
        width_m=0.8,
        height_m=round(rng.uniform(0.90, 1.40), 3),
        received_at=received_at,
        initial_location=location,
        current_location=location,
        state="en_reception" if location is None else "en_rack",
    )


def _populate_stock(
    spec: _SiteSpec,
    site: SiteDefinition,
    patterns: tuple[RackPattern, ...],
    rng: random.Random,
    counters: _Counters,
) -> tuple[dict[str, str], list[_MutablePallet]]:
    if not patterns or spec.sku_range is None:
        return {}, []

    slots = rack_slots(site, patterns)
    skus = _sku_list(spec)
    ordered_bays = [bay for pattern in patterns for bay in pattern.bays]
    assignments: dict[str, str] = {}
    pallets: list[_MutablePallet] = []
    base_time = datetime(2026, 11, 2, 6, 0, 0)

    def rec_time() -> datetime:
        return base_time + timedelta(
            days=rng.randint(0, 13),
            hours=rng.randint(0, 10),
            minutes=rng.randint(0, 59),
        )

    def place(sku: str, qty: int, loc: RackLocation | None) -> None:
        pallet = _create_pallet(counters, rng, sku, qty, rec_time(), loc)
        if loc is not None:
            model = Pallet(
                id=pallet.pallet_id,
                sku=sku,
                quantity=qty,
                length_m=pallet.length_m,
                width_m=pallet.width_m,
                height_m=pallet.height_m,
            )
            assert slots[loc].fits(model)
        pallets.append(pallet)

    if spec.site_id == "test-stock":
        stock4 = next(p for p in patterns if p.zone_id == "stock-4-haut")
        unassigned_count = max(1, int(len(stock4.bays) * 0.25))
        unassigned_ids = {bay.id for bay in stock4.bays[-unassigned_count:]}

        b1 = patterns[0].bays
        # Cas limites dédiés
        assignments[b1[0].id] = "TST-00041"
        place("TST-00041", 60, RackLocation(bay_id=b1[0].id, level_id="N1"))

        assignments[b1[1].id] = "TST-00042"  # aucune palette

        assignments[b1[2].id] = "TST-00043"
        place("TST-00043", 1, RackLocation(bay_id=b1[2].id, level_id="N0"))

        assignments[b1[3].id] = "TST-00044"
        place("TST-00044", 2, RackLocation(bay_id=b1[3].id, level_id="N0"))

        for bay in b1[4:7]:
            assignments[bay.id] = "TST-00045"
            for level in bay.levels:
                place(
                    "TST-00045",
                    rng.randint(48, 120),
                    RackLocation(bay_id=bay.id, level_id=level.id),
                )
        for _ in range(4):
            place("TST-00045", rng.randint(48, 120), None)

        assignments[b1[7].id] = "TST-00046"
        for _ in range(2):
            place("TST-00046", rng.randint(36, 96), None)

        normal_skus = [f"TST-{num:05d}" for num in range(47, 53)]
        remaining = [bay for bay in ordered_bays[8:] if bay.id not in unassigned_ids]
        for idx, bay in enumerate(remaining):
            sku = normal_skus[idx % len(normal_skus)]
            assignments[bay.id] = sku
            place(
                sku,
                rng.randint(24, 180),
                RackLocation(bay_id=bay.id, level_id="N0"),
            )
            for level in bay.levels[1:]:
                if rng.random() < 0.5:
                    place(
                        sku,
                        rng.randint(24, 180),
                        RackLocation(bay_id=bay.id, level_id=level.id),
                    )
        return assignments, pallets

    if spec.site_id == "test-incomplet":
        for idx, bay in enumerate(ordered_bays[:16]):
            assignments[bay.id] = skus[idx % len(skus)]
        for idx in range(4):
            bay = ordered_bays[idx]
            place(
                assignments[bay.id],
                rng.randint(24, 160),
                RackLocation(bay_id=bay.id, level_id="N0"),
            )
        for idx in range(2):
            bay = ordered_bays[idx]
            place(
                assignments[bay.id],
                rng.randint(24, 160),
                RackLocation(bay_id=bay.id, level_id="N1"),
            )
        for idx in range(2):
            place(skus[idx], rng.randint(24, 120), None)
        return assignments, pallets

    p0, pr = {
        "test-mini": (1.0, 0.5),
        "test-standard": (0.9, 0.6),
        "test-grand": (0.85, 0.5),
        "test-commandes": (0.9, 0.5),
    }[spec.site_id]

    for idx, bay in enumerate(ordered_bays):
        sku = skus[idx % len(skus)]
        assignments[bay.id] = sku

    # Garantir au moins une palette N0 par SKU pour permettre les prélèvements
    seen_n0: set[str] = set()
    for bay in ordered_bays:
        sku = assignments[bay.id]
        if sku not in seen_n0 or rng.random() < p0:
            qty = (
                rng.randint(60, 240)
                if spec.site_id == "test-commandes"
                else rng.randint(24, 240)
            )
            place(sku, qty, RackLocation(bay_id=bay.id, level_id="N0"))
            seen_n0.add(sku)
        for level in bay.levels[1:]:
            if rng.random() < pr:
                place(
                    sku,
                    rng.randint(24, 240),
                    RackLocation(bay_id=bay.id, level_id=level.id),
                )

    reception_count = rng.randint(2, 5)
    for _ in range(reception_count):
        place(rng.choice(skus), rng.randint(24, 180), None)

    return assignments, pallets


def _build_stores(spec: _SiteSpec, counters: _Counters) -> tuple[StoreData, ...]:
    stores: list[StoreData] = []
    for idx in range(1, spec.store_count + 1):
        if spec.site_id == "test-commandes" and idx == 1:
            name = "Magasin Hyper 01"
        else:
            name = f"Magasin {spec.city} {idx:02d}"
        stores.append(
            StoreData(
                numeric_id=counters.next_store(),
                site_id=spec.site_id,
                name=name,
                sector=_SECTORS[(idx - 1) % len(_SECTORS)],
            )
        )
    return tuple(stores)


def _plan_orders(
    spec: _SiteSpec,
    stores: tuple[StoreData, ...],
    rng: random.Random,
    counters: _Counters,
) -> list[_PendingOrder]:
    if not stores:
        return []
    skus = _sku_list(spec)
    base_time = datetime(2026, 11, 16, 8, 0, 0)
    pending: list[_PendingOrder] = []

    def next_received(offset_idx: int) -> datetime:
        return base_time + timedelta(
            hours=offset_idx * 2,
            minutes=rng.randint(0, 55),
        )

    def make_lines(
        count: int, qty_min: int = 1, qty_max: int = 12
    ) -> tuple[OrderLine, ...]:
        chosen = rng.sample(skus, min(count, len(skus)))
        return tuple(
            OrderLine(sku=sku, quantity=rng.randint(qty_min, qty_max)) for sku in chosen
        )

    def add(
        store: StoreData,
        state: OrderState,
        lines: tuple[OrderLine, ...],
        offset_idx: int,
        *,
        partial_first: bool = False,
    ) -> None:
        num = counters.next_order()
        pending.append(
            _PendingOrder(
                numeric_id=num,
                order_id=f"cmd-{num:06d}",
                store_id=store.numeric_id,
                store_name=store.name,
                received_at=next_received(offset_idx),
                state=state,
                lines=lines,
                partial_first_line_only=partial_first,
            )
        )

    def state_bag(*pairs: tuple[OrderState, int]) -> list[OrderState]:
        return [state for state, count in pairs for _ in range(count)]

    if spec.site_id == "test-mini":
        mini_states: tuple[OrderState, ...] = (
            "expediee",
            "en_preparation",
            "a_preparer",
        )
        for idx, state in enumerate(mini_states):
            add(
                stores[idx % len(stores)],
                state,
                make_lines(rng.randint(2, 3), 2, 4),
                idx,
            )
    elif spec.site_id == "test-standard":
        states = state_bag(
            ("expediee", 6),
            ("en_preparation", 4),
            ("a_preparer", 8),
            ("annulee", 2),
        )
        rng.shuffle(states)
        for idx, state in enumerate(states):
            add(
                stores[idx % len(stores)],
                state,
                make_lines(rng.randint(2, 8), 2, 12),
                idx,
            )
    elif spec.site_id == "test-grand":
        states = state_bag(
            ("expediee", 120),
            ("en_preparation", 45),
            ("a_preparer", 120),
            ("annulee", 15),
        )
        rng.shuffle(states)
        for idx, state in enumerate(states):
            add(
                stores[idx % len(stores)],
                state,
                make_lines(rng.randint(2, 25), 1, 10),
                idx,
            )
    elif spec.site_id == "test-stock":
        target_skus = [f"TST-{num:05d}" for num in range(41, 47)]
        for idx, sku in enumerate(target_skus):
            add(
                stores[idx % len(stores)],
                "a_preparer",
                (OrderLine(sku=sku, quantity=5),),
                idx,
            )
    elif spec.site_id == "test-commandes":
        hyper = stores[0]
        others = stores[1:]
        # 1 commande massive avec les 30 SKU (quantités 500 à 2000)
        massive_lines = tuple(
            OrderLine(sku=sku, quantity=rng.randint(500, 2000)) for sku in skus
        )
        add(hyper, "a_preparer", massive_lines, 0)

        # 10 commandes monolignes de contention sur TST-00053
        contention_states = state_bag(
            ("expediee", 2),
            ("en_preparation", 3),
            ("a_preparer", 4),
            ("annulee", 1),
        )
        for idx, state in enumerate(contention_states, start=1):
            add(
                hyper if idx <= 5 else others[idx % len(others)],
                state,
                (OrderLine(sku="TST-00053", quantity=rng.randint(3, 8)),),
                idx,
                partial_first=(state == "en_preparation"),
            )

        # Compléter jusqu'à 15 commandes pour Magasin Hyper 01 (déjà 1 + 5 = 6 -> +9)
        hyper_states = state_bag(
            ("expediee", 3),
            ("en_preparation", 2),
            ("a_preparer", 3),
            ("annulee", 1),
        )
        for idx, state in enumerate(hyper_states, start=11):
            add(
                hyper,
                state,
                make_lines(rng.randint(2, 6), 2, 10),
                idx,
            )

        # 40 autres commandes réparties sur les 20 autres magasins (total 60)
        other_states = state_bag(
            ("expediee", 14),
            ("en_preparation", 8),
            ("a_preparer", 14),
            ("annulee", 4),
        )
        rng.shuffle(other_states)
        for idx, state in enumerate(other_states, start=20):
            add(
                others[idx % len(others)],
                state,
                make_lines(rng.randint(2, 8), 2, 10),
                idx,
            )
    elif spec.site_id == "test-incomplet":
        for idx in range(2):
            add(
                stores[idx % len(stores)],
                "a_preparer",
                make_lines(2, 1, 5),
                idx,
            )
    elif spec.site_id == "test-vierge":
        add(
            stores[0],
            "a_preparer",
            (OrderLine(sku="TST-00001", quantity=4),),
            0,
        )

    pending.sort(key=lambda item: (item.received_at, item.numeric_id))
    return pending


def _simulate_picks_and_movements(
    spec: _SiteSpec,
    pallets: list[_MutablePallet],
    pending_orders: list[_PendingOrder],
    vehicles: tuple[VehicleState, ...],
    counters: _Counters,
) -> tuple[tuple[OrderRecord, ...], tuple[MovementRecord, ...]]:
    vehicle_1b = next(
        (v.id for v in vehicles if v.category == VehicleCategory.CATEGORY_1B), None
    )
    vehicle_5 = next(
        (v.id for v in vehicles if v.category == VehicleCategory.CATEGORY_5), None
    )

    # Mouvements initiaux des palettes (réception, rangement réserve, réappro N0)
    movements: list[MovementRecord] = []
    n0_by_sku: dict[str, list[_MutablePallet]] = {}

    for pallet in pallets:
        movements.append(
            MovementRecord(
                numeric_id=counters.next_movement(),
                pallet_numeric_id=pallet.numeric_id,
                site_id=spec.site_id,
                sku=pallet.sku,
                performed_at=pallet.received_at,
                operation="reception",
                delta_units=pallet.initial_quantity,
                from_location=None,
                to_location=None,
                vehicle_id=vehicle_5,
                line_numeric_id=None,
            )
        )
        loc = pallet.initial_location
        if loc is None:
            continue
        if loc.level_id == "N0":
            n1 = RackLocation(bay_id=loc.bay_id, level_id="N1")
            movements.append(
                MovementRecord(
                    numeric_id=counters.next_movement(),
                    pallet_numeric_id=pallet.numeric_id,
                    site_id=spec.site_id,
                    sku=pallet.sku,
                    performed_at=pallet.received_at + timedelta(minutes=10),
                    operation="rangement_reserve",
                    delta_units=0,
                    from_location=None,
                    to_location=n1,
                    vehicle_id=vehicle_5,
                    line_numeric_id=None,
                )
            )
            movements.append(
                MovementRecord(
                    numeric_id=counters.next_movement(),
                    pallet_numeric_id=pallet.numeric_id,
                    site_id=spec.site_id,
                    sku=pallet.sku,
                    performed_at=pallet.received_at + timedelta(minutes=20),
                    operation="reapprovisionnement_n0",
                    delta_units=0,
                    from_location=n1,
                    to_location=loc,
                    vehicle_id=vehicle_5,
                    line_numeric_id=None,
                )
            )
            n0_by_sku.setdefault(pallet.sku, []).append(pallet)
        else:
            movements.append(
                MovementRecord(
                    numeric_id=counters.next_movement(),
                    pallet_numeric_id=pallet.numeric_id,
                    site_id=spec.site_id,
                    sku=pallet.sku,
                    performed_at=pallet.received_at + timedelta(minutes=10),
                    operation="rangement_reserve",
                    delta_units=0,
                    from_location=None,
                    to_location=loc,
                    vehicle_id=vehicle_5,
                    line_numeric_id=None,
                )
            )

    def available_n0(sku: str) -> int:
        return sum(p.quantity for p in n0_by_sku.get(sku, ()) if p.quantity > 0)

    def consume_n0(
        sku: str,
        qty_needed: int,
        line_id: int,
        pick_time: datetime,
        picks_out: list[PickDetail],
    ) -> int:
        remaining = qty_needed
        for pallet in n0_by_sku.get(sku, ()):
            if remaining <= 0:
                break
            if pallet.quantity <= 0 or pallet.current_location is None:
                continue
            taken = min(pallet.quantity, remaining)
            origin = pallet.current_location
            pallet.quantity -= taken
            remaining -= taken
            picks_out.append(
                PickDetail(
                    line_numeric_id=line_id,
                    sku=sku,
                    quantity=taken,
                    pallet_numeric_id=pallet.numeric_id,
                    picked_at=pick_time,
                )
            )
            movements.append(
                MovementRecord(
                    numeric_id=counters.next_movement(),
                    pallet_numeric_id=pallet.numeric_id,
                    site_id=spec.site_id,
                    sku=sku,
                    performed_at=pick_time,
                    operation="prelevement",
                    delta_units=-taken,
                    from_location=origin,
                    to_location=None,
                    vehicle_id=vehicle_1b,
                    line_numeric_id=line_id,
                )
            )
            if pallet.quantity == 0:
                pallet.current_location = None
                pallet.state = "videe"
                movements.append(
                    MovementRecord(
                        numeric_id=counters.next_movement(),
                        pallet_numeric_id=pallet.numeric_id,
                        site_id=spec.site_id,
                        sku=sku,
                        performed_at=pick_time + timedelta(minutes=2),
                        operation="retrait_palette_vide",
                        delta_units=0,
                        from_location=origin,
                        to_location=None,
                        vehicle_id=vehicle_5,
                        line_numeric_id=None,
                    )
                )
        return qty_needed - remaining

    orders_out: list[OrderRecord] = []
    for pending in pending_orders:
        line_ids: dict[str, int] = {}
        final_lines = list(pending.lines)
        final_state = pending.state
        picks: list[PickDetail] = []
        filmed_at: datetime | None = None
        shipped_at: datetime | None = None
        shipping_ref: str | None = None

        if final_state == "expediee":
            pickable_lines: list[OrderLine] = []
            for line in final_lines:
                avail = available_n0(line.sku)
                if avail > 0:
                    pickable_lines.append(
                        OrderLine(sku=line.sku, quantity=min(line.quantity, avail))
                    )
            if not pickable_lines:
                final_state = "a_preparer"
            else:
                final_lines = pickable_lines

        for line in final_lines:
            line_ids[line.sku] = counters.next_line()

        if final_state == "expediee":
            for idx, line in enumerate(final_lines):
                pick_time = pending.received_at + timedelta(minutes=30 + idx)
                consume_n0(
                    line.sku,
                    line.quantity,
                    line_ids[line.sku],
                    pick_time,
                    picks,
                )
            last_pick = picks[-1].picked_at
            filmed_at = last_pick + timedelta(minutes=20)
            shipped_at = filmed_at + timedelta(minutes=30)
            shipping_ref = f"ENV-{pending.numeric_id:06d}"

        elif final_state == "en_preparation":
            if pending.partial_first_line_only and final_lines:
                first = final_lines[0]
                avail = available_n0(first.sku)
                if avail >= 1 and first.quantity > 1:
                    target = min(avail, max(1, first.quantity // 2))
                    if target == first.quantity:
                        target = first.quantity - 1
                    if target >= 1:
                        consume_n0(
                            first.sku,
                            target,
                            line_ids[first.sku],
                            pending.received_at + timedelta(minutes=30),
                            picks,
                        )
            else:
                pickable = [line for line in final_lines if available_n0(line.sku) > 0]
                full_count = min(len(pickable), math.ceil(len(final_lines) / 2))
                # Garder au moins une ligne partielle ou non prélevée si possible
                if full_count == len(final_lines) and full_count > 1:
                    full_count -= 1
                step = 0
                for line in pickable[:full_count]:
                    avail = available_n0(line.sku)
                    qty = min(line.quantity, avail)
                    if qty > 0:
                        consume_n0(
                            line.sku,
                            qty,
                            line_ids[line.sku],
                            pending.received_at + timedelta(minutes=30 + step),
                            picks,
                        )
                        step += 1
                if full_count < len(pickable):
                    partial_line = pickable[full_count]
                    avail = available_n0(partial_line.sku)
                    if avail >= 1 and partial_line.quantity > 1:
                        partial_qty = min(avail, max(1, partial_line.quantity // 2))
                        if partial_qty >= partial_line.quantity:
                            partial_qty = partial_line.quantity - 1
                        if partial_qty >= 1:
                            consume_n0(
                                partial_line.sku,
                                partial_qty,
                                line_ids[partial_line.sku],
                                pending.received_at + timedelta(minutes=30 + step),
                                picks,
                            )

        orders_out.append(
            OrderRecord(
                numeric_id=pending.numeric_id,
                order=StoreOrder(
                    id=pending.order_id,
                    store=pending.store_name,
                    lines=tuple(final_lines),
                ),
                store_id=pending.store_id,
                received_at=pending.received_at,
                state=final_state,
                line_numeric_ids=line_ids,
                picks=tuple(picks),
                filmed_at=filmed_at,
                shipped_at=shipped_at,
                shipping_ref=shipping_ref,
            )
        )

    return tuple(orders_out), tuple(movements)


def build_environments() -> EnvironmentDataset:
    """Construit l’ensemble des scénarios déterministes de test."""
    rng = random.Random(SEED)
    counters = _Counters()
    products = _generate_products(rng)
    sites_out: list[SiteScenario] = []

    for spec in _SITE_SPECS:
        site = SiteDefinition(
            id=spec.site_id,
            name=spec.name,
            dimensions=SiteDimensions(
                length_m=spec.length_m,
                width_m=spec.width_m,
                height_m=spec.height_m,
            ),
        )
        layout, rack_settings, patterns, aisle_plan, bay_band_map = _build_geometry(
            spec, site
        )
        vehicles = _build_vehicles(spec, aisle_plan, layout)
        assignments, mutable_pallets = _populate_stock(
            spec, site, patterns, rng, counters
        )
        stores = _build_stores(spec, counters)
        pending_orders = _plan_orders(spec, stores, rng, counters)
        orders, movements = _simulate_picks_and_movements(
            spec, mutable_pallets, pending_orders, vehicles, counters
        )
        pallets_out = tuple(
            PalletRecord(
                numeric_id=mp.numeric_id,
                pallet=Pallet(
                    id=mp.pallet_id,
                    sku=mp.sku,
                    quantity=mp.quantity,
                    length_m=mp.length_m,
                    width_m=mp.width_m,
                    height_m=mp.height_m,
                ),
                initial_quantity=mp.initial_quantity,
                received_at=mp.received_at,
                initial_location=mp.initial_location,
                current_location=mp.current_location,
                state=mp.state,
            )
            for mp in mutable_pallets
        )
        sites_out.append(
            SiteScenario(
                site=site,
                template=spec.template,
                layout=layout,
                rack_settings=rack_settings,
                patterns=patterns,
                aisle_plan=aisle_plan,
                vehicles=vehicles,
                assignments=assignments,
                bay_band_map=bay_band_map,
                pallets=pallets_out,
                stores=stores,
                orders=orders,
                movements=movements,
                expected_diagnostics=spec.expected_diagnostics,
                edge_cases=spec.edge_cases,
            )
        )

    return EnvironmentDataset(products=products, sites=tuple(sites_out))
