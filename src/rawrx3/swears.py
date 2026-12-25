"""The anti comment cuwse detectow."""
import re

# rude anywhere, even glued to other letters
STRONG = ("fuck", "shit", "bitch", "cunt", "bastard", "whore", "slut", "asshole", "dumbass",
          "jackass", "bullshit", "wanker", "twat")
# only rude as whole words: "grass", "grape", "hello" and "cocktail" are fine
SENSITIVE = ("ass", "asses", "arse", "rape", "raped", "hell", "damn", "crap", "cum", "tit", "tits",
             "anal", "cock", "cocks", "dick", "dicks", "piss", "pissed", "hoe", "prick", "wtf", "stfu")

PATTERN = re.compile("|".join(STRONG) + r"|\b(?:" + "|".join(SENSITIVE) + r")\b", re.I)


def find(text):
    return PATTERN.search(text)
