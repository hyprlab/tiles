"""Another app beside this one: Punchdown, which documents what services.yaml
lists, reads the services over a small API and, when it is let, changes them.

access      the connection link, its token, and whether it may change anything
identity    an id for each service that stays when it is renamed or moved
services    what is told of each service
changes     changing one in services.yaml, only from what it was thought to be
api         the routes, for the other app and for Settings > Punchdown

Tiles never calls the other app: it is asked, so only one side has to reach the
other. What is kept is one file in DATA_DIR, connect.json.
"""
