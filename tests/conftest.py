import pytest
from pathlib import Path
from datetime import datetime
from playwright.sync_api import sync_playwright

from src.core.config import get_browser_name, get_headless, get_slow_mo


ARTIFACTS_DIR = Path("artifacts/screenshots")
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)


@pytest.fixture()
def page(request):
    """
    Provides a Playwright page per test.
    If a test fails, it auto-captures screenshot (enterprise demo feel ✅).
    """
    with sync_playwright() as p:
        browser_name = get_browser_name()
        headless = get_headless()
        slow_mo = get_slow_mo()

        browser_type = getattr(p, browser_name)
        launch_args = []
        if browser_name == "chromium":
            launch_args = ["--start-maximized"]

        browser = browser_type.launch(
            headless=headless,
            slow_mo=slow_mo,
            args=launch_args
        )

        # ✅ no_viewport=True disables fixed 1280x720 viewport and allows real maximize
        context = browser.new_context(no_viewport=True)

        pg = context.new_page()

        yield pg

        # If test failed, take screenshot
        if hasattr(request.node, "rep_call") and request.node.rep_call.failed:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            screenshot_path = ARTIFACTS_DIR / f"{request.node.name}_{ts}.png"
            pg.screenshot(path=str(screenshot_path), full_page=True)

        context.close()
        browser.close()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """
    Needed for request.node.rep_call.failed
    """
    outcome = yield
    rep = outcome.get_result()
    setattr(item, "rep_" + rep.when, rep)
