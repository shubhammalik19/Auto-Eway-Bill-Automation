import logging
from typing import Optional

from playwright.async_api import Browser, BrowserContext, Playwright, async_playwright

from core.config import settings

logger = logging.getLogger(__name__)


class BrowserManager:
    """Manages a shared Async Playwright Chromium instance with isolated contexts."""

    def __init__(self) -> None:
        self._playwright: Optional[Playwright] = None
        self._browser: Optional[Browser] = None

    @property
    def is_initialized(self) -> bool:
        return self._browser is not None and self._browser.is_connected()

    async def start(self) -> Browser:
        """Lazily launch the Chromium browser instance."""
        if self.is_initialized and self._browser is not None:
            return self._browser

        logger.info("Launching Async Playwright Chromium (headless=%s)", settings.PLAYWRIGHT_HEADLESS)
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(
            headless=settings.PLAYWRIGHT_HEADLESS,
        )
        return self._browser

    async def create_isolated_context(self, storage_key: Optional[str] = None) -> BrowserContext:
        """Create a fresh, isolated browser context for a portal login or session."""
        browser = await self.start()
        context_kwargs = {
            "viewport": {"width": 1280, "height": 800},
            "accept_downloads": True,
        }
        if storage_key:
            storage_file = settings.browser_sessions_dir / f"{storage_key}.json"
            if storage_file.exists():
                context_kwargs["storage_state"] = str(storage_file)
        return await browser.new_context(**context_kwargs)

    async def close_context(self, context: Optional[BrowserContext]) -> None:
        """Safely close a Playwright BrowserContext."""
        if context is None:
            return
        try:
            await context.close()
        except Exception as exc:
            logger.debug("Ignoring error while closing browser context: %s", exc)

    async def shutdown(self) -> None:
        """Close the Chromium browser and stop Playwright cleanly."""
        if self._browser is not None:
            try:
                await self._browser.close()
            except Exception as exc:
                logger.debug("Error closing browser: %s", exc)
            self._browser = None
        if self._playwright is not None:
            try:
                await self._playwright.stop()
            except Exception as exc:
                logger.debug("Error stopping Playwright: %s", exc)
            self._playwright = None
        logger.info("Playwright Chromium shut down")


browser_manager = BrowserManager()
