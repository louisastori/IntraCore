import pytest

from intracore.domain import VehiclePose
from intracore.swept_envelope import swept_envelope
from intracore.traffic_reservations import ReservationBook, TimedOccupancy
from tests.test_vehicle_kinematics import geometry


def occupancy(x: float, y: float, start: int, end: int) -> TimedOccupancy:
    pose = VehiclePose(x_m=x, y_m=y, heading_rad=0)
    return TimedOccupancy(start, end, swept_envelope(geometry(), (pose,))[0])


def test_replacement_is_atomic_and_identifies_blockers() -> None:
    book = ReservationBook()
    initial = occupancy(4, 4, 100, 200)
    occupied = occupancy(10, 4, 100, 200)
    assert book.replace("a", (initial,)) == ()
    assert book.replace("b", (occupied,)) == ()
    before = book.reservations()
    assert book.replace("a", (occupancy(4, 4, 200, 300), occupied)) == ("b",)
    assert book.reservations() == before
    book.release("b")
    assert book.replace("a", (occupied,)) == ()
    assert book.reservations() == (("a", occupied),)


def test_expiration_and_contiguous_slots() -> None:
    book = ReservationBook()
    first = occupancy(4, 4, 100, 200)
    second = occupancy(4, 4, 200, 300)
    assert book.replace("a", (first,)) == ()
    assert book.replace("b", (second,)) == ()
    book.advance(200)
    assert book.reservations() == (("b", second),)
    with pytest.raises(ValueError):
        book.advance(199)
    with pytest.raises(ValueError):
        book.replace("c", (first,))
    assert book.reservations() == (("b", second),)


def test_time_window_must_have_a_positive_duration() -> None:
    with pytest.raises(ValueError):
        occupancy(4, 4, 100, 100)
