"""Testes da colisão e do progresso do chefe sem interface gráfica."""

import importlib
import os
import sys
import types
import unittest
from unittest.mock import MagicMock, patch


class GameLogicTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fake_modules = {}
        for name in ("rich", "rich.panel", "rich.text", "rich.align", "rich.console"):
            fake_modules[name] = types.ModuleType(name)
        for name, symbol in (("rich.panel", "Panel"), ("rich.text", "Text"),
                             ("rich.align", "Align"), ("rich.console", "Group")):
            setattr(fake_modules[name], symbol, MagicMock())
        achievement = types.ModuleType("modules.achievements.main_achievements")
        achievement.desbloquear = MagicMock()
        fake_modules[achievement.__name__] = achievement
        sound = types.ModuleType("modules.space_invader.sound")
        for name in ("play_music", "play_boss_music", "play_explosion", "play_defeat", "play_shoot"):
            setattr(sound, name, MagicMock())
        fake_modules[sound.__name__] = sound

        cls._patcher = patch.dict(sys.modules, fake_modules)
        cls._patcher.start()
        cls.game_module = importlib.import_module("modules.space_invader.game")
        cls.sound = sound

    @classmethod
    def tearDownClass(cls):
        for name in ("modules.space_invader.game", "modules.space_invader.boss"):
            sys.modules.pop(name, None)
        cls._patcher.stop()

    def setUp(self):
        self.game = self.game_module.Game(0)
        self.game.boss = self.game_module.Boss()
        self.game.boss.intro_done = True

    def test_projectile_hits_on_first_frame_at_player_row(self):
        self.game.boss.bullets = [[self.game.player_pos, self.game_module.HEIGHT - 2]]
        self.game.update()
        self.assertTrue(self.game.game_over)

    def test_shot_outside_player_does_not_kill(self):
        self.game.boss.bullets = [[0, self.game_module.HEIGHT - 2]]
        self.game.update()
        self.assertFalse(self.game.game_over)

    def test_cannon_reaches_player_at_end_of_its_duration(self):
        boss = self.game.boss
        boss.cannon_active = True
        boss._cannon_duration = 56
        boss._cannon_timer = 2
        boss._cannon_x = self.game.player_pos
        self.game.update()
        self.assertTrue(self.game.game_over)

    def test_invalid_boss_wave_does_not_prevent_import(self):
        with patch.dict(os.environ, {"VIBEROS_BOSS_WAVE": "invalid"}):
            importlib.reload(self.game_module)
            self.assertEqual(self.game_module.BOSS_WAVE, 10)


if __name__ == "__main__":
    unittest.main()
