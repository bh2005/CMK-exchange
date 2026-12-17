#!/usr/bin/env python3
"""Command line of the active check host_off_downtime."""

import base64
import json

from cmk.server_side_calls.v1 import ActiveCheckCommand, ActiveCheckConfig, noop_parser

RULE_KEYS = (
    "host_regex",
    "labels",
    "tags",
    "exclude_regex",
    "min_down",
    "max_duration",
    "max_periods",
    "include_services",
    "include_unreachable",
    "comment",
)


def commands(params, host_config):
    rules = [{key: rule[key] for key in RULE_KEYS if key in rule} for rule in params["rules"]]
    args = [
        "--user", params["username"],
        "--secret-id", params["secret"],
        "--rules", base64.b64encode(json.dumps(rules).encode("utf-8")).decode("ascii"),
    ]
    if params.get("url"):
        args += ["--url", params["url"]]
    if params.get("timeout"):
        args += ["--timeout", str(params["timeout"])]
    if not params.get("verify_ssl", True):
        args.append("--no-verify-ssl")
    if params.get("dry_run"):
        args.append("--dry-run")
    yield ActiveCheckCommand(service_description=params["description"], command_arguments=args)


active_check_host_off_downtime = ActiveCheckConfig(
    name="host_off_downtime",
    parameter_parser=noop_parser,
    commands_function=commands,
)
