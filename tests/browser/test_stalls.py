"""What is noted when a page is slow to load (stalls.py)."""

from . import stalls


def test_a_slow_load_says_what_it_waited_for(site, monkeypatch):
    monkeypatch.setattr(stalls, "notes", [])
    page = site.open()
    assert stalls.notes == []
    monkeypatch.setattr(stalls, "LIMIT", 0.3)
    held = []
    page.route("**/js/level.js*", lambda route: held.append(route))
    page.reload(wait_until="commit")
    page.wait_for_timeout(1500)
    held[0].continue_()
    page.wait_for_load_state()
    stalls.settle()
    [note] = stalls.notes
    assert "test_a_slow_load" in note
    assert "/js/level.js" in note.split("still fetching")[1]
    assert "gthread.py" in note.split("threads that are not idle:")[1]
