"""The rules for a good title, description and tag list, as plain code that checks text.

Nothing here calls an AI. It is all deterministic, so the same text always gets the same answer.
"""
import re
from typing import Dict, Iterable, List, Optional, Tuple

# ---- YouTube limits -------------------------------------------------------------------------
TITLE_MAX = 100          # hard limit of the platform
TITLE_SOFT_MAX = 70      # longer titles are cut off in many feeds
TITLE_BEST = (35, 58)    # the length that reads well in a feed
TITLE_MIN = 15
DESCRIPTION_MAX = 5000
TAGS_MAX_CHARS = 500     # all tags together (a tag with a space counts 2 extra for its quotes, commas count 1)
TAG_MAX_CHARS = 30       # one tag
HOOK_MAX = 110           # the first sentence of a description is what search shows
HASHTAGS_MAX = 15        # more than 15 hashtags and YouTube ignores them all

# ---- words ---------------------------------------------------------------------------------
# Words that make a title sound like every other title, or promise too much. Rejected in a title.
BANNED: Dict[str, List[str]] = {
    "en": ["insane", "crazy", "unbelievable", "epic", "wild", "chaos", "chaotic", "hilarious", "amazing", "incredible",
           "mindblowing", "mind-blowing", "shocking", "goes viral", "must watch", "best ever", "you won't believe",
           "you wont believe", "gone wrong", "goes feral", "feral", "legendary", "unreal", "absolute"],
    "es": ["increíble", "increible", "locura", "épico", "epico", "brutal", "no vas a creer", "no creerás", "impactante"],
    "fr": ["incroyable", "dingue", "épique", "epique", "choquant", "tu ne vas pas croire", "vous ne croirez pas"],
    "de": ["unglaublich", "krass", "episch", "schockierend", "das glaubst du nicht", "wahnsinn"],
    "pt": ["inacreditável", "inacreditavel", "louco", "épico", "epico", "chocante", "você não vai acreditar", "voce nao vai acreditar"],
    "it": ["incredibile", "pazzesco", "epico", "scioccante", "non crederai"],
}
# Sentences with these are removed from a description (they say nothing).
FILLER = {
    "en": ["worth watching", "watch to see", "watch how", "watch as", "in this clip", "in this video", "this clip",
           "a clip where", "a clip of", "the chaos", "must watch", "you won't believe", "you wont believe", "like and subscribe"],
    "es": ["vale la pena ver", "en este video", "en este vídeo", "no vas a creer"],
    "fr": ["ça vaut le coup", "dans cette vidéo", "vous ne croirez pas"],
    "de": ["in diesem video", "sehenswert", "das glaubst du nicht"],
    "pt": ["vale a pena assistir", "neste vídeo", "você não vai acreditar"],
    "it": ["in questo video", "da non perdere", "non crederai"],
}
# Claims a title may make only when the facts say so (no fake leaks, dates or confirmations).
CLAIM_WORDS = ["leaked", "leak", "confirmed", "release date", "exposed", "banned", "secret", "official", "free",
               "hack", "glitch", "rare", "world record", "first ever", "new update"]
GENERIC_OPENERS = ("the craziest", "the best", "the funniest", "the most", "top 10", "best of")

# I / my / we words per language: for a video of someone else, the channel must not speak as the player.
_FIRST_PERSON = {
    "en": r"i|i'm|i've|i'll|i'd|my|me|mine|we|we're|our|us",
    "es": r"yo|mi|mis|me|nosotros|nuestro|nuestra",
    "fr": r"je|j'|mon|ma|mes|moi|nous|notre",
    "de": r"ich|mein|meine|mir|mich|wir|unser|unsere",
    "pt": r"eu|meu|minha|meus|nós|nos|nosso|nossa",
    "it": r"io|mio|mia|miei|noi|nostro|nostra",
}

LANGUAGES = {"en": "English", "es": "Spanish", "fr": "French", "de": "German", "pt": "Portuguese", "it": "Italian"}

_EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿]")


def lang_code(language: Optional[str]) -> str:
    """'English', 'en', 'en-US', 'Spanish' -> 'en' / 'es'. Unknown languages come back as their own 2-letter code or 'en'."""
    s = (language or "en").strip().lower()
    if not s:
        return "en"
    for code, name in LANGUAGES.items():
        if s == name.lower():
            return code
    return s.replace("_", "-").split("-")[0][:2] or "en"


def lang_name(code: str) -> str:
    return LANGUAGES.get(code, code)


def words_of(s: str) -> List[str]:
    return re.findall(r"[^\W_]+(?:'[^\W_]+)?", s or "", re.UNICODE)


def clean_text(t) -> str:
    """One line, no angle brackets (YouTube refuses them), no surrounding quotes, no #Shorts."""
    t = str(t or "").replace("#Shorts", "").replace("#shorts", "").replace("<", "").replace(">", "")
    return " ".join(t.split()).strip(' "\'')


def clean_text_keep_lines(t: str) -> str:
    """Keep the line breaks of a description, but remove < > and spaces at line ends."""
    t = str(t or "").replace("<", "").replace(">", "")
    return "\n".join(line.rstrip() for line in t.splitlines()).strip()


def clean_title(t) -> str:
    return clean_text(t).rstrip(" -–—:|,")


def first_person(text: str, language: str = "en") -> bool:
    rx = _FIRST_PERSON.get(lang_code(language), _FIRST_PERSON["en"])
    return bool(re.search(r"(?<!\w)(?:" + rx + r")(?!\w)", text or "", re.I | re.U))


def banned_in(text: str, language: str = "en") -> List[str]:
    """Banned words found in the text (the English list always applies, plus the list of the language)."""
    low = (text or "").lower()
    words = list(BANNED["en"]) + list(BANNED.get(lang_code(language), []))
    return [w for w in words if re.search(r"(?<!\w)" + re.escape(w) + r"(?!\w)", low, re.U)]


def _name_parts(names: Optional[Iterable[str]]) -> List[str]:
    out = []
    for n in names or []:
        for w in words_of(n):
            if len(w) >= 3:
                out.append(w.lower())
    return out


def facts_blob(facts: Dict) -> str:
    """All the text the facts hold, lower case: what a title is allowed to talk about."""
    parts = []
    for k in ("topic", "game", "kind", "what_happens", "summary", "keywords", "title"):
        v = facts.get(k)
        if isinstance(v, (list, tuple)):
            parts.extend(str(x) for x in v)
        elif v:
            parts.append(str(v))
    return " ".join(parts).lower()


def check_title(title: str, facts: Optional[Dict] = None, language: str = "en") -> Tuple[int, List[str], List[str]]:
    """Returns (score 0-100, hard problems, soft problems).

    A hard problem means the title must not be used (too long, banned word, a claim not in the facts, speaks as the player,
    creator's name, hashtag). A soft problem only costs points.
    """
    facts = facts or {}
    t = clean_title(title)
    low = t.lower()
    ws = words_of(t)
    hard: List[str] = []
    soft: List[str] = []
    score = 70
    n = len(t)
    if n < TITLE_MIN:
        hard.append("too short")
    if n > TITLE_MAX:
        hard.append("longer than %d characters" % TITLE_MAX)
    elif n > TITLE_SOFT_MAX:
        score -= 25; soft.append("too long (cut off in a feed)")
    elif n > TITLE_BEST[1]:
        score -= 8; soft.append("a little long")
    elif n < 25:
        score -= 20; soft.append("short")
    elif n < TITLE_BEST[0]:
        score -= 6; soft.append("a little short")

    bad = banned_in(t, language)
    if bad:
        hard.append("banned words: " + ", ".join(bad))
    blob = facts_blob(facts)
    claims = [c for c in CLAIM_WORDS if re.search(r"(?<!\w)" + re.escape(c) + r"(?!\w)", low) and c not in blob]
    if claims:
        hard.append("claims not in the facts: " + ", ".join(claims))
    if "#" in t:
        hard.append("hashtag in the title")
    creator = facts.get("creator")
    names = creator if isinstance(creator, (list, tuple)) else ([creator] if creator else [])
    if names and any(re.search(r"(?<!\w)" + re.escape(p) + r"(?!\w)", low) for p in _name_parts(names)):
        hard.append("uses the creator's name")
    if facts.get("third_person", bool(names)) and first_person(t, language):
        hard.append("speaks as the player (I / my / we)")

    if any(low.startswith(g) for g in GENERIC_OPENERS):
        score -= 18; soft.append("generic opener")
    known_caps = {w for w in words_of(" ".join(str(facts.get(k) or "") for k in ("topic", "game", "what_happens"))) if w.isupper()}
    caps = [w for w in ws if len(w) > 2 and w.isupper() and not w.isdigit() and w not in known_caps]
    if len(caps) > 1:
        score -= 14; soft.append("too many ALL-CAPS words")
    if len(_EMOJI.findall(t)) > 1:
        score -= 8; soft.append("too many emoji")
    if t.count("!") > 1 or t.count("?") > 1:
        score -= 8; soft.append("too many ! or ?")

    topic = str(facts.get("topic") or facts.get("game") or "").lower().strip()
    if topic:
        pos = low.find(topic)
        if pos < 0:
            parts = [w for w in words_of(topic) if len(w) > 3]
            if parts and not any(p.lower() in low for p in parts):
                score -= 6; soft.append("the main keyword is missing")
        elif pos > 30:
            score -= 5; soft.append("keyword is late in the title")
        elif pos == 0:
            score += 3
        if low.count(topic) > 1:
            score -= 10; soft.append("topic named twice")
    if "?" in t:
        score += 8
    if re.search(r"\d", t):
        score += 5
    if re.search(r"\b(but|until|instead|after|before|when|then|wait|nobody|never|always|only|why|how)\b", low):
        score += 6
    if 4 <= len(ws) <= 11:
        score += 4
    if ws and len(set(w.lower() for w in ws)) < len(ws) - 2:
        score -= 6; soft.append("repeats words")
    return max(0, min(100, score)), hard, soft


def cut_at_word(text: str, limit: int) -> str:
    """Shorten text to `limit` characters at a word end, with no dots added."""
    text = " ".join((text or "").split())
    if len(text) <= limit:
        return text
    cut = text[:limit]
    if " " in cut:
        cut = cut.rsplit(" ", 1)[0]
    return cut.rstrip(" ,;:-–—|")


def repair_title(title: str) -> str:
    """Make a too-long title fit: cut at a separator (: - | , ?) before the soft limit, else at a word. Keeps '?' endings."""
    t = clean_title(title)
    if len(t) <= TITLE_SOFT_MAX:
        return t
    for sep in (": ", " - ", " – ", " | ", ", ", ". "):
        head = t.split(sep)[0]
        if TITLE_MIN <= len(head) <= TITLE_SOFT_MAX and len(head) < len(t):
            return clean_title(head)
    return clean_title(cut_at_word(t, TITLE_SOFT_MAX))


def clean_about(text: str, language: str = "en") -> str:
    """Remove filler sentences, hashtags and links from the story part. Keeps the text if that would empty it."""
    text = (text or "").strip()
    text = re.sub(r"https?://\S+", "", text)
    text = re.sub(r"(?<!\w)#\w+", "", text).replace("<", "").replace(">", "")
    text = re.sub(r"[ \t]+", " ", text).strip()
    if not text:
        return text
    fill = FILLER["en"] + FILLER.get(lang_code(language), [])
    parts = re.split(r"(?<=[.!?])\s+", text)
    keep = [p for p in parts if not any(f in p.lower() for f in fill)]
    out = " ".join(keep).strip()
    return out if len(out.split()) >= 12 else (text if len(text.split()) >= 12 else out or text)


def clean_hook(text: str, language: str = "en", third_person: bool = True) -> str:
    """One short sentence. Returns '' when it is filler or speaks as the player (the caller then builds its own)."""
    text = clean_text(text).replace("\n", " ")
    low = text.lower()
    fill = FILLER["en"] + FILLER.get(lang_code(language), [])
    if not text or any(f in low for f in fill) or banned_in(text, language) or (third_person and first_person(text, language)):
        return ""
    return cut_at_word(text, HOOK_MAX) if len(text) > HOOK_MAX else text


def clean_tag(tag) -> str:
    t = str(tag or "").replace("#", "").replace("<", "").replace(">", "").replace('"', "")
    t = " ".join(t.split()).strip(" ,;")
    return t[:TAG_MAX_CHARS].rstrip() if len(t) > TAG_MAX_CHARS else t


def tags_length(tags: Iterable[str]) -> int:
    """The length YouTube counts: commas between tags and two quotes around a tag with a space."""
    tags = list(tags)
    return sum(len(t) + (2 if " " in t else 0) for t in tags) + max(0, len(tags) - 1)


def clean_tags(raw, first: Optional[List[str]] = None, limit: int = TAGS_MAX_CHARS) -> List[str]:
    """Clean, remove repeats, put the `first` tags in front, stop before the total passes the limit."""
    if isinstance(raw, str):
        raw = re.split(r"[,\n]", raw)
    out: List[str] = []
    seen = set()
    for t in list(first or []) + list(raw or []):
        t = clean_tag(t)
        k = t.replace(" ", "").lower()
        if len(t) < 2 or k in seen or t.isdigit():
            continue
        if tags_length(out + [t]) > limit:
            continue
        seen.add(k)
        out.append(t)
    return out


def hashtags_from(tags: Iterable[str], n: int = 3) -> List[str]:
    """The first n tags as one-word hashtags (YouTube shows the first 3 above the title)."""
    out, seen = [], set()
    for t in tags:
        h = re.sub(r"[^\w]", "", t, flags=re.U)
        if h and h.lower() not in seen and not h.isdigit():
            seen.add(h.lower()); out.append("#" + h)
        if len(out) >= n:
            break
    return out
