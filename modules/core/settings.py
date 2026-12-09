from __future__ import annotations

from dataclasses import asdict, dataclass
import math

from modules.core.paths import SETTINGS_FILE
from modules.core.storage import load_json, save_json

VERSION = "1.3.0"
KERNEL_VERSION = f"Viberlinux {VERSION}"


@dataclass(slots=True)
class SystemSettings:
    theme: str = "vibe-green"
    language: str = "pt-BR"
    music_volume: float = 0.5
    effects_volume: float = 1.0
    music_autoplay: bool = True
    music_shuffle: bool = True
    music_fade_ms: int = 1600
    show_changelog_after_update: bool = True
    animations: bool = True

    @classmethod
    def load(cls) -> "SystemSettings":
        raw = load_json(SETTINGS_FILE, {})
        if not isinstance(raw, dict):
            raw = {}
        valid = {key: value for key, value in raw.items() if key in cls.__dataclass_fields__}
        settings = cls(**valid)
        defaults = cls()
        for key in ("music_volume", "effects_volume"):
            try:
                value = float(getattr(settings, key))
                if not math.isfinite(value):
                    raise ValueError
            except (TypeError, ValueError, OverflowError):
                value = getattr(defaults, key)
            setattr(settings, key, max(0.0, min(value, 1.0)))
        try:
            settings.music_fade_ms = max(0, min(int(settings.music_fade_ms), 10_000))
        except (TypeError, ValueError, OverflowError):
            settings.music_fade_ms = defaults.music_fade_ms
        for key in ("music_autoplay", "music_shuffle", "show_changelog_after_update", "animations"):
            if not isinstance(getattr(settings, key), bool):
                setattr(settings, key, getattr(defaults, key))
        for key in ("theme", "language"):
            if not isinstance(getattr(settings, key), str):
                setattr(settings, key, getattr(defaults, key))
        return settings

    def save(self) -> None:
        save_json(SETTINGS_FILE, asdict(self))


settings = SystemSettings.load()
