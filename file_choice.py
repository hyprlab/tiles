"""Which services.yaml and bookmarks.yaml are edited, when one is chosen in the
app: a path picked or typed is checked here, and the bookmarks.yaml files on
offer are worked out from where the search for services.yaml looked
(discovery.py). Homepage reads both from its one config folder, so the
bookmarks.yaml beside the services.yaml in use is always offered."""

import os

from yaml_model import BOOKMARKS_HEADER, HEADER

# kind -> (the file's name, what a new one starts with)
FILES = {"services": ("services.yaml", HEADER), "bookmarks": ("bookmarks.yaml", BOOKMARKS_HEADER)}


class PathProblem(ValueError):
    """A rejected path, with a message meant to be read by whoever typed it.

    `can_create` marks the one case the UI can resolve by itself: the folder is
    there, the file simply isn't, so it can offer to make an empty one.
    """

    def __init__(self, message, can_create=False):
        super().__init__(message)
        self.can_create = can_create


def _checked(raw, name):
    if not raw.startswith("/"):
        raise PathProblem("Use an absolute path as this container sees it, e.g. /config/%s." % name)
    path = os.path.normpath(raw)
    if os.path.isdir(path):
        path = os.path.join(path, name)
    if os.path.splitext(path)[1].lower() not in (".yaml", ".yml"):
        raise PathProblem("Pick a .yaml file — Homepage's is called %s." % name)
    return path


def resolve(raw, create, kind="services"):
    """Validate a user-supplied path, optionally creating an empty file."""
    name, header = FILES[kind]
    path = _checked(raw, name)
    if os.path.exists(path):
        if not os.path.isfile(path):
            raise PathProblem("%s isn't a file." % path)
        if not os.access(path, os.R_OK):
            raise PathProblem("Can't read %s — check the file's permissions." % path)
        return path

    parent = os.path.dirname(path) or "/"
    if not os.path.isdir(parent):
        raise PathProblem(
            "This container can't see %s. Mount your Homepage config directory into it and try again."
            % parent
        )
    if not create:
        raise PathProblem("There's no file at %s yet." % path, can_create=True)
    if not os.access(parent, os.W_OK):
        raise PathProblem("%s is read-only for this container, so nothing can be created there." % parent)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(header)
    return path


def _offered(path, reason, to_host):
    exists = os.path.isfile(path)
    parent = os.path.dirname(path) or "/"
    return {
        "path": path,
        "exists": exists,
        "writable": os.access(path if exists else parent, os.W_OK),
        "host_path": to_host(path),
        "mtime": os.path.getmtime(path) if exists else None,
        "reason": reason,
    }


def bookmarks_candidates(found, current, beside, to_host):
    """The bookmarks.yaml files to choose from: the one in use, the one beside
    the services.yaml in use, then any beside another services.yaml that was
    found. found: discovery.detect()'s candidates; to_host: a path -> the
    host's."""
    offered = [(current, "")] if current != beside else []
    offered.append((beside, "beside the services.yaml in use, where Homepage reads it"))
    for place in found:
        offered.append(
            (os.path.join(os.path.dirname(place["path"]), "bookmarks.yaml"), "beside " + place["path"])
        )
    seen, out = set(), []
    for path, reason in offered:
        if path in seen or (not os.path.isfile(path) and path not in (current, beside)):
            continue
        seen.add(path)
        out.append(_offered(path, reason, to_host))
    return out
