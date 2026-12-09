"""Entrada da interface principal em Textual."""

from modules.core.logger import logger


def menu(nome: str, nome_dados: str) -> bool:
    from modules.ui.app import run_viberos

    try:
        return run_viberos(nome, nome_dados)
    except Exception:
        logger.exception("Integrated Textual UI failed")
        raise