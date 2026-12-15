"""The panels on the right slide in and out, as the panel a service is edited in
does, rather than appearing at once."""

import pytest

SLIDING = """async ([button, panel]) => {
  const seen = [];
  document.querySelector(button).click();
  for (const start = performance.now(); performance.now() - start < 500;) {
    await new Promise(requestAnimationFrame);
    seen.push(Math.round(document.querySelector(panel).getBoundingClientRect().left));
  }
  return seen;
}"""


@pytest.mark.parametrize(
    ("button", "panel"),
    [("#found-open", "#found-panel"), ("#tank-open", "#tank"), ("#show-yaml", "#yaml-panel")],
)
def test_it_slides_in_and_out(site, lab, button, panel):
    lab.connect()
    page = site.open("/?view=services", reduced_motion="no-preference")
    width = page.viewport_size["width"]
    going_in = page.evaluate(SLIDING, [button, panel])
    # From outside the window to its place, on its way there in between.
    assert going_in[-1] < width - 300
    assert len({x for x in going_in if going_in[-1] < x < width}) >= 3
    page.wait_for_timeout(200)
    going_out = page.evaluate(SLIDING, [button, panel])
    assert going_out[-1] >= width - 1
    assert len({x for x in going_out if going_in[-1] < x < width}) >= 3
