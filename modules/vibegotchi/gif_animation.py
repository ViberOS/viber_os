"""Reproduz os frames dos GIFs do VibeGotchi usando gráficos do terminal."""

from bisect import bisect_right
from functools import lru_cache
from os import environ
from pathlib import Path
from sys import platform
from time import monotonic

from PIL import Image, ImageFilter, ImageOps, ImageSequence
from rich.color import Color
from rich.control import Control
from rich.segment import ControlType, Segment
from rich.style import Style
from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Center
from textual.geometry import Region
from textual.strip import Strip
from textual.widgets import Static
from textual_image._sixel import image_to_sixels
from textual_image.widget import HalfcellImage, Image as TerminalImage, SixelImage, get_cell_size

from modules.core.logger import logger
from modules.core.paths import MEDIA_DIR
from modules.core.settings import settings


_GIF_DIR = MEDIA_DIR / "vibegotchi"
_MAX_COLUMNS = 32
_MAX_ROWS = 9
# Os GIFs têm ruído perto do preto. Use o mesmo ponto de preto em todos os frames.
_GIF_BLACK_LEVEL = 12
_GIF_TONE_CURVE = tuple(
    round(max(0, value - _GIF_BLACK_LEVEL) * 255 / (255 - _GIF_BLACK_LEVEL))
    for value in range(256)
) * 3
_QUADRANTS = (" ", "▘", "▝", "▀", "▖", "▌", "▞", "▛", "▗", "▚", "▐", "▜", "▄", "▙", "▟", "█")
# Os sextantes Unicode são ordenados pela máscara dos seis subpixels,
# exceto os quatro desenhos que já existiam entre os elementos de bloco.
_SEXTANT_GLYPHS = {0: " ", 21: "▌", 42: "▐", 63: "█"}
_SEXTANT_GLYPHS.update(
    (mask, chr(0x1FB00 + index))
    for index, mask in enumerate(mask for mask in range(1, 63) if mask not in (21, 42))
)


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


def _average_color(pixels: list[tuple[int, int, int]]) -> Color:
    red, green, blue = (sum(channel) // len(pixels) for channel in zip(*pixels, strict=True))
    return Color.from_rgb(red, green, blue)


def _render_blocks(image: Image.Image, width: int, height: int, subdivisions: int) -> Text:
    """Mostra o raster com duas cores e quatro ou seis subpixels por célula."""
    glyphs = _SEXTANT_GLYPHS if subdivisions == 3 else _QUADRANTS
    sampled = image.resize((width * 2, height * subdivisions), Image.Resampling.LANCZOS)
    # Recupere o contraste dos traços finos na resolução real do terminal.
    sharpened = sampled.filter(ImageFilter.UnsharpMask(radius=0.8, percent=100, threshold=8))
    raster = sharpened.point(_GIF_TONE_CURVE).load()
    assert raster is not None
    rendered = Text(no_wrap=True)
    for row in range(height):
        if row:
            rendered.append("\n")
        for column in range(width):
            pixels = [
                raster[column * 2 + x, row * subdivisions + y]
                for y in range(subdivisions)
                for x in range(2)
            ]
            brightness = [sum(pixel) for pixel in pixels]
            threshold = (min(brightness) + max(brightness)) / 2
            light, dark = [], []
            mask = 0
            for index, (pixel, value) in enumerate(zip(pixels, brightness, strict=True)):
                if value > threshold:
                    light.append(pixel)
                    mask |= 1 << index
                else:
                    dark.append(pixel)
            background = _average_color(dark)
            foreground = _average_color(light) if light else None
            rendered.append(glyphs[mask], Style(color=foreground, bgcolor=background))
    return rendered


class _SixelOverlay(Static):
    """Desenha o Sixel por cima dos blocos que servem de fallback."""

    _sixels = ""
    _encoding_failed = False

    def set_pixels(self, frame: Image.Image, size: tuple[int, int]) -> None:
        if self._encoding_failed:
            return
        try:
            pixels = ImageOps.pad(frame, size, Image.Resampling.NEAREST, color="black")
            self._sixels = image_to_sixels(pixels)
        except (OSError, ValueError) as error:
            self._sixels = ""
            self._encoding_failed = True
            logger.warning("Could not encode the VibeGotchi Sixel frame: %s", error)

    def render_lines(self, crop: Region) -> list[Strip]:
        lines = super().render_lines(crop)
        if not lines or not self._sixels or not self.screen.is_active or crop != self.size.region:
            return lines

        # O terminal pode apagar pixels ao escrever texto sobre eles. Envie a
        # imagem depois da última linha de blocos e retome daí o desenho da tela.
        region = self.region
        segments = [
            *lines[-1],
            Control.move_to(region.x, region.y).segment,
            Segment(self._sixels, control=((ControlType.CURSOR_FORWARD, 0),)),
            Control.move_to(region.right, region.bottom - 1).segment,
        ]
        lines[-1] = Strip(segments, cell_length=crop.width)
        return lines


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
        # WT_SESSION ajuda a escolher os blocos disponíveis. A capacidade de
        # enviar Sixel vem da consulta ao próprio terminal.
        windows_terminal = bool(environ.get("WT_SESSION"))
        sixel_supported = TerminalImage is SixelImage
        self._subdivisions = 3 if windows_terminal else 2 if platform == "win32" else 0
        self._native = sixel_supported and not self._subdivisions
        self._image: Static | SixelImage | HalfcellImage
        if self._subdivisions:
            block_widget = _SixelOverlay if sixel_supported else Static
            self._image = block_widget(id="pet-graphic", markup=False)
        else:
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
        # Os GIFs atuais têm quadros de 100 ms. Verificar a cada 25 ms
        # evita alternar entre 80 e 120 ms por causa do intervalo do timer.
        self.set_interval(0.025, self._display_frame)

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
            if isinstance(self._image, Static):
                if isinstance(self._image, _SixelOverlay):
                    self._image.set_pixels(image, (width * cells.width, height * cells.height))
                self._image.update(_render_blocks(image, width, height, self._subdivisions))
            elif self._native:
                size = (width * cells.width, height * cells.height)
                self._image.image = image.resize(size, Image.Resampling.NEAREST)
            else:
                # Cada célula tem dois pixels nesta representação. A média de área
                # reduz serrilhado em detalhes que ficam menores que um bloco.
                size = (width, height * 2)
                self._image.image = image.resize(size, Image.Resampling.BOX)
            self._shown = frame
