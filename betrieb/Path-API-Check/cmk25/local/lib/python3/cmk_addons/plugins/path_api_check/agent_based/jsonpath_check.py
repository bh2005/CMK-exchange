#!/usr/bin/env python3
# -*- encoding: utf-8; py-indent-offset: 4 -*-
#   _____  __          __  _____
#  / ____| \ \        / / |  __ \
# | (___    \ \  /\  / /  | |__) |
#  \___ \    \ \/  \/ /   |  _  /
#  ____) |    \  /\  /    | | \ \
# |_____/      \/  \/     |_|  \_\
#
# (c) 2026 SWR
# @author Frank Baier <frank.baier@swr.de>
#
from __future__ import annotations
import re
import json
from http import HTTPStatus
from typing import Any, Callable, Literal, TypeAlias

from pydantic import BaseModel, Field, ValidationError

from cmk.agent_based.v2 import (
    AgentSection,
    check_levels,
    CheckPlugin,
    CheckResult,
    DiscoveryResult,
    render,
    Result,
    Service,
    State,
    StringTable,
)

SectionData = dict[str, dict[str, Any]]
Levels: TypeAlias = (
    tuple[Literal["no_levels"], None]
    | tuple[Literal["fixed"], tuple[int | float, int | float]]
)
CALCULATION_PATTERN = re.compile(
    r"^\s*(?:value|\d+(?:\.\d+)?|[+\-*/()])(?:\s*(?:value|\d+(?:\.\d+)?|[+\-*/()]))*\s*$"
)


class StringComparisonOptions(BaseModel):
    string_expected: str
    state_string_match: int
    state_string_not_match: int


class StringValueOptions(BaseModel):
    comparison: StringComparisonOptions | None = None


class StringAlternativeComparisonOptions(BaseModel):
    string_ok: str | None = None
    string_warn: str | None = None
    string_crit: str | None = None


class StringAlternativeValueOptions(BaseModel):
    comparison: StringAlternativeComparisonOptions | None = None


class RenderFormatOptions(BaseModel):
    render_format: str


RenderFunction: TypeAlias = (
    tuple[Literal["render_date"], Literal["render_date"]]
    | tuple[Literal["render_timespan"], Literal["render_timespan"]]
    | tuple[Literal["render_disksize"], Literal["render_disksize"]]
    | tuple[Literal["render_filesize"], Literal["render_filesize"]]
    | tuple[Literal["render_bytes"], Literal["render_bytes"]]
    | tuple[Literal["render_iobandwidth"], Literal["render_iobandwidth"]]
    | tuple[Literal["render_percent"], Literal["render_percent"]]
    | tuple[Literal["render_format"], RenderFormatOptions]
)


class IntegerValueOptions(BaseModel):
    calculation: str | None = None
    render_function: RenderFunction | None = None
    metric: str | None = None
    levels_lower: Levels = ("no_levels", None)
    levels_upper: Levels = ("no_levels", None)


class FloatValueOptions(BaseModel):
    calculation: str | None = None
    render_function: RenderFunction | None = None
    metric: str | None = None
    levels_lower: Levels = ("no_levels", None)
    levels_upper: Levels = ("no_levels", None)


class CountValueOptions(BaseModel):
    calculation: str | None = None
    render_function: RenderFunction | None = None
    metric: str | None = None
    levels_lower: Levels = ("no_levels", None)
    levels_upper: Levels = ("no_levels", None)


ValueType: TypeAlias = (
    tuple[Literal["string"], StringValueOptions]
    | tuple[Literal["string_alternative"], StringAlternativeValueOptions]
    | tuple[Literal["integer"], IntegerValueOptions]
    | tuple[Literal["float"], FloatValueOptions]
    | tuple[Literal["count"], CountValueOptions]
)


class JsonPathElement(BaseModel):
    name: str = ""
    path_expr: str = "$"
    value_type: ValueType = Field(
        default_factory=lambda: ("string", StringValueOptions())
    )


class JsonPathCheckParameters(BaseModel):
    path_elements: list[JsonPathElement] = Field(default_factory=list)
    # State for HTTP status codes >= 400. Rules saved without this key get CRIT.
    http_error_state: Literal["ignore", "warn", "crit"] = "crit"


_HTTP_ERROR_STATES = {"warn": State.WARN, "crit": State.CRIT}


def _http_status_text(code: int) -> str:
    try:
        return f"HTTP {code} {HTTPStatus(code).phrase}"
    except ValueError:
        return f"HTTP {code}"


def parse_jsonpath_check(
        string_table: StringTable
) -> SectionData:
    entries: SectionData = {}
    for row in string_table:
        if not row:
            continue
        try:
            data = json.loads(row[0])
        except json.JSONDecodeError:
            continue
        item = data.get("item")
        if item:
            entries[item] = data
    return entries


def discover_jsonpath_check(
        section: SectionData
) -> DiscoveryResult:
    for item in section.keys():
        yield Service(item=item)


def _jsonpath_tokens(
        expr: str
) -> list[str]:
    expr = expr.strip()
    if expr.startswith("$"):
        expr = expr[1:]
    if expr.startswith("."):
        expr = expr[1:]

    tokens: list[str] = []
    i = 0
    while i < len(expr):
        if expr[i] == ".":
            i += 1
            continue
        if expr[i] == "[":
            end = expr.find("]", i)
            if end == -1:
                raise ValueError("Unclosed bracket in JSONPath")
            content = expr[i + 1:end].strip()
            if content and content[0] in ('"', "'") and content[-1] == content[0]:
                content = content[1:-1]
            tokens.append(content)
            i = end + 1
            continue
        # bare token
        end = i
        while end < len(expr) and expr[end] not in ".[":
            end += 1
        tokens.append(expr[i:end])
        i = end
    return [t for t in tokens if t != ""]


def _jsonpath_get(data: Any, expr: str) -> Any:
    tokens = _jsonpath_tokens(expr)
    current = data
    for token in tokens:
        if isinstance(current, list):
            try:
                idx = int(token)
            except ValueError as exc:
                raise ValueError("JSONPath index is not an integer") from exc
            try:
                current = current[idx]
            except IndexError as exc:
                raise ValueError("JSONPath index out of range") from exc
        elif isinstance(current, dict):
            if token not in current:
                raise ValueError("JSONPath key not found")
            current = current[token]
        else:
            raise ValueError("JSONPath cannot be applied to non-container value")
    return current


def _coerce_value(
        value: Any,
        value_type: str
) -> Any:
    """
    Coerce a value to the specified type.
    """
    if isinstance(value, list) and len(value) == 1:
        value = value[0]

    if value_type in ("string", "string_alternative"):
        return "" if value is None else str(value)
    if value_type == "integer":
        return int(float(str(value)))
    if value_type == "float":
        return float(str(value))
    if value_type == "count":
        return int(len(value))

    raise ValueError("Unsupported value type")


def calculate(
        calculation: str,
        value: dict[str, int | float]
) -> float:
    if not CALCULATION_PATTERN.fullmatch(calculation):
        raise ValueError("Invalid calculation")
    return float(eval(
        calculation,
        {"__builtins__": {}},
        value,
    ))


def _apply_calculation(
        value: int | float,
        value_type: str,
        options: dict[str, Any]
) -> int | float:
    calculation = options.get("calculation")
    if not calculation or value_type not in ("integer", "float", "count"):
        return value

    result = calculate(str(calculation), {"value": value})
    if value_type in ("integer", "count"):
        return int(result)
    return float(result)


def _metric_name(
        options: dict[str, Any]
) -> str | None:
    metric = options.get("metric")
    return metric if isinstance(metric, str) else None


def _render_func(
        options: dict[str, Any],
        default_render_format: str,
) -> Callable[[int | float], str]:
    render_function = options.get("render_function")
    if not render_function:
        return lambda v, fmt=default_render_format: fmt % v

    render_function_name, render_function_options = render_function
    if render_function_name == "render_format":
        render_format = default_render_format
        if isinstance(render_function_options, dict):
            render_format = str(
                render_function_options.get("render_format") or default_render_format
            )
        return lambda v, fmt=render_format: fmt % v

    render_functions: dict[str, Callable[[int | float], str]] = {
        "render_date": render.date,
        "render_timespan": render.timespan,
        "render_disksize": render.disksize,
        "render_filesize": render.filesize,
        "render_bytes": render.bytes,
        "render_iobandwidth": render.iobandwidth,
        "render_percent": render.percent,
    }
    return render_functions.get(
        str(render_function_name),
        lambda v, fmt=default_render_format: fmt % v,
    )


def _options_dict(options: BaseModel) -> dict[str, Any]:
    return options.model_dump(exclude_none=True)


def _string_comparison(
        value_name: str,
        value: Any,
        comparison: dict[str, Any] | None,
) -> CheckResult:
    if not comparison:
        yield Result(state=State.OK, summary=f"{value_name}: '{value}'")
        return

    expected = str(comparison.get("string_expected", ""))
    try:
        match = re.search(expected, str(value))
    except re.error as exc:
        yield Result(
            state=State.CRIT,
            summary=f"{value_name}: invalid regex '{expected}': {exc}",
        )
        return

    if match:
        state = State(comparison.get("state_string_match", 0))
        yield Result(state=state, summary=f"{value_name}: '{value}'")
    else:
        state = State(comparison.get("state_string_not_match", 2))
        yield Result(
            state=state,
            summary=f"{value_name}: '{value}' (does not match regex '{expected}')",
        )


def _string_alternative_comparison(
        value_name: str,
        value: Any,
        comparison: dict[str, Any] | None,
) -> CheckResult:
    comparison = comparison or {}
    state_patterns = (
        (State.OK, "OK", comparison.get("string_ok")),
        (State.WARN, "WARN", comparison.get("string_warn")),
        (State.CRIT, "CRIT", comparison.get("string_crit")),
    )

    for state, state_name, pattern in state_patterns:
        if not pattern:
            continue
        try:
            if re.search(str(pattern), str(value)):
                yield Result(
                    state=state,
                    summary=f"{value_name}: '{value}' (matched {state_name})",
                )
                return
        except re.error as exc:
            yield Result(
                state=State.CRIT,
                summary=f"{value_name}: invalid {state_name} regex: {exc}",
            )
            return

    yield Result(state=State.OK, summary=f"{value_name}: '{value}'")


def _validation_error_summary(exc: ValidationError) -> str:
    errors = exc.errors()
    if not errors:
        return "Parameter validation failed"
    first_error = errors[0]
    location = ".".join(str(part) for part in first_error.get("loc", ()))
    message = first_error.get("msg", str(exc)).replace("\n", " ")
    return f"Parameter validation failed ({location}): {message}"


def check_jsonpath_check(
        item: str,
        params: JsonPathCheckParameters,
        section: SectionData
) -> CheckResult:
    try:
        check_params = JsonPathCheckParameters.model_validate(params)
    except ValidationError as exc:
        yield Result(state=State.CRIT, summary=_validation_error_summary(exc))
        return

    entry = section.get(item)
    if not entry:
        yield Result(state=State.UNKNOWN, summary="No data from special agent")
        return

    if entry.get("error"):
        yield Result(state=State.CRIT, summary=f"Request error: {entry.get('error')}")
        return

    status_code = entry.get("status_code")
    if (
        isinstance(status_code, int)
        and status_code >= 400
        and check_params.http_error_state in _HTTP_ERROR_STATES
    ):
        yield Result(
            state=_HTTP_ERROR_STATES[check_params.http_error_state],
            summary=_http_status_text(status_code),
        )
        return

    body = entry.get("body")
    if body is None:
        yield Result(state=State.CRIT, summary="Empty response from target")
        return

    no_element = True
    for element in check_params.path_elements:
        no_element = False
        path_expr = element.path_expr
        value_type_name, value_type_options = element.value_type
        value_options = _options_dict(value_type_options)
        value_name = element.name

        try:
            data = json.loads(str(body))
            raw_value = _jsonpath_get(data, path_expr)
        except (ValueError, json.JSONDecodeError) as exc:
            yield Result(state=State.CRIT, summary=f"Path evaluation failed: {exc}")
            return

        try:
            value = _coerce_value(raw_value, value_type_name)
            value = _apply_calculation(value, value_type_name, value_options)
        except (ValueError, TypeError) as exc:
            yield Result(state=State.CRIT, summary=f"Value type conversion failed: {exc}")
            return

        if value_type_name == "string":
            yield from _string_comparison(
                value_name,
                value,
                value_options.get("comparison"),
            )

        elif value_type_name == "string_alternative":
            yield from _string_alternative_comparison(
                value_name,
                value,
                value_options.get("comparison"),
            )

        elif value_type_name == "integer" or value_type_name == "count":
            metric_name = _metric_name(value_options)
            render_func = _render_func(value_options, "%.0f")
            levels_lower = value_options.get("levels_lower", ('no_levels', None))
            levels_upper = value_options.get("levels_upper", ('no_levels', None))

            yield from check_levels(
                value,
                metric_name=metric_name,
                levels_lower=levels_lower,
                levels_upper=levels_upper,
                render_func=render_func,
                label=value_name,
            )


        elif value_type_name == "float":
            metric_name = _metric_name(value_options)
            render_func = _render_func(value_options, "%.1f")
            levels_lower = value_options.get("levels_lower", ('no_levels', None))
            levels_upper = value_options.get("levels_upper", ('no_levels', None))

            yield from check_levels(
                value,
                metric_name=metric_name,
                levels_lower=levels_lower,
                levels_upper=levels_upper,
                render_func=render_func,
                label=value_name,
            )

    if no_element:
        yield Result(state=State.UNKNOWN, notice=f"No 'JsonPath Check' rule for service '{item}' JSON: {str(body)}")


agent_section_jsonpath_check = AgentSection(
    name="jsonpath_check",
    parse_function=parse_jsonpath_check,
)


check_plugin_jsonpath_check = CheckPlugin(
    name="jsonpath_check",
    sections=["jsonpath_check"],
    service_name="%s",
    discovery_function=discover_jsonpath_check,
    check_function=check_jsonpath_check,
    check_ruleset_name="jsonpath_check",
    check_default_parameters=JsonPathCheckParameters().model_dump(),
)
