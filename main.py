from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from modules.achievements.main_achievements import desbloquear, restaurar_recompensas_pendentes
from modules.core.logger import logger
from modules.core.paths import USER_DATA_FILE
from modules.core.storage import load_json
from modules.gerenciar_pastas import gerenciador_pastas
from modules.iniciar import boas_vindas, boot, checar_senha, coletar_dados, desligamento, menor_idade
from modules.menu import menu


def _nome_pasta_usuario(nome: str) -> str:
    seguro = nome.lower()
    seguro = "".join(
        "-" if char in ' /\\:*?"<>|' or ord(char) < 32 else char
        for char in seguro
    ).strip("-.") or "usuario"
    reservado = seguro.split(".", 1)[0]
    if reservado in {"con", "prn", "aux", "nul"} or (
        reservado.startswith(("com", "lpt")) and len(reservado) == 4
        and reservado[-1] in "123456789¹²³"
    ):
        seguro = f"usuario-{seguro}"
    return seguro


def _ler_idade(dados: dict) -> int | None:
    valor = dados.get("idade")
    if isinstance(valor, bool) or not isinstance(valor, (int, str)):
        return None
    try:
        idade = int(valor)
    except ValueError:
        return None
    return idade if idade >= 0 else None


def _preservar_perfil(path: Path) -> bool:
    backup = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=path.parent, prefix=f"{path.name}.", suffix=".bak", delete=False,
        ) as temporario:
            backup = Path(temporario.name)
        shutil.copy2(path, backup)
    except OSError:
        logger.exception("Could not back up unreadable or invalid profile")
        if backup is not None:
            try:
                backup.unlink(missing_ok=True)
            except OSError:
                logger.warning("Could not remove incomplete profile backup")
        return False
    logger.warning("Previous profile backed up as %s", backup.name)
    return True


def main() -> None:
    boot()

    primeira_vez = not USER_DATA_FILE.exists()
    if primeira_vez:
        if not coletar_dados():
            desligamento()
            return

    dados = load_json(USER_DATA_FILE, {})
    if not isinstance(dados, dict):
        dados = {}
    idade = _ler_idade(dados)
    adulto_incompleto = idade is not None and idade >= 18 and (
        not str(dados.get("nome") or "").strip()
        or not ((dados.get("password_hash") and dados.get("password_salt"))
                or "senha" in dados)
    )

    if idade is None or adulto_incompleto:
        logger.warning("User data invalid or incomplete; collecting again")
        if USER_DATA_FILE.exists() and not _preservar_perfil(USER_DATA_FILE):
            desligamento()
            print("Não foi possível preservar o perfil anterior. Nenhum perfil foi sobrescrito.")
            return
        if not coletar_dados():
            desligamento()
            return
        dados = load_json(USER_DATA_FILE, {})
        idade = _ler_idade(dados) if isinstance(dados, dict) else None
        if idade is None:
            logger.error("User setup did not create a valid profile")
            desligamento()
            return
        primeira_vez = True

    if idade < 18:
        menor_idade()
        desligamento()
        return

    if not checar_senha(primeira_vez):
        desligamento()
        return

    restaurar_recompensas_pendentes()
    desbloquear("sys_primeiro_login")
    boas_vindas()

    nome_dados = str(dados.get("nome", "Usuário"))
    nome = _nome_pasta_usuario(nome_dados)
    user_dir = gerenciador_pastas.raiz / nome
    if not user_dir.exists():
        criacao = gerenciador_pastas.criar_pasta_resultado(nome)
        if not criacao.ok and not user_dir.is_dir():
            logger.error("Could not create the user home directory")
            desligamento()
            print("Não foi possível criar a pasta do usuário. Confira as permissões e tente novamente.")
            return
    if not gerenciador_pastas.trocar_pasta_resultado(nome).ok:
        logger.error("Could not enter the user home directory")
        desligamento()
        print("Não foi possível abrir a pasta do usuário. Confira se o caminho é um diretório.")
        return

    shutdown_animated = False
    try:
        shutdown_animated = bool(menu(nome, nome_dados))
    except (KeyboardInterrupt, EOFError):
        logger.info("Shell interrupted")
    except Exception:
        logger.exception("Fatal shell error")
        raise
    finally:
        # O desligamento normal já acontece dentro do App Textual. Este fallback
        # cobre interrupções, modo legado e encerramentos antes de abrir o menu.
        if not shutdown_animated:
            desligamento()


if __name__ == "__main__":
    main()
