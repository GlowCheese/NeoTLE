from .duel_abc import DuelModeClass
from .classic import ClassicDuel
from .tictactoe import TictactoeDuel

duel_map: dict[str, DuelModeClass] = {
    "classic": ClassicDuel,
    "tictactoe": TictactoeDuel
}

def setup(bot):
    pass