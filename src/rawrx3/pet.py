"""The compiler's pet. It has feelings about your code."""
import zlib

from rich.cells import cell_len
from rich.text import Text

MOODS = {  # color, mark, faces, lines
    "hmph": ("magenta", "  ", ["-_-", "╥‸╥", ",,>﹏<,,"],
             ["Hmph. You again?", "I wasn't waiting or anything."]),
    "angry": ("red", "💢", ["•̀⤙•́", ">⩊<"], ["B-BAKA!", "Who said you could poke me?!"]),
    "flustered": ("bright_red", "!", [">~<", "⸝⸝⸝O﹏ O⸝⸝⸝", ",,>﹏<,,"],
                  ["D-don't stare at me!", "My face isn't red! It's the lighting!"]),
    "happy": ("yellow", "♪ ", ["^.^", "๑>◡<๑", ">⩊<", "˶˃⤙˂˶", "> ˕ <"],
              ["...That was kinda nice.", "Hehe— I mean, whatever."]),
    "sad": ("blue", "  ", [">_<", "╥‸╥", "╥ ω ╥"],
            ["You're leaving already?", "It's not like I'll miss you..."]),
    "smug": ("cyan", "✧ ", [">W<", "˶˃⤙˂˶", ">⩊<"],
             ["Admit it, you need me.", "Obviously I'm the cutest."]),
    "love": ("bright_magenta", "♡ ", ["♡.♡", "*＞ω＜* ♡", "> ˕ <"],
             ["I-I made this heart by accident.", "You're... okay. I guess."]),
    "cold": ("blue", "❄ ", ["-_-", "¬_¬"], ["..."]),
    "jealous": ("green", "💢", ["¬_¬", "•̀⤙•́"], ["Who was that?"]),
    "sleepy": ("bright_black", "zZ", ["-.-"],
               ["Five more minutes...", "Stay until I fall asleep. NOT that I care."]),
}
ACTIONS = {"pat": ["flustered", "happy", "love"], "poke": ["angry", "hmph"],
           "compliment": ["flustered", "smug"], "ignore": ["sad", "angry"],
           "snack": ["happy", "smug", "love"], "wait": ["sleepy", "hmph"]}


def cat(face):
    """The cat, five wide inside. Small faces get a margin, bigger ones don't,
    and the cat stretches around the really big ones."""
    width = cell_len(face)
    if width <= 3:
        face, width = f" {face} ".center(5), 5
    width = max(width, 5)
    return (f" /\\{'_' * (width - 4)}/\\\n"
            f"({face})\n"
            f" >{' ' * (width - 2)}<")


def draw(mood, key="", line=None):
    """The pet in `mood`. The same `key` always draws the same pet."""
    color, mark, faces, lines = MOODS[mood]
    n = zlib.crc32(f"{mood}:{key}".encode("utf-8", "replace"))
    out = Text(cat(faces[n % len(faces)]), style=color)
    out.append(f"  {mark}\n", style=color)
    out.append(f"  [{mood}] {line or lines[(n >> 16) % len(lines)]}", style=f"italic {color}")
    return out
