from __future__ import annotations

from pathlib import Path

from art import text2art
from rich import box
from rich.align import Align
from rich.console import Group
from rich.panel import Panel
from rich.text import Text
from textual.app import App, ComposeResult, RenderResult
from textual.events import Key
from textual.widget import Widget

from modules.achievements.main_achievements import desbloquear
from modules.caixa_som import caixa_som
from modules.core.logger import logger
from modules.core.navigation import close_current_view


_MUSIC_LOGO = text2art("MUSICAS")


class MusicLibraryWidget(Widget):
    """Biblioteca clássica com indicação da faixa selecionada e navegação por teclado."""

    can_focus = True
    DEFAULT_CSS = """
    MusicLibraryWidget { width: 80%; min-width: 40; max-width: 100%; height: 100%; }
    """

    def __init__(self) -> None:
        super().__init__()
        self.musicas: list[Path] = []
        self.selected = 0
        self.error_message = ""

    def on_mount(self) -> None:
        try:
            caixa_som.init()
        except Exception:
            logger.exception("Music library could not initialize audio")
            self.error_message = "Áudio indisponível. Veja o log do sistema."
        self.focus()
        self._refresh_list()
        self.set_interval(0.5, self._refresh_list)

    def _refresh_list(self) -> None:
        try:
            new = caixa_som.listar_musicas()
        except OSError:
            logger.exception("Music library refresh failed")
            self.error_message = "Falha ao atualizar a biblioteca."
        else:
            if new != self.musicas:
                previous = self.musicas[self.selected] if self.musicas else None
                self.musicas = new
                self.selected = new.index(previous) if previous in new else min(self.selected, max(0, len(new) - 1))
        self.refresh()

    def on_key(self, event: Key) -> None:
        key = event.key.lower()
        if key not in {"up", "down", "enter", "n", "m", "q", "escape"}:
            return
        event.stop()
        if key in {"q", "escape"}:
            close_current_view(self)
            return
        try:
            if key in {"up", "down"} and self.musicas:
                self.selected = (self.selected + (1 if key == "down" else -1)) % len(self.musicas)
            elif key == "enter" and self.musicas:
                track = self.musicas[self.selected]
                if track in caixa_som.listar_musicas():
                    caixa_som.tocar_musica(track.name, loop=0)
                    desbloquear("sys_musica")
                self._refresh_list()
            elif key == "n":
                caixa_som.tocar_proxima()
            elif key == "m":
                if caixa_som.get_musica_atual() == "mute":
                    caixa_som.desmutar()
                else:
                    caixa_som.mutar()
        except (OSError, RuntimeError, ValueError):
            logger.exception("Music library input failed")
            self.error_message = "Erro no controle de áudio. Veja o log."
        else:
            self.error_message = ""
        self.refresh()

    def render(self) -> RenderResult:
        accent = self.app.current_theme.primary
        large = self.size.width >= 49 and self.size.height >= 23
        title = (
            Panel(Align.center(_MUSIC_LOGO), border_style=accent, style=accent, box=box.DOUBLE)
            if large else Text("MÚSICAS", justify="center", style=f"bold {accent}")
        )
        title_height = len(_MUSIC_LOGO.splitlines()) + 2 if large else 1
        capacity = max(1, self.size.height - title_height - 7 - bool(self.error_message))
        spaced = large and bool(self.musicas) and 2 * len(self.musicas) - 1 <= capacity
        if spaced:
            capacity = len(self.musicas)
        first = min((self.selected // capacity) * capacity, max(0, len(self.musicas) - capacity))
        listing = Text(no_wrap=True, overflow="ellipsis")
        for index, track in enumerate(self.musicas[first:first + capacity], start=first):
            if listing:
                listing.append("\n\n" if spaced else "\n")
            selected = index == self.selected
            marker = "▶" if selected else " "
            listing.append(f"[{index + 1:02d}]  {marker}  {track.stem}", style=f"bold {accent}" if selected else "dim")
        if not self.musicas:
            listing.append("Nenhuma música disponível.", style="yellow")

        filename, state = caixa_som.playback_status()
        now = "Mudo" if state == "muted" else Path(filename).stem if filename else "—"
        current = Text(f"Música atual: {now}", justify="center", style=f"bold {accent}")
        footer = Text("↑ ↓ Navegar · Enter Toca · N Próxima · M Mudo · Esc Volta", justify="center", style="dim")
        content = [title, listing, current]
        if self.error_message:
            content.append(Text(self.error_message, style="bold red", justify="center"))
        content.append(footer)
        return Align.center(Panel(Group(*content), border_style=accent), vertical="middle")


class MusicLibraryApp(App[None]):
    CSS = "Screen { align-horizontal: center; }"

    def on_mount(self) -> None:
        caixa_som.set_scheduler(lambda delay, callback: self.set_timer(delay, callback))
        self.set_interval(0.5, caixa_som.atualizar_playlist)

    def on_unmount(self) -> None:
        caixa_som.clear_scheduler()

    def compose(self) -> ComposeResult:
        yield MusicLibraryWidget()


def biblioteca_musicas() -> None:
    MusicLibraryApp().run(mouse=False)


if __name__ == "__main__":
    biblioteca_musicas()
