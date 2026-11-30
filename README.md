# video-title-writer

Write YouTube titles, descriptions and tags with any AI. Every AI answer is checked against plain rules and repaired or replaced.
If the AI is missing, down or answers badly, a built-in writer still gives a usable result and tells you so. No dependencies.

What it checks:
- **Title**: 15-100 characters (best 35-58, cut off after 70), no banned hype words, no claims that are not in your facts (fake leaks, dates), no hashtags, at most one ALL-CAPS word and one emoji, the creator's name and "I / my / we" kept out when you credit someone else, the main keyword early.
- **Description**: a one-sentence hook (max 110 characters), a short story part with filler sentences removed, one comment question, a subscribe line, the credit block for source creators (name, platform, channel, original link, licence), optional chapters and disclaimer, the first 3 hashtags. Never over 5000 characters; credits are the last thing cut.
- **Tags**: no `#`, no repeats, max 30 characters each, 500 characters in total (the way YouTube counts them).
- **Languages**: set `language` to `en`, `es`, `fr`, `de`, `pt` or `it` (or a name such as `"German"`). Other languages work with the AI; the built-in fallback then uses English words.

## Install

```
pip install git+https://github.com/Aadi100/video-title-writer
```

## Quick start

```python
from video_title_writer import TitleWriter

llm = ...   # any function llm(prompt, *, system=None, images=None, json=False, max_tokens=None, temperature=None) -> str
writer = TitleWriter(llm)                       # TitleWriter() with no llm uses the built-in rules only

facts = {
    "topic": "Street Racer",                    # game / subject: the main keyword
    "kind": "short",                            # short, compilation, tutorial, news, reaction, review, story ...
    "what_happens": "A driver reverses out of a dead end and still wins by a car length.",
    "creator": "SpeedyDan",                     # whose video it is (credited, never put in the title)
    "language": "en",
}
r = writer.package(facts, credits=[{"creator": "SpeedyDan", "platform": "youtube", "video_url": "https://example.com/v"}])
print(r.title, r.titles)          # best title and the other good ones
print(r.description)              # hook, story, question, credits, hashtags
print(r.tags)
print(r.used_ai, r.fallback, r.notes)   # what was AI, what was built-in, and why
```

Separate calls: `writer.titles(facts, n=5, style=None)`, `writer.description(facts, credits=None)`, `writer.tags(facts)`.
`package` uses one AI call for all three parts and checks each part on its own.

`facts` keys (all optional, but `topic` and `what_happens` make the result much better): `topic` (or `game`), `kind`, `what_happens`, `creator` (text or list), `language`, `keywords`, `hashtags`, `chapters` (list of lines), `disclaimer`, `call_to_action` (replaces the subscribe line), `third_person` (default true when a creator is given).
`credits` items: `creator`, `platform`, `title`, `channel_url`, `video_url`, `license` (`"cc-by"` adds the Creative Commons line).

Every result has `used_ai`, `fallback` and `notes` (for example `dropped a title (banned words: epic): ...`).

## Plug in any AI

With [llm-router](https://github.com/Aadi100/llm-router):

```python
from llm_router import Router, gemini, deepseek, anthropic
writer = TitleWriter(Router([deepseek(), gemini(), anthropic()]))     # keys come from environment variables
```

With a plain function around any SDK (the key is read from the environment by the SDK, never stored here):

```python
from anthropic import Anthropic
client = Anthropic()
def llm(prompt, *, system=None, images=None, json=False, max_tokens=None, temperature=None):
    r = client.messages.create(model="your-model", max_tokens=max_tokens or 1500, system=system or "",
                               messages=[{"role": "user", "content": prompt}], temperature=temperature or 0.8)
    return r.content[0].text
writer = TitleWriter(llm)
```

## Use the rules alone

`check_title(title, facts, language)` returns `(score, hard_problems, soft_problems)`; `clean_tags`, `repair_title`, `clean_hook`, `clean_about`, `format_credits` and `fallback_titles` can be used on their own.

## Use it as a Claude Code skill / agent

This repo is also a Claude Code plugin (`.claude-plugin/plugin.json`, `skills/`, `agents/`). For Cursor, Codex or Gemini CLI copy the text of
`skills/video-title-writer/SKILL.md` into their rules file: the rules and the checklist work without the library.

## Tests

```
pip install pytest
python -m pytest -q
```

Tests use a fake `llm` (good, bad, not-JSON, failing and no answers). No network, no keys.

## License

MIT
