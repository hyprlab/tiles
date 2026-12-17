"""An entry that is nothing found is watched only by its site monitor: visited
every five minutes, and asked about once it stops answering."""

from dynamic import links

EVERY = links.EVERY
PRINTER = """---
- Network:
    - Printer: {href: "http://printer.lan", siteMonitor: "http://printer.lan/status"}
    - Switch: {href: "http://switch.lan"}
"""


def visits(monkeypatch, answer):
    """Every site monitor visited, each answering so."""
    asked = []

    def visit(url):
        asked.append(url)
        return answer

    monkeypatch.setattr("dynamic.links.probes.visit", visit)
    return asked


def test_only_a_site_monitor_is_visited(lab, nas, config, monkeypatch):
    (config / "services.yaml").write_text(PRINTER)
    asked = visits(monkeypatch, {"up": True, "text": "12 ms"})
    lab.round(later=EVERY)
    assert asked == ["http://printer.lan/status"]
    # What it says is on the dashboard from Homepage's own checks, not from here.
    assert lab.entries()["Printer"]["state"] == {"up": None, "text": ""}


def test_a_site_monitor_that_stops_answering_is_asked_about(lab, nas, config, monkeypatch):
    (config / "services.yaml").write_text(PRINTER)
    visits(monkeypatch, {"up": False, "text": "No answer"})
    for _ in range(4):
        lab.round(later=86400)
    (item,) = [each for each in lab.get("/tank")["waiting"] if each["name"] == "Printer"]
    assert item["title"] == "Printer hasn't answered for 3 days"
    assert "http://printer.lan/status" in item["text"]


def printer_waits(lab):
    return [each for each in lab.get("/tank")["waiting"] if each["name"] == "Printer"]


def test_with_notifications_off_a_site_monitor_is_not_told_of(lab, nas, config, monkeypatch):
    (config / "services.yaml").write_text(PRINTER)
    visits(monkeypatch, {"up": False, "text": "No answer"})
    for _ in range(4):
        lab.round(later=86400)
    assert printer_waits(lab)
    printer = "s:services:Printer"
    assert lab.entries()["Printer"]["notify"] is True
    # Off: what waits about it is taken away, and nothing more comes.
    assert lab.post("/notify", {"entry": printer, "notify": False}).status_code == 200
    assert lab.entries()["Printer"]["notify"] is False
    lab.round(later=86400)
    assert not printer_waits(lab)
    lab.round(later=4 * 86400)
    assert not printer_waits(lab)
    # On again: it is asked about once more.
    lab.post("/notify", {"entry": printer, "notify": True})
    for _ in range(4):
        lab.round(later=86400)
    assert printer_waits(lab)
