"""The cat sound schedule. Pseudo-random looking, but fully predictable.

Names and keywords are counted per file, starting at 1. Every 4th prime from
11 (11, 23, 41, 59, ...) must be followed by the sound picked for that number.
"""

SOUNDS = ("Nya!", "Meow", "Purr", "Mrrp")
SOUND_PATTERN = r"Nya!|(?:Meow|Purr|Mrrp)(?!\w)"


def _is_prime(n):
    return n > 1 and all(n % d for d in range(2, int(n ** 0.5) + 1))


def sound_at(n):
    """The sound the n-th name needs after it, or None."""
    if n < 11 or not _is_prime(n):
        return None
    rank = sum(map(_is_prime, range(11, n)))  # 11 is rank 0
    if rank % 4:
        return None
    return SOUNDS[(n * 2654435761 >> 28) % len(SOUNDS)]
