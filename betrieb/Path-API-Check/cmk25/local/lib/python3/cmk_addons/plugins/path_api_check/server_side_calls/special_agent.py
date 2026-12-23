#!/usr/bin/env python3
# -*- encoding: utf-8; py-indent-offset: 4 -*-
#
# (c) 2026
#
from __future__ import annotations

from collections.abc import Iterable
from typing import Any, Literal
from pydantic import BaseModel

from cmk.server_side_calls.v1 import (
    replace_macros,
    HostConfig,
    Secret,
    SpecialAgentConfig,
    SpecialAgentCommand,
)
import json, base64

class ServiceEntry(BaseModel):
    check_type: str | None = None
    service_name: Any
    url: str
    request_type: Literal["GET", "POST"]
    # Compatibility for rules saved before auth_type moved to rule level.
    auth_type: Any = None


class Params(BaseModel):
    auth_type: Any = None
    no_cert_validation: bool = False
    lenient_x509: bool = False
    services: list[ServiceEntry]

def _normalize_service_names(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(name).strip() for name in value if str(name).strip()]
    if isinstance(value, tuple):
        return [str(name).strip() for name in value if str(name).strip()]
    name = str(value).strip()
    return [name] if name else []


def _parse_service_name(value: Any) -> tuple[str, list[str]]:
    if isinstance(value, dict):
        prefix_mode = str(value.get("prefix", "auto"))
        return prefix_mode, _normalize_service_names(value.get("name", []))
    if isinstance(value, (list, tuple)) and len(value) == 2:
        return str(value[0]), _normalize_service_names(value[1])
    return "auto", _normalize_service_names(value)


def _parse_cascading(value: Any) -> tuple[str | None, dict[str, Any]]:
    if value is None:
        return None, {}
    if isinstance(value, str):
        return value, {}
    if isinstance(value, (list, tuple)) and len(value) == 2:
        choice, params = value
        return str(choice), (params or {})
    if isinstance(value, dict):
        for key in ("choice", "selected", "type", "name"):
            if key in value and isinstance(value[key], str):
                params = value.get("value") or value.get("params") or {}
                if not params:
                    params = {k: v for k, v in value.items() if k not in (key, "value", "params")}
                return value[key], params
        if len(value) == 1:
            only_key = next(iter(value))
            if isinstance(only_key, str):
                return only_key, (value[only_key] or {})
    return None, {}


def json_to_b64url(obj: list[dict]) -> str:
    raw = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii")
    return b64.rstrip("=")  # Padding optional entfernen (praktisch für CLI)


def _auth_arguments(auth_choice: str | None, auth_params: dict[str, Any]) -> list[str | Secret]:
    command_arguments: list[str | Secret] = ["--auth", auth_choice or "none"]

    if auth_choice == "basic":
        username = auth_params.get("username")
        password_ref = auth_params.get("password")
        if username:
            command_arguments += ["--username", str(username)]
        if password_ref:
            command_arguments += ["--password-ref", password_ref]
    elif auth_choice == "bearer":
        token_ref = auth_params.get("token")
        if token_ref:
            command_arguments += ["--token-ref", token_ref]

    return command_arguments


def _agent_path_check_arguments(
    params: Params,
    host_config: HostConfig,
) -> Iterable[SpecialAgentCommand]:
    services = []
    auth_choice, auth_params = _parse_cascading(params.auth_type)

    for entry in params.services:
        prefix_mode, service_names = _parse_service_name(entry.service_name)
        check_type = entry.check_type or "check_json"
        macros = host_config.macros

        service = {
            "service_name": ",".join(service_names),
            "check_type": check_type,
            "prefix_mode": prefix_mode,
            "request_type": entry.request_type,
            "url": replace_macros(entry.url, macros),
        }

        services.append(service)

    auth_arguments = _auth_arguments(auth_choice, auth_params)
    if params.no_cert_validation:
        auth_arguments += ["--no-cert-validation"]
    if params.lenient_x509:
        auth_arguments += ["--lenient-x509"]

    if len(services) > 1:
        command_arguments: list[str | Secret] = auth_arguments + [
            "--request-json-b64", json_to_b64url(services)
        ]
        yield SpecialAgentCommand(command_arguments=command_arguments)

    elif len(services) == 1:
        for entry in services:
            command_arguments: list[str | Secret] = [
                "--service-name",
                entry["service_name"],
                "--check-type",
                entry["check_type"],
                "--prefix-mode",
                entry["prefix_mode"],
                "--request-type",
                entry["request_type"],
                "--url",
                entry["url"],
            ] + auth_arguments

            yield SpecialAgentCommand(command_arguments=command_arguments)


special_agent_path_check = SpecialAgentConfig(
    name="path_check",
    parameter_parser=Params.model_validate,
    commands_function=_agent_path_check_arguments,
)
