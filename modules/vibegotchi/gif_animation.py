"""Reproduz os frames dos GIFs do VibeGotchi usando gráficos do terminal."""

from bisect import bisect_right
from functools import lru_cache
from pathlib import Path
from time import monotonic

from PIL import Image, ImageSequence
from textual.app import ComposeResult
from textual.containers import Center
from textual.widgets import Static
from textual_image.widget import HalfcellImage, Image as TerminalImage, SixelImage, get_cell_size

from modules.core.logger import logger
from modules.core.paths import MEDIA_DIR
from modules.core.settings import settings


_GIF_DIR = MEDIA_DIR / "vibegotchi"
_MAX_COLUMNS = 32
_MAX_ROWS = 9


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


class GifAnimation(Center):
    DEFAULT_CSS = """
    GifAnimation { width: 100%; height: auto; }
    GifAnimation #gif-help { width: 100%; height: auto; text-align: center; color: $warning; }
    """

    def __init__(self, state: str, *, id: str) -> None:
        super().__init__(id=id)
        self.state = state
        self._started = monotonic()
        self._shown = None
        self._native = TerminalImage is SixelImage
        image_widget = SixelImage if self._native else HalfcellImage
        self._image = image_widget(id="pet-graphic", on_error=self._image_error)
        self._failed = False
        self._cell_bounds: tuple[int, int] | None = None

    @property
    def path(self) -> Path:
        return _GIF_DIR / f"{self.state}.gif"

    def compose(self) -> ComposeResult:
        yield self._image

    def on_mount(self) -> None:
        self._display_frame()
        self.set_interval(0.04, self._display_frame)

    def _image_error(self, error: Exception) -> Static | HalfcellImage:
        logger.warning("Could not display the VibeGotchi GIF: %s", error)
        if self._native:
            self._native = False
            self._cell_bounds = None
            self._shown = None
            fallback = HalfcellImage(on_error=self._image_error)
            self._image = fallback
            return fallback
        self._failed = True
        return Static("Animação indisponível.", id="gif-help")

    def show_state(self, state: str) -> None:
        if state != self.state:
            self.state = state
            self._started = monotonic()
            self._display_frame()

    def _display_frame(self) -> None:
        if self._failed or not self.display or self.screen is not self.app.screen:
            return
        columns = min(_MAX_COLUMNS, self.content_size.width)
        if not columns:
            return
        try:
            deadlines, frames = load_gif(self.path)
        except OSError as error:
            self._native = False
            self._image.display = False
            self.mount(self._image_error(error))
            return
        elapsed = int((monotonic() - self._started) * 1000)
        index = bisect_right(deadlines, elapsed % deadlines[-1]) if settings.animations else 0
        image = frames[index]
        cells = get_cell_size()
        rows = columns * cells.width * image.height // (cells.height * image.width)
        height = max(1, min(_MAX_ROWS, rows))
        fitted_columns = round(height * cells.height * image.width / (cells.width * image.height))
        width = max(1, min(columns, fitted_columns))
        if self._cell_bounds != (width, height):
            self._image.styles.width = width
            self._image.styles.height = height
            self._cell_bounds = (width, height)
        frame = (self.state, index, width, height)
        if frame != self._shown:
            if self._native:
                size = (width * cells.width, height * cells.height)
                resampling = Image.Resampling.NEAREST
            else:
                # Cada célula tem dois pixels nesta representação. A média de área
                # reduz serrilhado em detalhes que ficam menores que um bloco.
                size = (width, height * 2)
                resampling = Image.Resampling.BOX
            self._image.image = image.resize(size, resampling)
            self._shown = frame
