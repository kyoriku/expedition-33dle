"""The per-mode guess caps in app.constants are mirrored by hand in the client.

They are deliberately not shipped in /today, so nothing at runtime keeps the
two stacks in step. A client cap below the server's means a losing player's
/reveal 403s and the answer never shows. Reads the client source as text; the
CI server job checks out the whole repo, so the file is there.
"""

import re
from pathlib import Path

from app import constants

STATS_TS = Path(__file__).resolve().parents[2] / "client" / "src" / "lib" / "stats.ts"
CLIENT_CAP = re.compile(r"^export const (\w+_MAX_GUESSES) = (\d+);$", re.MULTILINE)


def test_client_guess_caps_match_server():
    client = {name: int(n) for name, n in CLIENT_CAP.findall(STATS_TS.read_text())}
    server = {
        name: value
        for name, value in vars(constants).items()
        if name.endswith("_MAX_GUESSES")
    }
    # Non-empty, so renamed server constants can't make two empty dicts compare
    # equal. Every mode must appear on both sides: a cap added to one stack only,
    # or a client declaration the regex no longer matches, fails here too.
    assert server
    assert client == server
