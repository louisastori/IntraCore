"""Paramètres de simulation par défaut dérivés de l’état d’un site."""

from math import cos, pi, sin
from typing import TYPE_CHECKING

from intracore.aisles import Point
from intracore.domain import SiteDefinition, VehicleCategory, VehicleState
from intracore.layout import LayoutElement, LayoutKind
from intracore.pallet_inventory import RackLocation
from intracore.pallet_packing import MAX_ITEMS, Deck
from intracore.rack_storage import rack_slots
from intracore.robotic_arm import ArmModel, JointLimit, Point3
from intracore.serpentine_navigation import SerpentineConfig
from intracore.vehicle_kinematics import (
    KinematicGeometry,
    MotionCommand,
    MotionLimits,
    SteeredAxle,
    VehicleKinematics,
)

if TYPE_CHECKING:
    from intracore.digital_twin import (
        ReceivingAssignment,
        TwinParameters,
        TwinScenario,
    )

# Paramètres provisoires de simulation (unités SI) utilisés lorsqu’aucun profil
# personnalisé n’est fourni par le client bureau.
DEFAULT_ARM_MODEL = ArmModel(
    mount=Point3(x_m=0.0, y_m=0.0, z_m=0.8),
    upper_length_m=1.6,
    forearm_length_m=1.4,
    upper_radius_m=0.05,
    forearm_radius_m=0.04,
    payload_kg=10.0,
    yaw_limit=JointLimit(min_rad=-pi, max_rad=pi),
    shoulder_limit=JointLimit(min_rad=-2.4, max_rad=2.4),
    elbow_limit=JointLimit(min_rad=-2.95, max_rad=2.95),
)
DEFAULT_PALLET_DECK = Deck(length_m=1.2, width_m=0.8, height_m=1.4, max_load_kg=500.0)
DEFAULT_DECK_ORIGIN = Point3(x_m=0.45, y_m=-0.5, z_m=0.5)

PROVISIONAL_KINEMATICS_1B = VehicleKinematics(
    geometry=KinematicGeometry(
        steered_axle=SteeredAxle.REAR,
        wheelbase_m=1.45,
        width_m=0.81,
        front_overhang_m=0.45,
        rear_overhang_m=0.35,
    ),
    laden=MotionLimits(forward_m_s=2.0, reverse_m_s=1.2, steering_rad=0.65),
    unladen=MotionLimits(forward_m_s=2.5, reverse_m_s=1.5, steering_rad=0.75),
)

PROVISIONAL_KINEMATICS_5 = VehicleKinematics(
    geometry=KinematicGeometry(
        steered_axle=SteeredAxle.REAR,
        wheelbase_m=1.41,
        width_m=1.27,
        front_overhang_m=0.55,
        rear_overhang_m=0.40,
    ),
    laden=MotionLimits(forward_m_s=2.2, reverse_m_s=1.6, steering_rad=0.70),
    unladen=MotionLimits(forward_m_s=2.8, reverse_m_s=2.0, steering_rad=0.80),
)


def _require_zone(
    elements: tuple[LayoutElement, ...], kind: LayoutKind, label: str
) -> LayoutElement:
    matches = sorted(
        (element for element in elements if element.kind == kind),
        key=lambda element: element.id,
    )
    if not matches:
        raise ValueError(f"Aucune zone de {label} n’est configurée sur ce site.")
    return matches[0]


def _default_arrivals(
    scenario: "TwinScenario",
) -> "tuple[ReceivingAssignment, ...]":
    from intracore.digital_twin import ReceivingAssignment

    inventory = scenario.inventory
    slots = rack_slots(scenario.site, scenario.patterns)
    occupied: set[RackLocation] = set(inventory.locations.values())
    placed_skus = {
        pallet.sku
        for pallet in inventory.pallets
        if pallet.id in inventory.locations and pallet.quantity > 0
    }
    arrivals: list[ReceivingAssignment] = []
    for line in scenario.order.lines:
        if line.sku in placed_skus or len(arrivals) >= MAX_ITEMS:
            continue
        candidate_pallets = sorted(
            (
                pallet
                for pallet in inventory.pallets
                if pallet.sku == line.sku
                and pallet.quantity > 0
                and pallet.id not in inventory.locations
            ),
            key=lambda pallet: pallet.id,
        )
        for pallet in candidate_pallets:
            target = next(
                (
                    location
                    for location, geometry in sorted(
                        slots.items(),
                        key=lambda item: (item[0].bay_id, item[1].level.height_m),
                    )
                    if geometry.level.role == "reserve"
                    and location not in occupied
                    and inventory.assignments.get(location.bay_id) == pallet.sku
                    and geometry.fits(pallet)
                ),
                None,
            )
            if target is not None:
                arrivals.append(
                    ReceivingAssignment(pallet_id=pallet.id, reserve=target)
                )
                occupied.add(target)
                placed_skus.add(pallet.sku)
                break
    return tuple(arrivals)


def default_twin_parameters(scenario: "TwinScenario") -> "TwinParameters":
    """Dérive des paramètres de rejeu déterministes depuis l’état du site."""
    from intracore.digital_twin import TwinParameters

    receiving = _require_zone(
        scenario.layout.elements, LayoutKind.RECEIVING, "réception"
    )
    wrapping = _require_zone(scenario.layout.elements, LayoutKind.WRAPPING, "filmage")
    dispatch = _require_zone(
        scenario.layout.elements, LayoutKind.DISPATCH, "expédition"
    )
    internal = sorted(
        (
            aisle.definition
            for aisle in scenario.aisles.aisles
            if aisle.definition.kind == "internal"
        ),
        key=lambda definition: definition.id,
    )
    if not internal:
        raise ValueError("Aucune allée interne n’est configurée sur ce site.")
    first = internal[0]
    if first.horizontal():
        span = abs(first.end.x_m - first.start.x_m)
        offset = min(0.5, span / 2)
        start_1b = Point(
            x_m=round(min(first.start.x_m, first.end.x_m) + offset, 3),
            y_m=round(first.start.y_m, 3),
        )
    else:
        span = abs(first.end.y_m - first.start.y_m)
        offset = min(0.5, span / 2)
        start_1b = Point(
            x_m=round(first.start.x_m, 3),
            y_m=round(min(first.start.y_m, first.end.y_m) + offset, 3),
        )
    return TwinParameters(
        arrivals=_default_arrivals(scenario),
        receiving_zone=receiving.id,
        wrapping_zone=wrapping.id,
        dispatch_zone=dispatch.id,
        start_1b=start_1b,
        serpentine=SerpentineConfig(
            order=tuple(definition.id for definition in internal),
            first_forward=True,
        ),
        pallet=DEFAULT_PALLET_DECK,
        deck_origin=DEFAULT_DECK_ORIGIN,
        arm=DEFAULT_ARM_MODEL,
        speed_1b_m_s=1.1,
        speed_5_m_s=1.2,
        handling_ms=4_000,
        pick_ms=1_500,
        wrap_ms=5_000,
    )


def default_fleet_profiles(
    vehicles: tuple[VehicleState, ...],
) -> dict[str, VehicleKinematics]:
    """Retourne les profils cinématiques provisoires de simulation pour chaque chariot."""
    return {
        vehicle.id: (
            PROVISIONAL_KINEMATICS_1B
            if vehicle.category == VehicleCategory.CATEGORY_1B
            else PROVISIONAL_KINEMATICS_5
        )
        for vehicle in vehicles
    }


def patrol_commands(
    site: SiteDefinition,
    vehicles: tuple[VehicleState, ...],
    directions: dict[str, float],
    blocked_ids: set[str],
) -> dict[str, MotionCommand]:
    """Calcule des consignes déterministes de va-et-vient dans le bâtiment."""
    length_m = site.dimensions.length_m
    width_m = site.dimensions.width_m
    dock = round(length_m * 0.1, 3)
    min_x = min(dock + 3.0, length_m * 0.25)
    max_x = max(length_m - dock - 3.5, length_m * 0.75)
    min_y = min(2.0, width_m * 0.2)
    max_y = max(width_m - 3.0, width_m * 0.8)

    commands: dict[str, MotionCommand] = {}
    for vehicle in vehicles:
        direction = directions.get(vehicle.id, 1.0)
        if vehicle.id in blocked_ids:
            direction = -direction
        heading = vehicle.pose.heading_rad
        along_x = abs(cos(heading)) >= abs(sin(heading))
        if along_x:
            if vehicle.pose.x_m >= max_x:
                direction = -1.0 if cos(heading) >= 0 else 1.0
            elif vehicle.pose.x_m <= min_x:
                direction = 1.0 if cos(heading) >= 0 else -1.0
        else:
            if vehicle.pose.y_m >= max_y:
                direction = -1.0 if sin(heading) >= 0 else 1.0
            elif vehicle.pose.y_m <= min_y:
                direction = 1.0 if sin(heading) >= 0 else -1.0
        directions[vehicle.id] = direction
        if vehicle.category == VehicleCategory.CATEGORY_1B:
            speed = 1.2 if direction > 0 else -0.9
            commands[vehicle.id] = MotionCommand(
                speed_m_s=speed, steering_rad=0.0, load="laden"
            )
        else:
            speed = 1.4 if direction > 0 else -1.1
            commands[vehicle.id] = MotionCommand(
                speed_m_s=speed, steering_rad=0.0, load="unladen"
            )
    return commands
