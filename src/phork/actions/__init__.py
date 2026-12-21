"""Hand-ported action routines (object actions and room actions).

Everything the engine can derive from data lives in the data; what is here is the code
the original wrote by hand, ported one routine at a time. Message text is copied from the
source, and tests/test_provenance.py checks that every message here occurs there verbatim.
"""

from phork.actions import bank as _bank  # noqa: F401
from phork.actions import caverns as _caverns  # noqa: F401
from phork.actions import caves as _caves  # noqa: F401
from phork.actions import cells as _cells  # noqa: F401
from phork.actions import containers as _containers  # noqa: F401
from phork.actions import curios as _curios  # noqa: F401
from phork.actions import dam as _dam  # noqa: F401
from phork.actions import endgame as _endgame  # noqa: F401
from phork.actions import explosives as _explosives  # noqa: F401
from phork.actions import forest as _forest  # noqa: F401
from phork.actions import gnomes as _gnomes  # noqa: F401
from phork.actions import hades as _hades  # noqa: F401
from phork.actions import house as _house  # noqa: F401
from phork.actions import inquisitor as _inquisitor  # noqa: F401
from phork.actions import light as _light  # noqa: F401
from phork.actions import machine as _machine  # noqa: F401
from phork.actions import master as _master  # noqa: F401
from phork.actions import mirror as _mirror  # noqa: F401
from phork.actions import palantir as _palantir  # noqa: F401
from phork.actions import puzzle as _puzzle  # noqa: F401
from phork.actions import robot as _robot  # noqa: F401
from phork.actions import thief as _thief  # noqa: F401
from phork.actions import vehicles as _vehicles  # noqa: F401
from phork.actions import villains as _villains  # noqa: F401
