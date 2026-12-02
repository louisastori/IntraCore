"""Sessions locales de simulation propres à chaque instance du backend."""

from dataclasses import dataclass
from http import HTTPStatus
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, ConfigDict

from intracore.domain import Identifier, WarehouseSnapshot
from intracore.simulation_clock import (
    SimulationClock,
    SimulationEngine,
    SimulationFrame,
    StepMilliseconds,
    TickNumber,
)
from intracore.site_management import require_site
from intracore.transport import SnapshotStore
from intracore.vehicle_kinematics import MotionCommand, VehicleKinematics


class StartSimulation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    step_ms: StepMilliseconds
    profiles: dict[Identifier, VehicleKinematics]


class SimulationStep(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: Identifier
    expected_tick: TickNumber
    commands: dict[Identifier, MotionCommand]


class SimulationStatus(BaseModel):
    session_id: Identifier
    step_ms: StepMilliseconds
    frame: SimulationFrame


@dataclass(slots=True)
class _Session:
    id: str
    engine: SimulationEngine
    frame: SimulationFrame

    def status(self) -> SimulationStatus:
        return SimulationStatus(
            session_id=self.id, step_ms=self.engine.clock.step_ms, frame=self.frame
        )


def simulation_router(store: SnapshotStore) -> APIRouter:
    router = APIRouter(prefix="/api/v1/sites/{site_id}/simulation")
    sessions: dict[str, _Session] = {}

    def require_session(site_id: str) -> _Session:
        session = sessions.get(site_id)
        if session is None:
            raise HTTPException(
                HTTPStatus.NOT_FOUND, "Aucune simulation ouverte pour ce site."
            )
        return session

    @router.get("")
    async def current(site_id: str) -> SimulationStatus:
        return require_session(site_id).status()

    @router.post("", status_code=HTTPStatus.CREATED)
    async def start(site_id: str, request: StartSimulation) -> SimulationStatus:
        site = require_site(store, site_id)
        if site.id in sessions:
            raise HTTPException(
                HTTPStatus.CONFLICT, "Une simulation est déjà ouverte pour ce site."
            )
        vehicles = tuple(
            vehicle
            for vehicle in store.current()[1].vehicles
            if vehicle.site_id == site.id
        )
        snapshot = WarehouseSnapshot(
            schema_version="1", sites=(site,), vehicles=vehicles
        )
        engine = SimulationEngine(
            SimulationClock(step_ms=request.step_ms), request.profiles
        )
        try:
            frame = engine.initial(snapshot)
        except ValueError as error:
            raise HTTPException(HTTPStatus.UNPROCESSABLE_ENTITY, str(error)) from error
        session = _Session(uuid4().hex, engine, frame)
        sessions[site.id] = session
        return session.status()

    @router.post("/step")
    async def step(site_id: str, request: SimulationStep) -> SimulationStatus:
        session = require_session(site_id)
        if (
            request.session_id != session.id
            or request.expected_tick != session.frame.tick
        ):
            raise HTTPException(
                HTTPStatus.CONFLICT, "La session ou le numéro de pas a changé."
            )
        try:
            updated = session.engine.advance(session.frame, request.commands)
        except ValueError as error:
            raise HTTPException(HTTPStatus.UNPROCESSABLE_ENTITY, str(error)) from error
        session.frame = updated
        return session.status()

    @router.delete("", status_code=HTTPStatus.NO_CONTENT)
    async def close(site_id: str, session_id: str) -> Response:
        session = require_session(site_id)
        if session.id != session_id:
            raise HTTPException(HTTPStatus.CONFLICT, "La session a changé.")
        del sessions[site_id]
        return Response(status_code=HTTPStatus.NO_CONTENT)

    return router
