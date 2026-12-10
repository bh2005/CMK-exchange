#!/usr/bin/env python3
"""Baut den Aufruf des Spezialagenten aus der Regel."""
from collections.abc import Iterator

from pydantic import BaseModel

from cmk.server_side_calls.v1 import HostConfig, Secret, SpecialAgentCommand, SpecialAgentConfig


class Params(BaseModel):
    user: str
    password: Secret
    host: str | None = None
    ports: str = "5432"
    database: str = "postgres"
    sequences: bool = True
    builtin: bool = False
    bloat: bool = True


def _commands(params: Params, host_config: HostConfig) -> Iterator[SpecialAgentCommand]:
    args: list[str | Secret] = [
        "--host", params.host or host_config.primary_ip_config.address,
        "--port", params.ports,
        "--user", params.user,
        "--database", params.database,
        "--password-id", params.password,
    ]
    if not params.sequences:
        args.append("--no-sequences")
    if params.builtin:
        args.append("--builtin")
        if not params.bloat:
            args.append("--no-bloat")
    yield SpecialAgentCommand(command_arguments=args)


special_agent_postgres_health = SpecialAgentConfig(
    name="postgres_health",
    parameter_parser=Params.model_validate,
    commands_function=_commands,
)
