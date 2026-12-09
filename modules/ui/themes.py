"""Temas escuros do ViberOS para o runtime Textual."""

from textual.theme import Theme


CLASSIC = "vibe-green"
THEMES = (
    ("Viber Classic", Theme(CLASSIC, primary="#59ef9b", secondary="#89dcb2", accent="#7affbd",
                            background="#060b08", surface="#122419", foreground="#e2f8e9")),
    ("Midnight", Theme("midnight", primary="#90bcff", secondary="#8bcfdd", accent="#c2d7ff",
                       background="#090e20", surface="#192641", foreground="#ebf2ff")),
    ("Cyberpunk", Theme("cyberpunk", primary="#f6a4f1", secondary="#c09bff", accent="#55ecf4",
                        background="#140d21", surface="#302040", foreground="#fbebff")),
    ("Terminal Retro", Theme("terminal-retro", primary="#bafa79", secondary="#a3c882", accent="#d5ff95",
                             background="#090e05", surface="#1b2a12", foreground="#e6f7d2")),
    ("Crimson", Theme("crimson", primary="#ff9ca9", secondary="#f6baa7", accent="#ffcfbd",
                      background="#190c13", surface="#38202b", foreground="#ffedf0")),
)
THEME_NAMES = {theme.name for _, theme in THEMES}


def valid_theme(value):
    return value if value in THEME_NAMES else CLASSIC
