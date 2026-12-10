"""Regressões do rework 1.3.0 nos pontos de entrada do Textual."""

from __future__ import annotations

import asyncio
from collections import deque
from datetime import date
from pathlib import Path
from unittest.mock import Mock

import pytest
from PIL import Image
from rich.console import Console
from textual.app import App
from textual.geometry import Region
from textual.widgets import Input, Select, Static, Switch
from textual_image.widget import HalfcellImage, SixelImage, get_cell_size

from modules import christmas
from modules.achievements import main_achievements as achievements
from modules.biblioteca import MusicLibraryWidget
from modules.caixa_som import CaixaSom, caixa_som
from modules.core import profile
from modules.core.paths import MUSIC_DIR
from modules.core.settings import settings
from modules.core.storage import load_json, save_json
from modules.shell.commands import CommandProcessor
from modules.ui.app import ViberOSApp
from modules.ui.ascii_animation import AsciiAnimation, load_ascii_animations
from modules.ui.dynamic_island import IslandNotice
from modules.ui.lifecycle import UserSetupApp
from modules.space_invader.widget import VibeInvadersWidget
from modules.vibegotchi import main_vibegotchi as pet_ui
from modules.vibegotchi.gif_animation import GifAnimation, _render_blocks, load_gif
from modules.vibegotchi.pet import Vibegotchi


class LocalClock(date):
    day = date(2026, 12, 1)

    @classmethod
    def today(cls):
        return cls.day


@pytest.fixture
def clock(tmp_path, monkeypatch):
    monkeypatch.setattr(christmas, "date", LocalClock)
    monkeypatch.setattr(christmas, "_DISCOVERY", tmp_path / "christmas.json")
    monkeypatch.setattr(LocalClock, "day", date(2026, 12, 1))
    return LocalClock


@pytest.fixture
def saves(tmp_path, monkeypatch):
    monkeypatch.setattr(profile, "USER_DATA_FILE", tmp_path / "perfil.json")
    monkeypatch.setattr(achievements, "_SAVE", tmp_path / "conquistas.json")
    monkeypatch.setattr(achievements, "_MUSICAS_DIR", tmp_path)
    monkeypatch.setattr(achievements, "_recent_unlocks", deque())
    monkeypatch.setattr(pet_ui, "SAVE", tmp_path / "pet.json")
    monkeypatch.setattr("modules.core.settings.SETTINGS_FILE", tmp_path / "config.json")
    monkeypatch.setattr(settings, "theme", "vibe-green")
    monkeypatch.setattr(settings, "animations", True)
    return tmp_path


def test_all_three_attributes_must_reach_zero_before_illness():
    pet = Vibegotchi("Pixel")
    pet.energia = 0
    pet.limitar_valores()
    assert pet.expressao() == "sleepy"
    assert not pet.doente
    pet.fome = 100
    pet.humor = 5
    pet.passar_tempo()
    assert pet.cuidados == (0, 0, 0)
    assert pet.expressao("happy") == "sick"
    assert not pet.medicar()
    pet.alimentar()
    assert pet.doente and pet.medicar()
    assert pet.expressao() != "sick"
    assert pet.vezes_alimentado == 1


def test_pet_migration_and_achievement_history(saves):
    old = {"nome": "Pixel", "fome": 95, "energia": 0, "humor": 0,
           "aura": 1000, "vezes_alimentado": 2, "transcendeu": True}
    save_json(pet_ui.SAVE, old)
    save_json(achievements._SAVE, ["vg_aura"])
    pet = pet_ui.carregar_jogo()
    assert pet is not None
    assert pet.cuidados == (5, 0, 0) and not pet.doente
    pet.passar_tempo()
    pet_ui.salvar_jogo(pet)
    pet_ui.registrar_conquistas(pet)
    pet_ui.registrar_conquistas(pet)
    assert load_json(pet_ui.SAVE.with_name("pet.json.1.2.bak"), {}) == old
    assert "aura" not in load_json(pet_ui.SAVE, {})
    assert achievements._load() == {"vg_aura", "pet_sick"}
    assert achievements.new_achievement_ids() == ["pet_sick"]
    assert pet_ui.carregar_jogo().doente


def test_perfect_care_identity_survives_gender_edits(saves):
    save_json(profile.USER_DATA_FILE, {"nome": "Pessoa", "password_hash": "existing"})
    pet = Vibegotchi("Pixel")
    assert not pet.cuidados_perfeitos
    pet_ui.registrar_conquistas(pet)
    pet.fome = 0
    pet_ui.registrar_conquistas(pet)
    assert achievements.achievement_details("pet_perfect_care") == (
        "Tutor do Ano", "Deixe os três indicadores de cuidado no máximo", "Rara"
    )
    for value, title in (("male", "Pai do Ano"), ("female", "Mãe do Ano"), ("unspecified", "Tutor do Ano")):
        assert profile.set_profile_gender(value)
        pet_ui.registrar_conquistas(pet)
        assert achievements.achievement_details("pet_perfect_care")[0] == title
    assert achievements._load() == {"pet_perfect_care"}
    assert achievements.new_achievement_ids() == ["pet_perfect_care"]
    assert load_json(profile.USER_DATA_FILE, {})["password_hash"] == "existing"


@pytest.mark.parametrize("day, expected", [
    (date(2026, 11, 30), False), (date(2026, 12, 1), True),
    (date(2026, 12, 31), True), (date(2027, 1, 1), False),
])
def test_christmas_boundaries(day, expected, clock, monkeypatch):
    clock.day = day
    monkeypatch.setattr(caixa_som, "atualizar_disponibilidade_sazonal", lambda: None)
    assert "christmas" not in CommandProcessor.PUBLIC_COMMANDS
    assert not christmas.christmas_music_available()
    result = CommandProcessor("tester", "Tester").execute("ChRiStMaS")
    assert (result.launch == "christmas") is expected
    assert christmas.christmas_music_available() is expected
    assert not christmas.christmas_music_available(date(2027, 12, 1))


@pytest.fixture
def seasonal_player(tmp_path, clock, monkeypatch):
    monkeypatch.setattr(CaixaSom, "_instance", None)
    monkeypatch.setattr("modules.caixa_som.MUSIC_STATE_FILE", tmp_path / "state.json")
    monkeypatch.setattr("modules.caixa_som.MUSIC_DIR", tmp_path)
    for filename in ("Bits.mp3", christmas.CHRISTMAS_TRACK):
        (tmp_path / filename).write_bytes(b"fake audio")
    mixer = Mock()
    mixer.get_init.return_value = True
    mixer.music.get_busy.return_value = True
    mixer.music.get_volume.return_value = 0.5
    monkeypatch.setattr("modules.caixa_som.mixer", mixer)
    monkeypatch.setattr(settings, "music_autoplay", True)
    monkeypatch.setattr(settings, "music_fade_ms", 100)
    audio = CaixaSom()
    return audio, mixer


def test_seasonal_queue_random_direct_and_saved_state(seasonal_player, clock, monkeypatch):
    audio, mixer = seasonal_player
    track = christmas.CHRISTMAS_TRACK
    assert {p.name for p in audio.listar_musicas()} == {"Bits.mp3"}
    audio.tocar_musica(track, transicao=False)
    mixer.music.load.assert_not_called()
    audio._refill_queue()
    assert track not in audio._queue

    assert christmas.unlock_christmas()
    audio._refill_queue()
    assert track in audio._queue
    audio.tocar_musica(track, transicao=False)
    assert audio.playback_status() == (track, "playing")
    assert load_json(audio.musica_atual, {})["musica_atual"] == track
    clock.day = date(2027, 1, 1)
    audio._queue.insert(0, track)
    audio.atualizar_playlist()
    mixer.music.stop.assert_called_once()
    assert track not in audio._queue
    assert audio.get_musica_atual() != track

    save_json(audio.musica_atual, {"musica_atual": track, "muted": True})
    monkeypatch.setattr(CaixaSom, "_instance", None)
    restored = CaixaSom()
    assert restored.get_musica_atual() == "mute"
    assert restored.playback_status()[0] != track


def test_year_turn_cancels_pending_fade_and_preserves_active_track(seasonal_player, clock):
    audio, mixer = seasonal_player
    normal = "Bits.mp3"
    audio.tocar_musica(normal, volume=0.32, transicao=False)
    pending = []
    audio.set_scheduler(lambda _, fn: pending.append(fn))
    assert christmas.unlock_christmas()
    audio.tocar_musica(christmas.CHRISTMAS_TRACK, transicao=True)
    assert audio.get_musica_atual() == normal
    pending[0]()
    clock.day = date(2027, 1, 1)
    pending[-1]()
    assert audio.playback_status() == (normal, "playing")
    assert mixer.music.load.call_count == 1
    mixer.music.set_volume.assert_called_with(0.32)
    mixer.music.stop.assert_not_called()


def test_pet_loads_actual_gifs_and_preserves_the_loop_duration():
    for state in ("idle", "happy", "sick", "angry", "sad", "sleepy", "affectionate"):
        deadlines, frames = load_gif(GifAnimation(state, id="test").path)
        assert deadlines[-1] == 3000
        assert len(frames) == 30
        assert frames[0].mode == "RGB" and frames[0].size == (512, 288)
        assert frames[0].tobytes() != frames[-1].tobytes()
    tree = load_ascii_animations("christmas")["tree"]
    assert "113x56" in tree
    assert all(deadlines[-1] == 2560 for deadlines, _ in tree.values())


@pytest.mark.parametrize("subdivisions", [2, 3])
def test_pet_blocks_keep_thin_edges_without_drawing_background_noise(subdivisions):
    frame = Image.new("RGB", (8, 3 * subdivisions), (9, 7, 5))
    frame.putpixel((1, 1), (11, 10, 9))
    for row in range(subdivisions, frame.height):
        frame.putpixel((4, row), (226, 226, 226))

    rendered = _render_blocks(frame, 4, 3, subdivisions)
    assert rendered.plain.splitlines() == ["    ", "  ▌ ", "  ▌ "]
    console = Console()
    assert rendered.get_style_at_offset(console, 0).bgcolor.triplet == (0, 0, 0)
    assert min(rendered.get_style_at_offset(console, 7).color.triplet) >= 226


def test_pet_sends_sixel_on_windows_without_the_terminal_session_marker(monkeypatch):
    monkeypatch.setattr("modules.vibegotchi.gif_animation.platform", "win32")
    monkeypatch.setattr("modules.vibegotchi.gif_animation.TerminalImage", SixelImage)
    monkeypatch.delenv("WT_SESSION", raising=False)

    class PetGraphicsApp(App):
        def compose(self):
            yield GifAnimation("happy", id="pet-animation")

    async def scenario():
        app = PetGraphicsApp()
        async with app.run_test(size=(80, 24)) as pilot:
            await pilot.pause(0.1)
            graphic = app.screen.query_one("#pet-graphic", Static)
            assert (graphic.region.width, graphic.region.height) == (32, 9)
            console = Console(force_terminal=True, color_system="truecolor")
            output = app.screen._compositor.render_full_update().render_segments(console)
            before_image, _ = output.split("\x1bP0;0;0q", 1)
            assert any(char in "▘▝▖▗▚▞" for char in before_image)

    asyncio.run(scenario())


def test_removed_music_cannot_be_restored_as_selected(tmp_path, monkeypatch):
    removed = {"Estacao de Sinais.wav", "Linha do Horizonte.wav", "Luzes na Neve.wav"}
    assert all(not (MUSIC_DIR / name).exists() for name in removed)
    state = tmp_path / "state.json"
    monkeypatch.setattr("modules.caixa_som.MUSIC_STATE_FILE", state)
    for name in removed:
        monkeypatch.setattr(CaixaSom, "_instance", None)
        save_json(state, {"musica_atual": name, "muted": True})
        audio = CaixaSom()
        assert audio.playback_status() == ("ViberOS.mp3", "muted")
        assert load_json(state, {})["musica_atual"] == "ViberOS.mp3"


def test_profile_setup_accepts_new_step():
    async def scenario():
        app = UserSetupApp()
        async with app.run_test(size=(46, 20)) as pilot:
            for value in ("22", "Tester", "2", "senha-segura"):
                app.screen.query_one(Input).value = value
                await pilot.press("enter")
            await pilot.pause(0.4)
        assert app.return_value["gender"] == "female"
    asyncio.run(scenario())


def test_textual_navigation_theme_and_christmas(clock, saves, monkeypatch):
    save_json(profile.USER_DATA_FILE, {"nome": "Tester"})
    save_json(pet_ui.SAVE, Vibegotchi("Pixel").para_dict())
    normal = "Bits.mp3"
    playback = [normal, "playing"]
    for method in ("init", "garantir_playlist", "atualizar_playlist", "pausar_musica", "atualizar_disponibilidade_sazonal"):
        monkeypatch.setattr(caixa_som, method, lambda: None)
    monkeypatch.setattr(caixa_som, "playback_status", lambda: tuple(playback))
    for track in (normal, christmas.CHRISTMAS_TRACK):
        (saves / track).write_bytes(b"test audio")
    monkeypatch.setattr(caixa_som, "musicas", saves)

    async def scenario():
        app = ViberOSApp("tester", "Tester")
        async with app.run_test(size=(42, 16)) as pilot:
            async def main_command(raw):
                app.screen.query_one("#classic-command", Input).value = raw
                await pilot.press("enter")
                await pilot.pause(0.2)

            await pilot.pause(0.2)
            island = app.screen.query_one("#dynamic-island")
            assert "Bits" in island.render().plain
            assert app.screen.query_one("#classic-command").region.y < 16
            rows = [line.text for line in app.screen._compositor.render_strips()]
            settings_row = next(i for i, line in enumerate(rows) if "[8] Configurações" in line)
            assert "[9] Desligar sistema" in rows[settings_row + 1]

            await pilot.press("up")
            rows = [line.text for line in app.screen._compositor.render_strips()]
            assert any("▶ [9] Desligar sistema" in row for row in rows)
            await pilot.press(*(["down"] * 8))
            rows = [line.text for line in app.screen._compositor.render_strips()]
            assert any("▶ [8] Configurações" in row for row in rows)
            await pilot.press("enter")
            await pilot.pause(0.2)
            themes = app.screen.query_one("#theme-choice", Select)
            themes.value = "crimson"
            app.screen.query_one("#profile-gender", Select).value = "male"
            app.screen.query_one("#animations", Switch).value = False
            await pilot.pause(0.2)
            assert app.theme == "crimson" and profile.profile_gender() == "male"
            assert load_json(saves / "config.json", {})["theme"] == "crimson"
            assert load_json(saves / "config.json", {})["animations"] is False
            with monkeypatch.context() as failure:
                failure.setattr("modules.core.settings.save_json", Mock(side_effect=OSError("read-only")))
                themes.value = "midnight"
                await pilot.pause(0.2)
                assert app.theme == themes.value == "crimson"
                assert "Falha ao salvar" in app.screen.query_one("#settings-status").render().plain
            await pilot.press("escape")
            await pilot.pause(0.1)

            with monkeypatch.context() as windows:
                windows.setattr("modules.vibegotchi.gif_animation.platform", "win32")
                windows.setattr("modules.vibegotchi.gif_animation.TerminalImage", HalfcellImage)
                windows.delenv("WT_SESSION", raising=False)
                await main_command("3")
            animation = app.screen.query_one(GifAnimation)
            graphic = animation.query_one("#pet-graphic", Static)
            assert 0 < graphic.region.width <= 32 and 0 < graphic.region.height <= 9
            graphic_rows = app.screen._compositor.render_strips()[graphic.region.y:graphic.region.bottom]
            assert any(any(char in "▘▝▖▗▚▞" for char in line.text) for line in graphic_rows)
            assert all("\x1bP" not in line.text for line in graphic_rows)
            still = animation._shown
            settings.animations = True
            await pilot.pause(0.25)
            assert animation._shown != still
            open_gif = Mock(side_effect=AssertionError("A tela do pet não deve abrir um visualizador"))
            monkeypatch.setattr("webbrowser.open", open_gif)
            await pilot.press("g")
            open_gif.assert_not_called()
            assert animation.state == "idle"
            await pilot.press("down", "enter")
            assert animation.state == "happy"
            assert app.screen.query_one("#pet-action-1").has_class("selected")
            rows = [line.text for line in app.screen._compositor.render_strips()]
            assert all(any(action in line for line in rows) for action in pet_ui.ACOES)
            await pilot.press("down", "down", "enter")
            assert animation.state == "affectionate"
            _, frames = load_gif(animation.path)
            # Durante o carinho, os corações claros sobem acima das orelhas.
            above_ears = frames[12].convert("L").crop((0, 0, frames[12].width, 40))
            assert above_ears.getextrema()[1] >= 200
            await pilot.resize_terminal(100, 38)
            await pilot.pause(0.2)
            assert graphic.region.width == 32 and graphic.region.height == 9
            rows = [line.text for line in app.screen._compositor.render_strips()]
            for action in pet_ui.ACOES:
                assert any(action in line for line in rows)
            await pilot.press("escape")
            await pilot.pause(0.1)

            with monkeypatch.context() as terminal:
                terminal.setenv("WT_SESSION", "test")
                terminal.setattr("modules.vibegotchi.gif_animation.TerminalImage", SixelImage)
                await main_command("3")
                graphic = app.screen.query_one("#pet-graphic", Static)
                assert (graphic.region.width, graphic.region.height) == (32, 9)
                assert any(0x1FB00 <= ord(char) <= 0x1FB3B for char in graphic.render().plain)
                assert not app.screen.query(SixelImage)

                console = Console(force_terminal=True, color_system="truecolor")
                compositor = app.screen._compositor
                cells = get_cell_size()
                raster = f'\x1bP0;0;0q"1;1;{32 * cells.width};{9 * cells.height}'
                full_output = compositor.render_full_update().render_segments(console)
                before_image, after_image = full_output.split(raster, 1)
                assert any(0x1FB00 <= ord(char) <= 0x1FB3B for char in before_image)
                assert "Saciedade" in after_image
                graphic.refresh()
                compositor.update_widgets({graphic})
                partial_output = compositor.render_partial_update().render_segments(console)
                assert raster in partial_output

                clipped = graphic.render_lines(Region(0, 1, 32, 8))
                assert raster not in "".join(row.render(console) for row in clipped)

                with monkeypatch.context() as encoder:
                    encoder.setattr(
                        "modules.vibegotchi.gif_animation.image_to_sixels",
                        Mock(side_effect=OSError("Sixel indisponível")),
                    )
                    app.screen.query_one(GifAnimation).show_state("sick")
                    fallback_output = compositor.render_full_update().render_segments(console)
                    assert raster not in fallback_output
                    assert any(0x1FB00 <= ord(char) <= 0x1FB3B for char in fallback_output)

                await pilot.press("escape")
                await pilot.pause(0.1)
                menu_output = app.screen._compositor.render_full_update().render_segments(console)
                assert raster not in menu_output

            with monkeypatch.context() as native:
                native.setattr("modules.vibegotchi.gif_animation.platform", "linux")
                native.setattr("modules.vibegotchi.gif_animation.TerminalImage", SixelImage)
                native.delenv("WT_SESSION", raising=False)
                await main_command("3")
                native_graphic = app.screen.query_one(SixelImage)
                cells = get_cell_size()
                assert native_graphic.image.size == (32 * cells.width, 9 * cells.height)
                assert any("\x1bP" in line.text for line in app.screen._compositor.render_strips())
                await pilot.press("escape")
                await pilot.pause(0.1)
            await pilot.resize_terminal(42, 16)

            await main_command("6")
            app.screen.query_one("#command", Input).value = "Christmas"
            await pilot.press("enter")
            await pilot.pause(0.3)
            tree = app.screen.query_one(AsciiAnimation)
            assert tree.state == "tree"
            small = tree.render().plain.splitlines()
            assert 7 <= len(small) <= tree.parent.content_size.height
            assert max(map(len, small)) <= tree.parent.content_size.width
            assert app.screen.query_one("#dynamic-island")
            await pilot.resize_terminal(120, 45)
            await pilot.pause(0.25)
            large = tree.render().plain.splitlines()
            assert 39 <= len(large) <= tree.parent.content_size.height
            assert max(map(len, large)) >= 79
            assert app.screen.query_one("#christmas-track").region.bottom <= 45
            await pilot.resize_terminal(42, 16)
            await pilot.pause(0.2)
            assert len(tree.render().plain.splitlines()) < len(large)
            await pilot.press("escape")
            await pilot.pause(0.15)
            await pilot.press("escape")
            await pilot.pause(0.15)

            await main_command("2")
            library = app.screen.query_one(MusicLibraryWidget)
            assert christmas.CHRISTMAS_TRACK in {track.name for track in library.musicas}
            assert any("[01]  ▶  Bits" in line.text for line in app.screen._compositor.render_strips())
            clock.day = date(2027, 1, 1)
            await pilot.pause(0.6)
            assert christmas.CHRISTMAS_TRACK not in {track.name for track in library.musicas}
            await pilot.press("escape")
            await pilot.pause(0.1)
            shutdown = Mock()
            monkeypatch.setattr(app, "request_shutdown", shutdown)
            await main_command("9")
            shutdown.assert_called_once()
            shell = CommandProcessor("tester", "Tester")
            assert shell.execute("8").launch == "settings"
            assert shell.execute("9").shutdown

    asyncio.run(scenario())


def test_textual_island_queues_rare_alerts_and_survives_navigation(saves, monkeypatch):
    display_time = [100.0]
    monkeypatch.setattr("modules.ui.dynamic_island.monotonic", lambda: display_time[0])
    for method in ("init", "garantir_playlist", "atualizar_playlist", "pausar_musica", "tocar_musica"):
        monkeypatch.setattr(caixa_som, method, lambda *args, **kwargs: None)
    monkeypatch.setattr(caixa_som, "playback_status", lambda: (None, "stopped"))
    monkeypatch.setattr("modules.space_invader.widget.load_style", lambda: "retro")
    save_style = Mock()
    monkeypatch.setattr("modules.space_invader.widget.save_style", save_style)
    assert achievements.desbloquear("vg_nomeado")
    assert achievements.desbloquear("pet_perfect_care")

    async def scenario():
        app = ViberOSApp("tester", "Tester")
        async with app.run_test(size=(88, 34)) as pilot:
            await pilot.pause(0.2)
            island = app.screen.query_one("#dynamic-island")
            assert "Tutor do Ano · Rara" in island.render().plain
            assert island.has_class("rare")
            before = island.render().plain
            display_time[0] += 0.25
            await pilot.pause(0.2)
            assert island.render().plain != before

            app.open_module("calendar")
            await pilot.pause(0.2)
            assert "Tutor do Ano" in app.screen.query_one("#dynamic-island").render().plain
            await pilot.press("right", "escape")
            await pilot.pause(0.15)
            display_time[0] += 5
            await pilot.pause(0.2)
            assert ":O · Comum" in app.screen.query_one("#dynamic-island").render().plain
            app.open_module("achievements")
            await pilot.pause(0.2)
            assert app.screen.query_one("#dynamic-island")
            await pilot.press("escape")
            await pilot.resize_terminal(43, 25)
            app.open_module("vibe_invaders")
            await pilot.pause(0.25)
            game = app.screen.query_one(VibeInvadersWidget)
            rows = [line.text for line in app.screen._compositor.render_strips()]
            assert any("Vibe Invaders" in row for row in rows)
            await pilot.press("enter")
            assert game._viber_state == "menu" and game._viber_resize_hint
            rows = [line.text for line in app.screen._compositor.render_strips()]
            assert any("44×24" in row for row in rows)

            await pilot.resize_terminal(44, 24)
            await pilot.pause(0.15)
            rows = [line.text for line in app.screen._compositor.render_strips()]
            assert any("Vibe Invaders" in row for row in rows)

            island_height = app.screen.query_one("#dynamic-island").size.height
            await pilot.resize_terminal(44, 24 + island_height)
            await pilot.pause(0.15)
            assert (game.size.width, game.size.height) == (44, 24)
            rows = [line.text for line in app.screen._compositor.render_strips()]
            assert any("v1.2" in row for row in rows)
            assert any("Voltar ao ViberOS" in row for row in rows)
            assert all("Aumente a área" not in row for row in rows)
            await pilot.press("down", "right")
            assert game._viber_style == "vibe"
            await pilot.pause(0.1)
            rows = [line.text for line in app.screen._compositor.render_strips()]
            assert any("VIBE (Hard)" in row for row in rows)
            save_style.assert_called_once_with("vibe")
            await pilot.press("left", "up")
            await pilot.press("enter")
            assert game._viber_state == "game"
            await pilot.press("escape")
            await pilot.pause(0.15)
            assert app.screen.query_one("#classic-command", Input).has_focus

    asyncio.run(scenario())


def test_island_keeps_the_invaders_arena_fixed_during_track_changes_and_achievements(saves, monkeypatch):
    now = [100.0]
    playback = [("Code Line.mp3", "playing")]
    monkeypatch.setattr("modules.ui.dynamic_island.monotonic", lambda: now[0])
    monkeypatch.setattr(caixa_som, "playback_status", lambda: playback[0])
    for method in ("init", "garantir_playlist", "atualizar_playlist", "pausar_musica"):
        monkeypatch.setattr(caixa_som, method, lambda *args, **kwargs: None)
    for method in ("play_music", "stop_music"):
        monkeypatch.setattr(f"modules.space_invader.sound.{method}", Mock())
    monkeypatch.setattr("modules.space_invader.widget.Game.update", lambda _: None)
    monkeypatch.setattr("modules.space_invader.widget.load_style", lambda: "retro")
    monkeypatch.setattr("modules.space_invader.widget.load_highscore", lambda: 0)

    async def scenario():
        app = ViberOSApp("tester", "Tester")
        async with app.run_test(size=(60, 34)) as pilot:
            await pilot.pause(0.2)
            app.open_module("vibe_invaders")
            await pilot.pause(0.25)
            await pilot.press("enter")
            await pilot.pause(0.15)
            screen = app.screen
            game = screen.query_one(VibeInvadersWidget)
            capsule = screen.query_one("#dynamic-island", Static)
            card = screen.query_one(IslandNotice)
            arena = game.region
            assert game._viber_state == "game" and (arena.width, arena.height) == (44, 24)
            assert capsule.region.height == 1 and capsule.region.width < screen.size.width
            assert not card.display

            def arena_rows():
                return [row.text for row in screen._compositor.render_strips()[arena.y:arena.bottom]]

            baseline = arena_rows()
            now[0] += 3
            await pilot.pause(0.18)
            compact_width = capsule.region.width
            playback[0] = ("Variable.mp3", "playing")
            await pilot.pause(0.18)
            assert "Variable · Nova faixa" in capsule.render().plain and capsule.region.width > compact_width
            assert game.region == arena and arena_rows() == baseline

            assert achievements.desbloquear("cal_primeira_vez")
            await pilot.pause(0.18)
            assert card.display and not card.has_class("rare")
            assert card.region.y == 1 and card.region.bottom <= arena.y
            assert "Que dia é hoje? · Comum" in card.render().plain
            assert "Acesse o calendário pela primeira vez" in card.render().plain
            assert "Variable" in capsule.render().plain
            assert game.region == arena and arena_rows() == baseline

            assert achievements.desbloquear("pet_perfect_care")
            now[0] += 5
            await pilot.pause(0.18)
            assert card.display and card.has_class("rare")
            assert "Tutor do Ano · Rara" in card.render().plain
            before = card.render().plain
            now[0] += 0.25
            await pilot.pause(0.18)
            assert card.render().plain != before and "•" in card.render().plain
            settings.animations = False
            await pilot.pause(0.18)
            assert "•" not in card.render().plain
            assert game.region == arena and arena_rows() == baseline

            await pilot.resize_terminal(44, 25)
            await pilot.pause(0.18)
            assert not card.display and "Tutor do Ano · Rara" in capsule.render().plain
            assert (game.region.y, game.region.width, game.region.height) == (1, 44, 24)
            assert game._viber_game is not None
            ship_position = game._viber_game.player_pos
            await pilot.press("right")
            assert game._viber_game.player_pos == ship_position + 1

            now[0] += 3
            await pilot.pause(0.18)
            assert "Deixe os três indicadores" in capsule.render().plain
            now[0] += 2
            await pilot.pause(0.18)
            assert "Variable" in capsule.render().plain and "Rara" not in capsule.render().plain
            assert (game.region.y, game.region.width, game.region.height) == (1, 44, 24)
            playback[0] = ("Uma faixa com um nome maior do que a largura do terminal.mp3", "paused")
            await pilot.pause(0.18)
            assert "Em pausa" in capsule.render().plain and capsule.region.height == 1

    asyncio.run(scenario())
