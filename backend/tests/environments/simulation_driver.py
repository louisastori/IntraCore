"""Pilote de simulation de commandes (jumeau numérique) et de trafic temps réel."""

from __future__ import annotations

import json
import math
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from intracore.aisles import Point, build_network
from intracore.collision_detection import fixed_obstacles
from intracore.digital_twin import ReceivingAssignment, TwinParameters
from intracore.domain import VehicleCategory, VehicleState
from intracore.pallet_inventory import RackLocation
from intracore.pallet_packing import Deck
from intracore.robotic_arm import ArmModel, JointLimit, Point3
from intracore.serpentine_navigation import SerpentineConfig
from intracore.serpentine_patrol import SerpentinePatrol
from intracore.simulation_defaults import patrol_commands
from intracore.storage import write_json_atomic
from intracore.vehicle_kinematics import (
    KinematicGeometry,
    MotionLimits,
    SteeredAxle,
    VehicleKinematics,
)
from tests.environments.scenarios import EnvironmentDataset, SiteScenario

# Profils cinématiques de simulation (cotes provisoires en unités SI).
KINEMATICS_1B = VehicleKinematics(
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

KINEMATICS_5 = VehicleKinematics(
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

DEFAULT_ARM = ArmModel(
    mount=Point3(x_m=0.0, y_m=0.0, z_m=0.8),
    upper_length_m=1.6,
    forearm_length_m=1.4,
    upper_radius_m=0.05,
    forearm_radius_m=0.04,
    payload_kg=10.0,
    yaw_limit=JointLimit(min_rad=-math.pi, max_rad=math.pi),
    shoulder_limit=JointLimit(min_rad=-2.4, max_rad=2.4),
    elbow_limit=JointLimit(min_rad=-2.95, max_rad=2.95),
)


@dataclass(frozen=True)
class OrderSimulationSummary:
    slug: str
    site_id: str
    order_id: str
    description: str
    status_code: int
    blocked_phase: str | None
    blocked_message: str | None
    phases: tuple[str, ...]
    picked_units: int
    replenished_pallets: int
    stored_pallets: int
    dispatched_orders: int
    distance_1b_m: float
    distance_5_m: float
    elapsed_ms: int


def _twin_parameters(
    scenario: SiteScenario,
    *,
    arrivals: tuple[ReceivingAssignment, ...] = (),
) -> TwinParameters:
    internal = [a for a in scenario.aisle_plan.aisles if a.kind == "internal"]
    first = internal[0]
    return TwinParameters(
        arrivals=arrivals,
        receiving_zone="reception",
        wrapping_zone="filmage",
        dispatch_zone="expedition",
        start_1b=Point(
            x_m=round(first.start.x_m, 3),
            y_m=round(first.start.y_m, 3),
        ),
        serpentine=SerpentineConfig(
            order=tuple(aisle.id for aisle in internal),
            first_forward=True,
        ),
        pallet=Deck(length_m=1.2, width_m=0.8, height_m=1.4, max_load_kg=500.0),
        deck_origin=Point3(x_m=0.45, y_m=-0.5, z_m=0.5),
        arm=DEFAULT_ARM,
        speed_1b_m_s=1.1,
        speed_5_m_s=1.2,
        handling_ms=4_000,
        pick_ms=1_500,
        wrap_ms=5_000,
    )


def _select_simulable_order(
    client: TestClient, scenario: SiteScenario
) -> tuple[str, dict[str, Any]] | None:
    params = _twin_parameters(scenario).model_dump(mode="json")
    for order_rec in scenario.orders:
        total_units = sum(line.quantity for line in order_rec.order.lines)
        if total_units > 60:
            continue
        response = client.post(
            f"/api/v1/sites/{scenario.site.id}/orders/{order_rec.order.id}/simulation",
            json=params,
        )
        if response.is_success:
            payload = response.json()
            if (
                payload.get("blocked") is None
                and payload["stats"]["dispatched_orders"] == 1
            ):
                return order_rec.order.id, payload
    return None


def generate_order_simulations(
    env: EnvironmentDataset,
    client: TestClient,
    simulations_dir: Path,
) -> list[OrderSimulationSummary]:
    """Exécute et enregistre des rejeux de commandes vérifiés sur les sites de test."""
    simulations_dir.mkdir(parents=True, exist_ok=True)
    by_id = {scenario.site.id: scenario for scenario in env.sites}
    summaries: list[OrderSimulationSummary] = []

    def record(
        slug: str,
        site_id: str,
        order_id: str,
        description: str,
        status_code: int,
        payload: dict[str, Any],
    ) -> None:
        write_json_atomic(
            simulations_dir / f"{slug}.json",
            json.dumps(
                {
                    "slug": slug,
                    "site_id": site_id,
                    "order_id": order_id,
                    "description": description,
                    "status_code": status_code,
                    "replay": payload,
                },
                sort_keys=True,
                indent=2,
                ensure_ascii=False,
            ),
        )
        blocked = payload.get("blocked") if status_code == 200 else None
        stats = payload.get("stats") if status_code == 200 else None
        events = payload.get("events", []) if status_code == 200 else []
        phases = tuple(dict.fromkeys(event["phase"] for event in events))
        summaries.append(
            OrderSimulationSummary(
                slug=slug,
                site_id=site_id,
                order_id=order_id,
                description=description,
                status_code=status_code,
                blocked_phase=blocked["phase"] if blocked else None,
                blocked_message=blocked["message"] if blocked else None,
                phases=phases,
                picked_units=int(stats["picked_units"]) if stats else 0,
                replenished_pallets=int(stats["replenished_pallets"]) if stats else 0,
                stored_pallets=int(stats["stored_pallets"]) if stats else 0,
                dispatched_orders=int(stats["dispatched_orders"]) if stats else 0,
                distance_1b_m=round(float(stats["distance_1b_m"]), 3) if stats else 0.0,
                distance_5_m=round(float(stats["distance_5_m"]), 3) if stats else 0.0,
                elapsed_ms=int(stats["elapsed_ms"]) if stats else 0,
            )
        )

    # 1. test-mini : préparation complète rapide (1B + bras robot + filmage + expédition)
    mini = by_id["test-mini"]
    mini_order = mini.orders[0].order.id
    res_mini = client.post(
        f"/api/v1/sites/test-mini/orders/{mini_order}/simulation",
        json=_twin_parameters(mini).model_dump(mode="json"),
    )
    if not res_mini.is_success or res_mini.json().get("blocked") is not None:
        raise RuntimeError(
            f"La simulation complète sur test-mini a échoué : {res_mini.text}"
        )
    record(
        "test-mini-complet",
        "test-mini",
        mini_order,
        "Préparation complète sur petit site (prélèvement bras robot, filmage, expédition)",
        res_mini.status_code,
        res_mini.json(),
    )

    # 2. test-stock TST-00041 : N0 vide -> réapprovisionnement par chariot 5 + prélèvement 1B
    stock = by_id["test-stock"]
    order_41 = next(
        o.order.id for o in stock.orders if o.order.lines[0].sku == "TST-00041"
    )
    res_41 = client.post(
        f"/api/v1/sites/test-stock/orders/{order_41}/simulation",
        json=_twin_parameters(stock).model_dump(mode="json"),
    )
    if (
        not res_41.is_success
        or res_41.json().get("blocked") is not None
        or res_41.json()["stats"]["replenished_pallets"] < 1
    ):
        raise RuntimeError(
            f"Simulation réapprovisionnement test-stock échouée : {res_41.text}"
        )
    record(
        "test-stock-reappro-chariot-5",
        "test-stock",
        order_41,
        "Réapprovisionnement N0 par chariot 5 puis prélèvement 1B et expédition (TST-00041)",
        res_41.status_code,
        res_41.json(),
    )

    # 3. test-stock TST-00046 : cycle complet 6 phases (réception -> stockage -> réappro -> picking -> filmage -> expédition)
    order_46 = next(
        o.order.id for o in stock.orders if o.order.lines[0].sku == "TST-00046"
    )
    pal_46 = next(
        p.pallet.id
        for p in stock.pallets
        if p.pallet.sku == "TST-00046" and p.current_location is None
    )
    bay_46 = next(bay for bay, sku in stock.assignments.items() if sku == "TST-00046")
    params_46 = _twin_parameters(
        stock,
        arrivals=(
            ReceivingAssignment(
                pallet_id=pal_46,
                reserve=RackLocation(bay_id=bay_46, level_id="N1"),
            ),
        ),
    )
    res_46 = client.post(
        f"/api/v1/sites/test-stock/orders/{order_46}/simulation",
        json=params_46.model_dump(mode="json"),
    )
    if (
        not res_46.is_success
        or res_46.json().get("blocked") is not None
        or res_46.json()["stats"]["stored_pallets"] < 1
        or res_46.json()["stats"]["replenished_pallets"] < 1
    ):
        raise RuntimeError(f"Simulation 6 phases test-stock échouée : {res_46.text}")
    record(
        "test-stock-cycle-6-phases",
        "test-stock",
        order_46,
        "Cycle complet 6 phases : réception, stockage, réappro N0, prélèvement robot, filmage, expédition (TST-00046)",
        res_46.status_code,
        res_46.json(),
    )

    # 4. test-stock TST-00042 : cas limite rupture totale (bloqué avant expédition)
    order_42 = next(
        o.order.id for o in stock.orders if o.order.lines[0].sku == "TST-00042"
    )
    res_42 = client.post(
        f"/api/v1/sites/test-stock/orders/{order_42}/simulation",
        json=_twin_parameters(stock).model_dump(mode="json"),
    )
    if not res_42.is_success or res_42.json().get("blocked") is None:
        raise RuntimeError(f"La rupture TST-00042 aurait dû bloquer : {res_42.text}")
    record(
        "test-stock-rupture-bloquee",
        "test-stock",
        order_42,
        "Cas limite rupture totale sur TST-00042 : blocage propre sans expédition",
        res_42.status_code,
        res_42.json(),
    )

    # 5. test-standard : commande complète multi-allées
    standard = by_id["test-standard"]
    found_std = _select_simulable_order(client, standard)
    if found_std is None:
        raise RuntimeError("Aucune commande simulable trouvée sur test-standard.")
    record(
        "test-standard-multi-allees",
        "test-standard",
        found_std[0],
        "Préparation multi-allées en serpentin sur site standard",
        200,
        found_std[1],
    )

    # 6. test-commandes : contention monoligne réussie + commande massive rejetée (409)
    cmd_site = by_id["test-commandes"]
    found_cmd = _select_simulable_order(client, cmd_site)
    if found_cmd is None:
        raise RuntimeError("Aucune commande simulable trouvée sur test-commandes.")
    record(
        "test-commandes-contention",
        "test-commandes",
        found_cmd[0],
        "Commande simulée sur le site test-commandes",
        200,
        found_cmd[1],
    )

    massive = max(
        cmd_site.orders,
        key=lambda rec: sum(line.quantity for line in rec.order.lines),
    )
    res_massive = client.post(
        f"/api/v1/sites/test-commandes/orders/{massive.order.id}/simulation",
        json=_twin_parameters(cmd_site).model_dump(mode="json"),
    )
    record(
        "test-commandes-massive-rejetee",
        "test-commandes",
        massive.order.id,
        "Cas limite commande massive (30 lignes × 500–2000 unités > capacité palette)",
        res_massive.status_code,
        res_massive.json(),
    )

    write_json_atomic(
        simulations_dir / "index.json",
        json.dumps(
            {
                "schema_version": "1",
                "simulations": [
                    {
                        "slug": s.slug,
                        "site_id": s.site_id,
                        "order_id": s.order_id,
                        "description": s.description,
                        "status_code": s.status_code,
                        "blocked_phase": s.blocked_phase,
                        "blocked_message": s.blocked_message,
                        "phases": list(s.phases),
                        "picked_units": s.picked_units,
                        "replenished_pallets": s.replenished_pallets,
                        "stored_pallets": s.stored_pallets,
                        "dispatched_orders": s.dispatched_orders,
                        "distance_1b_m": s.distance_1b_m,
                        "distance_5_m": s.distance_5_m,
                        "elapsed_ms": s.elapsed_ms,
                    }
                    for s in summaries
                ],
            },
            sort_keys=True,
            indent=2,
            ensure_ascii=False,
        ),
    )
    return summaries


def build_traffic_profiles(scenario: SiteScenario) -> dict[str, dict[str, Any]]:
    """Construit les profils cinématiques de simulation pour toute la flotte du site."""
    return {
        vehicle.id: (
            KINEMATICS_1B
            if vehicle.category == VehicleCategory.CATEGORY_1B
            else KINEMATICS_5
        ).model_dump(mode="json")
        for vehicle in scenario.vehicles
    }


def _build_patrol(scenario: SiteScenario, step_ms: int) -> SerpentinePatrol:
    profiles = {
        vehicle.id: (
            KINEMATICS_1B
            if vehicle.category == VehicleCategory.CATEGORY_1B
            else KINEMATICS_5
        )
        for vehicle in scenario.vehicles
    }
    network = build_network(
        scenario.site, scenario.aisle_plan, scenario.layout, scenario.patterns
    )
    obstacles = fixed_obstacles(scenario.layout, scenario.patterns)
    return SerpentinePatrol(
        scenario.site,
        network,
        obstacles,
        profiles,
        step_ms=step_ms,
        layout=scenario.layout,
    )


def _commands_for_tick(
    scenario: SiteScenario,
    patrol: SerpentinePatrol,
    snapshot_vehicles: list[dict[str, Any]],
    directions: dict[str, float],
    blocked: set[str],
) -> dict[str, dict[str, Any]]:
    vehicles = tuple(VehicleState.model_validate(item) for item in snapshot_vehicles)
    patrol_cmds = patrol.commands(vehicles)
    free_vehicles = tuple(
        vehicle
        for vehicle in vehicles
        if vehicle.category != VehicleCategory.CATEGORY_1B
        and vehicle.id not in patrol_cmds
    )
    commands = patrol_commands(scenario.site, free_vehicles, directions, blocked)
    commands.update(patrol_cmds)
    return {
        vehicle_id: command.model_dump(mode="json")
        for vehicle_id, command in commands.items()
    }


@dataclass(frozen=True)
class TrafficRunReport:
    site_id: str
    session_id: str
    ticks_executed: int
    accepted_moves: int
    blocked_moves: int
    vehicles_moved: int


def drive_traffic_in_client(
    client: TestClient,
    scenario: SiteScenario,
    *,
    steps: int = 12,
    step_ms: int = 250,
) -> TrafficRunReport:
    """Exécute une session de trafic contrôlée sur TestClient et retourne son bilan."""
    site_id = scenario.site.id
    profiles = build_traffic_profiles(scenario)
    patrol = _build_patrol(scenario, step_ms)
    opened = client.post(
        f"/api/v1/sites/{site_id}/simulation",
        json={"step_ms": step_ms, "traffic_enabled": True, "profiles": profiles},
    )
    if not opened.is_success:
        raise RuntimeError(
            f"Ouverture de session impossible pour {site_id} ({opened.status_code}) : {opened.text}"
        )
    data = opened.json()
    session_id = str(data["session_id"])
    initial_poses = {
        v["id"]: (v["pose"]["x_m"], v["pose"]["y_m"])
        for v in data["frame"]["snapshot"]["vehicles"]
    }
    current_vehicles = data["frame"]["snapshot"]["vehicles"]
    directions: dict[str, float] = {}
    blocked_ids: set[str] = set()
    accepted = 0
    blocked = 0

    for tick in range(steps):
        commands = _commands_for_tick(
            scenario, patrol, current_vehicles, directions, blocked_ids
        )
        step_resp = client.post(
            f"/api/v1/sites/{site_id}/simulation/step",
            json={
                "session_id": session_id,
                "expected_tick": tick,
                "commands": commands,
            },
        )
        if not step_resp.is_success:
            raise RuntimeError(
                f"Pas {tick} refusé pour {site_id} ({step_resp.status_code}) : {step_resp.text}"
            )
        supervision = client.get(f"/api/v1/sites/{site_id}/simulation/supervision")
        if not supervision.is_success:
            raise RuntimeError(f"Lecture supervision échouée pour {site_id}.")
        sup_data = supervision.json()
        current_vehicles = sup_data["frame"]["snapshot"]["vehicles"]
        accepted_ids: set[str] = set()
        blocked_ids = set()
        for path in sup_data["paths"]:
            if path["accepted"]:
                accepted += 1
                accepted_ids.add(str(path["vehicle_id"]))
            else:
                blocked += 1
                blocked_ids.add(str(path["vehicle_id"]))
        patrol.update(accepted_ids)

    moved = sum(
        1
        for v in current_vehicles
        if (v["pose"]["x_m"], v["pose"]["y_m"]) != initial_poses[v["id"]]
    )
    return TrafficRunReport(
        site_id=site_id,
        session_id=session_id,
        ticks_executed=steps,
        accepted_moves=accepted,
        blocked_moves=blocked,
        vehicles_moved=moved,
    )


def _http_json(
    method: str, url: str, body: dict[str, Any] | None = None
) -> dict[str, Any]:
    encoded = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json"} if body is not None else {}
    req = urllib.request.Request(url, data=encoded, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            raw = response.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"Erreur HTTP {error.code} sur {method} {url} : {detail}"
        ) from error
    except urllib.error.URLError as error:
        raise RuntimeError(f"Backend injoignable sur {url} : {error.reason}") from error


def drive_traffic_http(
    base_url: str,
    scenarios: tuple[SiteScenario, ...],
    *,
    steps: int | None = 120,
    step_ms: int = 250,
    interval_ms: int = 250,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> list[TrafficRunReport]:
    """Ouvre et anime des sessions de trafic en direct sur un serveur HTTP IntraCore."""
    root = base_url.rstrip("/")
    active: list[
        tuple[
            SiteScenario,
            SerpentinePatrol,
            str,
            int,
            list[dict[str, Any]],
            dict[str, float],
            set[str],
            dict[str, tuple[float, float]],
            list[int],
        ]
    ] = []

    for scenario in scenarios:
        sid = scenario.site.id
        # Fermer une session éventuelle avant réouverture propre
        try:
            existing = _http_json("GET", f"{root}/api/v1/sites/{sid}/simulation")
            if "session_id" in existing:
                _http_json(
                    "DELETE",
                    f"{root}/api/v1/sites/{sid}/simulation?session_id={existing['session_id']}",
                )
        except RuntimeError:
            pass
        opened = _http_json(
            "POST",
            f"{root}/api/v1/sites/{sid}/simulation",
            {
                "step_ms": step_ms,
                "traffic_enabled": True,
                "profiles": build_traffic_profiles(scenario),
            },
        )
        vehicles = opened["frame"]["snapshot"]["vehicles"]
        initial = {v["id"]: (v["pose"]["x_m"], v["pose"]["y_m"]) for v in vehicles}
        active.append(
            (
                scenario,
                _build_patrol(scenario, step_ms),
                str(opened["session_id"]),
                0,
                vehicles,
                {},
                set(),
                initial,
                [0, 0],
            )
        )

    tick_count = 0
    try:
        while steps is None or tick_count < steps:
            for index, (
                scenario,
                patrol,
                session_id,
                tick,
                vehicles,
                directions,
                blocked_ids,
                initial,
                stats,
            ) in enumerate(active):
                sid = scenario.site.id
                commands = _commands_for_tick(
                    scenario, patrol, vehicles, directions, blocked_ids
                )
                _http_json(
                    "POST",
                    f"{root}/api/v1/sites/{sid}/simulation/step",
                    {
                        "session_id": session_id,
                        "expected_tick": tick,
                        "commands": commands,
                    },
                )
                sup = _http_json(
                    "GET", f"{root}/api/v1/sites/{sid}/simulation/supervision"
                )
                new_vehicles = sup["frame"]["snapshot"]["vehicles"]
                accepted_ids: set[str] = set()
                next_blocked: set[str] = set()
                for path in sup["paths"]:
                    if path["accepted"]:
                        stats[0] += 1
                        accepted_ids.add(str(path["vehicle_id"]))
                    else:
                        stats[1] += 1
                        next_blocked.add(str(path["vehicle_id"]))
                patrol.update(accepted_ids)
                active[index] = (
                    scenario,
                    patrol,
                    session_id,
                    tick + 1,
                    new_vehicles,
                    directions,
                    next_blocked,
                    initial,
                    stats,
                )
            tick_count += 1
            if interval_ms > 0 and (steps is None or tick_count < steps):
                sleep_fn(interval_ms / 1000.0)
    except KeyboardInterrupt:
        pass

    return [
        TrafficRunReport(
            site_id=scenario.site.id,
            session_id=session_id,
            ticks_executed=tick,
            accepted_moves=stats[0],
            blocked_moves=stats[1],
            vehicles_moved=sum(
                1
                for v in vehicles
                if (v["pose"]["x_m"], v["pose"]["y_m"]) != initial[v["id"]]
            ),
        )
        for scenario, _, session_id, tick, vehicles, _, _, initial, stats in active
    ]
