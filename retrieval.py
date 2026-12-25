"""Search bilingual records and return only cited passages."""

import json
import math
import os
import re
from collections import Counter
from pathlib import Path

raw = (Path(__file__).resolve().parent / "data" / "clean.jsonl").read_bytes()
docs = [json.loads(line) for line in raw.splitlines()]
if not docs or len({d["id"] for d in docs}) != len(docs):
    raise ValueError("Expected non-empty records with unique IDs")
neural = os.getenv("SEARCH_MODE", "lexical") == "hybrid"
if neural:
    from hybrid import similarities, selector

stop = set(
    "a in about the do that and of where was has were their to it are is i on for does what who can you me with which how my when many much mlops mena في عن من ما هو هي لي علي اي يا هل كم كام مين ايه ده دي عندكم فيه".split()
)


def tokens(text):
    text = text.lower().translate(str.maketrans("أإآى٠١٢٣٤٥٦٧٨٩", "اااي0123456789"))
    text = re.sub(r"[\u064b-\u065fـ]", "", text)
    words = re.findall(r"[a-z0-9]+|[ء-ي]+", text)
    if "mena" in words and all(
        w in stop or w in ("tell", "about", "يعني") for w in words
    ):
        return {"overview"}
    return {
        re.sub(r"^ال(?=.{3})", "", w) for w in words if w not in stop and len(w) > 1
    }


tags = [tokens(d["tags"]) for d in docs]
terms = [t | tokens(d["ar"] + " " + d["en"]) for t, d in zip(tags, docs)]
counts = Counter(w for row in terms for w in row)


def retrieve(question, lang):
    words = tokens(question)
    # Disambiguate roles, dates and ways to reach the community.
    normalized = question.lower().translate(str.maketrans("أإآى", "اااي"))
    if words & {"founded", "started", "established", "تاسس", "اتاسس", "اسس"}:
        if re.search(r"\b(who|مين|من)\b", normalized):
            words.add("founder")
        elif re.search(r"\b(when|year|امتي|متي|سنة|تاريخ)\b", normalized):
            words.update(["year", "تاريخ"])
    if words & {"اتواصل", "اكلمكم", "راسل", "email", "contact", "ايميل"}:
        words.add("contact")
    if words & {"channels", "قنوات", "وسائل", "منصات"}:
        words.update(["قنوات", "channels"])
    candidates = similarities(question) if neural else enumerate([1.0] * len(docs))
    ranked = []
    for i, similarity in candidates:
        d = docs[i]
        if d["status"] == "historical" and not words.intersection(tags[i]):
            continue
        common = words & terms[i]
        if words & {"cost", "fee", "price", "سعر", "بكام"} and not common & {
            "cost",
            "fee",
            "price",
            "سعر",
            "بكام",
        }:
            continue
        anchored = any(counts[w] <= 9 for w in common)
        # A place or generic price word alone cannot establish the subject.
        weak = {
            "price",
            "cost",
            "fee",
            "duration",
            "date",
            "time",
            "free",
            "schedule",
            "سعر",
            "مده",
            "مدة",
            "اسيوط",
            "assiut",
            "بكام",
            "مجاني",
            "فين",
            "امتي",
            "عدد",
            "وقت",
            "يوم",
            "days",
            "start",
            "help",
            "year",
            "سنة",
            "سنه",
            "قديم",
            "community",
            "name",
        }
        if not anchored or not common - weak or similarity < 0.71:
            continue
        weight = sum(
            math.log((len(docs) + 1) / (1 + counts[w])) * (1 if w in tags[i] else 0.45)
            for w in common
        )
        ranked.append((float(similarity) + 0.035 * weight, d))
    if not ranked:
        return None
    ranked.sort(key=lambda x: x[0], reverse=True)
    shortlist = [d for score, d in ranked[:3] if score >= ranked[0][0] - 0.045]
    return selector.choose(question, shortlist, lang) if neural else shortlist[0]


def answer(question):
    lang = "ar" if re.search("[ء-ي]", question) else "en"
    parts = re.split(
        r"[?؟;؛]+\s*|\s+(?:and|و)\s+(?=who |what |how |when |مين |ايه )",
        question,
        flags=re.I,
    )
    found = {}
    for part in [p for p in parts if p.strip()][:4]:
        doc = retrieve(part, lang)
        if doc:
            found[doc["id"]] = dict(
                text=doc[lang],
                section=doc["section"],
                pages=doc["pages"],
                id=doc["id"],
                evidence=doc["evidence"],
            )
        else:
            message = (
                "مش لاقي إجابة موثّقة في بيانات المجتمع. تواصل مع hello@mlopsmena.com."
                if lang == "ar"
                else "I don't know from the community records. Ask hello@mlopsmena.com."
            )
            found["unknown"] = dict(text=message, pages=[], section="", id="unknown")
    return dict(lang=lang, answers=list(found.values()))
