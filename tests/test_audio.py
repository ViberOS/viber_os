"""A música deve se recuperar sem interromper a interface ou o jogo."""

import importlib
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch


class AudioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fake_pygame = types.ModuleType("pygame")
        fake_pygame.mixer = MagicMock()
        cls._patcher = patch.dict(sys.modules, {"pygame": fake_pygame})
        cls._patcher.start()
        cls.module = importlib.import_module("modules.caixa_som")
        cls.mixer = fake_pygame.mixer

    @classmethod
    def tearDownClass(cls):
        sys.modules.pop("modules.caixa_som", None)
        cls._patcher.stop()

    def setUp(self):
        self.module.CaixaSom._instance = None
        self.audio = self.module.CaixaSom()
        self.mixer.reset_mock()
        self.mixer.get_init.return_value = False
        self.mixer.init.side_effect = None

    def test_missing_device_does_not_crash_effect_or_retry_every_frame(self):
        self.mixer.init.side_effect = OSError("no sound device")
        self.audio.tocar_efeito("shoot.ogg")
        self.audio.tocar_efeito("shoot.ogg")
        self.audio.atualizar_playlist()
        self.assertEqual(self.mixer.init.call_count, 1)

    def test_unmute_resumes_track_even_with_autoplay_disabled(self):
        with tempfile.TemporaryDirectory() as directory:
            self.audio.musicas = Path(directory)
            self.audio._current_track = "song.mp3"
            self.audio._muted = True
            with patch.object(self.module.settings, "music_autoplay", False), \
                 patch.object(self.audio, "_save_state"), \
                 patch.object(self.audio, "_play_now") as play:
                self.audio.desmutar()
            self.assertFalse(self.audio._muted)
            play.assert_called_once()
            self.assertEqual(play.call_args.args[0], "song.mp3")

    def test_game_music_respects_global_mute(self):
        self.audio._muted = True
        with patch.object(self.audio, "_play_now") as play:
            self.audio.tocar_musica("vibe_invader/vibe_space.mp3", salvar_musica_atual=False)
        play.assert_not_called()


if __name__ == "__main__":
    unittest.main()
