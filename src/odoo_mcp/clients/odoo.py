"""JSON-RPC client for Odoo (classic /jsonrpc API, valid up to Odoo 18)."""

from datetime import UTC, date, datetime
from functools import cache
from typing import Any, Literal

import httpx
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from odoo_mcp.settings import Settings

# Odoo stores and returns datetimes in UTC, without a time zone.
ODOO_DATETIME_FORMAT = "%Y-%m-%d %H:%M:%S"


def parse_datetime(value: str | Literal[False]) -> datetime | None:
    """Parse an Odoo datetime into a UTC datetime; Odoo uses False for empty values."""
    if not value:
        return None
    return datetime.strptime(value, ODOO_DATETIME_FORMAT).replace(tzinfo=UTC)


def parse_date(value: str | Literal[False]) -> date | None:
    """Parse an Odoo `date` field ("YYYY-MM-DD"); False when empty."""
    return date.fromisoformat(value) if value else None


def format_datetime(value: datetime) -> str:
    """Format a datetime for use in an Odoo domain."""
    return value.astimezone(UTC).strftime(ODOO_DATETIME_FORMAT)


# The only ORM methods this server may call. Anything else (create, write, unlink,
# copy, action_*, button_*, message_post...) is refused before a request is sent,
# so the read-only promise is enforced by the client, not by convention.
ALLOWED_METHODS: frozenset[str] = frozenset(
    {"search_read", "read", "search_count", "read_group", "fields_get", "search"}
)


class OdooError(Exception):
    """Error returned by Odoo, or failed authentication."""


class ReadOnlyViolation(OdooError):
    """A tool tried to call an ORM method outside ALLOWED_METHODS."""


class OdooClient:
    def __init__(self, settings: Settings, http: httpx.AsyncClient | None = None) -> None:
        self._db = settings.odoo_db
        self._username = settings.odoo_username
        self._api_key = settings.odoo_api_key
        self._http = http or httpx.AsyncClient(
            base_url=str(settings.odoo_url).rstrip("/"), timeout=30.0
        )
        self._uid: int | None = None

    @property
    def database(self) -> str:
        return self._db

    @property
    def username(self) -> str:
        return self._username

    @property
    def url(self) -> str:
        return str(self._http.base_url).rstrip("/")

    # Only network failures are retried; an Odoo error (access rights, data) won't improve.
    @retry(
        retry=retry_if_exception_type(httpx.TransportError),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=0.5, max=4),
        reraise=True,
    )
    async def _call(self, service: str, method: str, *args: Any) -> Any:
        payload = {
            "jsonrpc": "2.0",
            "method": "call",
            "params": {"service": service, "method": method, "args": list(args)},
        }
        response = await self._http.post("/jsonrpc", json=payload)
        response.raise_for_status()
        body = response.json()
        if "error" in body:
            error = body["error"]
            message = error.get("data", {}).get("message") or error.get("message", "Unknown error")
            raise OdooError(message)
        return body["result"]

    async def version(self) -> dict[str, Any]:
        result: dict[str, Any] = await self._call("common", "version")
        return result

    async def authenticate(self) -> int:
        if self._uid is None:
            uid = await self._call(
                "common",
                "authenticate",
                self._db,
                self._username,
                self._api_key.get_secret_value(),
                {},
            )
            if not uid:
                raise OdooError(
                    "Authentication failed: check ODOO_DB, ODOO_USERNAME and ODOO_API_KEY"
                )
            self._uid = int(uid)
        return self._uid

    async def execute_kw(
        self,
        model: str,
        method: str,
        args: list[Any],
        kwargs: dict[str, Any] | None = None,
    ) -> Any:
        if method not in ALLOWED_METHODS:
            raise ReadOnlyViolation(
                f"{model}.{method} is not allowed: odoo-mcp only calls "
                + ", ".join(sorted(ALLOWED_METHODS))
            )
        uid = await self.authenticate()
        return await self._call(
            "object",
            "execute_kw",
            self._db,
            uid,
            self._api_key.get_secret_value(),
            model,
            method,
            args,
            kwargs or {},
        )

    async def aclose(self) -> None:
        await self._http.aclose()


@cache
def get_client() -> OdooClient:
    """Shared client, created the first time a tool needs it."""
    return OdooClient(Settings())
