from __future__ import annotations

from datetime import datetime
from typing import Any

from rich import box
from rich.align import Align
from rich.console import Group
from rich.markdown import Markdown
from rich.panel import Panel
from rich.text import Text
from textual import on
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, VerticalScroll
from textual.events import Key
from textual.screen import Screen
from textual.widgets import Input, RichLog, Static

from modules.caixa_som import caixa_som
from modules.ui.branding import viberos_logo
from modules.core.logger import logger
from modules.core.paths import ROOT_DIR
from modules.core.settings import VERSION, settings
from modules.gerenciar_pastas import gerenciador_pastas
from modules.shell.commands import CommandProcessor, CommandResult
from modules.shell.vibash import VibashScreen
from modules.ui.dynamic_island import DynamicIsland
from modules.ui.themes import THEMES, valid_theme
from modules.vibegotchi.main_vibegotchi import VibegotchiView


APP_MENU = (
    ("1", "Calendário", "calendar"),
    ("2", "Biblioteca de músicas", "music"),
    ("3", "Vibegotchi", "vibegotchi"),
    ("4", "Vibe Invaders", "vibe_invaders"),
    ("5", "Conquistas", "achievements"),
    ("6", "Vibash", "vibash"),
    ("7", "Ajuda", "help"),
    ("8", "Configurações", "settings"),
    ("9", "Desligar sistema", "shutdown"),
)


def _plain_path() -> str:
    return (
        gerenciador_pastas.get_caminho_home()
        .replace("[magenta]", "")
        .replace("[/magenta]", "")
    )


def _local_datetime_label() -> tuple[str, str]:
    """Retorna data e hora no fuso configurado no sistema do usuário."""
    now = datetime.now().astimezone()
    raw_offset = now.strftime("%z")
    utc_offset = f"UTC{raw_offset[:3]}:{raw_offset[3:]}" if raw_offset else "UTC"
    return now.strftime("%Y-%m-%d"), f"{now.strftime('%H:%M')} ({utc_offset})"


def render_main_header(display_name: str, accent: str, spacious: bool) -> Group:
    if not spacious:
        return Group(Text(f"ViberOS {VERSION} · {display_name}", justify="center", style=f"bold {accent}"))
    current_date, current_time = _local_datetime_label()
    info = Panel(
        Text(f"User: {display_name}  |  Date: {current_date}  |  Time: {current_time}  |  Version: {VERSION}"),
        border_style=accent, box=box.SIMPLE_HEAD, expand=False,
    )
    logo = Panel(Align.center(viberos_logo()), border_style=accent, box=box.DOUBLE)
    title = Text("Lista de Aplicativos", style=f"bold {accent}", justify="center")
    return Group(Align.center(info), logo, title)


def render_app_list(accent: str, *, spacious: bool, spaced: bool, selected: int | None) -> Panel:
    separator = "\n\n" if spaced else "\n"
    entries = Text()
    for index, (number, label, _) in enumerate(APP_MENU):
        if index:
            entries.append(separator)
        row = f"[{number}] {label}"
        if index == selected:
            entries.append(f"▶ {row}", style=f"bold {accent}")
        else:
            entries.append(f"  {row}")
    return Panel(entries, border_style=accent, title=None if spacious else "Lista de Aplicativos",
                 subtitle="↑ ↓ selecionar · Enter abrir")


class MainMenuScreen(Screen):
    """Menu clássico do ViberOS, agora dentro do runtime Textual."""

    AUTO_FOCUS = "#classic-command"

    CSS = """
    MainMenuScreen {
        background: $background;
        color: $primary;
        layout: vertical;
    }

    #classic-header {
        height: auto;
        margin: 0 1;
    }

    #classic-apps {
        height: auto;
        margin: 0 2;
    }

    #classic-output {
        height: 1fr;
        min-height: 3;
        max-height: 12;
        margin: 0 2;
        background: $background;
        color: $text;
        scrollbar-color: $primary;
        scrollbar-background: $surface;
    }

    #classic-prompt-row {
        dock: bottom;
        height: 3;
        margin: 0 1;
        align-vertical: middle;
    }

    #classic-prompt {
        width: auto;
        min-width: 18;
        max-width: 55%;
        height: 1;
        text-wrap: nowrap;
        padding: 0 1;
        color: $primary;
    }

    #classic-command {
        width: 1fr;
        border: none;
        background: $surface;
        color: $text;
    }

    #classic-command:focus {
        border: none;
    }
    """

    def __init__(self, username: str, display_name: str):
        super().__init__()
        self.username = username
        self.display_name = display_name
        self.processor = CommandProcessor(username, display_name)
        self.pending_delete: str | None = None
        self._selected_app: int | None = None

    def compose(self) -> ComposeResult:
        yield Static(id="classic-header")
        yield Static(id="classic-apps")
        yield RichLog(id="classic-output", markup=True, highlight=False, wrap=True)
        with Horizontal(id="classic-prompt-row"):
            yield Static(id="classic-prompt", markup=False)
            yield Input(id="classic-command", placeholder="Digite um número ou comando...")

    def on_mount(self) -> None:
        try:
            caixa_som.init()
        except Exception:
            logger.warning("Menu will continue without audio")
        caixa_som.garantir_playlist()
        self._refresh_menu()
        self.query_one("#classic-command", Input).focus()
        self._clock = self.set_interval(0.75, self._refresh_header)
        logger.info("Classic Textual menu mounted")

    def on_screen_resume(self) -> None:
        if hasattr(self, "_clock"):
            self._clock.resume()
        caixa_som.garantir_playlist()
        self._refresh_menu()
        self.call_after_refresh(self.query_one("#classic-command", Input).focus)

    def _refresh_header(self) -> None:
        self.query_one("#classic-header", Static).update(
            render_main_header(self.display_name, self.app.current_theme.primary, self._spacious_menu)
        )
        self._update_prompt()

    def _refresh_menu(self) -> None:
        self._refresh_header()
        self._refresh_app_list()

    def _refresh_app_list(self) -> None:
        self.query_one("#classic-apps", Static).update(
            render_app_list(self.app.current_theme.primary, spacious=self._spacious_menu,
                            spaced=self.size.height >= 38, selected=self._selected_app)
        )

    def on_key(self, event: Key) -> None:
        if event.key not in {"up", "down"} or self.pending_delete:
            return
        command = self.query_one("#classic-command", Input)
        if not command.has_focus or command.value.strip():
            return
        if self._selected_app is None:
            self._selected_app = 0 if event.key == "down" else len(APP_MENU) - 1
        else:
            step = 1 if event.key == "down" else -1
            self._selected_app = (self._selected_app + step) % len(APP_MENU)
        event.prevent_default()
        event.stop()
        self._refresh_app_list()

    @property
    def _spacious_menu(self) -> bool:
        return self.size.width >= 70 and self.size.height >= 29

    def on_resize(self) -> None:
        if self.is_mounted:
            self._refresh_menu()

    def on_screen_suspend(self) -> None:
        if hasattr(self, "_clock"):
            self._clock.pause()

    def _update_prompt(self) -> None:
        if self.pending_delete:
            prompt = f"Remover {self.pending_delete}? (S/N) >"
        else:
            prompt = f"{self.username}@viber-os:{_plain_path()} >"
        self.query_one("#classic-prompt", Static).update(prompt)

    def _write(self, item: Any) -> None:
        self.query_one("#classic-output", RichLog).write(item)

    def _clear_output(self) -> None:
        self.query_one("#classic-output", RichLog).clear()

    @on(Input.Submitted, "#classic-command")
    def submitted(self, event: Input.Submitted) -> None:
        raw = event.value.strip()
        event.input.value = ""

        if self.pending_delete:
            answer = raw.lower()
            if answer not in {"s", "sim", "y", "yes", "n", "nao", "não", "no"}:
                self._write(Text("Responda S ou N.", style="yellow"))
                return
            filename = self.pending_delete
            self.pending_delete = None
            result = self.processor.confirm_delete(filename, answer in {"s", "sim", "y", "yes"})
            self._apply_result(result)
            self._update_prompt()
            event.input.focus()
            return

        if not raw:
            if self._selected_app is not None:
                self._activate_menu_item(APP_MENU[self._selected_app][2])
            return

        # Mantém os atalhos numéricos do menu original e inclui o Vibash.
        direct = {
            **{number: target for number, _, target in APP_MENU},
            "calendar": "calendar",
            "music": "music",
            "vibegotchi": "vibegotchi",
            "vibe_invaders": "vibe_invaders",
            "achievements": "achievements",
            "conquistas": "achievements",
            "vibash": "vibash",
            "help": "help",
            "shutdown": "shutdown",
            # aliases antigos durante a transição de nome
            "vibershell": "vibash",
            "shell": "vibash",
        }
        key = raw.lower()
        if key in direct:
            self._activate_menu_item(direct[key])
            return

        # O menu clássico continua aceitando os comandos antigos; Vibash é
        # a experiência de terminal completa com histórico e autocomplete.
        entered = Text()
        entered.append(f"{self.username}@viber-os:{_plain_path()} > ", style="bright_green")
        entered.append(raw, style="white")
        self._write(entered)
        view_changed = self._apply_result(self.processor.execute(raw))
        self._update_prompt()
        if not view_changed:
            event.input.focus()

    def _activate_menu_item(self, target: str) -> None:
        if target == "help":
            self._show_help()
        elif target == "shutdown":
            self.app.request_shutdown()
        else:
            self.app.open_module(target)

    def _show_help(self) -> None:
        try:
            markdown = Markdown((ROOT_DIR / "modules" / "help.md").read_text(encoding="utf-8"))
            self._write(Panel(markdown, border_style="green"))
        except OSError:
            self._write(Text("Não foi possível abrir a ajuda.", style="bold red"))

    def _apply_result(self, result: CommandResult) -> bool:
        """Aplica resultado e informa se outra tela assumiu o foco."""
        view_changed = False
        if result.clear:
            self._clear_output()
        for item in result.output:
            self._write(item)
        if result.confirm_delete:
            self.pending_delete = result.confirm_delete
            self._write(Text(f"Confirmar exclusão de {result.confirm_delete}?", style="yellow"))
        if result.launch:
            self.app.open_module(result.launch, *result.launch_args)
            view_changed = True
        if result.back_to_menu:
            # Já estamos no menu principal.
            pass
        if result.shutdown:
            self.app.request_shutdown()
            view_changed = True
        if result.redraw and not view_changed:
            self._refresh_menu()
        return view_changed


class CalendarScreen(Screen):
    CSS = "CalendarScreen { align: center middle; } CalendarWidget { width: 100%; height: 100%; max-width: 76; }"
    def compose(self) -> ComposeResult:
        from modules.calendario import CalendarWidget
        yield CalendarWidget()
    def on_mount(self) -> None:
        from modules.achievements.main_achievements import desbloquear
        desbloquear("cal_primeira_vez")


class MusicScreen(Screen):
    CSS = "MusicScreen { align-horizontal: center; }"
    def compose(self) -> ComposeResult:
        from modules.biblioteca import MusicLibraryWidget
        yield MusicLibraryWidget()


class AchievementsScreen(Screen):
    CSS = """AchievementsScreen VerticalScroll { padding: 0 1; }"""
    def compose(self) -> ComposeResult:
        from modules.achievements.main_achievements import AchievementsWidget
        with VerticalScroll():
            yield AchievementsWidget()


class VibegotchiScreen(Screen):
    def compose(self) -> ComposeResult:
        yield VibegotchiView()


class VibeInvadersScreen(Screen):
    CSS = """
    VibeInvadersScreen { background: $background; align: center middle; }
    """
    def compose(self) -> ComposeResult:
        from modules.space_invader.config import HEIGHT, WIDTH
        from modules.space_invader.widget import VibeInvadersWidget
        view = VibeInvadersWidget()
        # A região do widget acompanha o painel real de 44×24. A ilha
        # pode ocupar a margem acima dele sem tocar na área do jogo.
        view.styles.max_width = WIDTH + 4
        view.styles.max_height = HEIGHT + 4
        yield view

    def prepare_for_close(self) -> None:
        caixa_som.pausar_musica()


class ViberOSApp(App[bool]):
    """Runtime único do ViberOS.

    O menu clássico, o Vibash e os apps Textual compartilham o mesmo loop.
    Isso evita iniciar um segundo ``App.run()`` dentro do terminal — a causa da
    perda de foco/estado observada na refatoração anterior.
    """

    BINDINGS = [
        Binding("ctrl+c", "back_or_clear", show=False, priority=True),
    ]

    CSS = "Screen { background: $background; }"
    CSS_PATH = "dynamic_island.tcss"

    def __init__(self, username: str, display_name: str):
        super().__init__()
        self.username = username
        self.display_name = display_name
        self._viber_shutdown_requested = False
        self.island = DynamicIsland()
        for _, theme in THEMES:
            self.register_theme(theme)
        self.theme = valid_theme(settings.theme)

    def on_mount(self) -> None:
        # O áudio usa o mesmo event loop do Textual: nada de pygame.music
        # sendo manipulado por threads enquanto o terminal está em app mode.
        caixa_som.set_scheduler(lambda delay, callback: self.set_timer(delay, callback))
        self.set_interval(0.5, caixa_som.atualizar_playlist)
        self.set_interval(0.15, self._refresh_island)
        main_menu = MainMenuScreen(self.username, self.display_name)
        self.island.attach(main_menu)
        self.install_screen(main_menu, name="main_menu")
        self.install_screen(VibashScreen(self.username, self.display_name), name="vibash")
        self.push_screen("main_menu")

    def _refresh_island(self) -> None:
        if self.screen.is_mounted:
            self.island.refresh(self.screen)

    def on_unmount(self) -> None:
        caixa_som.clear_scheduler()

    def _push_view(self, screen: Screen | str) -> None:
        """Empilha uma tela e restaura o contexto somente após o dismiss.

        ``pop_screen()`` retorna um AwaitComplete; restaurar foco logo depois
        pode acontecer antes de a tela anterior estar realmente ativa. Usar o
        callback de ``push_screen`` + ``Screen.dismiss`` mantém o lifecycle no
        fluxo esperado pelo Textual.
        """
        target = self.get_screen(screen)
        if not target.is_attached:
            self.island.attach(target)
        self.push_screen(target, callback=self._after_view_closed)

    def _after_view_closed(self, _result: object = None) -> None:
        try:
            caixa_som.garantir_playlist()
        except Exception:
            logger.exception("Could not restore system playlist after closing view")
        self.call_after_refresh(self._restore_focus)

    def open_module(self, name: str, *args: Any) -> None:
        logger.info("Opening integrated module: %s", name)
        if name in {"vibash", "shell", "vibershell"}:
            self._push_view("vibash")
            return
        if name == "calendar":
            self._push_view(CalendarScreen())
            return
        if name == "music":
            self._push_view(MusicScreen())
            return
        if name == "vibegotchi":
            self._push_view(VibegotchiScreen())
            return
        if name == "vibe_invaders":
            caixa_som.pausar_musica()
            self._push_view(VibeInvadersScreen())
            return
        if name == "achievements":
            self._push_view(AchievementsScreen())
            return
        if name == "settings":
            from modules.ui.settings_screen import SettingsScreen
            self._push_view(SettingsScreen())
            return
        if name in {"rick", "dvd", "hacker", "soldar", "christmas"}:
            from modules.ui.secrets import make_secret_screen
            secret = make_secret_screen(name, *args)
            if secret is not None:
                self._push_view(secret)
                return
        logger.warning("Unknown module requested: %s", name)

    def close_active_screen(self) -> None:
        # Main menu é a raiz visível e nunca deve ser removido pela navegação.
        current = self.screen
        if isinstance(current, MainMenuScreen):
            command = current.query_one("#classic-command", Input)
            command.value = ""
            command.focus()
            return

        try:
            prepare = getattr(current, "prepare_for_close", None)
            if callable(prepare):
                prepare()
            # Não aguardamos aqui: handlers de Screen devem apenas solicitar o
            # dismiss. O callback registrado em _push_view faz o pós-retorno.
            current.dismiss(None)
        except Exception:
            logger.exception("Could not dismiss active Textual screen")
            self.call_after_refresh(self._restore_focus)

    def _restore_focus(self) -> None:
        try:
            if isinstance(self.screen, MainMenuScreen):
                self.screen.query_one("#classic-command", Input).focus()
            elif isinstance(self.screen, VibashScreen):
                self.screen.focus_command()
        except Exception:
            logger.exception("Could not restore Textual input focus")

    def request_shutdown(self) -> None:
        """Mostra o desligamento dentro do mesmo runtime Textual."""
        if self._viber_shutdown_requested:
            return
        self._viber_shutdown_requested = True
        try:
            caixa_som.pausar_musica()
        except Exception:
            logger.exception("Could not stop music before shutdown")
        from modules.ui.lifecycle import make_shutdown_screen
        shutdown_screen = make_shutdown_screen(self._finish_shutdown)
        self.island.attach(shutdown_screen)
        self.push_screen(shutdown_screen)

    def _finish_shutdown(self) -> None:
        logger.info("ViberOS shutdown completed in Textual UI")
        self.exit(True)

    def action_back_or_clear(self) -> None:
        if self._viber_shutdown_requested:
            return
        self.close_active_screen()



def run_viberos(username: str, display_name: str) -> bool:
    return bool(ViberOSApp(username, display_name).run())
