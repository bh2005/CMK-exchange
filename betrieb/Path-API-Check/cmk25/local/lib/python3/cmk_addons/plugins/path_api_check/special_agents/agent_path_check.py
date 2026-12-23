#!/usr/bin/env python3
# -*- encoding: utf-8; py-indent-offset: 4 -*-
#
# (c) 2026
#
from __future__ import annotations

import base64
import json
import re
import sys
import pathlib
import ssl
from collections.abc import Sequence
import requests
from requests.auth import HTTPBasicAuth
from typing import Literal
from urllib.parse import urlparse
from cmk.special_agents.v0_unstable.agent_common import (
    SectionWriter,
    special_agent_main,
)
from cmk.special_agents.v0_unstable.argument_parsing import (
    Args,
    create_default_argument_parser,
)
from cmk.utils import password_store

def _add_common_args(parser) -> None:
    parser.add_argument("--service-name", required=True)
    parser.add_argument(
        "--check-type",
        choices=["check_xml", "check_json"],
        default="check_json",
        help="Check type to determine prefix label",
    )
    parser.add_argument(
        "--prefix-mode",
        choices=["auto", "none"],
        default="auto",
        help="Use automatic XML/Json prefix or none",
    )
    parser.add_argument(
        "--request-type",
        choices=["GET", "POST"],
        default="GET",
        help="Set the request type (GET or POST). Default: GET-request",
    )
    parser.add_argument(
        "--no-cert-validation",
        action="store_true",
        default=False,
        help="Disable TLS certificate validation (default: validation enabled)",
    )
    parser.add_argument(
        "--lenient-x509",
        action="store_true",
        default=False,
        help="Certificate is still verified, but without the strict X.509 checks of Python 3.13 (e.g. intermediate CA with pathlen but without keyCertSign).",
    )
    parser.add_argument("--url", required=True)
    parser.add_argument(
        "--auth",
        choices=["none", "basic", "bearer"],
        default="none",
        required=True,
    )
    parser.add_argument(
        "--request-json-b64",
        help="Base64URL encoded JSON list with request configurations.",
    )

def _add_auth_none(parser) -> None:
    return

def _add_auth_basic(parser) -> None:
    parser.add_argument("--username", required=True)
    group_token = parser.add_mutually_exclusive_group(required=True)
    group_token.add_argument(
        "--password-ref",
        help="Password store reference to the secret token/password for login.",
    )
    group_token.add_argument(
        "--password",
        type=str,
        help="Token/password for login",
    )


def _add_auth_bearer(parser) -> None:
    group_token = parser.add_mutually_exclusive_group(required=True)
    group_token.add_argument(
        "--token-ref",
        help="Password store reference to the secret token/password for login.",
    )
    group_token.add_argument(
        "--token",
        type=str,
        help="Token/password for login",
    )


def parse_arguments(argv: Sequence[str] | None) -> Args:
    pre_parser = create_default_argument_parser(description=__doc__)
    pre_parser.add_argument("--request-json-b64")
    pre_parser.add_argument(
        "--no-cert-validation",
        action="store_true",
        default=False,
        help="Disable TLS certificate validation (default: validation enabled)",
    )
    pre_parser.add_argument(
        "--lenient-x509",
        action="store_true",
        default=False,
        help="Certificate is still verified, but without the strict X.509 checks of Python 3.13 (e.g. intermediate CA with pathlen but without keyCertSign).",
    )
    pre_args, _ = pre_parser.parse_known_args(argv)
    if pre_args.request_json_b64:
        pre_parser = create_default_argument_parser(description=__doc__)
        pre_parser.add_argument(
            "--auth",
            choices=["none", "basic", "bearer"],
            default=None,
            required=False,
        )
        pre_args, _ = pre_parser.parse_known_args(argv)

        parser = create_default_argument_parser(description=__doc__)
        parser.add_argument("--request-json-b64", required=True)
        parser.add_argument(
            "--no-cert-validation",
            action="store_true",
            default=False,
            help="Disable TLS certificate validation (default: validation enabled)",
        )
        parser.add_argument(
            "--lenient-x509",
            action="store_true",
            default=False,
            help="Certificate is still verified, but without the strict X.509 checks of Python 3.13 (e.g. intermediate CA with pathlen but without keyCertSign).",
        )
        parser.add_argument(
            "--auth",
            choices=["none", "basic", "bearer"],
            default=None,
            required=False,
        )

        auth_adders = {
            "none": _add_auth_none,
            "basic": _add_auth_basic,
            "bearer": _add_auth_bearer,
        }
        auth_adders[pre_args.auth or "none"](parser)

        return parser.parse_args(argv)

    pre_parser = create_default_argument_parser(description=__doc__)
    pre_parser.add_argument(
        "--auth",
        choices=["none", "basic", "bearer"],
        default="none",
        required=False,
    )
    pre_args, _ = pre_parser.parse_known_args(argv)

    parser = create_default_argument_parser(description=__doc__)
    _add_common_args(parser)

    auth_adders = {
        "none": _add_auth_none,
        "basic": _add_auth_basic,
        "bearer": _add_auth_bearer,
    }
    auth_adders[pre_args.auth](parser)

    return parser.parse_args(argv)


def _get_token_from_args(args: Args) -> str | None:
    if getattr(args, "token", None):
        return args.token
    token_ref = getattr(args, "token_ref", None)
    if token_ref:
        token_id, token_file = token_ref.split(":", maxsplit=1)
        return password_store.lookup(token_file, token_id)
    return None


def get_password_from_args(args: Args, what: Literal["token", "password"]) -> str:
    if getattr(args, what, None):
        return getattr(args, what)
    token_ref = getattr(args, f"{what}_ref", None)
    pw_id, pw_file = token_ref.split(":", maxsplit=1)
    return password_store.lookup(pathlib.Path(pw_file), pw_id)


def _service_names(value: str) -> list[str]:
    return [name.strip() for name in value.split(",") if name.strip()]


def _item_name(args: Args, service_name: str) -> str:
    if args.prefix_mode == "auto":
        prefix = "XPath" if args.check_type == "check_xml" else "JsonPath"
        return f"{prefix} {service_name}"
    return service_name


def _cert_validation_enabled(args: Args) -> bool:
    return not bool(getattr(args, "no_cert_validation", False))


class _LenientX509Adapter(requests.adapters.HTTPAdapter):
    """HTTPS adapter that keeps full certificate verification but drops VERIFY_X509_STRICT.

    Python 3.13 rejects chains whose intermediate CA has a pathlen constraint but no
    keyUsage keyCertSign. Trust anchor, chain, validity and host name are still checked.
    """

    def init_poolmanager(self, *args, **kwargs):
        context = ssl.create_default_context()
        context.verify_flags &= ~ssl.VERIFY_X509_STRICT
        kwargs["ssl_context"] = context
        super().init_poolmanager(*args, **kwargs)


def _http_session(args: Args) -> requests.Session:
    session = requests.Session()
    if getattr(args, "lenient_x509", False):
        session.mount("https://", _LenientX509Adapter())
    return session


REQUEST_TIMEOUT = 10


def _short_error(exc: Exception, url: str) -> str:
    """Condense a requests exception into one short line (target + cause)."""
    parsed = urlparse(url)
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    target = f"{parsed.hostname}:{port}"
    text = str(exc)

    if "CERTIFICATE_VERIFY_FAILED" in text or isinstance(exc, requests.exceptions.SSLError):
        match = re.search(r"certificate verify failed: ([^()\"']+)", text)
        detail = match.group(1).strip() if match else "TLS error"
        return f"{target}: TLS certificate verification failed: {detail}"
    if isinstance(exc, requests.exceptions.ProxyError) or "ProxyError" in text:
        match = re.search(r"Tunnel connection failed: ([^\"')]+)", text)
        detail = match.group(1).strip() if match else "proxy error"
        return f"{target}: proxy error: {detail}"
    if isinstance(exc, requests.exceptions.ConnectTimeout) or "ConnectTimeoutError" in text:
        return f"{target}: connection timed out ({REQUEST_TIMEOUT} s)"
    if isinstance(exc, requests.exceptions.ReadTimeout) or "Read timed out" in text:
        return f"{target}: no response within {REQUEST_TIMEOUT} s"
    match = re.search(r"\[Errno -?\d+\] ([^'\")]+)", text)
    if match:
        return f"{target}: {match.group(1).strip()}"
    short = re.sub(r"<[^>]*0x[0-9a-fA-F]+[^>]*>", "...", text)
    return f"{target}: {short[:200]}"


def _fetch_url(args: Args) -> dict:
    service_names = _service_names(args.service_name)

    result: dict[str, object] = {
        "item": _item_name(args, service_names[0]) if service_names else args.service_name,
        "check_type": args.check_type,
        "url": args.url,
        "request_type": args.request_type,
        "status_code": None,
        "content_type": None,
        "body": None,
        "error": None,
    }

    headers: dict[str, str] = {}
    auth = None

    if args.auth == "basic":
        password = get_password_from_args(args, 'password')
        if not args.username or not password:
            result["error"] = "Basic Auth selected but username/password missing"
            return result
        auth = HTTPBasicAuth(args.username, password)
    elif args.auth == "bearer":
        token = get_password_from_args(args, 'token')
        if not token:
            result["error"] = "Bearer Token selected but token missing"
            return result
        headers["Authorization"] = f"Bearer {token}"

    if args.check_type == "check_json":
        headers["Accept"] = "application/json"
        headers["Content-Type"] = "application/json"

    try:
        verify = _cert_validation_enabled(args)
        session = _http_session(args)
        if args.request_type == "GET":
            response = session.get(args.url, headers=headers, auth=auth, timeout=REQUEST_TIMEOUT, verify=verify)
        elif args.request_type == "POST":
            response = session.post(args.url, headers=headers, auth=auth, timeout=REQUEST_TIMEOUT, verify=verify)
        result["status_code"] = response.status_code
        result["content_type"] = response.headers.get("content-type")
        result["body"] = response.text
    except requests.exceptions.RequestException as exc:
        result["error"] = _short_error(exc, args.url)

    return result


def _request_configs_from_b64(value: str) -> list[dict]:
    padding = "=" * (-len(value) % 4)
    decoded = base64.urlsafe_b64decode(f"{value}{padding}").decode("utf-8")
    configs = json.loads(decoded)
    if not isinstance(configs, list):
        raise ValueError("--request-json-b64 must decode to a JSON list")
    if not all(isinstance(config, dict) for config in configs):
        raise ValueError("--request-json-b64 list entries must be JSON objects")
    return configs


def _args_from_request_config(
    config: dict,
    *,
    auth_args: Args,
    no_cert_validation: bool = False,
    lenient_x509: bool = False,
) -> Args:
    return Args(
        service_name=str(config.get("service_name", "")),
        check_type=config.get("check_type") or "check_json",
        prefix_mode=config.get("prefix_mode") or "auto",
        request_type=config.get("request_type") or "GET",
        url=str(config.get("url", "")),
        auth=getattr(auth_args, "auth", None) or config.get("auth") or "none",
        username=getattr(auth_args, "username", None) or config.get("username"),
        password=None,
        password_ref=getattr(auth_args, "password_ref", None) or config.get("password_ref"),
        token=None,
        token_ref=getattr(auth_args, "token_ref", None) or config.get("token_ref"),
        no_cert_validation=bool(config.get("no_cert_validation", no_cert_validation)),
        lenient_x509=bool(config.get("lenient_x509", lenient_x509)),
        request_json_b64=None,
    )


def _write_request_result(args: Args) -> None:
    section_name = "xpath_check" if args.check_type == "check_xml" else "jsonpath_check"
    section = SectionWriter(section_name)
    result = _fetch_url(args)
    for service_name in _service_names(args.service_name):
        service_result = dict(result)
        service_result["item"] = _item_name(args, service_name)
        section.append_json(service_result)


def agent_path_check_main(args: Args) -> int:
    if request_json_b64 := getattr(args, "request_json_b64", None):
        for config in _request_configs_from_b64(request_json_b64):
            _write_request_result(
                _args_from_request_config(
                    config,
                    auth_args=args,
                    no_cert_validation=bool(getattr(args, "no_cert_validation", False)),
                    lenient_x509=bool(getattr(args, "lenient_x509", False)),
                )
            )
        return 0

    _write_request_result(args)
    return 0


def main() -> int:
    return special_agent_main(parse_arguments, agent_path_check_main)


if __name__ == "__main__":
    sys.exit(main())
