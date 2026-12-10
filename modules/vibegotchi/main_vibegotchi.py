from __future__ import annotations

from pathlib import Path
from time import monotonic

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
    VibegotchiView { width: 100%; height: 100%; padding: 0 1; align-horizontal: center; }
    VibegotchiView #pet-title { height: 1; text-align: center; text-style: bold; color: $primary; }
    VibegotchiView #pet-status, VibegotchiView #pet-action, VibegotchiView #pet-message {
        width: 100%;
        height: auto;
        text-align: center;
    }
    VibegotchiView #pet-action { color: $accent; text-style: bold; }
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
        yield Static(id="pet-title", markup=False)
        yield GifAnimation("idle", id="pet-animation")
        yield Static(id="pet-status", markup=False)
        yield Static(id="pet-action", markup=False)
        yield Static(id="pet-message", markup=False)

    def on_mount(self) -> None:
        self._set_view()
        if self.pet:
            registrar_conquistas(self.pet)
        self.set_interval(0.5, self._tick)

    def _set_view(self) -> None:
        has_pet = self.pet is not None
        self.query_one("#pet-create").display = not has_pet
        for selector in ("#pet-title", "#pet-animation", "#pet-status", "#pet-action", "#pet-message"):
            self.query_one(selector).display = has_pet
        if has_pet:
            self.focus()
            self._refresh_view()
        else:
            self.query_one("#pet-name", Input).focus()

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
        elif key == "g":
            if not self.query_one(GifAnimation).open_original():
                self.message = "Não foi possível abrir o GIF no visualizador."
        else:
            return
        event.prevent_default()
        event.stop()
        self._refresh_view()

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
        self.query_one("#pet-title", Static).update(f"VibeGotchi · {pet.nome}")
        self.query_one(GifAnimation).show_state(mood)
        self.query_one("#pet-status", Static).update(
            f"Saciedade {pet.saciedade:g}  Energia {pet.energia:g}  Humor {pet.humor:g}"
        )
        self.query_one("#pet-action", Static).update(f"↑ ↓  {ACOES[self.selected]}  ·  Enter")
        message = self.message
        if pet.doente:
            message = message if self.selected == ACOES.index("Medicar") and message else "Doente · cuide do pet e depois medique"
        self.query_one("#pet-message", Static).update(message or "G abre o GIF · Esc volta")


class VibegotchiApp(App[None]):
    def compose(self) -> ComposeResult:
        yield VibegotchiView()


def play() -> None:
    VibegotchiApp().run(mouse=False)


if __name__ == "__main__":
    play()
