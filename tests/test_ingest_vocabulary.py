from __future__ import annotations

import pytest

from phork.ingest.common import DEFAULT_SOURCE, IngestError, Json
from phork.ingest.vocabulary import extract_vocabulary
from tests.helpers import needs_source

SNIPPET = """
<ADD-ZORK PREP "IN" "WITH" "AT">
<SYNONYM "WITH" "USING">
<ADD-ACTION "OPEN" "Open"
  [(<+ ,DOORBIT ,CONTBIT> REACH AOBJS ROBJS) ["OPEN" OPENER] DRIVER]
  [(<+ ,DOORBIT ,CONTBIT> REACH AOBJS ROBJS) "WITH" (,TOOLBIT AOBJS HAVE) ["OPEN" OPENER]]>
<ADD-ACTION "KILL" "Kill"
  [(,VILLAIN ROBJS REACH =) "WITH" (,WEAPONBIT AOBJS TAKE) ["ATTAC" ATTACKER]]>
<ADD-ACTION "GIVE" "Give" [(,VICBIT REACH ROBJS) OBJ ["GIVE" DROPPER] FLIP]>
<1ADD-ACTION "KICK" "Taunt" KICKER>
<1NRADD-ACTION "FIND" "Find" FIND>
<SADD-ACTION "WAIT" WAIT>
<VSYNONYM "OPEN" "UNSEAL">
<OBJECT ["BOX" "CHEST"] ["SMALL"] "box" ,OVISON>
<OBJECT ["BOX" "CRATE" "PIN"] ["WITH"] "other" ,OVISON>
"""


def syntax_of(action: str) -> list[Json]:
    syntaxes: list[Json] = extract_vocabulary(SNIPPET)["syntax"][action]
    return syntaxes


def test_objspec_with_a_fix_second_item_separates_bits_from_fwim() -> None:
    first, second = syntax_of("OPEN")
    assert first["driver"] is True and second["driver"] is False
    direct = first["direct"]
    assert direct["bits"] is None and direct["fwim"] == ["DOORBIT", "CONTBIT"]
    assert (direct["reach"], direct["hand"], direct["room"], direct["have"]) == (
        True,
        True,
        True,
        False,
    )
    indirect = second["indirect"]
    assert indirect["prep"] == "WITH" and indirect["have"] is True and indirect["room"] is False


def test_equals_makes_the_fwim_bits_the_required_bits() -> None:
    (kill,) = syntax_of("KILL")
    assert kill["direct"]["bits"] == ["VILLAIN"] == kill["direct"]["fwim"]
    assert kill["indirect"]["try"] is True and kill["indirect"]["have"] is True  # TAKE
    assert kill["verb"] == "ATTAC"


def test_flip_obj_and_the_one_object_shorthands() -> None:
    (give,) = syntax_of("GIVE")
    assert give["flip"] is True and give["indirect"]["bits"] is None and give["indirect"]["reach"]
    (kick,) = syntax_of("KICK")
    assert kick["direct"]["bits"] is None and kick["indirect"]["bits"] == []  # no second object
    (find,) = syntax_of("FIND")
    assert find["direct"]["reach"] is False  # NROBJ has no REACH
    (wait,) = syntax_of("WAIT")
    assert wait["direct"]["bits"] == [] and wait["verb"] == "WAIT"


def test_later_insertions_replace_earlier_ones() -> None:
    vocab = extract_vocabulary(SNIPPET)
    # "WITH" was a preposition; an object adjective of the same name replaces it
    assert vocab["words"]["WITH"] == {"type": "adj", "id": "WITH"}
    assert vocab["words"]["USING"] == {"type": "prep", "id": "WITH"}
    # the first object to use a name keeps it, and the id always names its own object
    assert vocab["objects"]["CHEST"] == "BOX" and vocab["objects"]["PIN"] == "BOX"
    assert vocab["verbs"]["UNSEAL"] == "OPEN"


def test_a_syntax_cannot_reuse_a_word_of_another_kind() -> None:
    clash = '<OBJECT ["X"] ["AT"] "x" 0> <ADD-ACTION "LOOK" "Look" ["AT" OBJ ["LKAT" ROOM-DESC]]>'
    with pytest.raises(IngestError, match="preposition"):
        extract_vocabulary(clash)


@needs_source
def test_real_source_syntaxes() -> None:
    vocab = extract_vocabulary(DEFAULT_SOURCE.read_text(encoding="utf-8"))
    assert len(vocab["syntax"]) == len(vocab["verb_strings"]) == 129
    assert vocab["verbs"]["GET"] == "TAKE" and vocab["verbs"]["INTO"] == "GTHRO"
    assert [s["verb"] for s in vocab["syntax"]["LOOK"]][:3] == ["LOOK", "LKAT", "LKIN"]
    put = vocab["syntax"]["PUT"][0]
    assert put["driver"] and put["indirect"]["prep"] == "IN"
    assert vocab["words"]["OFF"] == {"type": "prep", "id": "OFF"}
    assert vocab["words"]["BUNCH"]["type"] == "verb"
