"""O boot deve lidar com perfis persistidos sem estrutura válida."""

import importlib.util
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch


class StartupTests(unittest.TestCase):
    def test_invalid_profile_is_recollected_before_login(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            profile = Path(directory) / "dados_usuario.json"
            profile.write_text(json.dumps(["perfil inválido"]), encoding="utf-8")

            def create_profile():
                profile.write_text(json.dumps({
                    "idade": 19, "nome": "Teste", "password_salt": "ab",
                    "password_hash": "cd",
                }), encoding="utf-8")
                return True

            setup = types.ModuleType("modules.iniciar")
            setup.boot = MagicMock()
            setup.boas_vindas = MagicMock()
            setup.checar_senha = MagicMock(return_value=True)
            setup.coletar_dados = MagicMock(side_effect=create_profile)
            setup.desligamento = MagicMock()
            setup.menor_idade = MagicMock()

            achievements = types.ModuleType("modules.achievements.main_achievements")
            achievements.desbloquear = MagicMock()
            achievements.restaurar_recompensas_pendentes = MagicMock()
            menu_module = types.ModuleType("modules.menu")
            menu_module.menu = MagicMock(return_value=True)
            folders = types.ModuleType("modules.gerenciar_pastas")
            folders.gerenciador_pastas = types.SimpleNamespace(
                raiz=Path(directory) / "home", criar_pasta_resultado=MagicMock(),
                trocar_pasta_resultado=MagicMock(),
            )

            spec = importlib.util.spec_from_file_location("startup_under_test", root / "main.py")
            module = importlib.util.module_from_spec(spec)
            with patch.dict(sys.modules, {
                setup.__name__: setup, achievements.__name__: achievements,
                menu_module.__name__: menu_module, folders.__name__: folders,
            }):
                spec.loader.exec_module(module)
            with patch.object(module, "USER_DATA_FILE", profile):
                module.main()

            self.assertEqual(module._nome_pasta_usuario("CON.txt"), "usuario-con.txt")
            self.assertEqual(module._nome_pasta_usuario("LPT¹"), "usuario-lpt¹")
            backup, = profile.parent.glob(f"{profile.name}.*.bak")
            self.assertEqual(json.loads(backup.read_text(encoding="utf-8")), ["perfil inválido"])
            self.assertIsNone(module._ler_idade({"idade": float("inf")}))
            self.assertIsNone(module._ler_idade({"idade": True}))
            setup.coletar_dados.assert_called_once()
            setup.checar_senha.assert_called_once_with(True)
            menu_module.menu.assert_called_once_with("teste", "Teste")
            setup.desligamento.assert_not_called()


if __name__ == "__main__":
    unittest.main()
