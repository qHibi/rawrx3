"""The compiler's attitude. The same mistake always gets the same complaint."""
import zlib

OPENERS = (
    "Hmph!",
    "Y-you b-baka!",
    "That's not how that works (>_<)",
    "Are you even trying?!",
    "Ugh, again?",
    "W-what is this supposed to be?!",
    "Geez, do I have to spell everything out?",
)
CLOSERS = (
    "I-it's not like I'm helping you ow anything.",
    "Fix it befowe I change my mind.",
    "Don't get the wrong idea, I just want it to compile.",
    "Honestly, what would you do without me?",
    "...You'ww get it next time. Probably.",
)


def complain(message):
    """(opener, closer) for an error message."""
    n = zlib.crc32(message.encode("utf-8", "replace"))
    return OPENERS[n % len(OPENERS)], CLOSERS[(n >> 8) % len(CLOSERS)]
