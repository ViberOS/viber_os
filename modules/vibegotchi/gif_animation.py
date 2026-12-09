"""Reproduz os frames dos GIFs do VibeGotchi usando gráficos do terminal."""

from bisect import bisect_right
from functools import lru_cache
from os import environ
from pathlib import Path
import sys
from time import monotonic
import webbrowser

from PIL import Image, ImageSequence
from textual.app import ComposeResult
from textual.containers import Center
from textual.widgets import Static
from textual_image import renderable
from textual_image.widget import Image as TerminalImage, SixelImage, TGPImage

from modules.core.logger import logger
from modules.core.paths import MEDIA_DIR
from modules.core.settings import settings


_GIF_DIR = MEDIA_DIR / "vibegotchi"


@lru_cache(maxsize=2)
def load_gif(path: Path) -> tuple[tuple[int, ...], tuple[Image.Image, ...]]:
    deadlines = []
    frames = []
    elapsed = 0
    with Image.open(path) as gif:
        for frame in ImageSequence.Iterator(gif):
            elapsed += frame.info.get("duration") or 100
            deadlines.append(elapsed)
            pixels = frame.convert("RGB")
            pixels.thumbnail((512, 288), Image.Resampling.NEAREST)
            frames.append(pixels)
    return tuple(deadlines), tuple(frames)


def native_image_widget() -> type[SixelImage] | type[TGPImage] | None:
    if TerminalImage is SixelImage:
        return SixelImage
    if renderable.Image is renderable.TGPImage:
        return TGPImage
    # O ConPTY nem sempre repassa a resposta da consulta de gráficos.
    if environ.get("WT_SESSION") and sys.__stdout__ and sys.__stdout__.isatty():
        return SixelImage
    return None


class GifAnimation(Center):
    DEFAULT_CSS = """
    GifAnimation { width: 100%; height: auto; }
    GifAnimation #pet-graphic { width: auto; }
    GifAnimation #gif-help { width: 100%; height: auto; text-align: center; color: $warning; }
    """

    def __init__(self, state: str, *, id: str) -> None:
        super().__init__(id=id)
        self.state = state
        self._started = monotonic()
        self._shown = None
        self._image = None
        self._failed = False
        self._last_height = None

    @property
    def path(self) -> Path:
        return _GIF_DIR / f"{self.state}.gif"

    def compose(self) -> ComposeResult:
        widget = native_image_widget()
        if widget:
            self._image = widget(id="pet-graphic", on_error=self._image_error)
            yield self._image
        else:
            yield Static("Pressione G para abrir o GIF original.", id="gif-help")

    def on_mount(self) -> None:
        if self._image is not None:
            self._display_frame()
            self.set_interval(0.04, self._display_frame)

    def _image_error(self, error: Exception) -> Static:
        self._failed = True
        logger.warning("Could not display the VibeGotchi GIF: %s", error)
        return Static("Pressione G para abrir o GIF original.", id="gif-help")

    def show_state(self, state: str) -> None:
        if state != self.state:
            self.state = state
            self._started = monotonic()
            self._display_frame()

    def _display_frame(self) -> None:
        if self._image is None or self._failed or not self.display or self.screen is not self.app.screen:
            return
        bounds = self.screen.size
        height = max(3, min(22, (bounds.width - 4) // 4, bounds.height - 9))
        if self._last_height != height:
            self._image.styles.height = height
            self._last_height = height
        try:
            deadlines, frames = load_gif(self.path)
        except OSError as error:
            self._image.display = False
            self.mount(self._image_error(error))
            return
        elapsed = int((monotonic() - self._started) * 1000)
        index = bisect_right(deadlines, elapsed % deadlines[-1]) if settings.animations else 0
        frame = (self.state, index)
        if frame != self._shown:
            self._image.image = frames[index]
            self._shown = frame

    def open_original(self) -> bool:
        return webbrowser.open(self.path.resolve().as_uri())
