from __future__ import annotations

import shutil
import tempfile
from collections import deque
from pathlib import Path

from rich import box
from rich.align import Align
from rich.console import Group
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from textual.app import App, ComposeResult, RenderResult
from textual.events import Key
from textual.widget import Widget

from modules.core.logger import logger
from modules.core.navigation import close_current_view
from modules.core.profile import profile_gender
from modules.core.storage import load_json, save_json

_MUSICAS_DIR = Path(__file__).parents[2] / "medias" / "sons" / "musicas"
_CONQUISTAS_DIR = _MUSICAS_DIR / "conquistas"
_SAVE = Path(__file__).parent / "conquistas.json"

CONQUISTAS = [
    ("sys_primeiro_login", "Bem-vindo ao ViberOS", "Faça login pela primeira vez", None),
    ("sys_musica", "Bom Gosto", "Toque uma música na biblioteca", None),
    ("sys_segredo", "Curioso feito um gato", "Descubra um comando secreto", "memory_drift.mp3"),
    ("vi_primeira_onda", "Primeira Onda", "Complete a wave 1 no Vibe Invaders", None),
    ("vi_wave_5", "Resistência", "Chegue até a wave 5 no Vibe Invaders", None),
    ("vi_boss_derrotado", "Vibe Hero", "Derrote o Vibe Destroyer na dificuldade Vibe (Difícil)", "happy_vibe.mp3"),
    ("vg_nomeado", ":O", "Dê um nome pro seu Vibegotchi", None),
    ("vg_cuidado", "Amigo do Gochinho", "Alimente o seu Vibegotchi 3 vezes", None),
    ("pet_sick", "Irresponsável", "Deixou o VibeGotchi adoecer", None),
    ("pet_perfect_care", "Tutor do Ano", "Deixe os três indicadores de cuidado no máximo", None),
    ("cal_primeira_vez", "Que dia é hoje?", "Acesse o calendário pela primeira vez", None),
]
_RETIRED = ("vg_aura", "Transcendência", "Conquista histórica do VibeGotchi", None)
_RARE = {"vi_boss_derrotado", "sys_segredo", "pet_perfect_care"}
_recent_unlocks: deque[str] = deque()


def achievement_title(achievement_id: str, default: str) -> str:
    if achievement_id == "pet_perfect_care":
        return {"male": "Pai do Ano", "female": "Mãe do Ano"}.get(profile_gender(), default)
    return default


def achievement_details(achievement_id: str) -> tuple[str, str, str]:
    _, title, description, _ = next(item for item in CONQUISTAS if item[0] == achievement_id)
    rarity = "Rara" if is_rare(achievement_id) else "Comum"
    return achievement_title(achievement_id, title), description, rarity


def is_rare(achievement_id: str) -> bool:
    return achievement_id in _RARE


def new_achievement_ids() -> list[str]:
    result = list(_recent_unlocks)
    _recent_unlocks.clear()
    return result


def _load() -> set[str]:
    data = load_json(_SAVE, [])
    return {item for item in data if isinstance(item, str)} if isinstance(data, list) else set()


def _save(desbloqueadas: set[str]) -> None:
    save_json(_SAVE, sorted(desbloqueadas))


def _desbloquear_musica(arquivo: str) -> bool:
    origem = _CONQUISTAS_DIR / arquivo
    destino = _MUSICAS_DIR / arquivo
    if destino.is_file():
        return False
    if not origem.is_file():
        logger.warning("Achievement reward track missing: %s", arquivo)
        return False
    temporario = None
    try:
        with tempfile.NamedTemporaryFile(dir=destino.parent, suffix=".tmp", delete=False) as fd:
            temporario = Path(fd.name)
        shutil.copy2(origem, temporario)
        temporario.replace(destino)
        logger.info("Achievement reward track unlocked: %s", arquivo)
        return True
    except OSError:
        logger.exception("Could not copy achievement reward track: %s", arquivo)
        return False
    finally:
        if temporario is not None:
            try:
                temporario.unlink(missing_ok=True)
            except OSError:
                logger.warning("Could not remove temporary achievement reward")


def restaurar_recompensas_pendentes() -> None:
    desbloqueadas = _load()
    for achievement_id, _, _, musica in CONQUISTAS:
        if musica and achievement_id in desbloqueadas:
            _desbloquear_musica(musica)


def desbloquear(achievement_id: str) -> bool:
    desbloqueadas = _load()
    if achievement_id in desbloqueadas:
        return False

    known = next((item for item in CONQUISTAS if item[0] == achievement_id), None)
    if known is None:
        logger.warning("Unknown achievement id: %s", achievement_id)
        return False

    desbloqueadas.add(achievement_id)
    _save(desbloqueadas)
    _recent_unlocks.append(achievement_id)
    logger.info("Achievement unlocked: %s", achievement_id)

    musica = known[3]
    if musica:
        _desbloquear_musica(musica)
    return True


def esta_desbloqueada(achievement_id: str) -> bool:
    return achievement_id in _load()


def render_achievements(desbloqueadas: set[str], accent: str = "green") -> Align:
    titulo = Text("Conquistas", style=f"bold {accent}", justify="center")
    table = Table(
        box=box.SIMPLE_HEAD,
        border_style=accent,
        expand=True,
        show_header=False,
        padding=(0, 2),
    )
    table.add_column("check", width=3, no_wrap=True)
    table.add_column("info", ratio=1)

    catalogo = [*CONQUISTAS]
    if _RETIRED[0] in desbloqueadas:
        catalogo.append(_RETIRED)
    for aid, titulo_ach, descricao, musica in catalogo:
        unlocked = aid in desbloqueadas
        check = Text("☑" if unlocked else "☐", style=f"bold {accent}" if unlocked else "dim")
        nome = Text(achievement_title(aid, titulo_ach), style=f"bold {accent}" if unlocked else "bold")
        desc = Text(descricao, style="dim")
        if aid in _RARE:
            nome.append(" · Rara", style=accent)
        if musica:
            nome.append(" 🎵" if unlocked else " 🔒")
        table.add_row(check, Group(nome, desc))

    total = len(catalogo)
    feitas = len(desbloqueadas & {a[0] for a in catalogo})
    rodape = Text(f"{feitas}/{total} desbloqueadas · Q/Esc para voltar", style="dim", justify="center")
    return Align.center(Panel(Group(titulo, table, rodape), border_style=accent))


class AchievementsWidget(Widget):
    can_focus = True
    DEFAULT_CSS = "AchievementsWidget { height: auto; }"

    def on_mount(self) -> None:
        self.focus()

    def on_key(self, event: Key) -> None:
        if event.key.lower() in {"q", "escape"}:
            event.stop()
            close_current_view(self)

    def render(self) -> RenderResult:
        return render_achievements(_load(), self.app.current_theme.primary)


class AchievementsApp(App[None]):
    CSS = """
    Screen { background: #000000; align: center middle; }
    AchievementsWidget { width: 90%; height: 95%; }
    """

    def compose(self) -> ComposeResult:
        yield AchievementsWidget()


def main() -> None:
    AchievementsApp(ansi_color=True).run(mouse=False)


if __name__ == "__main__":
    main()
