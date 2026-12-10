from __future__ import annotations

from pathlib import Path
from time import monotonic

from art import text2art
from rich.text import Text
from textual import on
from textual.app import App, ComposeResult
from textual.events import Key
from textual.containers import Vertical, VerticalScroll
from textual.widgets import Input, Static

from modules.achievements.main_achievements import desbloquear
from modules.core.navigation import close_current_view
from modules.core.storage import load_json, save_json
from modules.vibegotchi.gif_animation import GifAnimation
from modules.vibegotchi.pet import Vibegotchi


SAVE = Path(__file__).parent / "dados" / "save.json"
ACOES = ("Alimentar", "Brincar", "Dormir", "Acariciar", "Medicar", "Sair")
DECAY_SECONDS = 30
PET_LOGO = text2art("VIBEGOTCHI").rstrip("\n")
PET_LOGO_WIDTH = max(map(len, PET_LOGO.splitlines()))


def salvar_jogo(pet: Vibegotchi) -> None:
    dados = load_json(SAVE, None)
    if isinstance(dados, dict) and "doente" not in dados:
        backup = SAVE.with_name(SAVE.name + ".1.2.bak")
        if not backup.exists():
            save_json(backup, dados)
    save_json(SAVE, pet.para_dict())


def carregar_jogo() -> Vibegotchi | None:
    dados = load_json(SAVE, {})
    if not isinstance(dados, dict) or not dados.get("nome"):
        return None
    try:
        return Vibegotchi.de_dict(dados)
    except (KeyError, TypeError, ValueError, OverflowError):
        return None


def registrar_conquistas(pet: Vibegotchi) -> None:
    if pet.doente:
        desbloquear("pet_sick")
    if pet.cuidados_perfeitos:
        desbloquear("pet_perfect_care")
    if pet.vezes_alimentado >= 3:
        desbloquear("vg_cuidado")


class VibegotchiView(VerticalScroll):
    """Conteúdo reutilizável dentro do ViberOS Textual."""

    can_focus = True
    DEFAULT_CSS = """
    VibegotchiView { width: 100%; height: 100%; padding: 0 1; align: center middle; }
    VibegotchiView #pet-panel {
        width: 85%;
        height: auto;
        border: round $primary;
        padding: 0 1;
    }
    VibegotchiView #pet-title, VibegotchiView #pet-art,
    VibegotchiView #pet-status, VibegotchiView #pet-actions {
        width: 100%;
        height: auto;
    }
    VibegotchiView #pet-title {
        border: double $primary;
        color: $primary;
        text-align: center;
        text-wrap: nowrap;
    }
    VibegotchiView #pet-art { border: round $warning; }
    VibegotchiView #pet-art.sick { border: round $error; }
    VibegotchiView #pet-status, VibegotchiView #pet-actions { border: round $primary; }
    VibegotchiView #pet-status { padding: 0 1; }
    VibegotchiView .pet-action, VibegotchiView #pet-shortcuts, VibegotchiView #pet-message {
        width: 100%;
        height: auto;
        text-align: center;
    }
    VibegotchiView .pet-action { color: $text-muted; }
    VibegotchiView .pet-action.selected { color: $primary; text-style: bold; }
    VibegotchiView #pet-shortcuts { color: $text-muted; }
    VibegotchiView #pet-message { color: $warning; }
    VibegotchiView #pet-create { width: 100%; max-width: 52; height: auto; padding: 1; }
    VibegotchiView #pet-create-hint { height: auto; }
    """

    def __init__(self) -> None:
        super().__init__()
        self.pet = carregar_jogo()
        self.selected = 0
        self.last_time = monotonic()
        self.message = ""
        self.reaction = None
        self.reaction_until = 0.0

    def compose(self) -> ComposeResult:
        with Vertical(id="pet-create"):
            yield Static("Crie seu VibeGotchi para começar.", id="pet-create-hint")
            yield Input(placeholder="Nome do VibeGotchi", id="pet-name", max_length=32)
        with Vertical(id="pet-panel"):
            yield Static("VIBEGOTCHI", id="pet-title", markup=False)
            with Vertical(id="pet-art"):
                yield GifAnimation("idle", id="pet-animation")
            yield Static(id="pet-status", markup=False)
            with Vertical(id="pet-actions"):
                for index, action in enumerate(ACOES):
                    yield Static(action, id=f"pet-action-{index}", classes="pet-action", markup=False)
                yield Static("↑ ↓ Navegar · Enter Confirmar · Q/Esc Voltar", id="pet-shortcuts")
                yield Static(id="pet-message", markup=False)

    def on_mount(self) -> None:
        self._set_view()
        if self.pet:
            registrar_conquistas(self.pet)
        self.set_interval(0.5, self._tick)

    def _set_view(self) -> None:
        has_pet = self.pet is not None
        self.query_one("#pet-create").display = not has_pet
        self.query_one("#pet-panel").display = has_pet
        if has_pet:
            self.query_one("#pet-status").border_title = "Status"
            self.query_one("#pet-actions").border_title = "Ações"
            self.focus()
            self._refresh_view()
            self.call_after_refresh(self._fit_title)
        else:
            self.query_one("#pet-name", Input).focus()

    def on_resize(self) -> None:
        if self.pet is not None:
            self.call_after_refresh(self._fit_title)

    def _fit_title(self) -> None:
        title = self.query_one("#pet-title", Static)
        fits = title.content_size.width >= PET_LOGO_WIDTH and self.size.height >= 32
        title.update(PET_LOGO if fits else "VIBEGOTCHI")

    @on(Input.Submitted, "#pet-name")
    def create_pet(self, event: Input.Submitted) -> None:
        nome = event.value.strip()
        if not nome or self.pet is not None:
            return
        self.pet = Vibegotchi(nome)
        salvar_jogo(self.pet)
        desbloquear("vg_nomeado")
        self.last_time = monotonic()
        self._set_view()

    def _tick(self) -> None:
        if not self.pet or self.screen is not self.app.screen:
            return
        now = monotonic()
        if now - self.last_time >= DECAY_SECONDS:
            # Um atraso no terminal conta como um único passo, sem cobrança retroativa.
            before = self.pet.cuidados
            self.pet.passar_tempo()
            self.last_time = now
            if self.pet.cuidados != before:
                salvar_jogo(self.pet)
                registrar_conquistas(self.pet)
                self._refresh_view()
        if self.reaction and now >= self.reaction_until:
            self.reaction = None
            self._refresh_view()

    def on_key(self, event: Key) -> None:
        key = event.key.lower()
        if key == "escape" or (key == "q" and self.pet is not None):
            event.stop()
            close_current_view(self)
            return
        if self.pet is None:
            return
        if key in {"up", "left"}:
            self.selected = (self.selected - 1) % len(ACOES)
        elif key in {"down", "right"}:
            self.selected = (self.selected + 1) % len(ACOES)
        elif key == "enter":
            self._execute_action()
        else:
            return
        event.prevent_default()
        event.stop()
        self._refresh_view()
        if key != "enter" or ACOES[self.selected] != "Sair":
            self.call_after_refresh(self._show_selection)

    def _show_selection(self) -> None:
        actions = self.query_one("#pet-actions", Vertical)
        if actions.size.height <= self.scrollable_content_region.height:
            actions.scroll_visible(animate=False)
        else:
            self.query_one(f"#pet-action-{self.selected}", Static).scroll_visible(animate=False)

    def _execute_action(self) -> None:
        pet = self.pet
        if pet is None:
            return
        acao = ACOES[self.selected]
        if acao == "Sair":
            close_current_view(self)
            return
        if acao == "Medicar":
            if not pet.doente:
                self.message = "O VibeGotchi está saudável."
                return
            if not pet.medicar():
                self.message = "Primeiro recupere os três indicadores acima de zero."
                return
            self.message = "Seu VibeGotchi se recuperou!"
            self.reaction = "happy"
        else:
            cuidar, self.reaction, self.message = {
                "Alimentar": (pet.alimentar, "happy", "Hora do lanche!"),
                "Brincar": (pet.brincar, "happy", "Vocês brincaram juntos."),
                "Dormir": (pet.dormir, "sleepy", "Uma boa soneca."),
                "Acariciar": (pet.acariciar, "affectionate", "O carinho foi bem recebido."),
            }[acao]
            cuidar()
        self.reaction_until = monotonic() + 3
        salvar_jogo(pet)
        registrar_conquistas(pet)

    def _refresh_view(self) -> None:
        pet = self.pet
        if pet is None:
            return
        mood = pet.expressao(self.reaction)
        art = self.query_one("#pet-art", Vertical)
        art.border_title = Text(pet.nome)
        art.set_class(pet.doente, "sick")
        self.query_one(GifAnimation).show_state(mood)
        status = Text.assemble(
            (f"Saciedade: {pet.saciedade:g}\n", self.app.current_theme.primary),
            (f"Energia: {pet.energia:g}\n", self.app.current_theme.warning),
            (f"Humor: {pet.humor:g}", self.app.current_theme.accent),
        )
        self.query_one("#pet-status", Static).update(status)
        for index, action in enumerate(ACOES):
            row = self.query_one(f"#pet-action-{index}", Static)
            selected = index == self.selected
            row.update(f"{'▶' if selected else ' '}  {action}")
            row.set_class(selected, "selected")
        message = self.message
        if pet.doente:
            message = message if self.selected == ACOES.index("Medicar") and message else "Doente · cuide do pet e depois medique"
        message_widget = self.query_one("#pet-message", Static)
        message_widget.update(message)
        message_widget.display = bool(message)


class VibegotchiApp(App[None]):
    def compose(self) -> ComposeResult:
        yield VibegotchiView()


def play() -> None:
    VibegotchiApp().run(mouse=False)


if __name__ == "__main__":
    play()
