from __future__ import annotations

from pathlib import Path

from textual import on
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.widgets import OptionList, Static
from textual.widgets.option_list import Option

from modules.achievements.main_achievements import desbloquear
from modules.caixa_som import caixa_som
from modules.core.logger import logger
from modules.core.navigation import close_current_view


class MusicLibraryWidget(Vertical):
    BINDINGS = [
        Binding("n", "next_track", show=False),
        Binding("m", "mute", show=False),
        Binding("q,escape", "back", show=False),
    ]
    DEFAULT_CSS = """
    MusicLibraryWidget { width: 100%; max-width: 76; height: 100%; padding: 0 1; }
    MusicLibraryWidget #music-title { height: 1; color: $primary; text-style: bold; }
    MusicLibraryWidget OptionList { height: 1fr; }
    MusicLibraryWidget #music-help, MusicLibraryWidget #music-error { height: auto; }
    MusicLibraryWidget #music-error { color: $error; }
    """

    def __init__(self) -> None:
        super().__init__()
        self.musicas: list[Path] = []

    def compose(self) -> ComposeResult:
        yield Static("VibeMusic", id="music-title")
        yield OptionList(id="music-tracks")
        yield Static("Enter toca · N próxima · M mudo · Esc volta", id="music-help")
        yield Static("", id="music-error")

    def on_mount(self) -> None:
        try:
            caixa_som.init()
        except Exception:
            logger.exception("Music library could not initialize audio")
            self._error("Áudio indisponível. Veja o log do sistema.")
        self._refresh_list()
        self.query_one(OptionList).focus()
        self.set_interval(0.5, self._refresh_list)

    def _error(self, message: str) -> None:
        widget = self.query_one("#music-error", Static)
        widget.update(message)
        widget.display = bool(message)

    def _refresh_list(self) -> None:
        tracks = self.query_one(OptionList)
        new = caixa_som.listar_musicas()
        if new == self.musicas and tracks.option_count:
            return
        prior = None
        if tracks.highlighted is not None:
            prior = tracks.get_option_at_index(tracks.highlighted).id
        self.musicas = new
        tracks.clear_options()
        if not new:
            tracks.add_option(Option("Nenhuma música disponível", disabled=True))
            return
        tracks.add_options(Option(track.stem, id=track.name) for track in new)
        tracks.highlighted = next((index for index, track in enumerate(new) if track.name == prior), 0)

    @on(OptionList.OptionSelected)
    def play_track(self, event: OptionList.OptionSelected) -> None:
        filename = event.option.id
        # A lista pode ter ficado um frame atrás da mudança de data.
        if filename not in {track.name for track in caixa_som.listar_musicas()}:
            self._refresh_list()
            return
        try:
            caixa_som.tocar_musica(filename, loop=0)
            desbloquear("sys_musica")
            self._error("")
        except Exception:
            logger.exception("Music library could not play track")
            self._error("Não foi possível tocar a faixa.")

    def action_next_track(self) -> None:
        caixa_som.tocar_proxima()
        self._error("")

    def action_mute(self) -> None:
        if caixa_som.get_musica_atual() == "mute":
            caixa_som.desmutar()
        else:
            caixa_som.mutar()

    def action_back(self) -> None:
        close_current_view(self)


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