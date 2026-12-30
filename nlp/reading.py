import re
import fugashi
import jaconv

tagger = fugashi.Tagger()


def to_reading(text: str) -> tuple[str, str]:
    """Returns (hiragana, romaji) using MeCab/UniDic context-aware parsing"""
    kana_parts: list[str] = []
    for word in tagger(text):
        # word.feature.kana gives the reading; fallback to surface for punctuation/unknowns
        reading = word.feature.kana or word.surface
        hira = jaconv.kata2hira(reading)

        # Merge into the previous token if it ends with small っ (sokuon)
        # so jaconv can double the next consonant instead of dropping っ
        if kana_parts and kana_parts[-1].endswith("っ"):
            kana_parts[-1] += hira
        else:
            kana_parts.append(hira)

    hiragana = " ".join(kana_parts)
    # Use kana2alphabet on the merged tokens (with optional punctuation cleanup)
    romaji = jaconv.kana2alphabet(hiragana)
    romaji = re.sub(r"\s+([、。！？「」])", r"\1", romaji)
    return hiragana, romaji
