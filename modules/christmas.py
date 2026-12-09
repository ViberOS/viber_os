"""Regras do evento, baseadas na data local da máquina."""

from datetime import date

from modules.core.paths import DATA_DIR
from modules.core.storage import load_json, save_json


CHRISTMAS_TRACK = "Luzes na Neve.wav"
_DISCOVERY = DATA_DIR / "christmas.json"


def christmas_in_season(today: date | None = None) -> bool:
    return (today or date.today()).month == 12


def christmas_music_available(today: date | None = None) -> bool:
    today = today or date.today()
    if not christmas_in_season(today):
        return False
    saved = load_json(_DISCOVERY, {})
    return isinstance(saved, dict) and saved.get("year") == today.year


def unlock_christmas(today: date | None = None) -> bool:
    today = today or date.today()
    if not christmas_in_season(today):
        return False
    if not christmas_music_available(today):
        save_json(_DISCOVERY, {"year": today.year})
    return True
