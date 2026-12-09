from textual import on
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import VerticalScroll
from textual.screen import Screen
from textual.widgets import Label, Select, Static, Switch

from modules.core.logger import logger
from modules.core.navigation import close_current_view
from modules.core.profile import GENDER_OPTIONS, profile_gender, set_profile_gender
from modules.core.settings import settings
from modules.ui.themes import THEMES, valid_theme


class SettingsScreen(Screen):
    HELP = "Tab para navegar · Esc para voltar"
    BINDINGS = [
        Binding("q", "back", "Voltar", show=False),
        Binding("escape", "back", "Voltar", show=False),
    ]
    CSS = """
    SettingsScreen { align-horizontal: center; }
    SettingsScreen VerticalScroll { width: 100%; max-width: 58; padding: 0 2; }
    SettingsScreen Label { margin-top: 1; color: $primary; }
    SettingsScreen #settings-title { text-style: bold; color: $accent; }
    SettingsScreen #settings-status { height: auto; color: $warning; }
    """

    def compose(self) -> ComposeResult:
        with VerticalScroll():
            yield Static("Configurações", id="settings-title")
            yield Label("Tema")
            yield Select([(label, theme.name) for label, theme in THEMES],
                         value=valid_theme(settings.theme), allow_blank=False, compact=True, id="theme-choice")
            yield Label("Preferência de gênero no perfil")
            yield Select([(label, key) for key, label in GENDER_OPTIONS.items()],
                         value=profile_gender(), allow_blank=False, compact=True, id="profile-gender")
            yield Label("Animações")
            yield Switch(value=settings.animations, id="animations")
            yield Static(self.HELP, id="settings-status")

    def _status(self, message: str) -> None:
        self.query_one("#settings-status", Static).update(message)

    def _save_setting(self, key: str, value: str | bool) -> bool:
        previous = getattr(settings, key)
        setattr(settings, key, value)
        try:
            settings.save()
        except OSError:
            setattr(settings, key, previous)
            logger.exception("Could not save setting: %s", key)
            self._status("Falha ao salvar. Tente novamente.")
            return False
        self._status(self.HELP)
        return True

    @on(Select.Changed, "#theme-choice")
    def theme_changed(self, event: Select.Changed) -> None:
        if event.value == Select.NULL or event.value == valid_theme(settings.theme):
            return
        if self._save_setting("theme", str(event.value)):
            self.app.theme = settings.theme
        else:
            event.select.value = valid_theme(settings.theme)

    @on(Select.Changed, "#profile-gender")
    def gender_changed(self, event: Select.Changed) -> None:
        current = profile_gender()
        if event.value == Select.NULL or event.value == current:
            return
        try:
            saved = set_profile_gender(event.value)
        except OSError:
            logger.exception("Could not save gender preference")
            self._status("Falha ao salvar o perfil. Tente novamente.")
        else:
            if saved:
                self._status(self.HELP)
                return
            self._status("Nenhum perfil local disponível.")
        event.select.value = current

    @on(Switch.Changed, "#animations")
    def animations_changed(self, event: Switch.Changed) -> None:
        if event.value != settings.animations and not self._save_setting("animations", event.value):
            event.switch.value = settings.animations

    def action_back(self) -> None:
        close_current_view(self)
