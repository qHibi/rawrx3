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
    "happy": ("yellow", "♪ ", ["^.^", "๑>◡<๑", ">⩊<", "˶˃⤙˂˶", "/ᐠ > ˕ <マ ₊˚⊹♡"],
              ["...That was kinda nice.", "Hehe— I mean, whatever."]),
    "sad": ("blue", "  ", [">_<", "╥‸╥", "╥ ω ╥"],
            ["You're leaving already?", "It's not like I'll miss you..."]),
    "smug": ("cyan", "✧ ", [">W<", "˶˃⤙˂˶", ">⩊<"],
             ["Admit it, you need me.", "Obviously I'm the cutest."]),
    "love": ("bright_magenta", "♡ ", ["♡.♡", "*＞ω＜* ♡", "/ᐠ > ˕ <マ ₊˚⊹♡"],
             ["I-I made this heart by accident.", "You're... okay. I guess."]),
    "sleepy": ("bright_black", "zZ", ["-.-"],
               ["Five more minutes...", "Stay until I fall asleep. NOT that I care."]),
}
# these already have their own head
WHOLE = {"/ᐠ > ˕ <マ ₊˚⊹♡"}
SHAPES = (None, "⪩ [face] ⪨ ꠹", "/ᐠ [face] マ")  # None is the regular cat
ACTIONS = {"pat": ["flustered", "happy", "love"], "poke": ["angry", "hmph"],
           "compliment": ["flustered", "smug"], "ignore": ["sad", "angry"],
           "snack": ["happy", "smug", "love"], "wait": ["sleepy", "hmph"]}


def cat(face, shape=None):
    """`face` drawn in a shape. The regular cat stretches to fit it."""
    if face in WHOLE:
        return face
    if shape:
        return shape.replace("[face]", face)
    width = cell_len(face)
    return (f" /\\{'_' * max(1, width - 2)}/\\\n"
            f"( {face} )\n"
            f" >{' ' * width}<")


def draw(mood, key="", line=None):
    """The pet in `mood`. The same `key` always draws the same pet."""
    color, mark, faces, lines = MOODS[mood]
    n = zlib.crc32(f"{mood}:{key}".encode("utf-8", "replace"))
    face = faces[n % len(faces)]
    shape = SHAPES[(n >> 8) % len(SHAPES)]
    out = Text(cat(face, shape), style=color)
    out.append(f"  {mark}\n", style=color)
    out.append(f"  [{mood}] {line or lines[(n >> 16) % len(lines)]}", style=f"italic {color}")
    return out
