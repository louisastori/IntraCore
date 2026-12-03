"""Configuration persistée des scénarios de trafic du site."""

from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from intracore.domain import DisplayName, Identifier
from intracore.storage import write_json_atomic


class TrafficScenario(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: Identifier
    label: DisplayName
    max_ticks: Annotated[int, Field(strict=True, ge=1, le=48)]
    stop_on_refusal: bool = False


class TrafficScenarioList(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    schema_version: Literal["1"] = "1"
    site_id: Identifier
    scenarios: tuple[TrafficScenario, ...] = ()

    @model_validator(mode="after")
    def unique_ids(self) -> Self:
        if len({scenario.id for scenario in self.scenarios}) != len(self.scenarios):
            raise ValueError("Les identifiants des scénarios doivent être uniques.")
        return self


class TrafficScenarioFiles:
    def __init__(self, state_path: Path) -> None:
        self.directory = state_path.with_name(f"{state_path.stem}-traffic-scenarios")

    def read(self, site_id: str) -> TrafficScenarioList:
        try:
            content = (self.directory / f"{site_id}.json").read_text(encoding="utf-8")
        except (FileNotFoundError, NotADirectoryError):
            return TrafficScenarioList(site_id=site_id)
        document = TrafficScenarioList.model_validate_json(content)
        if document.site_id != site_id:
            raise ValueError("Le fichier de scénarios correspond à un autre site.")
        return document

    def save(self, document: TrafficScenarioList) -> None:
        write_json_atomic(
            self.directory / f"{document.site_id}.json",
            document.model_dump_json(indent=2),
        )
