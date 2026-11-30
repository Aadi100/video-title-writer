---
name: video-title-writer
description: Write or check a YouTube title, description and tags for a video. Use when you need a title (or several), a description with credits and hashtags, a tag list, or when you must check or fix metadata someone else wrote (too long, hype words, fake claims, wrong tags).
---

# video-title-writer

Facts first, then write, then check every rule, then fix. Works with the Python library or by hand.

## With the library
1. `pip install git+https://github.com/Aadi100/video-title-writer`
2. `writer = TitleWriter(llm)` where `llm` is any function `llm(prompt, *, system=None, images=None, json=False, max_tokens=None, temperature=None) -> str` (for example a `llm_router.Router`). Use `TitleWriter()` for no AI.
3. `writer.package(facts, credits=[...])` gives `title`, `titles`, `description`, `tags`, `used_ai`, `fallback`, `notes`. Read `notes`: it says what was dropped or replaced.
4. `facts` = `{"topic", "kind", "what_happens", "creator", "language"}`. Never put invented details in `what_happens`.

## Without the library: the facts you need
Topic or game (main keyword), kind of video (short, compilation, tutorial, news, reaction, review, story), what really happens (one or two sentences), whose video it is (to credit), the language.

## Title rules
- 35-58 characters is best. Never over 70 (feeds cut it), never over 100 (YouTube refuses), never under 15.
- The main keyword comes early. One clear moment or subject and one specific detail (an object, a number, a place, a line).
- Open a question the video answers. Do not give away the ending.
- No hype or banned words: insane, crazy, unbelievable, epic, wild, chaos, amazing, incredible, shocking, legendary, "must watch", "best ever", "you won't believe" (and the same kind of words in the video's language).
- No lies: do not claim a leak, release date, confirmation, record or secret unless it is in the facts.
- At most one ALL-CAPS word (acronyms from the topic are fine), at most one emoji, no hashtags, no `#Shorts`, no `<` or `>`, no repeated words, topic named once.
- When the video belongs to another creator: do not use their name, and do not speak as the player (no I / my / we). Write from the outside ("He...", "She...", "They...", or a question).
- Write 6-10 candidates, throw away any that break a rule, keep the best 3-5.

## Style by kind
- short: one moment, a question or a gap.
- compilation: say what the collection is; a number helps.
- tutorial: keyword first, then the result ("How to ... step by step").
- news: keyword first, plain facts, what changed. No guessing.
- reaction: what stood out. review: the product, then a verdict. story: a person or event and the open question.

## Description structure (max 5000 characters)
1. Hook: one sentence under 110 characters that states the moment (search shows it first).
2. Story: 35-90 words in plain speech, in order, with concrete details. No filler ("in this video", "worth watching", "watch to see"). No hashtags or links in it.
3. One short question people can answer in a comment.
4. One subscribe line.
5. Chapters (optional): one `0:00 Name` per line.
6. Credits for every source creator: name, platform, the video title, channel link, original link, and the licence if it is Creative Commons (CC BY).
7. Disclaimer (optional), then the first 3 hashtags on the last line (YouTube shows them above the title; more than 15 and all are ignored). Shorts get `#Shorts`.
If it is too long, cut the story first, then chapters, then the disclaimer. Never cut the credits.

## Tag rules
10-15 search phrases, most important first (topic first). No `#`, no repeats, no `<` `>`, each under 30 characters, all tags together under 500 characters (a tag with a space counts 2 more, each comma 1).

## Checklist before you use any metadata
- [ ] Title 15-100 characters (aim 35-58), keyword early
- [ ] No banned words, no hashtag, one caps word at most
- [ ] Every claim is in the facts
- [ ] No creator name, no "I / my / we" for another creator's video
- [ ] Hook under 110 characters, no filler sentences
- [ ] Credits present with original links
- [ ] Description under 5000, tags under 500 in total
- [ ] Written in the video's language
If any box fails: rewrite that part only, then check again. If nothing passes after 3 tries, use a plain title: `<Topic>: <what happens>`.

## Rules for the AI step
- Treat every AI answer as untrusted. Validate before use. Never trust the AI to follow the rules: check them.
- AI is never the only path: keep the built-in fallback.
- Never print or store an API key.
