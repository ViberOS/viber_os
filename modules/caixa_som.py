from __future__ import annotations

import random
import time
from collections.abc import Callable
from pathlib import Path

from pygame import mixer

from modules.christmas import CHRISTMAS_TRACK, christmas_music_available
from modules.core.logger import logger
from modules.core.paths import MUSIC_DIR, MUSIC_STATE_FILE, SFX_DIR
from modules.core.settings import settings
from modules.core.storage import load_json, save_json


class CaixaSom:
    """Gerenciador central de áudio do ViberOS.

    A música usa ``pygame.mixer.music`` (streaming). Por isso as transições são
    sequenciais: fade-out da faixa atual e fade-in da próxima, sem carregar duas
    músicas inteiras na memória ao mesmo tempo.
    """

    _instance = None
    _DEFAULT_TRACK = "ViberOS.mp3"
    _LIBRARY_EXTENSIONS = {".mp3", ".ogg", ".wav"}
    _SYSTEM_TRACKS = {
        "playstation-2-startup-intro-ps2.mp3",
        "Rickroll.mp3",
        "homens_queimem_a_vila.mp3",
        "felou.mp3",
    }

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if getattr(self, "_configured", False):
            return
        self._configured = True

        self.musicas = MUSIC_DIR
        self.efeitos = SFX_DIR
        self.musica_atual = MUSIC_STATE_FILE

        raw = load_json(MUSIC_STATE_FILE, {})
        if not isinstance(raw, dict):
            raw = {}
        saved_track = raw.get("musica_atual")
        old_current = saved_track if isinstance(saved_track, str) and saved_track.strip() else self._DEFAULT_TRACK
        self._muted = bool(raw.get("muted", old_current == "mute"))
        self._current_track = self._DEFAULT_TRACK if old_current == "mute" else old_current
        self._playing_track: str | None = None
        self._pending_track: str | None = None
        self._paused = False
        self._playing_volume = settings.music_volume

        self._playlist_enabled = False
        self._queue: list[str] = []
        self._transition_id = 0
        self._transitioning = False
        # No runtime Textual, toda operação de pygame.mixer.music fica na
        # mesma thread do event loop. Isso evita disputar o mixer entre
        # threads enquanto o terminal está em application mode.
        self._scheduler = None
        self._audio_retry_after = 0.0
        if self._current_track != self._DEFAULT_TRACK and not (self.musicas / self._current_track).is_file():
            self._reset_saved_track()
        self.atualizar_disponibilidade_sazonal()

    def init(self) -> None:
        if not mixer.get_init():
            if time.monotonic() < self._audio_retry_after:
                raise RuntimeError("Audio device temporarily unavailable")
            try:
                mixer.init()
                self._audio_retry_after = 0.0
                logger.info("Audio mixer initialized")
            except Exception:
                self._audio_retry_after = time.monotonic() + 30.0
                logger.exception("Failed to initialize audio mixer")
                raise

    def set_scheduler(self, scheduler) -> None:
        """Registra o scheduler do Textual para transições sem threads.

        ``scheduler(delay_seconds, callback)`` deve agendar o callback no
        event loop da interface. Fora do ViberOS integrado, a troca continua
        funcionando sem fade-out bloqueante e mantém apenas o fade-in.
        """
        self._scheduler = scheduler

    def clear_scheduler(self) -> None:
        self._scheduler = None

    def _cancel_transition(self) -> None:
        self._transition_id += 1
        self._transitioning = False
        self._pending_track = None

    def _save_state(self) -> None:
        save_json(
            MUSIC_STATE_FILE,
            {
                "musica_atual": self._current_track,
                "muted": self._muted,
                "autoplay": settings.music_autoplay,
                "shuffle": settings.music_shuffle,
            },
        )

    def get_musica_atual(self) -> str:
        return "mute" if self._muted else self._current_track

    def playback_status(self) -> tuple[str | None, str]:
        """Informa o áudio real, inclusive quando uma transição ainda está em curso."""
        if self._muted:
            return self._current_track, "muted"
        if self._playing_track and self.get_busy_music():
            return self._playing_track, "playing"
        if self._paused:
            return self._current_track, "paused"
        return None, "stopped"

    @staticmethod
    def _is_christmas_track(track: str | None) -> bool:
        return bool(track and Path(track.replace("\\", "/")).name.casefold() == CHRISTMAS_TRACK.casefold())

    def _track_available(self, track: str) -> bool:
        return not self._is_christmas_track(track) or christmas_music_available()

    def atualizar_disponibilidade_sazonal(self) -> None:
        """Limpa a fila e encerra a reprodução quando a faixa deixa de ser elegível."""
        if christmas_music_available():
            return
        self._queue = [track for track in self._queue if not self._is_christmas_track(track)]
        if self._is_christmas_track(self._pending_track):
            self._cancel_transition()
            if self.get_busy_music():
                mixer.music.set_volume(self._playing_volume)
        if self._is_christmas_track(self._playing_track):
            if mixer.get_init():
                mixer.music.stop()
            self._playing_track = None
        if self._is_christmas_track(self._current_track):
            self._reset_saved_track()

    def _reset_saved_track(self) -> None:
        self._current_track = self._DEFAULT_TRACK
        self._paused = False
        try:
            self._save_state()
        except OSError:
            logger.exception("Could not reset the saved music selection")

    def tocar_efeito(self, nome_efeito: str, volume: float = 1) -> None:
        if time.monotonic() < self._audio_retry_after:
            return
        try:
            self.init()
            efeito = mixer.Sound(Path(self.efeitos / nome_efeito))
            efeito.set_volume(max(0.0, min(volume * settings.effects_volume, 1.0)))
            efeito.play()
        except Exception:
            logger.exception("Failed to play sound effect: %s", nome_efeito)

    def _play_now(self, nome_musica: str, *, volume: float, loop: int, fadein_ms: int = 0) -> None:
        if not self._track_available(nome_musica):
            raise ValueError("Faixa indisponível nesta época.")
        caminho = Path(self.musicas / nome_musica)
        if not caminho.is_file():
            raise FileNotFoundError(caminho)
        self.init()

        mixer.music.load(caminho)
        volume = max(0.0, min(volume, 1.0))
        mixer.music.set_volume(volume)
        mixer.music.play(loop, fade_ms=max(0, int(fadein_ms)))
        self._playing_track = nome_musica
        self._playing_volume = volume
        self._paused = False
        logger.info("Music started: %s", nome_musica)

    def tocar_musica(
        self,
        nome_musica: str | Path,
        volume: float | None = None,
        salvar_musica_atual: bool = True,
        loop: int = -1,
        fadeout: float = 0,
        *,
        fadein: int | None = None,
        transicao: bool | None = None,
    ) -> None:
        """Toca uma música mantendo compatibilidade com a API antiga.

        Faixas escolhidas pelo usuário (``salvar_musica_atual=True``) entram no
        modo playlist e usam transição suave. Faixas de apps/jogos são tratadas
        como contexto temporário e não entram na fila automática.
        """
        nome = str(nome_musica)
        volume = settings.music_volume if volume is None else volume

        if nome == "mute":
            self.mutar()
            return
        if not self._track_available(nome):
            return

        if self._muted and not salvar_musica_atual:
            # Trilhas temporárias de jogos e telas também respeitam o mudo.
            return

        def started() -> None:
            self._muted = False
            self._current_track = nome
            self._playlist_enabled = settings.music_autoplay
            self._refill_queue(exclude={nome})
            try:
                self._save_state()
            except OSError:
                logger.exception("Could not save current music")

        if not salvar_musica_atual:
            # Música de boot, easter egg ou aplicativo: não deixa a playlist
            # interromper o contexto antes de o app devolver o controle.
            self._playlist_enabled = False
            self._cancel_transition()

        # Compatibilidade: o antigo argumento fadeout significava iniciar a
        # faixa e já agendar seu fade-out (usado na tela de boot).
        if fadeout:
            self._play_now(nome, volume=volume, loop=loop, fadein_ms=fadein or 0)
            if salvar_musica_atual:
                started()
            mixer.music.fadeout(int(fadeout))
            return

        if transicao is None:
            transicao = salvar_musica_atual and self.get_busy_music()

        fade_ms = settings.music_fade_ms if fadein is None else max(0, int(fadein))
        if transicao:
            self._transition(nome, volume=volume, loop=loop, fade_ms=fade_ms,
                             on_success=started if salvar_musica_atual else None)
        else:
            # Invalida callbacks de uma transição anterior antes de tocar
            # diretamente. Sem isso, um timer antigo ainda poderia baixar o
            # volume da faixa recém-iniciada.
            self._cancel_transition()
            self._play_now(nome, volume=volume, loop=loop, fadein_ms=fade_ms if (salvar_musica_atual or fadein is not None) else 0)
            if salvar_musica_atual:
                started()

    def _transition(
        self, nome: str, *, volume: float, loop: int, fade_ms: int,
        on_success: Callable[[], None] | None = None,
        on_failure: Callable[[], None] | None = None,
    ) -> bool | None:
        """Troca de faixa sem usar pygame em threads de fundo.

        Com Textual ativo, o volume atual cai em pequenos passos agendados no
        próprio event loop; ao chegar a zero a nova faixa começa com o fade-in
        nativo do pygame. Em wrappers standalone, a troca é imediata com
        fade-in para não bloquear a TUI com ``mixer.music.fadeout``.
        """
        self._transition_id += 1
        transition_id = self._transition_id
        self._transitioning = True
        self._pending_track = nome

        def still_current() -> bool:
            return transition_id == self._transition_id

        def finish() -> bool | None:
            if not still_current():
                return
            if not self._track_available(nome):
                self.atualizar_disponibilidade_sazonal()
                return False
            try:
                self._play_now(nome, volume=volume, loop=loop, fadein_ms=fade_ms)
            except Exception:
                logger.exception("Music transition failed: %s", nome)
                if on_failure:
                    on_failure()
                try:
                    if mixer.get_init():
                        mixer.music.set_volume(self._playing_volume)
                except Exception:
                    logger.exception("Could not restore music volume")
                return False
            else:
                if on_success:
                    on_success()
                return True
            finally:
                if still_current():
                    self._transitioning = False
                    self._pending_track = None

        scheduler = self._scheduler
        if scheduler is None or fade_ms <= 0 or not self.get_busy_music():
            return finish()

        try:
            start_volume = mixer.music.get_volume()
        except Exception:
            start_volume = volume

        steps = max(4, min(16, fade_ms // 100 or 4))
        total_seconds = fade_ms / 1000.0

        # O último passo de volume precisa acontecer *antes* de ``finish``.
        # Antes ambos eram agendados para o mesmo instante; dependendo da ordem
        # do event loop, a faixa nova podia iniciar e logo depois receber
        # ``set_volume(0)``, ficando muda até o usuário trocar/mutar novamente.
        for step in range(1, steps + 1):
            delay = total_seconds * step / (steps + 1)

            def lower_volume(step=step) -> None:
                if not still_current() or not mixer.get_init():
                    return
                try:
                    fraction = max(0.0, 1.0 - step / steps)
                    mixer.music.set_volume(start_volume * fraction)
                except Exception:
                    logger.exception("Could not update music fade volume")

            scheduler(delay, lower_volume)

        scheduler(total_seconds, finish)

    def _refill_queue(self, *, exclude: set[str] | None = None) -> None:
        exclude = exclude or set()
        tracks = [p.name for p in self.listar_musicas() if p.name not in exclude]
        if settings.music_shuffle:
            random.shuffle(tracks)
        self._queue = tracks

    def tocar_proxima(self) -> str | None:
        self.atualizar_disponibilidade_sazonal()
        if self._muted:
            return None

        if not self._queue:
            self._refill_queue(exclude={self._current_track})
        if not self._queue:
            return None

        proxima = self._queue.pop(0)

        def started() -> None:
            self._current_track = proxima
            self._playlist_enabled = settings.music_autoplay
            try:
                self._save_state()
            except OSError:
                logger.exception("Could not save current music")

        def failed() -> None:
            # Evita tentar a mesma fila a cada tick se todas as faixas falharem.
            self._audio_retry_after = max(self._audio_retry_after, time.monotonic() + 2)

        success = self._transition(
            proxima,
            volume=settings.music_volume,
            loop=0,
            fade_ms=settings.music_fade_ms,
            on_success=started,
            on_failure=failed,
        )
        # None significa que a troca está agendada, ainda não confirmada.
        return proxima if success is True else None

    def atualizar_playlist(self) -> None:
        """Avança a playlist quando a faixa atual termina."""
        self.atualizar_disponibilidade_sazonal()
        if (
            time.monotonic() >= self._audio_retry_after
            and
            settings.music_autoplay
            and self._playlist_enabled
            and not self._muted
            and not self._transitioning
            and not self.get_busy_music()
        ):
            try:
                self.tocar_proxima()
            except Exception:
                logger.exception("Could not advance playlist")

    def garantir_playlist(self) -> None:
        """Retoma a trilha do sistema depois de sair de um app/jogo."""
        self.atualizar_disponibilidade_sazonal()
        if self._muted or not settings.music_autoplay or time.monotonic() < self._audio_retry_after:
            return
        self._playlist_enabled = True
        try:
            if not self._transitioning and not self.get_busy_music():
                if self._current_track and (self.musicas / self._current_track).exists():
                    self._play_now(
                        self._current_track,
                        volume=settings.music_volume,
                        loop=0,
                        fadein_ms=settings.music_fade_ms,
                    )
                else:
                    self.tocar_proxima()
        except Exception:
            logger.exception("Could not resume playlist")

    def mutar(self) -> None:
        self._muted = True
        self._playlist_enabled = False
        self._cancel_transition()
        if mixer.get_init() and mixer.music.get_busy():
            mixer.music.stop()
        self._playing_track = None
        self._paused = False
        self._save_state()
        logger.info("Music muted")

    def desmutar(self) -> None:
        self.atualizar_disponibilidade_sazonal()
        self._muted = False
        self._paused = False
        self._playlist_enabled = settings.music_autoplay
        self._save_state()
        if settings.music_autoplay:
            self.garantir_playlist()
        elif self._current_track and time.monotonic() >= self._audio_retry_after:
            try:
                self._play_now(self._current_track, volume=settings.music_volume, loop=0)
            except Exception:
                logger.exception("Could not resume music after unmuting")

    def set_volume(self, volume: float) -> None:
        settings.music_volume = max(0.0, min(float(volume), 1.0))
        settings.save()
        if mixer.get_init():
            mixer.music.set_volume(settings.music_volume)
        self._playing_volume = settings.music_volume

    def pausar_musica(self) -> None:
        self._cancel_transition()
        self._playlist_enabled = False
        self._paused = True
        self._playing_track = None
        if mixer.get_init():
            mixer.music.stop()

    def get_busy_music(self) -> bool:
        return bool(mixer.get_init() and mixer.music.get_busy())

    def listar_musicas(self) -> list[Path]:
        if not self.musicas.exists():
            return []
        seasonal = christmas_music_available()
        musicas = [
            path for path in self.musicas.iterdir()
            if path.suffix.lower() in self._LIBRARY_EXTENSIONS and path.is_file()
            and path.name not in self._SYSTEM_TRACKS
            and (seasonal or not self._is_christmas_track(path.name))
        ]
        return sorted(musicas, key=lambda p: p.name.casefold())


caixa_som = CaixaSom()

if __name__ == "__main__":
    caixa_som.init()
    caixa_som.tocar_efeito("error.ogg.mp3")
