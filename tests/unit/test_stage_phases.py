"""Every phase a stage script sends must be exercised by the browser driver."""

import re
from pathlib import Path

STAGES = Path(__file__).resolve().parents[1] / "integration"


def test_every_stage_phase_has_a_browser_handler() -> None:
    driver = (STAGES / "web-browser.cjs").read_text()
    modules = dict(
        re.findall(
            r"phase\.startsWith\('([a-z]+-)'\)\) \{\s*await require\('\./([a-z-]+\.cjs)'\)",
            driver,
        )
    )
    sent = {
        name
        for script in STAGES.glob("*.py")
        for call in re.findall(r"\bphase\(([^()]*)\)", script.read_text())
        for name in re.findall(r'"([a-z-]+)"', call)
    }
    assert {"baseline", "recover", "preview-form", "chart-period-reader", "account-ui"} <= sent
    unhandled = []
    for name in sorted(sent):
        prefix = name.split("-")[0] + "-"
        handler = (STAGES / modules[prefix]).read_text() if prefix in modules else driver
        if f"'{name}'" not in handler:
            unhandled.append(name)
    assert unhandled == []
    # The driver echoes a phase as done, so a phase it does not know must fail the stage.
    assert "} else throw new Error('Unknown phase');" in driver
