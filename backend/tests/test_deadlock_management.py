from intracore.collision_detection import CollisionEvent
from intracore.deadlock_management import resolve_deadlocks, wait_cycles
from intracore.domain import VehicleCategory
from intracore.forklift_priority import TrafficDecision
from intracore.traffic_reservations import ReservationBook
from tests.test_traffic_reservations import occupancy


def test_finds_whole_cycles_and_ignores_chains() -> None:
    assert wait_cycles({"a": ["b"], "b": ["c"], "c": ["a"], "d": ["e"]}) == (
        ("a", "b", "c"),
    )
    assert wait_cycles({"a": ["b"], "b": ["c"], "c": []}) == ()
    assert wait_cycles({"m": ["m"], "y": ["z"], "z": ["y"]}) == (("m",), ("y", "z"))


def test_releases_only_future_reservations_and_prefers_yielding_one_b() -> None:
    book = ReservationBook()
    current = occupancy(4, 4, 0, 100)
    next_a = occupancy(4, 4, 100, 200)
    next_b = occupancy(15, 15, 100, 200)
    assert book.replace("a", (current, next_a)) == ()
    assert book.replace("b", (next_b,)) == ()
    book.advance(50)
    decisions = (TrafficDecision("b", ("a",), ()), TrafficDecision("a", ("b",), ()))
    categories = {"a": VehicleCategory.CATEGORY_1B, "b": VehicleCategory.CATEGORY_5}
    (event,) = resolve_deadlocks(book, decisions, categories)
    assert (event.vehicles, event.yielding, event.released) == (("a", "b"), "a", 1)
    assert book.reservations() == (("a", current), ("b", next_b))


def test_detected_physical_contact_keeps_the_stop_without_a_future_slot() -> None:
    book = ReservationBook()
    contact = CollisionEvent("vehicle", "a", "b", 0)
    decisions = (
        TrafficDecision("a", (), (contact,)),
        TrafficDecision("b", (), (contact,)),
    )
    categories = {"a": VehicleCategory.CATEGORY_1B, "b": VehicleCategory.CATEGORY_5}
    (event,) = resolve_deadlocks(book, decisions, categories)
    assert event.vehicles == ("a", "b")
    assert event.yielding is None and event.released == 0
