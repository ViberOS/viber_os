# ViberOS

A pseudo-operating system inspired by retro green-screen terminals, digital nostalgia, and classic computers.

ViberOS combines a modern **Textual** TUI, Rich renderables, a Bash-inspired shell, integrated applications, games, music, and hidden commands.

---

## ViberOS 1.3.0 — Christmas Update

- The main menu, Vibash, and integrated applications share one Textual runtime. The Dynamic Island displays playback and queues achievement notifications.
- Use `settings` or menu shortcut `9` to change the theme, edit your gender preference, or control animations.
- VibeGotchi has seven ASCII animations, three care attributes, and a medicine action.
- VibeMusic adds two permanent tracks and one tied to December’s secret event.

See the [changelog](CHANGELOG-ENGLISH.md) for release details.

---

## 🖥️ System flow

```text
Textual Boot
    ↓
First-run Setup / Textual Login
    ↓
Welcome Screen
    ↓
Classic ViberOS Menu
    ├─ Calendar
    ├─ Music Library
    ├─ Vibegotchi
    ├─ Vibe Invaders
    ├─ Achievements
    ├─ Vibash
    ├─ Help
    ├─ Shutdown
    └─ Settings
```

On first run, ViberOS asks for **age, username, gender preference, and password** through a Textual setup wizard. Password input is masked and only a derived password hash is stored locally.

---

## 💻 Vibash

**Vibash** is the ViberOS shell, inspired by Bash commands and conventions.

Available commands include:

- `ls`
- `cd`
- `mkdir`
- `rmdir`
- `touch`
- `rm`
- `cat`
- `echo`
- `pwd`
- `whoami` (the historical `whoiam` alias also works)
- `hostname`
- `uname`
- `help`
- `man`
- `clear`
- `shutdown`
- `menu`
- `music status`
- `music next`
- `settings`
- `changelog`

Vibash supports `↑` / `↓` command history, basic `Tab` autocomplete, and **Q to return to the main menu when the command line is empty**.

---

## 🎮 Integrated applications

| Application | Description |
|---|---|
| `calendar` | System calendar |
| `music` | Music library |
| `vibegotchi` | ViberOS virtual pet |
| `vibe_invaders` | Retro arcade game with RETRO / VIBE modes and a final boss |
| `achievements` | Achievement center |
| `vibash` | Bash-inspired system shell |

The main applications share the same `ViberOSApp`, preventing nested Textual event loops and preserving focus/navigation when returning to the menu.

### Quick controls

| Screen | Controls |
|---|---|
| Calendar | `←/→` or `A/D` changes month, `G` jumps to a date, `Q/Esc` goes back |
| Music Library | `↑/↓` navigates, `Enter` plays, `N` next, `M` mute, `Q/Esc` goes back |
| Vibegotchi | `↑/↓` navigates, `Enter` confirms, `Q/Esc` goes back; `Esc` cancels name setup |
| Vibe Invaders | `A/←` and `D/→` move, `Space` fires; `Q/Esc` returns from the game menu |
| Achievements | `Q/Esc` goes back |
| Vibash | `↑/↓` history, `Tab` autocomplete, `Ctrl+L` clears, empty `Q` or `Esc` goes back |

---

## 👾 Vibe Invaders

### RETRO
- Classic visuals
- More accessible difficulty
- Original minimal aesthetic

### VIBE
- Alternate visuals
- Higher difficulty
- Additional boss mechanics

Vibe Invaders uses Textual for runtime events/timers while preserving Rich renderables where they remain useful.

---

## VibeGotchi

Fullness, energy, and mood range from 0 to 100. The pet gets sick when all three reach zero. Restore each attribute above zero, then choose **Medicar** to help it recover. Attributes decay while the pet screen is open.

Existing saves keep the pet’s name, care attributes, and feeding count. The first write in the new format keeps a backup at `save.json.1.2.bak`. Players who earned the retired Transcendence achievement keep it in their history. Gender preference changes the perfect-care achievement’s title.

Vibe Invaders uses a 44-column, 24-row playfield, with additional room for the Dynamic Island.

---

## 🎵 Music

ViberOS includes its own music library and an automatic playback system.

The playlist can:

- shuffle tracks;
- avoid immediate repeats;
- automatically start another track when one ends;
- use fade-out/fade-in transitions scheduled by the Textual event loop in the main runtime;
- pause while an application owns the soundtrack;
- resume system playback after returning.

The library includes **Estacao de Sinais** and **Linha do Horizonte**. See the [audio credits](medias/sons/CREDITS.md) for authorship and licensing.

Most of the current soundtrack was created specifically for the project. The temporary main track `ViberOS.mp3` is still planned to be replaced by a fully original composition.

---

## 🥚 Hidden experiences

Not everything is shown in the menu or command documentation.

Some internal secrets now run as native Textual screens, including ASCII video, animations, and special sequences, returning to ViberOS without leaving the main runtime.

Some secrets are meant to be discovered. 👀

---

## 🏆 Achievements

The Dynamic Island displays the title, description, and rarity of each newly unlocked achievement. Rare achievements have an ASCII animation that can be disabled in settings.

---

## ➗ Mathematical expressions

Vibash supports simple expressions such as:

- `5 + 5`
- `10 * 8`
- `(4 + 2) ** 2`
- `25 % 4`

Supported operators: `+`, `-`, `*`, `/`, `//`, `%`, `**`, and `()`.

---

## 🔐 Local data and security

- The virtual filesystem is contained inside the ViberOS home area.
- New passwords use **PBKDF2-SHA256** with a salt.
- Legacy plaintext-password profiles are migrated after a valid login.
- Critical JSON files use atomic writes and corruption fallbacks.
- Logs avoid recording full command arguments.

---

## 🛠️ Running and testing

Install dependencies:

```bash
pip install -r requirements.txt
```

Run ViberOS:

```bash
python main.py
```

Run tests:

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

Regression tests cover saved data, audio, seasonal dates, game collisions, and Textual navigation. The ASCII frames ship as data. To regenerate them from the original GIFs, install Pillow and run `python scripts/convert_gif_animations.py <GIF-directory>`.

The current UI layer uses **Textual 8.2.8 + Rich 15.0.0**. Rich renders content inside Textual widgets.

For quick boss testing:

```bash
VIBEROS_BOSS_WAVE=2 python main.py
```

The normal boss wave remains wave 10.

---

## 🎨 Aesthetic

Green screen. Command line. Retro music. ASCII. Minimal interface.

As if a forgotten computer from another era were still running somewhere.

---

## ⚠️ Notice

Not every command is documented.
Some are meant to be discovered.
