"""The game loop: parse, dispatch to a verb handler, run daemons."""

from __future__ import annotations

from phork.engine import registry
from phork.engine.parser import Command, parse
from phork.model import PLAYER, GameObject, Room, State, World


class Game:
    def __init__(self, world: World, state: State | None = None) -> None:
        self.world = world
        self.state = state or State.initial(world)
        self.finished = False

    @property
    def room(self) -> Room:
        return self.world.rooms[self.state.location]

    def objects_at(self, location: str) -> list[GameObject]:
        return [
            o for o in self.world.objects.values() if self.state.object_locations[o.id] == location
        ]

    def inventory(self) -> list[GameObject]:
        return self.objects_at(PLAYER)

    def find_object(self, noun: str, *, where: tuple[str, ...]) -> GameObject | None:
        noun = noun.lower()
        for loc in where:
            for obj in self.objects_at(loc):
                if noun == obj.name.lower() or noun in obj.synonyms:
                    return obj
        return None

    def execute(self, line: str) -> str:
        cmd = parse(line)
        output = self._dispatch(cmd)
        if cmd.verb is not None:
            self.state.moves += 1
        extras = [msg for d in registry.DAEMONS if (msg := d(self))]
        return "\n".join([output, *extras])

    def _dispatch(self, cmd: Command) -> str:
        if cmd.verb is None:
            if cmd.direct is None:
                return "I beg your pardon?"
            return f'I don\'t know the word "{cmd.direct}".'
        return registry.VERBS[cmd.verb](self, cmd)
