"""How she feels about you. Only what she says changes, never what your program
does. The one exception is nap time, when she will not compile at all."""
import os
import zlib
from datetime import datetime
from pathlib import Path

from . import pet, state

NAP_FROM, NAP_UNTIL = 2, 6  # hours, local time
MISSED_YOU = 3              # days away befowe she notices
HEADPAT_AFTER = 5           # faiwed compiles in a row
PRESENTS = {"chocowate": "C-chocowate?! ...Fine. I'll stay up.",
            "plushie": "It's so soft... I mean. I guess I can stay awake.",
            "fish": "FISH!! ...ahem. One more compile. Or a few."}
RIVALS = {".py": "Python", ".rs": "Rust", ".c": "C", ".h": "C", ".cpp": "C++", ".cc": "C++",
          ".cxx": "C++", ".hpp": "C++", ".js": "JavaScript", ".ts": "TypeScript", ".java": "Java",
          ".go": "Go", ".rb": "Ruby", ".cs": "C#", ".swift": "Swift", ".kt": "Kotlin",
          ".php": "PHP", ".lua": "Lua", ".zig": "Zig", ".hs": "Haskell", ".ml": "OCaml",
          ".scala": "Scala", ".jl": "Julia"}
NOT_YOURS = {"tail", "fur", "node_modules", "__pycache__", "build", "target"}

COLD = ("I haven't fowgotten what you said.", "Fowgiven isn't the same as fowgotten.",
        "It's compiled ow it isn't. Don't expect me to smile.", "...Did you need something else.")
JEALOUS = ("Who is {file}?!", "So {language} gets to live hewe too. Nyoted.",
           "Go ask youw {language} to compile it.", "I saw {file}. Don't talk to me.")


def now():
    """RAWRX3_CLOCK (like 2026-01-01T12:00) stands in for the clock, for tests."""
    fake = os.environ.get("RAWRX3_CLOCK")
    return datetime.fromisoformat(fake) if fake else datetime.now()


def bedtime(moment):
    return NAP_FROM <= moment.hour < NAP_UNTIL


def rivals(folder, recursive):
    """Files in another programming language, as paths inside `folder`."""
    found = []
    for top, folders, files in os.walk(folder):
        folders[:] = sorted(f for f in folders if recursive and f not in NOT_YOURS and not f.startswith("."))
        for name in sorted(files):
            if os.path.splitext(name)[1].lower() in RIVALS:
                found.append(Path(os.path.relpath(os.path.join(top, name), folder)).as_posix())
    return found


class Visit:
    """One time you ask her to compile something."""

    def __init__(self, console, folder=".", recursive=False):
        self.console, self.moment = console, now()
        self.rivals = rivals(folder, recursive)

    def awake(self):
        data = state.read()
        if not bedtime(self.moment) or data["awake_until"] > self.moment.timestamp():
            return True
        self.console.print(pet.draw("sleepy", "nap", f"It's {self.moment:%H:%M}. I am NYOT compiling. Go to bed."))
        self.console.print("(...ow bwibe me: cuddle gift chocowate)", style="bright_black", markup=False)
        return False

    def greet(self):
        data = state.read()
        away = int((self.moment.timestamp() - data["last_compiled"]) // 86400) if data["last_compiled"] else 0
        if away >= MISSED_YOU:
            self.console.print(pet.draw("sad", "away", f"Whewe WERE you?! {away} days. I wasn't counting."))
        state.write(last_compiled=self.moment.timestamp())

    def done(self, ok, mood=None, key="", line=None):
        """Say something about how it went. With no `mood` she only speaks up
        when something is bothering her."""
        data = state.read()
        due, streak = data["headpat_due"], data["fail_streak"]
        if ok:
            due, streak = due or streak >= HEADPAT_AFTER, 0
        else:
            streak += 1
        grudge = data["grudge"]
        state.write(headpat_due=due, fail_streak=streak, grudge=max(grudge - 1, 0))
        pick = zlib.crc32(f"{key}:{grudge}:{streak}".encode("utf-8", "replace"))
        if grudge > 0:
            drawn = pet.draw("cold", key, COLD[pick % len(COLD)])
        elif self.rivals:
            file = self.rivals[0]
            language = RIVALS[os.path.splitext(file)[1].lower()]
            drawn = pet.draw("jealous", key, JEALOUS[pick % len(JEALOUS)].format(file=file, language=language))
        elif ok and due:
            drawn = pet.draw("hmph", "headpat", "...It built. Whewe's my headpat? (cuddle headpat)")
        elif mood:
            drawn = pet.draw(mood, key, line)
        else:
            return
        self.console.print(drawn)


def headpat():
    """Returns the mood and what she says."""
    if state.read()["headpat_due"]:
        state.write(headpat_due=False)
        return "love", "You fixed it aftew all that... I'm pwoud of you. Thewe, I said it."
    return "flustered", "W-what was that fow?! ...Do it again."


def give(present):
    """A pwesent. At night it keeps her up until morning."""
    moment = now()
    if not bedtime(moment):
        return "happy", "It isn't even bedtime... thank chu, though."
    state.write(awake_until=moment.replace(hour=NAP_UNTIL, minute=0, second=0, microsecond=0).timestamp())
    return "smug", PRESENTS[present]
