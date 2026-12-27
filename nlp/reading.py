import fugashi
import jaconv

tagger = fugashi.Tagger()


def to_reading(text: str) -> tuple[str, str]:
    """Returns (hiragana, romaji) using MeCab/UniDic context-aware parsing"""
    kana_parts = []
    for word in tagger(text):
        # word.feature.kana gives the reading; fallback to surface for punctuation/unknowns
        reading = word.feature.kana or word.surface
        kana_parts.append(reading)

    hiragana = jaconv.kata2hira(" ". join(kana_parts))
    romaji = jaconv.kana2alphabet(hiragana)
    return hiragana, romaji
