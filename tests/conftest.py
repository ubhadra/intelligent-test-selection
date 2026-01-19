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

# cycle-change (framework): 2026-01-18 07:40:13



import json
from pathlib import Path
from datetime import datetime

ART = Path("artifacts")
FAIL_DIR = ART / "failures"
ART.mkdir(exist_ok=True)
FAIL_DIR.mkdir(exist_ok=True)

RESULT_FILE = ART / "last_run_results.json"

_SESSION_RESULTS = []


def pytest_sessionstart(session):
    global _SESSION_RESULTS
    _SESSION_RESULTS = []


def pytest_runtest_logreport(report):
    """
    Captures only the call phase result (actual test execution).
    """
    if report.when != "call":
        return

    nodeid = report.nodeid
    outcome = report.outcome  # passed/failed/skipped
    duration = round(report.duration, 3)

    err = ""
    snapshot_path = ""

    if outcome == "failed":
        # Write failure snapshot (text file)
        snapshot_path = str(FAIL_DIR / f"{safe_filename(nodeid)}.txt")
        err = getattr(report, "longreprtext", "") or str(report.longrepr)

        Path(snapshot_path).write_text(err, encoding="utf-8")

        # keep short message in dashboard
        err = err[:500] + "..." if len(err) > 500 else err

    _SESSION_RESULTS.append({
        "nodeid": nodeid,
        "outcome": outcome,
        "duration_sec": duration,
        "error": err,
        "failure_snapshot": snapshot_path,
        "executed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    })


def pytest_sessionfinish(session, exitstatus):
    RESULT_FILE.write_text(json.dumps(_SESSION_RESULTS, indent=2), encoding="utf-8")


def safe_filename(nodeid: str) -> str:
    return nodeid.replace("/", "_").replace("\\", "_").replace("::", "__").replace(" ", "_")
