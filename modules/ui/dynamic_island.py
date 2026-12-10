"""Cápsula de áudio e notificações de conquistas do ViberOS."""

from pathlib import Path
from time import monotonic

from rich.cells import cell_len
from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Center
from textual.errors import NoWidget
from textual.geometry import Region
from textual.screen import Screen
from textual.widgets import Static

from modules.achievements.main_achievements import achievement_details, is_rare, new_achievement_ids
from modules.caixa_som import caixa_som
from modules.core.settings import settings


_NOTICE_SECONDS = 5.0
_TRACK_CHANGE_SECONDS = 2.5
_CARD_MAX_WIDTH = 52
_CARD_MIN_WIDTH = 26
_PLAYBACK_LABELS = {
    "playing": "Tocando",
    "paused": "Em pausa",
    "muted": "Mudo",
    "stopped": "Sem reprodução",
}
_LEVELS = ("▂▅▃▆▂", "▃▆▂▅▃", "▅▂▆▃▂", "▂▃▅▂▆")


def _single_line(value: str, width: int) -> Text:
    text = Text(value, no_wrap=True, overflow="ellipsis")
    text.truncate(max(0, width), overflow="ellipsis")
    return text


class IslandStatus(Static):
    COMPONENT_CLASSES = {"island-status--end", "island-status--signal"}

    def __init__(self) -> None:
        super().__init__(id="dynamic-island", markup=False)
        self._label = ""
        self._signal = ""

    def show(self, label: str, *, signal: str = "", rare: bool = False) -> None:
        self.set_class(rare, "rare")
        if (label, signal) != (self._label, self._signal):
            relayout = cell_len(label + signal) != cell_len(self._label + self._signal)
            self._label, self._signal = label, signal
            self.refresh(layout=relayout)

    def render(self) -> Text:
        text = Text(no_wrap=True, overflow="ellipsis")
        if not self._label:
            return text
        end = self.get_component_rich_style("island-status--end", partial=True)
        text.append("▐", end).append(self._label)
        if self._signal:
            text.append(self._signal, self.get_component_rich_style("island-status--signal", partial=True))
        return text.append("▌", end)


class IslandRow(Center):
    def compose(self) -> ComposeResult:
        yield IslandStatus()


class IslandNotice(Static):
    COMPONENT_CLASSES = {"island-notice--border", "island-notice--title", "island-notice--spark"}

    def __init__(self) -> None:
        super().__init__(id="island-notice", markup=False)
        self._lines: tuple[str, ...] = ()
        self._width = 0
        self._spark: int | None = None

    def show(self, region: Region, lines: tuple[str, ...], *, rare: bool, spark: int | None) -> None:
        self.styles.offset = (region.x, region.y)
        self.styles.width = region.width
        self.styles.height = region.height
        self.set_class(rare, "rare")
        self.display = True
        if (region.width, lines, spark) != (self._width, self._lines, self._spark):
            self._width, self._lines, self._spark = region.width, lines, spark
            self.refresh()

    def render(self) -> Text:
        text = Text(no_wrap=True)
        if not self._lines:
            return text
        border = self.get_component_rich_style("island-notice--border", partial=True)
        title = self.get_component_rich_style("island-notice--title", partial=True)
        inner_width = self._width - 2
        text.append("╭" + "─" * inner_width + "╮\n", border)
        for index, line in enumerate(self._lines):
            row = Text(line, style=title if index == 0 else None)
            row.align("center", width=inner_width)
            text.append("│", border).append_text(row).append("│\n", border)
        if self._spark is None:
            return text.append("╰" + "─" * inner_width + "╯", border)
        sparkle = self.get_component_rich_style("island-notice--spark", partial=True)
        text.append("╰" + "─" * self._spark, border)
        text.append("•", sparkle)
        return text.append("─" * (inner_width - self._spark - 1) + "╯", border)


def _has_space_for_notice(screen: Screen, region: Region) -> bool:
    if not screen.size.region.contains_region(region):
        return False
    for widget in screen.children:
        if isinstance(widget, (IslandRow, IslandNotice)) or not widget.display or not widget.visible:
            continue
        try:
            occupied = screen.find_widget(widget).visible_region
        except NoWidget:
            return False
        if occupied.overlaps(region):
            return False
    return True


class DynamicIsland:
    """Compartilha a fila e o estado do player entre as telas do ViberOS."""

    def __init__(self) -> None:
        self._track = ""
        self._music_until = 0.0
        self._queue: list[str] = []
        self._achievement: str | None = None
        self._shown_since = 0.0

    @staticmethod
    def attach(screen: Screen) -> None:
        """Inclui a linha fixa antes do primeiro layout da tela."""
        screen.compose_add_child(IslandRow())
        screen.compose_add_child(IslandNotice())

    def refresh(self, screen: Screen) -> None:
        capsule = next(iter(screen.query(IslandStatus)), None)
        card = next(iter(screen.query(IslandNotice)), None)
        if capsule is None or card is None or not screen.size.width:
            return

        now = monotonic()
        unlocks = new_achievement_ids()
        if unlocks:
            self._queue.extend(unlocks)
            self._queue.sort(key=is_rare, reverse=True)
        if self._achievement and now - self._shown_since >= _NOTICE_SECONDS:
            self._achievement = None
        if self._achievement is None and self._queue:
            self._achievement = self._queue.pop(0)
            self._shown_since = now

        filename, state = caixa_som.playback_status()
        track = Path(filename).stem if filename else ""
        if track != self._track:
            self._track = track
            self._music_until = now + _TRACK_CHANGE_SECONDS if track and state == "playing" else now

        if self._achievement:
            title, description, rarity = achievement_details(self._achievement)
            rare = rarity == "Rara"
            age = now - self._shown_since
            heading = f"{'◇' if rare else '✓'} {title} · {rarity}"
            if not self._show_card(card, screen, heading, description, rare=rare, age=age):
                card.display = False
                width = screen.size.width - 2
                label = description if age >= 3 and description else heading
                if label == heading and rare and settings.animations and int(age * 5) % 2:
                    label = "•" + heading[1:]
                with_track = f"♫ {track} · {label}"
                if track and cell_len(with_track) <= width:
                    label = with_track
                capsule.show(_single_line(label, width).plain, rare=rare)
                return
        else:
            card.display = False

        self._show_music(capsule, track, state, now, screen.size.width - 2)

    def _show_music(self, capsule: IslandStatus, track: str, state: str, now: float, width: int) -> None:
        status = _PLAYBACK_LABELS[state]
        label = f"♫ {track or status}"
        signal = ""
        if state == "playing":
            level = int(now * 5) % len(_LEVELS) if settings.animations else 0
            if width >= 14:
                signal = f"  {_LEVELS[level]}"
            if settings.animations and now < self._music_until and cell_len(label + signal) + 13 <= width:
                label += " · Nova faixa"
        elif track:
            if cell_len(status) + 6 <= width:
                signal = f" · {status}"
            else:
                label = f"♫ {status}"
        capsule.show(_single_line(label, width - cell_len(signal)).plain, signal=signal)

    @staticmethod
    def _show_card(
        card: IslandNotice, screen: Screen, heading: str, description: str, *, rare: bool, age: float
    ) -> bool:
        width = min(_CARD_MAX_WIDTH, screen.size.width)
        if width < _CARD_MIN_WIDTH:
            return False
        description_lines = Text(description).wrap(screen.app.console, width - 4, overflow="fold")
        lines = (_single_line(heading, width - 4).plain, *(line.plain for line in description_lines))
        region = Region((screen.size.width - width) // 2, 1, width, len(lines) + 2)
        if not _has_space_for_notice(screen, region):
            return False
        spark = int((width - 3) * age / _NOTICE_SECONDS) if rare and settings.animations else None
        card.show(region, lines, rare=rare, spark=spark)
        return True
