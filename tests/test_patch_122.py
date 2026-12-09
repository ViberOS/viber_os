"""Regressões da manutenção 1.2.2."""
from pathlib import Path
from unittest.mock import Mock

from modules import iniciar
from modules.achievements import main_achievements as achievements
from modules.caixa_som import CaixaSom
from modules.gerenciar_pastas import GerenciadorPastas
from modules.shell import commands


def test_welcome_never_replaces_selected_track(monkeypatch):
    audio = Mock()
    monkeypatch.setattr(iniciar, "caixa_som", audio)
    monkeypatch.setattr("modules.ui.lifecycle.run_welcome", lambda: None)
    iniciar.boas_vindas()
    audio.pausar_musica.assert_called_once_with()
    audio.garantir_playlist.assert_called_once_with()
    audio.tocar_musica.assert_not_called()


def test_next_failure_does_not_commit_track(monkeypatch):
    monkeypatch.setattr(CaixaSom, "_instance", None)
    audio = CaixaSom()
    audio._muted = False
    audio._current_track = "anterior.mp3"
    audio._queue = ["quebrada.mp3", "nova.mp3"]
    monkeypatch.setattr(audio, "get_busy_music", lambda: False)
    play = Mock(side_effect=[OSError("audio unavailable"), None])
    save = Mock()
    monkeypatch.setattr(audio, "_play_now", play)
    monkeypatch.setattr(audio, "_save_state", save)

    assert audio.tocar_proxima() is None
    assert audio.get_musica_atual() == "anterior.mp3"
    save.assert_not_called()
    assert audio.tocar_proxima() == "nova.mp3"
    save.assert_called_once()
    assert audio.get_musica_atual() == "nova.mp3"


def test_scheduled_music_only_saves_after_playback(monkeypatch):
    monkeypatch.setattr(CaixaSom, "_instance", None)
    audio = CaixaSom()
    audio._muted = False
    audio._current_track = "anterior.mp3"
    audio._queue = ["nova.mp3"]
    monkeypatch.setattr(audio, "get_busy_music", lambda: True)
    monkeypatch.setattr("modules.caixa_som.settings.music_fade_ms", 100)
    monkeypatch.setattr(audio, "_play_now", Mock())
    save = Mock()
    monkeypatch.setattr(audio, "_save_state", save)
    scheduled = []
    audio.set_scheduler(lambda _, callback: scheduled.append(callback))

    assert audio.tocar_proxima() is None
    assert audio.get_musica_atual() == "anterior.mp3"
    save.assert_not_called()
    scheduled[-1]()
    assert audio.get_musica_atual() == "nova.mp3"
    save.assert_called_once()


def test_echo_overwrites_or_appends_a_line(tmp_path, monkeypatch):
    monkeypatch.setattr("modules.gerenciar_pastas.HOME_DIR", tmp_path)
    monkeypatch.setattr(commands, "gerenciador_pastas", GerenciadorPastas())
    shell = commands.CommandProcessor("tester", "Tester")
    target = tmp_path / "arquivo.txt"
    target.write_text("old", encoding="utf-8")
    assert not shell.execute("echo primeira > arquivo.txt").output
    assert target.read_text(encoding="utf-8") == "primeira\n"
    assert not shell.execute("echo segunda >> arquivo.txt").output
    assert target.read_text(encoding="utf-8") == "primeira\nsegunda\n"
    assert shell.execute("echo a > b >> arquivo.txt").output
    assert target.read_text(encoding="utf-8") == "primeira\nsegunda\n"


def test_unavailable_secret_has_visible_feedback():
    result = commands.CommandProcessor("tester", "Tester").execute("felou")
    assert result.launch is None
    assert "indisponível" in result.output[0].plain


def test_achievement_reward_can_retry_after_initial_failure(tmp_path, monkeypatch):
    src = tmp_path / "conquistas"
    src.mkdir()
    source = src / "memory_drift.mp3"
    source.write_bytes(b"test content")
    target = tmp_path / source.name
    monkeypatch.setattr(achievements, "_CONQUISTAS_DIR", src)
    monkeypatch.setattr(achievements, "_MUSICAS_DIR", tmp_path)
    monkeypatch.setattr(achievements, "_SAVE", tmp_path / "save.json")
    original = achievements.shutil.copy2

    def broken_copy(_, destination):
        Path(destination).write_bytes(b"partial")
        raise OSError("disk write failed")

    with monkeypatch.context() as scoped:
        scoped.setattr(achievements.shutil, "copy2", broken_copy)
        assert achievements.desbloquear("sys_segredo")
        assert not target.exists()
        assert not list(tmp_path.glob("*.tmp"))
    assert achievements.shutil.copy2 is original
    achievements.restaurar_recompensas_pendentes()
    assert target.read_bytes() == source.read_bytes()
    assert not achievements.desbloquear("sys_segredo")
