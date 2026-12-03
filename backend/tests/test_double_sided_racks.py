"""Tests des racks dos-à-dos de chaque côté des allées et du prélèvement bilatéral."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from intracore.aisles import AisleNetwork, build_network
from intracore.digital_twin import run_twin
from intracore.digital_twin_demo import demo_scenario
from intracore.guided_site import GuidedSiteRequest, _warehouse_plan
from intracore.main import create_app
from intracore.order_route_optimization import waypoint_for_bay
from intracore.racks import RackPattern
from intracore.site_management import SnapshotFile
from tests.environments.scenarios import build_environments
from tests.environments.traffic_fixtures import (
    prepare_maneuver_fixture,
    prepare_traffic_fixtures,
)
from tests.test_layout import EXAMPLE


def _assert_equal_racks_on_both_sides(
    network: AisleNetwork, patterns: tuple[RackPattern, ...], label: str
) -> None:
    internal = sorted(
        (aisle for aisle in network.aisles if aisle.definition.kind == "internal"),
        key=lambda aisle: (round(aisle.definition.start.y_m, 3), aisle.definition.id),
    )
    assert internal, f"{label}: aucune allée interne"
    rows: dict[float, list[str]] = {}
    for aisle in internal:
        rows.setdefault(round(aisle.definition.start.y_m, 3), []).append(
            aisle.definition.id
        )

    counts: dict[str, dict[str, int]] = {
        aisle.definition.id: {"low": 0, "high": 0} for aisle in internal
    }
    for pattern in patterns:
        for bay in pattern.bays:
            wp = waypoint_for_bay(network, bay)
            assert wp is not None, f"{label}: travée {bay.id} sans accès allée"
            aisle_id, side = wp.lane_id.rsplit("-", 1)
            counts[aisle_id][side] += 1

    for row_y, aisle_ids in rows.items():
        low_total = sum(counts[aid]["low"] for aid in aisle_ids)
        high_total = sum(counts[aid]["high"] for aid in aisle_ids)
        assert low_total > 0, f"{label} rangée y={row_y}: aucun rack en dessous"
        assert high_total > 0, f"{label} rangée y={row_y}: aucun rack au-dessus"
        assert low_total == high_total, (
            f"{label} rangée y={row_y}: asymétrie bas={low_total} != haut={high_total}"
        )


def test_guided_warehouse_places_equal_racks_on_both_sides_of_every_aisle() -> None:
    req = GuidedSiteRequest.model_validate(
        {
            "creation_key": "double-rack-key-01",
            "name": "Entrepôt double face",
            "dimensions": {"length_m": 44.0, "width_m": 25.0, "height_m": 6.0},
            "template": "warehouse",
        }
    )
    site = req.site()
    preview = _warehouse_plan(site).preview(site)
    _assert_equal_racks_on_both_sides(preview.aisles, preview.racks, "guided")


def test_demo_and_test_environments_have_double_sided_racks_and_two_sided_picking(
    tmp_path: Path,
) -> None:
    # 1. Démonstration embarquée : racks des deux côtés + prélèvement bas ET haut
    scenario, params = demo_scenario()
    _assert_equal_racks_on_both_sides(scenario.aisles, scenario.patterns, "demo")
    replay = run_twin(scenario, params)
    assert replay.blocked is None, replay.blocked
    assert replay.stats.dispatched_orders == 1

    pick_ys = [
        event.path[-1][1]
        for event in replay.events
        if event.phase == "picking" and event.path
    ]
    aisle1 = next(a for a in scenario.aisles.aisles if a.definition.id == "allee-1")
    center_y = aisle1.definition.start.y_m
    assert any(y < center_y for y in pick_ys), (
        f"Aucun prélèvement côté bas de allee-1 (center_y={center_y}, pick_ys={pick_ys})"
    )
    assert any(y > center_y for y in pick_ys), (
        f"Aucun prélèvement côté haut de allee-1 (center_y={center_y}, pick_ys={pick_ys})"
    )

    # 2. Tous les environnements complets générés
    env = build_environments()
    for site_sc in env.sites:
        if site_sc.template not in ("complet", "incomplet"):
            continue
        net = build_network(
            site_sc.site, site_sc.aisle_plan, site_sc.layout, site_sc.patterns
        )
        _assert_equal_racks_on_both_sides(net, site_sc.patterns, site_sc.site.id)

    # 3. Fixtures trafic et manœuvres
    repository = SnapshotFile(tmp_path / "sites-v1.json", EXAMPLE)
    prepare_traffic_fixtures(repository)
    prepare_maneuver_fixture(repository)
    with TestClient(create_app(repository=repository)) as client:
        for sid in ("test-flotte-simultanee", "test-arret-preventif", "site-scenario"):
            aisles_doc = client.get(f"/api/v1/sites/{sid}/aisles").json()
            racks_doc = client.get(f"/api/v1/sites/{sid}/rack-patterns").json()
            net = AisleNetwork.model_validate(aisles_doc)
            pats = tuple(RackPattern.model_validate(p) for p in racks_doc["patterns"])
            _assert_equal_racks_on_both_sides(net, pats, sid)
