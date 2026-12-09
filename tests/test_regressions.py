"""Regressões dos fluxos que devem continuar funcionando com dados inválidos."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from modules.core import settings as settings_module
from modules.gerenciar_pastas import GerenciadorPastas
from modules.vibegotchi.pet import Vibegotchi


class SettingsTests(unittest.TestCase):
    def test_invalid_json_shapes_and_values_use_defaults(self):
        defaults = settings_module.SystemSettings()
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "config.json"
            with patch.object(settings_module, "SETTINGS_FILE", config):
                for content in ([], "invalid", None):
                    config.write_text(json.dumps(content), encoding="utf-8")
                    self.assertEqual(settings_module.SystemSettings.load(), defaults)

                config.write_text(json.dumps({
                    "music_volume": "nan", "effects_volume": "invalid",
                    "music_fade_ms": None, "music_autoplay": "false",
                    "music_shuffle": 0, "language": 12,
                }), encoding="utf-8")
                self.assertEqual(settings_module.SystemSettings.load(), defaults)

    def test_valid_values_are_clamped(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "config.json"
            config.write_text('{"music_volume": 4, "effects_volume": -1, "music_fade_ms": 12000}', encoding="utf-8")
            with patch.object(settings_module, "SETTINGS_FILE", config):
                loaded = settings_module.SystemSettings.load()
            self.assertEqual((loaded.music_volume, loaded.effects_volume, loaded.music_fade_ms), (1, 0, 10_000))


class PetTests(unittest.TestCase):
    def test_invalid_saved_fields_are_rejected(self):
        good = Vibegotchi("Teste").para_dict()
        for field, value in (("fome", "50"), ("energia", None), ("vezes_alimentado", "3")):
            with self.subTest(field=field):
                with self.assertRaises(ValueError):
                    Vibegotchi.de_dict({**good, field: value})
        self.assertEqual(Vibegotchi.de_dict(good).para_dict(), good)


class FilesystemTests(unittest.TestCase):
    def test_rejects_paths_outside_home(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory) / "home"
            with patch("modules.gerenciar_pastas.HOME_DIR", home):
                manager = GerenciadorPastas()
            self.assertFalse(manager.criar_arquivo_resultado("../outside.txt").ok)
            self.assertFalse((Path(directory) / "outside.txt").exists())


if __name__ == "__main__":
    unittest.main()
