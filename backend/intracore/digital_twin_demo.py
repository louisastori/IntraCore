"""Scénario fictif servant à rejouer la préparation depuis le bureau."""

from math import pi

from intracore.aisles import AisleDefinition, AislePlan, Point, build_network
from intracore.digital_twin import ReceivingAssignment, TwinParameters, TwinScenario
from intracore.domain import SiteDefinition, SiteDimensions
from intracore.layout import AccessSide, LayoutElement, LayoutKind, SiteLayout
from intracore.pallet_inventory import Pallet, PalletInventory, RackLocation
from intracore.pallet_packing import Deck
from intracore.product_catalog import Product
from intracore.racks import RackParameters, calculate_racks
from intracore.robotic_arm import ArmModel, JointLimit, Point3
from intracore.serpentine_navigation import SerpentineConfig
from intracore.store_orders import OrderLine, StoreOrder


def demo_scenario() -> tuple[TwinScenario, TwinParameters]:
    site = SiteDefinition(
        id="site-scenario",
        name="Entrepôt de démonstration",
        dimensions=SiteDimensions(length_m=58, width_m=42, height_m=8),
    )
    storage = tuple(
        element
        for index in range(7)
        for element in (
            LayoutElement(
                id=f"racks-{index + 1}-bas",
                kind=LayoutKind.RACK_AREA,
                x_m=7,
                y_m=round(1.1 + 4.1 * index, 3),
                length_m=26,
                width_m=0.9,
            ),
            LayoutElement(
                id=f"racks-{index + 1}-haut",
                kind=LayoutKind.RACK_AREA,
                x_m=7,
                y_m=round(4.1 + 4.1 * index, 3),
                length_m=26,
                width_m=0.9,
            ),
        )
    )
    receiving_lanes = tuple(
        LayoutElement(
            id=f"reception-{number}",
            kind=LayoutKind.DOCK_BAY,
            parent_id="reception",
            access_side=AccessSide.EAST,
            x_m=0.8,
            y_m=y,
            length_m=3.2,
            width_m=6,
        )
        for number, y in enumerate((1.0, 7.0, 13.0, 19.0, 25.0), 1)
    )
    dispatch_lanes = tuple(
        LayoutElement(
            id=f"depot-{letter}",
            kind=LayoutKind.DOCK_BAY,
            parent_id="expedition",
            access_side=AccessSide.WEST,
            x_m=36.0,
            y_m=y,
            length_m=20.1,
            width_m=5,
        )
        for letter, y in zip("abcde", (26.0, 21.0, 16.0, 6.0, 1.0), strict=True)
    )
    charging = (
        LayoutElement(
            id="borne-recharge",
            kind=LayoutKind.CHARGING,
            x_m=36,
            y_m=33,
            length_m=21,
            width_m=8,
        ),
        LayoutElement(
            id="charge-a",
            kind=LayoutKind.CHARGING_BAY,
            parent_id="borne-recharge",
            access_side=AccessSide.SOUTH,
            x_m=41,
            y_m=34,
            length_m=5,
            width_m=6,
        ),
        LayoutElement(
            id="charge-b",
            kind=LayoutKind.CHARGING_BAY,
            parent_id="borne-recharge",
            access_side=AccessSide.SOUTH,
            x_m=51,
            y_m=34,
            length_m=5,
            width_m=6,
        ),
    )
    layout = SiteLayout(
        schema_version="1",
        site_id=site.id,
        elements=(
            LayoutElement(
                id="reception",
                kind=LayoutKind.RECEIVING,
                x_m=0.8,
                y_m=1,
                length_m=3.2,
                width_m=30,
            ),
            LayoutElement(
                id="expedition",
                kind=LayoutKind.DISPATCH,
                x_m=36.0,
                y_m=1,
                length_m=20.1,
                width_m=30,
            ),
            LayoutElement(
                id="filmage",
                kind=LayoutKind.WRAPPING,
                x_m=36.08,
                y_m=11.0,
                length_m=20.02,
                width_m=5.0,
            ),
            *storage,
            *receiving_lanes,
            *dispatch_lanes,
            *charging,
        ),
    )
    rack = RackParameters(
        orientation="x",
        rows=1,
        bays_per_row=10,
        bay_length_m=2.4,
        bay_depth_m=0.9,
        bay_gap_m=0.15,
        row_gap_m=0,
        offset_x_m=0,
        offset_y_m=0,
        level_heights_m=(0, 1.4, 2.8),
    )
    patterns = calculate_racks(site, layout, {zone.id: rack for zone in storage})
    aisles = tuple(
        AisleDefinition(
            id=f"allee-{index + 1}",
            kind="internal",
            start=Point(x_m=6, y_m=round(3.05 + 4.1 * index, 3)),
            end=Point(x_m=34, y_m=round(3.05 + 4.1 * index, 3)),
            width_m=1.8,
        )
        for index in range(7)
    )
    axes = tuple(
        AisleDefinition(
            id=identifier,
            kind="main",
            start=Point(x_m=x, y_m=1),
            end=Point(x_m=x, y_m=31),
            width_m=2,
        )
        for identifier, x in (("axe-ouest", 5), ("axe-est", 35))
    )
    network = build_network(
        site,
        AislePlan(schema_version="1", site_id=site.id, aisles=(*axes, *aisles)),
        layout,
        patterns,
    )
    products = {
        "DEMO-A": Product(
            sku="DEMO-A",
            name="Carton de démonstration",
            length_m=0.32,
            width_m=0.26,
            height_m=0.2,
            mass_kg=1.2,
            max_top_load_kg=8,
        ),
        "DEMO-B": Product(
            sku="DEMO-B",
            name="Boîte de démonstration",
            length_m=0.26,
            width_m=0.22,
            height_m=0.16,
            mass_kg=0.9,
            max_top_load_kg=0,
        ),
    }
    pallets = (
        Pallet(
            id="palette-a",
            sku="DEMO-A",
            quantity=2,
            length_m=1.2,
            width_m=0.8,
            height_m=0.75,
        ),
        Pallet(
            id="palette-b",
            sku="DEMO-B",
            quantity=5,
            length_m=1.2,
            width_m=0.8,
            height_m=0.7,
        ),
    )
    by_zone = {pattern.zone_id: pattern for pattern in patterns}
    assigned = {
        by_zone["racks-1-bas"].bays[2].id: "DEMO-A",
        by_zone["racks-1-haut"].bays[6].id: "DEMO-B",
    }
    order = StoreOrder(
        id="commande-demo",
        store="Magasin de démonstration",
        lines=(
            OrderLine(sku="DEMO-A", quantity=2),
            OrderLine(sku="DEMO-B", quantity=1),
        ),
    )
    scenario = TwinScenario(
        site=site,
        layout=layout,
        patterns=patterns,
        aisles=network,
        products=products,
        inventory=PalletInventory(
            site_id=site.id, pallets=pallets, assignments=assigned
        ),
        order=order,
    )
    parameters = TwinParameters(
        arrivals=tuple(
            ReceivingAssignment(
                pallet_id=pallet.id, reserve=RackLocation(bay_id=bay, level_id="N1")
            )
            for pallet, bay in zip(pallets, assigned, strict=True)
        ),
        receiving_zone="reception",
        wrapping_zone="filmage",
        dispatch_zone="expedition",
        start_1b=Point(x_m=6, y_m=3.05),
        serpentine=SerpentineConfig(
            order=tuple(aisle.id for aisle in aisles), first_forward=True
        ),
        pallet=Deck(length_m=1.2, width_m=0.8, height_m=1, max_load_kg=25),
        deck_origin=Point3(x_m=0.45, y_m=-0.5, z_m=0.5),
        arm=ArmModel(
            mount=Point3(x_m=0, y_m=0, z_m=0.8),
            upper_length_m=1.2,
            forearm_length_m=1.0,
            upper_radius_m=0.05,
            forearm_radius_m=0.04,
            payload_kg=5,
            yaw_limit=JointLimit(min_rad=-pi, max_rad=pi),
            shoulder_limit=JointLimit(min_rad=-2.4, max_rad=2.4),
            elbow_limit=JointLimit(min_rad=-2.95, max_rad=2.95),
        ),
        speed_1b_m_s=1.1,
        speed_5_m_s=1.2,
        handling_ms=4_000,
        pick_ms=1_500,
        wrap_ms=5_000,
    )
    return scenario, parameters
