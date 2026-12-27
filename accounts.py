"""accounts.py - the rules for passwords and sign-in. No database here, so it is easy to test."""
import hashlib
import re
import secrets

import settings

SHORTEST = settings.PRODUCT["limits"]["password_min_length"]
LONGEST = 200
TERMS = settings.PRODUCT["legal_documents"]["version"]
IDLE_HOURS = 12                       # no clicks for this long: please sign in again
DEMO_HOURS = 24                       # a demo workspace lives for one day
POWER, BLOCK, LANES = 17, 8, 1        # how hard the scrambling is: 128 MB of memory each time

EASY = ["password", "passwort", "motdepasse", "contrasena", "senha", "qwertyuiop", "qwerty", "azertyuiop",
        "azerty", "asdfghjkl", "letmein", "welcome", "iloveyou", "admin", "authhound"]
LOOKS_LIKE = str.maketrans("@013$", "aoies")          # p@ssw0rd is still "password"


def mix(password, salt, power, block, lanes):
    return hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2 ** int(power), r=int(block),
                          p=int(lanes), maxmem=2 ** 28).hex()


def scramble(password):
    """Never keep a real password. Keep a scrambled one, and remember how it was scrambled."""
    salt = secrets.token_hex(16)
    return f"scrypt:{POWER}:{BLOCK}:{LANES}:{salt}:{mix(password, salt, POWER, BLOCK, LANES)}"


NOBODY = f"scrypt:{POWER}:{BLOCK}:{LANES}:{'0' * 32}:{'0' * 128}"      # no password fits this


def fits(password, kept):
    """Is this the right password? Reads the old scrambling (salt:mess) and the new one."""
    parts = kept.split(":")
    if len(parts) == 2:
        parts = ["scrypt", "14", "8", "1", *parts]
    if len(parts) != 6:
        return False                                  # a demo workspace has no password
    _, power, block, lanes, salt, mess = parts
    return secrets.compare_digest(mix(password, salt, power, block, lanes), mess)


def is_old(kept):
    return not kept.startswith(f"scrypt:{POWER}:{BLOCK}:{LANES}:")


def too_easy(password, email):
    """Passwords that robots try first: "Password2026!", "123456789012", your own email..."""
    text = password.casefold()
    if len(set(text)) < 5 or text.isdigit():
        return True
    letters = re.sub(r"[\W\d_]", "", text.translate(LOOKS_LIKE))
    if letters and letters in "abcdefghijklmnopqrstuvwxyz":
        return True
    left = letters
    mine = [re.sub(r"[\W\d_]", "", part) for part in re.split(r"[@.]", email.casefold())]
    for word in EASY + [part for part in mine if len(part) > 2]:
        left = left.replace(word, "")
    return left != letters and len(left) < 4


def password_problem(password, email):
    """None = a good password. Otherwise the code of the message to show."""
    if not SHORTEST <= len(password) <= LONGEST:
        return "password"
    return "common" if too_easy(password, email) else None


def real_email(email):
    return len(email) <= 200 and bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email))


def next_page(wanted):
    """Where to go after signing in. Only our own app pages, never another website."""
    return wanted if re.fullmatch(r"(/[a-z]{2})?/app(/account([?]upgrade)?|/runs(/[0-9]{1,18})?)?", wanted or "") else "/app"
