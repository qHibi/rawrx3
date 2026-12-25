"""Some commands only work if you ask nicely. Very nicely."""
import re
import sys
import zlib

from . import pet

PHRASES = ("PWEASE", "PWEASE SENPAI", "I BEG OF CHU", "PWEASE OH CUTE COMPILEW")
APOLOGY = re.compile(r"sorry|sowwy|apolog|forgive", re.I)
LOVE = re.compile(r"\b(love|wuv|like you|like chu|crush|heart|darling|dear|marry|date|kiss)\b|♡|<3", re.I)
PRAISE = re.compile(r"\b(great|amazing|best|cute|cutest|smart|wonderful|beautiful|perfect|awesome|"
                    r"brilliant|genius|kawaii|adorable|incredible)\b", re.I)


def judge(text, phrase):
    """The mood a plea leaves the pet in, or None if it is not good enough."""
    words = text.split()
    if text.strip() == phrase:
        return "smug"
    if LOVE.search(text) and len(words) >= 8:
        return ("love", "flustered")[zlib.crc32(text.encode("utf-8", "replace")) % 2]
    if APOLOGY.search(text) and len(words) >= 10:
        return "smug"
    if len(words) >= 30 and len({w.lower() for w in PRAISE.findall(text)}) >= 2:
        return "smug"
    return None


def beg(console, key):
    """Ask on the terminal. Returns True once the compiler is satisfied."""
    phrase = PHRASES[zlib.crc32(key.encode("utf-8", "replace")) % len(PHRASES)]
    console.print(pet.draw("smug", key, "Oh? You want something? Beg."))
    console.print(f"Type '{phrase}', apologize (10+ words), praise me in an essay, or confess. "
                  "Finish with an empty line.", style="bold", markup=False)
    lines = []
    for line in sys.stdin:
        if not line.strip():
            break
        lines.append(line.strip())
        if len(lines) == 1 and lines[0] == phrase:
            break
    mood = judge(" ".join(lines), phrase)
    if not mood:
        console.print(pet.draw("angry", key, "That's your idea of begging?! No."))
        return False
    console.print(pet.draw(mood, key, {
        "smug": "Hehe~ Since you need me SO much...",
        "love": "I-if you feel that way... fine. ♡",
        "flustered": "W-WHAT?! S-stop it, I'll do it already!",
    }[mood]))
    return True
