import pytest

from intracore.collision_detection import CollisionEvent
from intracore.domain import VehicleCategory
from intracore.forklift_priority import MoveProposal, arbitrate
from intracore.traffic_reservations import ReservationBook
from tests.test_traffic_reservations import occupancy


def test_category_five_wins_only_an_uncommitted_conflict() -> None:
    space = occupancy(4, 4, 0, 100)
    one = MoveProposal("a", VehicleCategory.CATEGORY_1B, (space,))
    five = MoveProposal("z", VehicleCategory.CATEGORY_5, (space,))
    book = ReservationBook()
    winner, waiting = arbitrate(book, (one, five))
    assert winner.vehicle_id == "z" and winner.accepted
    assert waiting.vehicle_id == "a" and waiting.blockers == ("z",)

    committed = ReservationBook()
    assert committed.replace("a", (space,)) == ()
    (waiting,) = arbitrate(committed, (five,))
    assert waiting.blockers == ("a",)
    assert not waiting.accepted


def test_safety_rejection_overrides_priority() -> None:
    space = occupancy(4, 4, 0, 100)
    collision = CollisionEvent("obstacle", "z", "zone:barriere", 0)
    one = MoveProposal("a", VehicleCategory.CATEGORY_1B, (space,))
    five = MoveProposal("z", VehicleCategory.CATEGORY_5, (space,), (collision,))
    book = ReservationBook()
    denied, winner = arbitrate(book, (one, five))
    assert denied.collisions == (collision,) and not denied.accepted
    assert winner.accepted and book.reservations() == (("a", space),)


def test_bad_proposal_does_not_partly_update_the_book() -> None:
    book = ReservationBook()
    book.advance(50)
    first = MoveProposal("a", VehicleCategory.CATEGORY_5, (occupancy(4, 4, 50, 100),))
    second = MoveProposal("b", VehicleCategory.CATEGORY_1B, (occupancy(8, 8, 0, 100),))
    with pytest.raises(ValueError):
        arbitrate(book, (first, second))
    assert book.reservations() == ()
