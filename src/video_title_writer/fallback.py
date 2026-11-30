"""The no-AI path: a decent title, description and tags built from the facts alone."""
import re
from typing import Dict, List

from .rules import HOOK_MAX, clean_title, cut_at_word, lang_code, TITLE_BEST, TITLE_SOFT_MAX

KIND_GROUPS = {
    "short": "short", "shorts": "short", "clip": "short",
    "compilation": "compilation", "highlights": "compilation", "montage": "compilation",
    "tutorial": "tutorial", "guide": "tutorial", "howto": "tutorial", "how-to": "tutorial",
    "news": "news", "trailer": "news",
    "reaction": "reaction", "react": "reaction",
    "review": "review",
    "story": "story", "documentary": "story", "explainer": "story",
}


def kind_group(kind: str) -> str:
    return KIND_GROUPS.get((kind or "").strip().lower(), "default")


# {t} = topic. Written so they pass the rules (no banned words, no "I", no claims).
TITLES: Dict[str, Dict[str, List[str]]] = {
    "en": {
        "short": ["{t}: the moment that changed everything", "What happened next in {t} surprised everyone", "Watch what happens in {t} at the end", "Why did this happen in {t}?"],
        "compilation": ["The best moments in {t} this week", "{t} highlights you may have missed", "{t}: the moments people keep talking about", "Top moments in {t}, one after another"],
        "tutorial": ["{t}: how to do it step by step", "{t} guide for beginners", "How to get better at {t} fast", "{t} tips that save you time"],
        "news": ["{t}: everything we know so far", "{t} news explained in plain words", "What the latest {t} news means", "{t}: what changed and why it matters"],
        "reaction": ["Reacting to {t}: what stood out", "{t}: first reaction and thoughts", "Is {t} what people hoped for?"],
        "review": ["{t} review: is it worth your time?", "{t} honest review after real use", "{t}: the good and the bad"],
        "story": ["The story of {t}, told from the start", "{t}: how it all began", "What really happened with {t}?"],
        "default": ["{t}: the full story", "Everything to know about {t}", "{t}: what you should see first", "Why {t} is getting attention"],
    },
    "es": {
        "short": ["{t}: el momento que lo cambió todo", "Lo que pasó después en {t} sorprendió a todos", "¿Por qué pasó esto en {t}?"],
        "compilation": ["Los mejores momentos de {t} esta semana", "{t}: lo mejor que quizá te perdiste", "Momentos de {t}, uno tras otro"],
        "tutorial": ["{t}: cómo hacerlo paso a paso", "Guía de {t} para principiantes", "Cómo mejorar en {t} rápido"],
        "news": ["{t}: todo lo que sabemos hasta ahora", "Las noticias de {t} explicadas", "Qué significa lo último de {t}"],
        "reaction": ["Reaccionando a {t}: lo que destacó", "{t}: primera reacción y opinión"],
        "review": ["Reseña de {t}: ¿vale la pena?", "{t}: lo bueno y lo malo"],
        "story": ["La historia de {t}, desde el principio", "¿Qué pasó realmente con {t}?"],
        "default": ["{t}: la historia completa", "Todo lo que debes saber de {t}", "Por qué {t} llama la atención"],
    },
    "fr": {
        "short": ["{t} : le moment qui a tout changé", "Ce qui s'est passé ensuite dans {t} a surpris tout le monde", "Pourquoi cela est arrivé dans {t} ?"],
        "compilation": ["Les meilleurs moments de {t} cette semaine", "{t} : les moments que vous avez peut-être manqués", "Moments de {t}, l'un après l'autre"],
        "tutorial": ["{t} : comment faire, étape par étape", "Guide {t} pour débutants", "Comment progresser vite dans {t}"],
        "news": ["{t} : tout ce que nous savons pour l'instant", "Les actualités {t} expliquées", "Ce que changent les dernières infos sur {t}"],
        "reaction": ["Réaction à {t} : ce qui a marqué", "{t} : première réaction et avis"],
        "review": ["Test de {t} : est-ce que ça vaut le coup ?", "{t} : le bon et le mauvais"],
        "story": ["L'histoire de {t}, depuis le début", "Que s'est-il vraiment passé avec {t} ?"],
        "default": ["{t} : toute l'histoire", "Tout savoir sur {t}", "Pourquoi {t} attire l'attention"],
    },
    "de": {
        "short": ["{t}: der Moment, der alles änderte", "Was danach in {t} passierte, überraschte alle", "Warum geschah das in {t}?"],
        "compilation": ["Die besten Momente in {t} diese Woche", "{t}: Highlights, die du verpasst haben könntest", "{t}-Momente, einer nach dem anderen"],
        "tutorial": ["{t}: so geht es Schritt für Schritt", "{t}-Guide für Anfänger", "So wirst du schnell besser in {t}"],
        "news": ["{t}: alles, was wir bisher wissen", "{t}-News einfach erklärt", "Was die neuesten {t}-News bedeuten"],
        "reaction": ["Reaktion auf {t}: was auffiel", "{t}: erste Reaktion und Gedanken"],
        "review": ["{t} im Test: lohnt es sich?", "{t}: das Gute und das Schlechte"],
        "story": ["Die Geschichte von {t}, von Anfang an", "Was geschah wirklich bei {t}?"],
        "default": ["{t}: die ganze Geschichte", "Alles Wichtige zu {t}", "Warum {t} Aufmerksamkeit bekommt"],
    },
    "pt": {
        "short": ["{t}: o momento que mudou tudo", "O que aconteceu depois em {t} surpreendeu todos", "Por que isso aconteceu em {t}?"],
        "compilation": ["Os melhores momentos de {t} da semana", "{t}: destaques que você pode ter perdido", "Momentos de {t}, um após o outro"],
        "tutorial": ["{t}: como fazer passo a passo", "Guia de {t} para iniciantes", "Como melhorar rápido em {t}"],
        "news": ["{t}: tudo o que sabemos até agora", "Notícias de {t} explicadas", "O que significam as últimas notícias de {t}"],
        "reaction": ["Reagindo a {t}: o que chamou atenção", "{t}: primeira reação e opinião"],
        "review": ["Análise de {t}: vale a pena?", "{t}: o bom e o ruim"],
        "story": ["A história de {t}, desde o começo", "O que realmente aconteceu com {t}?"],
        "default": ["{t}: a história completa", "Tudo o que você precisa saber sobre {t}", "Por que {t} está chamando atenção"],
    },
    "it": {
        "short": ["{t}: il momento che ha cambiato tutto", "Cosa è successo dopo in {t} ha sorpreso tutti", "Perché è successo in {t}?"],
        "compilation": ["I migliori momenti di {t} della settimana", "{t}: i momenti che potresti aver perso", "Momenti di {t}, uno dopo l'altro"],
        "tutorial": ["{t}: come farlo passo dopo passo", "Guida a {t} per principianti", "Come migliorare in fretta in {t}"],
        "news": ["{t}: tutto quello che sappiamo finora", "Le notizie su {t} spiegate", "Cosa significano le ultime notizie su {t}"],
        "reaction": ["Reazione a {t}: cosa ha colpito", "{t}: prima reazione e opinione"],
        "review": ["Recensione di {t}: ne vale la pena?", "{t}: il bene e il male"],
        "story": ["La storia di {t}, dall'inizio", "Cosa è successo davvero con {t}?"],
        "default": ["{t}: la storia completa", "Tutto quello che devi sapere su {t}", "Perché {t} attira attenzione"],
    },
}

TEXT = {
    "en": {"question": "What do you think? Tell us in the comments.", "subscribe": "Subscribe for more {t}.",
           "credits": "CREDITS - please support the creators:", "chapters": "TIMESTAMPS:", "creator": "Featured creator",
           "license": "License: Creative Commons Attribution (CC BY), https://creativecommons.org/licenses/by/3.0/",
           "channel": "Channel", "original": "Original", "about": "A video about {t}.", "none": "this video"},
    "es": {"question": "¿Qué opinas? Cuéntanos en los comentarios.", "subscribe": "Suscríbete para ver más de {t}.",
           "credits": "CRÉDITOS - apoya a los creadores:", "chapters": "MARCAS DE TIEMPO:", "creator": "Creador destacado",
           "license": "Licencia: Creative Commons Atribución (CC BY), https://creativecommons.org/licenses/by/3.0/",
           "channel": "Canal", "original": "Original", "about": "Un video sobre {t}.", "none": "este video"},
    "fr": {"question": "Qu'en pensez-vous ? Dites-le en commentaire.", "subscribe": "Abonnez-vous pour plus de {t}.",
           "credits": "CRÉDITS - soutenez les créateurs :", "chapters": "CHAPITRES :", "creator": "Créateur présenté",
           "license": "Licence : Creative Commons Attribution (CC BY), https://creativecommons.org/licenses/by/3.0/",
           "channel": "Chaîne", "original": "Original", "about": "Une vidéo sur {t}.", "none": "cette vidéo"},
    "de": {"question": "Was denkst du? Schreib es in die Kommentare.", "subscribe": "Abonniere für mehr {t}.",
           "credits": "CREDITS - unterstütze die Creator:", "chapters": "KAPITEL:", "creator": "Gezeigter Creator",
           "license": "Lizenz: Creative Commons Namensnennung (CC BY), https://creativecommons.org/licenses/by/3.0/",
           "channel": "Kanal", "original": "Original", "about": "Ein Video über {t}.", "none": "dieses Video"},
    "pt": {"question": "O que você acha? Conte nos comentários.", "subscribe": "Inscreva-se para ver mais de {t}.",
           "credits": "CRÉDITOS - apoie os criadores:", "chapters": "MARCAÇÕES DE TEMPO:", "creator": "Criador em destaque",
           "license": "Licença: Creative Commons Atribuição (CC BY), https://creativecommons.org/licenses/by/3.0/",
           "channel": "Canal", "original": "Original", "about": "Um vídeo sobre {t}.", "none": "este vídeo"},
    "it": {"question": "Cosa ne pensi? Scrivilo nei commenti.", "subscribe": "Iscriviti per vedere altro su {t}.",
           "credits": "CREDITI - sostieni i creator:", "chapters": "CAPITOLI:", "creator": "Creator in evidenza",
           "license": "Licenza: Creative Commons Attribuzione (CC BY), https://creativecommons.org/licenses/by/3.0/",
           "channel": "Canale", "original": "Originale", "about": "Un video su {t}.", "none": "questo video"},
}

TAG_WORDS = {
    "en": ["gameplay", "highlights", "moments", "guide", "news", "review"],
    "es": ["gameplay", "mejores momentos", "guía", "noticias", "reseña"],
    "fr": ["gameplay", "meilleurs moments", "guide", "actualités", "test"],
    "de": ["gameplay", "highlights", "anleitung", "news", "test"],
    "pt": ["gameplay", "melhores momentos", "guia", "notícias", "análise"],
    "it": ["gameplay", "momenti migliori", "guida", "notizie", "recensione"],
}


def text_for(language: str) -> Dict[str, str]:
    return TEXT.get(lang_code(language), TEXT["en"])


def topic_of(facts: Dict) -> str:
    return str(facts.get("topic") or facts.get("game") or "").strip() or text_for(facts.get("language"))["none"]


def first_sentence(text: str, limit: int = HOOK_MAX) -> str:
    text = " ".join(str(text or "").split())
    if not text:
        return ""
    first = re.split(r"(?<=[.!?])\s+", text)[0].strip()
    return cut_at_word(first, limit)


def fallback_titles(facts: Dict, n: int = 5, style: str = None) -> List[str]:
    """Several plain titles from the topic, the kind of video and (if given) what happens. Not clever, but always usable."""
    code = lang_code(facts.get("language"))
    t = topic_of(facts)
    group = kind_group(style or facts.get("kind"))
    pool = TITLES.get(code, TITLES["en"])
    templates = list(pool.get(group, [])) + list(pool["default"])
    out: List[str] = []
    detail = first_sentence(facts.get("what_happens") or facts.get("summary"), 58).rstrip(".!")
    if len(detail) >= 20 and len(detail) <= TITLE_BEST[1]:
        out.append(clean_title(detail))                       # what really happens is the most specific title there is
    if detail and len(detail) > TITLE_BEST[1]:
        out.append(clean_title(cut_at_word(detail, TITLE_BEST[1])))
    for tpl in templates:
        title = clean_title(tpl.format(t=t))
        if len(title) > TITLE_SOFT_MAX:
            title = clean_title(cut_at_word(title, TITLE_SOFT_MAX))
        out.append(title)
    seen, uniq = set(), []
    for x in out:
        if x and x.lower() not in seen:
            seen.add(x.lower()); uniq.append(x)
    return uniq


def fallback_hook(facts: Dict) -> str:
    h = first_sentence(facts.get("what_happens") or facts.get("summary"))
    if h:
        return h
    return text_for(facts.get("language"))["about"].format(t=topic_of(facts))


def fallback_about(facts: Dict) -> str:
    body = " ".join(str(facts.get("what_happens") or facts.get("summary") or "").split())
    return body[:900] if body else ""


def fallback_tags(facts: Dict) -> List[str]:
    code = lang_code(facts.get("language"))
    t = topic_of(facts)
    out: List[str] = []
    if facts.get("topic") or facts.get("game"):
        out.append(t)
        out += ["%s %s" % (t, w) for w in TAG_WORDS.get(code, TAG_WORDS["en"])]
    kw = facts.get("keywords") or []
    if isinstance(kw, str):
        kw = kw.split(",")
    out += list(kw)
    out += list(facts.get("hashtags") or [])
    kind = str(facts.get("kind") or "").strip()
    if kind:
        out.append(kind)
    creator = facts.get("creator")
    for c in (creator if isinstance(creator, (list, tuple)) else [creator]):
        if c:
            out.append(str(c))
    return out
