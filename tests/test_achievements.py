"""Um histórico parcialmente inválido não deve impedir o login."""

import importlib.util
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch


class AchievementsTests(unittest.TestCase):
    def test_non_string_entries_in_save_are_ignored(self):
        stubs = {}
        for name in ("art", "rich", "rich.align", "rich.console", "rich.panel",
                     "rich.table", "rich.text", "textual", "textual.app",
                     "textual.events", "textual.widget"):
            stubs[name] = types.ModuleType(name)
        stubs["art"].text2art = MagicMock()
        stubs["rich"].box = MagicMock()
        for name, symbol in (("rich.align", "Align"), ("rich.console", "Group"),
                             ("rich.panel", "Panel"), ("rich.table", "Table"),
                             ("rich.text", "Text"), ("textual.events", "Key")):
            setattr(stubs[name], symbol, MagicMock())

        class Base:
            @classmethod
            def __class_getitem__(cls, _):
                return cls

        stubs["textual.app"].App = Base
        stubs["textual.app"].ComposeResult = object
        stubs["textual.app"].RenderResult = object
        stubs["textual.widget"].Widget = Base

        source = Path(__file__).resolve().parents[1] / "modules" / "achievements" / "main_achievements.py"
        spec = importlib.util.spec_from_file_location("achievements_under_test", source)
        module = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, stubs):
            spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as directory:
            saved = Path(directory) / "conquistas.json"
            saved.write_text(json.dumps([{"unexpected": 1}, "sys_primeiro_login", None]), encoding="utf-8")
            with patch.object(module, "_SAVE", saved):
                self.assertEqual(module._load(), {"sys_primeiro_login"})


if __name__ == "__main__":
    unittest.main()
