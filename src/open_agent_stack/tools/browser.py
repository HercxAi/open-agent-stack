"""Optional Playwright browser tool."""

from __future__ import annotations

from typing import Any

from open_agent_stack.config import BrowserConfig
from open_agent_stack.models import ToolSpec
from open_agent_stack.tools.base import Tool


def browser_tools(config: BrowserConfig) -> list[Tool]:
    async def browser_open(args: dict[str, Any]) -> str:
        if not config.enabled:
            return "Browser tool is disabled in config."
        try:
            from playwright.async_api import async_playwright
        except ImportError:
            return (
                "Playwright is not installed. "
                "Install with: pip install 'open-agent-stack[browser]' && playwright install chromium"
            )
        url = str(args.get("url") or "")
        if not url.startswith(("http://", "https://")):
            return "Only http(s) URLs are allowed."
        async with async_playwright() as playwright:
            browser = await playwright.chromium.launch(headless=config.headless)
            page = await browser.new_page()
            page.set_default_timeout(config.timeout_ms)
            await page.goto(url, wait_until="domcontentloaded")
            title = await page.title()
            text = await page.inner_text("body")
            await browser.close()
        snippet = text[:8000]
        return f"title={title}\nurl={url}\n\n{snippet}"

    return [
        Tool(
            ToolSpec(
                name="browser_open",
                description="Open a URL in a headless browser and return visible text.",
                parameters={
                    "type": "object",
                    "properties": {"url": {"type": "string"}},
                    "required": ["url"],
                },
            ),
            browser_open,
        )
    ]
