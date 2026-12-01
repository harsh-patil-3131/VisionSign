"""Text-to-Sign translation (VisionSign 2.0) and fingerspelling.

Pipeline for an English sentence:
  1. normalise: lower-case, expand contractions ("don't" -> "do not"), strip punctuation;
  2. greedy longest match (up to 4 words) against sign glosses and aliases, so "thank you" or
     "good morning" become one sign;
  3. light stemming for single words ("friends" -> "friend", "helping" -> "help");
  4. words ASL usually omits (articles, forms of "be", ...) are reported as skipped;
  5. any other word made of letters is fingerspelled letter by letter (A-Z);
  6. numbers and other symbols are reported as unsupported.
The result is an ASL gloss order that follows the English word order - it is NOT a grammatical
English-to-ASL translation (ASL grammar is listed as future work in the report).
"""
import re
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Sign, TranslationHistory
from app.services.vocabulary_service import favorite_ids, to_detail, to_item

MAX_INPUT_CHARS = 500
MAX_PHRASE_WORDS = 4
SKIP_WORDS = {"a", "an", "the", "is", "am", "are", "was", "were", "be", "been", "being", "to", "of", "do", "does", "did"}
CONTRACTIONS = [
    (r"\bcan't\b", "can not"), (r"\bwon't\b", "will not"), (r"n't\b", " not"), (r"'m\b", " am"),
    (r"'re\b", " are"), (r"'ll\b", " will"), (r"'ve\b", " have"), (r"'d\b", " would"), (r"'s\b", ""),
]


def normalize(text: str) -> list[str]:
    t = text.lower().replace("’", "'")
    for pattern, repl in CONTRACTIONS:
        t = re.sub(pattern, repl, t)
    t = re.sub(r"[^a-z0-9\s]", " ", t)
    return t.split()


@dataclass
class Lexicon:
    entries: dict[str, Sign] = field(default_factory=dict)  # "thank you" -> Sign
    letters: dict[str, Sign] = field(default_factory=dict)  # "a" -> LETTER-A

    @classmethod
    def load(cls, db: Session) -> "Lexicon":
        lex = cls()
        signs = db.scalars(select(Sign).options(selectinload(Sign.assets), selectinload(Sign.category)))
        for s in signs:
            if s.kind == "letter":
                lex.letters[s.gloss.strip().lower()] = s
                continue
            keys = {s.gloss.lower(), s.label.lower()} | {a for a in s.aliases.split("|") if a}
            for k in keys:
                k = " ".join(normalize(k))
                if k:
                    lex.entries.setdefault(k, s)
        return lex

    def lookup_word(self, word: str) -> Sign | None:
        if word in self.entries:
            return self.entries[word]
        for suffix, repl in (("ies", "y"), ("es", ""), ("s", ""), ("ing", ""), ("ing", "e"), ("ed", ""), ("ed", "e")):
            if word.endswith(suffix) and len(word) - len(suffix) >= 2:
                base = word[: -len(suffix)] + repl
                if base in self.entries:
                    return self.entries[base]
        return None


def fingerspell(lex: Lexicon, word: str, favs: set[int]) -> list[dict]:
    out = []
    for ch in word.upper():
        sign = lex.letters.get(ch.lower())
        out.append(
            {
                "char": ch,
                "sign": to_item(sign, favs).model_dump() if sign else None,
                "handshape": sign.handshape if sign else "",
                "how_to": sign.how_to if sign else "",
                "assets": [a.model_dump() for a in to_detail(sign).assets] if sign else [],
            }
        )
    return out


def text_to_sign(db: Session, user_id: int | None, text: str, save: bool = True, source: str = "translator") -> dict:
    text = text.strip()[:MAX_INPUT_CHARS]
    lex = Lexicon.load(db)
    favs = favorite_ids(db, user_id)
    words = normalize(text)
    tokens: list[dict] = []
    i = 0
    while i < len(words):
        match = None
        for n in range(min(MAX_PHRASE_WORDS, len(words) - i), 1, -1):  # multi-word phrases first
            key = " ".join(words[i : i + n])
            if key in lex.entries:
                match = (lex.entries[key], n)
                break
        if match is None:
            sign = lex.lookup_word(words[i])
            if sign is not None:
                match = (sign, 1)
        if match is not None:
            sign, n = match
            tokens.append({"type": "sign", "text": " ".join(words[i : i + n]), "sign": to_detail(sign, favs).model_dump()})
            i += n
            continue
        word = words[i]
        if word in SKIP_WORDS:
            tokens.append({"type": "skipped", "text": word, "reason": "usually omitted in ASL"})
        elif word.isalpha():
            tokens.append({"type": "fingerspell", "text": word, "letters": fingerspell(lex, word, favs)})
        else:
            tokens.append({"type": "unsupported", "text": word, "reason": "numbers and symbols are not supported yet"})
        i += 1

    gloss_parts = []
    for t in tokens:
        if t["type"] == "sign":
            gloss_parts.append(t["sign"]["label"])
        elif t["type"] == "fingerspell":
            gloss_parts.append("fs-" + t["text"].upper())
    coverage = {k: sum(1 for t in tokens if t["type"] == k) for k in ("sign", "fingerspell", "skipped", "unsupported")}
    result = {"input": text, "gloss": " ".join(gloss_parts), "tokens": tokens, "coverage": coverage}
    if save and user_id is not None and text:
        entry = TranslationHistory(
            user_id=user_id,
            direction="text_to_sign",
            input_text=text,
            output_text=result["gloss"],
            details={"coverage": coverage, "source": source},
        )
        db.add(entry)
        db.commit()
        result["history_id"] = entry.id
    return result


def fingerspell_text(db: Session, user_id: int | None, text: str) -> list[dict]:
    lex = Lexicon.load(db)
    favs = favorite_ids(db, user_id)
    letters = re.sub(r"[^a-zA-Z]", "", text)[:60]
    return fingerspell(lex, letters, favs)
