"""Faixa de áudio e conquistas compartilhada por todas as telas."""

from pathlib import Path
from time import monotonic

from textual.widgets import Static

from modules.achievements.main_achievements import achievement_details, is_rare, new_achievement_ids
from modules.caixa_som import caixa_som
from modules.core.settings import settings


class IslandStatus(Static):
    DEFAULT_CSS = """
    IslandStatus {
        dock: top;
        width: 100%;
        height: auto;
        max-height: 5;
        min-height: 1;
        padding: 0 1;
        text-align: center;
        background: $surface;
        color: $primary;
    }
    IslandStatus.expanded { color: $text; }
    IslandStatus.rare { background: $primary 15%; color: $accent; text-style: bold; }
    """

    def __init__(self):
        super().__init__(id="dynamic-island", markup=False)
        self._contents = None

    def show(self, contents, *, expanded, rare):
        if contents != self._contents:
            self._contents = contents
            self.update(contents)
        self.set_class(expanded, "expanded")
        self.set_class(rare, "rare")


class DynamicIsland:
    """Mantém a mesma fila e o mesmo estado ao trocar de Screen."""

    def __init__(self):
        self._track = None
        self._music_until = 0.0
        self._queue: list[str] = []
        self._achievement = None
        self._shown_since = 0.0

    async def refresh(self, screen):
        widget = next(iter(screen.query(IslandStatus)), None)
        if widget is None:
            widget = IslandStatus()
            await screen.mount(widget)

        now = monotonic()
        unlocks = new_achievement_ids()
        if unlocks:
            self._queue.extend(unlocks)
            self._queue.sort(key=is_rare, reverse=True)
        if self._achievement and now - self._shown_since >= 5:
            self._achievement = None
        if self._achievement is None and self._queue:
            self._achievement = self._queue.pop(0)
            self._shown_since = now

        filename, state = caixa_som.playback_status()
        track = Path(filename).stem if filename else ""
        if track != self._track:
            self._track = track
            self._music_until = now + 2.5 if track and state == "playing" else now

        status = {"playing": "Tocando", "paused": "Em pausa", "muted": "Mudo", "stopped": "Sem reprodução"}[state]
        music = f"♫ {track} · {status}" if track else f"♫ {status}"
        if self._achievement:
            title, description, rarity = achievement_details(self._achievement)
            rare = rarity == "Rara"
            spark = "*"
            if rare and settings.animations:
                spark = ("*", "+", ":", "+")[int((now - self._shown_since) * 5) % 4]
            header = f"{spark} {title} · {rarity} {spark}"
            widget.show(f"{music}\n{header}\n{description}", expanded=True, rare=rare)
        elif now < self._music_until and settings.animations:
            widget.show(f"♫ {track}\n{status}", expanded=True, rare=False)
        else:
            widget.show(music, expanded=False, rare=False)
