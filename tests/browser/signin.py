"""Carrying a sign-in made with requests over to the browser."""


def cookies_of(http, url):
    """The cookies `http` was given, as a browser's context takes them."""
    return [{"name": c.name, "value": c.value, "url": url} for c in http.cookies]
