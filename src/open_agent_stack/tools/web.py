"""Web fetch and SearXNG search, with SSRF guards."""

from __future__ import annotations

import ipaddress
import socket
from typing import Any
from urllib.parse import urlparse

import httpx

from open_agent_stack.config import SafetyConfig, SearchConfig
from open_agent_stack.models import ToolSpec
from open_agent_stack.tools.base import Tool


def web_tools(
    search: SearchConfig,
    safety: SafetyConfig,
    http: httpx.AsyncClient | None = None,
) -> list[Tool]:
    client = http or httpx.AsyncClient(timeout=search.timeout_seconds, follow_redirects=True)

    async def web_fetch(args: dict[str, Any]) -> str:
        url = str(args.get("url") or "")
        _assert_public_url(url, safety.allow_private_network)
        response = await client.get(url)
        response.raise_for_status()
        content = response.content[: safety.max_fetch_bytes]
        text = content.decode(response.encoding or "utf-8", errors="replace")
        return f"status={response.status_code}\nurl={response.url}\n\n{text}"

    async def web_search(args: dict[str, Any]) -> str:
        query = str(args.get("query") or "").strip()
        if not query:
            return "Empty query."
        endpoint = search.searxng_url.rstrip("/") + "/search"
        try:
            response = await client.get(
                endpoint, params={"q": query, "format": "json"}, timeout=search.timeout_seconds
            )
            response.raise_for_status()
            data = response.json()
        except Exception as exc:  # noqa: BLE001
            return (
                f"Search backend unavailable ({exc}). "
                "Start SearXNG or set OAS_SEARXNG_URL. "
                f"Query was: {query}"
            )
        results = data.get("results") or []
        lines = [f"Search results for: {query}"]
        for item in results[:8]:
            title = item.get("title") or "(untitled)"
            url = item.get("url") or ""
            snippet = item.get("content") or item.get("snippet") or ""
            lines.append(f"- {title}\n  {url}\n  {snippet}")
        return "\n".join(lines) if results else f"No results for: {query}"

    return [
        Tool(
            ToolSpec(
                name="web_fetch",
                description="Fetch a public HTTP(S) URL and return the body as text.",
                parameters={
                    "type": "object",
                    "properties": {"url": {"type": "string"}},
                    "required": ["url"],
                },
            ),
            web_fetch,
        ),
        Tool(
            ToolSpec(
                name="web_search",
                description="Search the web through a local SearXNG instance.",
                parameters={
                    "type": "object",
                    "properties": {"query": {"type": "string"}},
                    "required": ["query"],
                },
            ),
            web_search,
        ),
    ]


def _assert_public_url(url: str, allow_private: bool) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("Only http and https URLs are allowed.")
    host = parsed.hostname
    if not host:
        raise ValueError("URL is missing a host.")
    if allow_private:
        return
    try:
        infos = socket.getaddrinfo(host, parsed.port or 80, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise ValueError(f"Could not resolve host: {host}") from exc
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise ValueError(f"Refusing private or local address: {host}")
