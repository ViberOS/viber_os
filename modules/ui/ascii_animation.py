"""Reprodução em loop dos frames pré-convertidos, no relógio da interface."""

import json
from bisect import bisect_right
from functools import lru_cache
from itertools import accumulate
from time import monotonic

from textual.widget import Widget
from textual.widgets import Static

from modules.core.paths import MEDIA_DIR
from modules.core.settings import settings


@lru_cache(maxsize=2)
def load_ascii_animations(asset):
    source = MEDIA_DIR / "ascii" / f"{asset}.json"
    data = json.loads(source.read_text(encoding="ascii"))
    return {
        state: {
            size: (tuple(accumulate(duration for duration, _ in entries)),
                   tuple(frame for _, frame in entries))
            for size, entries in sizes.items()
        }
        for state, sizes in data.items()
    }


class AsciiAnimation(Static):
    DEFAULT_CSS = """
    AsciiAnimation {
        height: auto;
        width: 100%;
        text-align: center;
        color: $accent;
        text-wrap: nowrap;
    }
    """

    def __init__(self, asset, state, **kwargs):
        super().__init__(markup=False, **kwargs)
        self.animations = {
            name: sorted(
                ((len(frames[0].partition("\n")[0]), frames[0].count("\n") + 1, deadlines, frames)
                 for deadlines, frames in variants.values()),
                key=lambda variant: variant[0] * variant[1], reverse=True,
            )
            for name, variants in load_ascii_animations(asset).items()
        }
        self.state = state
        self.started = monotonic()
        self._shown_frame = None

    def on_mount(self):
        self._update_frame()
        self.set_interval(0.04, self._update_frame)

    def show_state(self, state):
        if state != self.state:
            self.state = state
            self.started = monotonic()
            self._update_frame()

    def _update_frame(self):
        if not self.display or self.screen is not self.app.screen:
            return
        parent = self.parent
        if not isinstance(parent, Widget):
            return
        available = parent.content_size
        variant = next(
            ((deadlines, frames) for width, height, deadlines, frames in self.animations[self.state]
             if width <= available.width and height <= available.height),
            None,
        )
        frame = ""
        if variant is not None:
            deadlines, frames = variant
            elapsed = int((monotonic() - self.started) * 1000)
            index = bisect_right(deadlines, elapsed % deadlines[-1]) if settings.animations else 0
            frame = frames[index]
        if frame != self._shown_frame:
            self._shown_frame = frame
            self.update(frame)
