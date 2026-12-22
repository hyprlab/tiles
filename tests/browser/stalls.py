"""What was going on whenever a page took over three seconds to load.

A load that is only slow says nothing of why. Three seconds into one, this
notes what was still being fetched, what each thread of the server was doing,
and how long the server and the browser had been ready to run with no processor
given to them. The notes are printed at the end of the run, passed or not.
"""

import os
import re
import signal
import threading
import time
from collections import Counter
from pathlib import Path

LIMIT = 3.0  # seconds
STACKS = signal.SIGRTMIN + 3  # asks the server for its threads (served.py)
PROC = Path("/proc")
TICKS = os.sysconf("SC_CLK_TCK")
notes = []


def _read(path):
    try:
        return path.read_text()
    except OSError:  # it ended meanwhile
        return ""


def _children(pid):
    for task in PROC.glob(f"{pid}/task/*/children"):
        for child in _read(task).split():
            yield int(child)
            yield from _children(child)


def _ran(pids):
    """Seconds each program ran, and seconds it waited for a processor."""
    ran, waited = Counter(), Counter()
    for pid in pids:
        try:
            name = (PROC / f"{pid}/exe").readlink().name
        except OSError:
            continue
        for task in PROC.glob(f"{pid}/task/*/schedstat"):
            on, off, *_ = [int(n) / 1e9 for n in _read(task).split()] or (0, 0)
            ran[name] += on
            waited[name] += off
    return ran, waited


def _processors():
    """Seconds all processors together were in use, and seconds they were idle."""
    times = [int(n) / TICKS for n in _read(PROC / "stat").split("\n")[0].split()[1:9]]
    idle = sum(times[3:5])
    return sum(times) - idle, idle


def _everyone():
    used = {}
    for stat in PROC.glob("[0-9]*/stat"):
        name, _, rest = _read(stat).partition(" (")[2].rpartition(") ")
        if name:
            fields = rest.split()
            used[int(stat.parent.name), name] = (int(fields[11]) + int(fields[12])) / TICKS
    return used


def _busiest(ours, over=0.5):
    """The programs outside this run using the most processor time right now."""
    before = _everyone()
    time.sleep(over)
    using = Counter()
    for (pid, name), used in _everyone().items():
        if pid not in ours:
            using[name] += (used - before.get((pid, name), used)) / over
    return ", ".join(f"{name} {n:.1f}" for name, n in using.most_common(4) if n >= 0.1) or "none"


def _share():
    """Where systemd gives this run less than the usual share of the processors (100)."""
    group = Path("/sys/fs/cgroup") / _read(PROC / "self/cgroup").rpartition("::/")[2].strip()
    for level in (group, *group.parents):
        weight = _read(level / "cpu.weight").strip()
        if weight and int(weight) < 100:
            yield f"  {level.name} has a processor weight of {weight}; the usual is 100"


def _doing(stacks):
    """The server's threads that are at something, a line each, innermost call first."""
    for stack in stacks.split("\n\n"):
        calls = re.findall(r'File "(.*?)", line (\d+) in (\S+)', stack)
        if calls and calls[0][2] != "_worker":  # one of the pool, with nothing to do
            yield "    " + " < ".join(f"{Path(f).name}:{line} {name}" for f, line, name in calls[:6])


def settle():
    """Wait for the notes still being taken."""
    for timer in [t for t in threading.enumerate() if isinstance(t, threading.Timer)]:
        timer.join(10)


class Watch:
    """Follows one page's loads, from outside the thread that is waiting for them."""

    def __init__(self, page, server):
        self.server, self.timer, self.fetching = server, None, {}
        self.test = os.environ.get("PYTEST_CURRENT_TEST", "")
        self.main = page.main_frame
        page.on("request", self.asked)
        page.on("requestfinished", lambda r: self.fetching.pop(r.url, None))
        page.on("requestfailed", lambda r: self.fetching.pop(r.url, None))
        page.on("load", lambda _: self.over())
        page.on("close", lambda _: self.over())

    def asked(self, request):
        if request.is_navigation_request() and request.frame == self.main:
            self.over()
            self.fetching.clear()
            ours = {os.getpid(), *_children(os.getpid())}
            begun = time.monotonic(), _ran(ours), _processors()
            self.timer = threading.Timer(LIMIT, self.note, (request.url, ours, begun))
            self.timer.daemon = True
            self.timer.start()
        self.fetching[request.url] = time.monotonic()

    def over(self):
        if self.timer:
            self.timer.cancel()

    def note(self, url, ours, begun):
        since, (ran, waited), (used, idle) = begun
        now, fetching = time.monotonic(), sorted(list(self.fetching.items()), key=lambda item: item[1])
        (ran_now, waited_now), (used_now, idle_now) = _ran(ours), _processors()
        doing = list(_doing(self.stacks()))
        lines = [
            f"{self.test}: {url}, after {now - since:.1f} s",
            f"  processors: {used_now - used:.1f} s in use, {idle_now - idle:.1f} s idle",
            *_share(),
        ]
        for name in ran_now:
            on, off = ran_now[name] - ran[name], waited_now[name] - waited[name]
            if on + off >= 0.1:
                lines.append(f"  {name}: ran {on:.1f} s, ready but waiting for a processor {off:.1f} s")
        lines.append(f"  processors used by programs outside this run: {_busiest(ours)}")
        lines.append(f"  still fetching {len(fetching)}:")
        lines += [f"    {now - at:.1f} s {address}" for address, at in fetching[:8]]
        lines += ["  the server's threads that are not idle:", *doing]
        notes.append("\n".join(lines))

    def stacks(self):
        """What faulthandler writes of the server's threads."""
        file, size = self.server["stacks"], self.server["stacks"].stat().st_size
        for worker in _children(self.server["pid"]):
            os.kill(worker, STACKS)
        time.sleep(0.2)
        return file.read_text()[size:]
