"""An entry that is nothing found: whether its address answers, said as a
container's state is, and taken off that check for one entry."""

PRINTER = "s:services:Printer"
EVERY = 300  # links.EVERY: how often the addresses are visited


def visits(monkeypatch, answer, here=True):
    """Every address visited, each answering so. here: whether they are on this network."""
    asked = []
    monkeypatch.setattr("dynamic.links.on_this_network", lambda href: here)

    def visit(url):
        asked.append(url)
        return answer

    monkeypatch.setattr("dynamic.links.probes.visit", visit)
    return asked


def test_an_address_that_answers_is_running(lab, nas, monkeypatch):
    asked = visits(monkeypatch, {"up": True, "text": "12 ms"})
    lab.round(later=EVERY)
    printer = lab.entries()["Printer"]
    assert "http://printer.lan" in asked and printer["checked"] is True
    assert printer["state"] == {"up": True, "text": "Running", "detail": "Answered in 12 ms"}
    # What is a container says how it is itself, and has no address check.
    assert lab.entries()["Films"]["checked"] is None


def test_an_address_that_does_not_answer_says_so(lab, nas, monkeypatch):
    visits(monkeypatch, {"up": False, "text": "No answer"})
    lab.round(later=EVERY)
    assert lab.entries()["Printer"]["state"] == {"up": False, "text": "No answer", "detail": "No answer"}


def test_one_entry_is_taken_off_the_check_and_put_back(lab, nas, monkeypatch):
    asked = visits(monkeypatch, {"up": True, "text": "12 ms"})
    lab.round(later=EVERY)
    assert lab.post("/check", {"entry": PRINTER, "check": False}).status_code == 200
    printer = lab.entries()["Printer"]
    assert printer["checked"] is False and printer["state"] == {"up": None, "text": ""}
    asked.clear()
    lab.round(later=2 * EVERY)
    assert asked == []
    lab.post("/check", {"entry": PRINTER, "check": True})
    lab.round()
    assert asked == ["http://printer.lan"] and lab.entries()["Printer"]["state"]["text"] == "Running"


def test_an_address_out_on_the_internet_is_not_checked(lab, nas, monkeypatch):
    visits(monkeypatch, {"up": True, "text": "12 ms"}, here=False)
    lab.round(later=EVERY)
    printer = lab.entries()["Printer"]
    assert printer["checked"] is None and printer["state"] == {"up": None, "text": ""}


def test_no_entry_is_checked_while_the_check_is_off(lab, nas):
    lab.post("/options", {"links": False})
    assert lab.entries()["Printer"]["checked"] is None


def test_an_entry_that_is_gone_cannot_be_taken_off(lab):
    answer = lab.post("/check", {"entry": "s:services:Nothing", "check": False})
    assert answer.status_code == 400 and "isn't in services.yaml" in answer.get_json()["error"]
