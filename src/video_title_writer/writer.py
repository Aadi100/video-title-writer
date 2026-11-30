"""TitleWriter: ask any AI for titles, descriptions and tags, check every answer, repair it or replace it."""
import json
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from . import fallback as FB
from . import rules as R

EXAMPLES = [
    "He Grabbed the Wrong Car and the Whole Street Turned on Him",
    "Nobody Warned Him About the Last Door",
    "Would You Quit a Chase for Tacos?",
    "The One Mistake That Cost Him the Round",
    "Why Did He Stop in the Middle of the Road?",
    "This Trick Shouldn't Be Possible",
]

KIND_STYLE = {
    "short": "one clear moment, a question or a gap the video answers; 35-58 characters",
    "compilation": "say what the collection is and what makes it worth a full watch; a number helps (e.g. 7 moments)",
    "tutorial": "the keyword first, then the result the viewer gets (How to ..., ... step by step)",
    "news": "the keyword first, plain facts only, say what changed; no guessing, no fake leaks",
    "reaction": "what stood out or the question the reaction answers",
    "review": "the product first, then a clear verdict question or promise",
    "story": "a specific person or event and the open question the story answers",
    "default": "one clear subject and one specific detail",
}


@dataclass
class Result:
    used_ai: bool = False
    fallback: bool = False
    notes: List[str] = field(default_factory=list)


@dataclass
class TitlesResult(Result):
    titles: List[str] = field(default_factory=list)
    scores: List[int] = field(default_factory=list)       # 0-100, same order as titles

    @property
    def best(self) -> str:
        return self.titles[0] if self.titles else ""


@dataclass
class DescriptionResult(Result):
    text: str = ""
    hook: str = ""


@dataclass
class TagsResult(Result):
    tags: List[str] = field(default_factory=list)


@dataclass
class PackageResult(Result):
    title: str = ""
    titles: List[str] = field(default_factory=list)
    description: str = ""
    tags: List[str] = field(default_factory=list)
    hashtags: List[str] = field(default_factory=list)
    sources: Dict[str, str] = field(default_factory=dict)  # "titles"/"description"/"tags" -> "ai" or "fallback"
    thumb_headline: str = ""     # only when package(..., thumbnail=True): 2-4 words, ALL CAPS, max 20 characters
    thumb_scene: str = ""        # only when package(..., thumbnail=True): one sentence describing a background picture


def parse_json(text: Any) -> Optional[Any]:
    """Get a JSON object or list out of an AI answer (fences and chatter around it are fine). None if there is none."""
    if isinstance(text, (dict, list)):
        return text
    s = str(text or "").strip()
    if not s:
        return None
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", s).strip()
    try:
        return json.loads(s)
    except ValueError:
        pass
    for open_c, close_c in (("{", "}"), ("[", "]")):
        a, b = s.find(open_c), s.rfind(close_c)
        if 0 <= a < b:
            try:
                return json.loads(s[a:b + 1])
            except ValueError:
                continue
    return None


def _credit_list(credits, facts) -> List[Dict]:
    out: List[Dict] = []
    src = credits if credits is not None else facts.get("credits")
    if src is None:
        c = facts.get("creator")
        src = [{"creator": x} for x in (c if isinstance(c, (list, tuple)) else [c]) if x]
    for c in src or []:
        if isinstance(c, str):
            c = {"creator": c}
        if isinstance(c, dict):
            out.append(c)
    return out


def format_credits(credits: List[Dict], language: str = "en") -> str:
    """Credit block for the source creators: name, platform, original video, channel link, licence."""
    tx = FB.text_for(language)
    lines: List[str] = []
    seen = set()
    for c in credits or []:
        key = (c.get("creator"), c.get("video_url"))
        if key in seen:
            continue
        seen.add(key)
        head = "- " + str(c.get("creator") or tx["creator"])
        if c.get("platform"):
            head += " (%s)" % str(c["platform"]).title()
        if c.get("title"):
            head += ' - "%s"' % R.clean_text(c["title"])
        lines.append(head)
        if c.get("channel_url"):
            lines.append("   %s: %s" % (tx["channel"], c["channel_url"]))
        if c.get("video_url"):
            lines.append("   %s: %s" % (tx["original"], c["video_url"]))
        if str(c.get("license") or "").lower() in ("cc-by", "cc by"):
            lines.append("   " + tx["license"])
    return "\n".join(lines)


class TitleWriter:
    """llm is any function: llm(prompt, *, system=None, images=None, json=False, max_tokens=None, temperature=None) -> str.
    With llm=None the writer works from the built-in rules alone."""

    def __init__(self, llm: Optional[Callable[..., str]] = None, max_tokens: int = 1500, temperature: float = 0.8,
                 examples: Optional[List[str]] = None):
        self.llm = llm
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.examples = list(examples or [])

    # ------------------------------------------------------------------ public
    def titles(self, facts: Dict, n: int = 5, style: Optional[str] = None) -> TitlesResult:
        facts = self._facts(facts)
        res = TitlesResult()
        data = self._ask(facts, ["titles"], res, n=n, style=style)
        got = self._take_titles(data, facts, n, res)
        self._finish_titles(got, facts, n, style, res)
        return res

    def description(self, facts: Dict, credits: Optional[List] = None, tags: Optional[List[str]] = None) -> DescriptionResult:
        facts = self._facts(facts)
        res = DescriptionResult()
        data = self._ask(facts, ["description"], res)
        hook, about, question = self._take_desc(data, facts, res)
        self._build_desc(facts, credits, tags, hook, about, question, res)
        return res

    def tags(self, facts: Dict) -> TagsResult:
        facts = self._facts(facts)
        res = TagsResult()
        data = self._ask(facts, ["tags"], res)
        self._finish_tags(self._take_tags(data, facts, res), facts, res)
        return res

    def package(self, facts: Dict, credits: Optional[List] = None, n: int = 5, style: Optional[str] = None, thumbnail: bool = False) -> PackageResult:
        """Title(s), description and tags from ONE AI call, each part checked on its own.
        thumbnail=True also asks, in the same call, for a thumbnail headline and a one-sentence background scene."""
        facts = self._facts(facts)
        res = PackageResult()
        data = self._ask(facts, ["titles", "description", "tags"] + (["thumbnail"] if thumbnail else []), res, n=n, style=style)
        tt = TitlesResult()
        got = self._take_titles(data, facts, n, tt)
        self._finish_titles(got, facts, n, style, tt)
        tg = TagsResult()
        self._finish_tags(self._take_tags(data, facts, tg), facts, tg)
        dd = DescriptionResult()
        hook, about, question = self._take_desc(data, facts, dd)
        self._build_desc(facts, credits, tg.tags, hook, about, question, dd)
        res.titles, res.title, res.tags, res.description = tt.titles, tt.best, tg.tags, dd.text
        res.hashtags = R.hashtags_from(self._hashtag_source(facts, tg.tags), 3)
        for name, part in (("titles", tt), ("description", dd), ("tags", tg)):
            res.sources[name] = "ai" if part.used_ai else "fallback"
            res.notes += ["%s: %s" % (name, x) for x in part.notes]
        res.used_ai = tt.used_ai or dd.used_ai or tg.used_ai
        res.fallback = tt.fallback or dd.fallback or tg.fallback
        if thumbnail:
            res.thumb_headline, res.thumb_scene = self._take_thumb(data, facts, res)
        return res

    def _take_thumb(self, data, facts: Dict, res: Result):
        """The thumbnail words from the AI, checked; empty strings when the AI gave nothing usable (the caller builds its own)."""
        d = data if isinstance(data, dict) else {}
        lang = facts["language"]
        head = " ".join(R.clean_text(d.get("thumb_headline")).split()).upper()
        if head and (len(head) > 24 or len(head.split()) > 5 or R.banned_in(head, lang) or "#" in head):
            res.notes.append("thumbnail headline rejected")
            head = ""
        scene = R.clean_text(d.get("thumb_scene"))
        if scene and (len(scene) > 220 or re.search(r"https?://|www\.|@", scene) or R.banned_in(scene, lang)):
            res.notes.append("thumbnail scene rejected")
            scene = ""
        return head, scene

    # ------------------------------------------------------------------ facts
    @staticmethod
    def _facts(facts: Dict) -> Dict:
        if not isinstance(facts, dict):
            raise TypeError("facts must be a dict")
        f = dict(facts)
        f["language"] = R.lang_code(f.get("language"))
        return f

    # ------------------------------------------------------------------ the AI call
    def _prompt(self, facts: Dict, parts: List[str], n: int, style: Optional[str]) -> str:
        lang = R.lang_name(facts["language"])
        topic = FB.topic_of(facts)
        group = FB.kind_group(style or facts.get("kind"))
        creator = facts.get("creator")
        names = ", ".join(creator) if isinstance(creator, (list, tuple)) else (creator or "")
        lines = ["You write YouTube metadata for ONE %s video about \"%s\". Write everything in %s." % (facts.get("kind") or "video", topic, lang),
                 "",
                 "FACTS (use only these; never invent events, names, numbers, quotes, leaks or dates):",
                 "- What happens: %s" % (facts.get("what_happens") or facts.get("summary") or "(not given: stay general)")]
        if names:
            lines.append("- Source creator: %s (viewers do not know the name: keep it out of the title; write about the person from the outside)" % names)
        if facts.get("keywords"):
            kw = facts["keywords"]
            lines.append("- Keywords: %s" % (", ".join(kw) if isinstance(kw, (list, tuple)) else kw))
        lines.append("")
        keys = []
        if "titles" in parts:
            lines += ["TITLES: write %d different ones as objects {\"t\": title, \"style\": word, \"score\": 1-10 (honest click appeal)}." % max(n + 3, 6),
                      "- %s." % KIND_STYLE.get(group, KIND_STYLE["default"]),
                      "- 35 to 58 characters, never over 70. Put the main keyword (\"%s\") early." % topic,
                      "- Not allowed: %s, hashtags, more than one emoji, more than one ALL-CAPS word." % ", ".join(R.BANNED["en"][:12]),
                      "- Mix these styles: question, reaction (what the player did or said), stakes (what could go wrong), contrast (expected vs what happened), pov, wait (builds anticipation).",
                      "- Never claim anything that is not in the facts.",
                      "- Do not speak as the player (no I / my / we)." if names else "- Write in a natural voice.",
                      "Feel of good titles (copy the feel, never the words):"]
            lines += ["  - " + e for e in (self.examples + EXAMPLES)[:6]]
            lines.append("")
            keys.append("titles (array)")
        if "description" in parts:
            lines += ["DESCRIPTION:",
                      "- \"hook\": ONE sentence under %d characters that states the moment on its own." % R.HOOK_MAX,
                      "- \"about\": 35-90 words of plain speech: what happens, in order, with concrete details. No filler like \"in this video\" or \"worth watching\". No hashtags, no links.",
                      "- \"question\": ONE short question viewers can answer in a comment.", ""]
            keys += ["hook", "about", "question"]
        if "tags" in parts:
            lines += ["TAGS: \"tags\": 10-15 search phrases people type (no # sign, each under 30 characters, most important first).", ""]
            keys.append("tags (array)")
        if "thumbnail" in parts:
            lines += ["THUMBNAIL:",
                      "- \"thumb_headline\": 2-4 words, ALL CAPS, max 20 characters, an emotion or curiosity trigger that is NOT the same as the title (like NO WAY!, HE PANICKED, WAIT FOR IT).",
                      "- \"thumb_scene\": ONE sentence describing a vivid, colourful background picture that matches the moment (setting, action, mood, lighting). No text, no real people, no names.", ""]
            keys += ["thumb_headline", "thumb_scene"]
        lines.append("Return ONLY a JSON object with the keys: " + ", ".join(keys) + ".")
        return "\n".join(x for x in lines if x is not None and not (x == "" and False))

    def _ask(self, facts: Dict, parts: List[str], res: Result, n: int = 5, style: Optional[str] = None) -> Optional[Any]:
        if not (facts.get("topic") or facts.get("game") or facts.get("what_happens") or facts.get("summary")):
            res.notes.append("facts have no topic or story: the result is generic")
        if self.llm is None:
            res.notes.append("no AI given: built-in rules used")
            return None
        try:
            raw = self.llm(self._prompt(facts, parts, n, style), system="You are a careful YouTube editor. Answer with JSON only.",
                           json=True, max_tokens=self.max_tokens, temperature=self.temperature)
        except Exception as e:                                   # any AI failure means "use the fallback"
            res.notes.append("AI call failed (%s): built-in rules used" % type(e).__name__)
            return None
        data = parse_json(raw)
        if data is None:
            res.notes.append("AI answer was not JSON: built-in rules used")
        return data

    # ------------------------------------------------------------------ titles
    def _take_titles(self, data, facts: Dict, n: int, res: Result) -> List[Dict]:
        if data is None:
            return []
        items = data.get("titles") if isinstance(data, dict) else data
        if items is None and isinstance(data, dict) and data.get("title"):
            items = [data["title"]]
        if not isinstance(items, list):
            res.notes.append("AI answer had no list of titles")
            return []
        rows, seen = [], set()
        for it in items:
            if isinstance(it, str):
                it = {"t": it}
            if not isinstance(it, dict):
                continue
            raw = R.clean_title(it.get("t") or it.get("title"))
            if not raw:
                continue
            t = R.repair_title(raw) if len(raw) > R.TITLE_SOFT_MAX else raw
            if t != raw:
                res.notes.append("shortened a long title (%d characters)" % len(raw))
            score, hard, soft = R.check_title(t, facts, facts["language"])
            if hard:
                res.notes.append("dropped a title (%s): %s" % ("; ".join(hard), raw[:50]))
                continue
            if t.lower() in seen:
                continue
            seen.add(t.lower())
            try:
                ai = max(1.0, min(10.0, float(it.get("score")))) * 10
            except (TypeError, ValueError):
                ai = score
            rows.append({"t": t, "score": round(0.6 * score + 0.4 * ai), "src": "ai"})
        return rows

    def _finish_titles(self, rows: List[Dict], facts: Dict, n: int, style: Optional[str], res: TitlesResult) -> None:
        if rows:
            res.used_ai = True
        if len(rows) < n:                                        # top up with the built-in titles that pass the same checks
            have = {r["t"].lower() for r in rows}
            extra = []
            for t in FB.fallback_titles(facts, n * 2, style):
                if t.lower() in have:
                    continue
                score, hard, _ = R.check_title(t, facts, facts["language"])
                if not hard:
                    extra.append({"t": t, "score": score, "src": "fb"})
            if not extra and not rows:                           # even a hard-failing template must not leave the caller empty
                t = R.clean_title(FB.fallback_titles(facts, 1, style)[0])
                extra.append({"t": R.cut_at_word(t, R.TITLE_MAX), "score": 0, "src": "fb"})
            rows = rows + extra[: max(0, n - len(rows))] if rows else extra
            if extra:
                res.fallback = True
                res.notes.append("added built-in titles" if res.used_ai else "built-in titles used")
        rows.sort(key=lambda r: (-r["score"], r["src"] != "ai"))
        rows = rows[:n]
        res.titles = [r["t"] for r in rows]
        res.scores = [r["score"] for r in rows]

    # ------------------------------------------------------------------ description
    def _take_desc(self, data, facts: Dict, res: Result):
        if not isinstance(data, dict):
            return "", "", ""
        d = data.get("description") if isinstance(data.get("description"), dict) else data
        lang, third = facts["language"], bool(facts.get("third_person", bool(facts.get("creator"))))
        hook = R.clean_hook(d.get("hook") or d.get("short_hook") or "", lang, third)
        if d.get("hook") and not hook:
            res.notes.append("hook rejected (filler, banned word or speaks as the player)")
        about = R.clean_about(str(d.get("about") or ""), lang)
        if about and len(about.split()) < 8:
            res.notes.append("about text too short: dropped")
            about = ""
        if about and R.banned_in(about, lang):
            res.notes.append("about text had banned words: dropped")
            about = ""
        if len(about.split()) > 200:
            about = R.cut_at_word(about, 1000)
        if about and not hook:
            hook = R.cut_at_word(re.split(r"(?<=[.!?])\s+", about)[0], R.HOOK_MAX)
        question = R.clean_text(d.get("question"))
        if question and (len(question) > 140 or R.banned_in(question, lang)):
            res.notes.append("question rejected")
            question = ""
        return hook, about, question

    def _build_desc(self, facts: Dict, credits, tags, hook: str, about: str, question: str, res: DescriptionResult) -> None:
        tx = FB.text_for(facts["language"])
        ai_parts = bool(hook or about or question)
        if ai_parts:
            res.used_ai = True
        if not hook:
            hook = FB.fallback_hook(facts); res.fallback = True
        if not about:
            about = FB.fallback_about(facts)
            if about and about.strip() == hook.strip():
                about = ""
            res.fallback = res.fallback or bool(about)
        if not question:
            question = tx["question"]; res.fallback = True
        topic = FB.topic_of(facts)
        sub = facts.get("call_to_action")
        sub = tx["subscribe"].format(t=topic) if sub is None else str(sub)
        chapters = "\n".join(str(c) for c in facts.get("chapters") or [])
        credit_text = format_credits(_credit_list(credits, facts), facts["language"])
        disclaimer = str(facts.get("disclaimer") or "").strip()
        hashes = R.hashtags_from(self._hashtag_source(facts, tags), 3)
        if FB.kind_group(facts.get("kind")) == "short" and "#shorts" not in [h.lower() for h in hashes]:
            hashes.append("#Shorts")
        hashes = hashes[:R.HASHTAGS_MAX]

        def build(about_text: str, with_chapters=True, with_disclaimer=True) -> str:
            blocks = [hook, about_text, question, sub]
            if with_chapters and chapters:
                blocks.append(tx["chapters"] + "\n" + chapters)
            if credit_text:
                blocks.append(tx["credits"] + "\n" + credit_text)
            if with_disclaimer and disclaimer:
                blocks.append(disclaimer)
            if hashes:
                blocks.append(" ".join(hashes))
            return R.clean_text_keep_lines("\n\n".join(b for b in blocks if b))

        text = build(about)
        notes = False
        while len(text) > R.DESCRIPTION_MAX and about:
            about = R.cut_at_word(about, int(len(about) * 0.7)) if len(about) > 120 else ""
            text = build(about); notes = True
        if len(text) > R.DESCRIPTION_MAX:
            text = build(about, with_chapters=False); notes = True
        if len(text) > R.DESCRIPTION_MAX:
            text = build(about, with_chapters=False, with_disclaimer=False); notes = True
        if len(text) > R.DESCRIPTION_MAX:
            text = text[:R.DESCRIPTION_MAX]; notes = True
        if notes:
            res.notes.append("description shortened to fit %d characters" % R.DESCRIPTION_MAX)
        if res.fallback and not res.used_ai:
            res.notes.append("built-in description used")
        res.text, res.hook = text, hook

    # ------------------------------------------------------------------ tags
    @staticmethod
    def _hashtag_source(facts: Dict, tags) -> List[str]:
        return list(facts.get("hashtags") or []) + list(tags or [])

    def _take_tags(self, data, facts: Dict, res: Result) -> List[str]:
        if not isinstance(data, dict):
            return []
        raw = data.get("tags")
        if not isinstance(raw, (list, str)):
            return []
        tags = R.clean_tags(raw)
        if tags and (facts.get("topic") or facts.get("game")):
            tags = R.clean_tags(tags, first=[FB.topic_of(facts)])
        bad = [t for t in tags if R.banned_in(t, facts["language"])]
        if bad:
            tags = [t for t in tags if t not in bad]
            res.notes.append("removed tags with banned words")
        return tags

    def _finish_tags(self, tags: List[str], facts: Dict, res: TagsResult) -> None:
        if tags:
            res.used_ai = True
        if len(tags) < 5:                                        # too few: add the built-in ones
            tags = R.clean_tags(FB.fallback_tags(facts), first=tags)
            res.fallback = True
            res.notes.append("added built-in tags" if res.used_ai else "built-in tags used")
        if R.tags_length(tags) > R.TAGS_MAX_CHARS:
            tags = R.clean_tags(tags)
        res.tags = tags
