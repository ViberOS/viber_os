"""Preferência de apresentação armazenada no perfil existente."""

from modules.core.paths import USER_DATA_FILE
from modules.core.storage import load_json, save_json


GENDER_OPTIONS = {
    "male": "Masculino",
    "female": "Feminino",
    "unspecified": "Prefiro não informar",
}


def normalize_gender(value):
    return value if isinstance(value, str) and value in GENDER_OPTIONS else "unspecified"


def profile_gender():
    profile = load_json(USER_DATA_FILE, {})
    return normalize_gender(profile.get("gender")) if isinstance(profile, dict) else "unspecified"


def set_profile_gender(value):
    if value not in GENDER_OPTIONS:
        raise ValueError("Preferência inválida")
    profile = load_json(USER_DATA_FILE, {})
    if not isinstance(profile, dict) or not profile.get("nome"):
        return False
    if profile.get("gender") != value:
        profile["gender"] = value
        save_json(USER_DATA_FILE, profile)
    return True
