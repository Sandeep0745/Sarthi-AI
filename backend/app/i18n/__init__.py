"""Locale registry, Indic script normalisation and per-language lexicons.

One registry describes every supported language. Capability levels are deliberately conservative:
  none          not available
  fallback      works through another language (named in `fallback`)
  text_tested   automated tests with written text pass (tests/test_locales.py)
  voice_preview browser STT/TTS locale exists and is wired, but no fluent speaker has verified it
  verified      a fluent speaker completed the journey (only set from a recorded human check)
Strings for languages other than English and Hindi are drafts written for this prototype and await fluent review.
"""
from __future__ import annotations

# ---- registry ---------------------------------------------------------------
# block: first code point of a Unicode Indic block laid out in parallel with Devanagari (U+0900).
LOCALES: dict[str, dict] = {
    "en": {"name": "English", "native": "English", "bcp47": "en-IN", "script": "Latn", "block": None, "fallback": None, "ui": "en"},
    "hi": {"name": "Hindi", "native": "हिंदी", "bcp47": "hi-IN", "script": "Deva", "block": 0x0900, "fallback": None, "ui": "hi"},
    "pa": {"name": "Punjabi", "native": "ਪੰਜਾਬੀ", "bcp47": "pa-IN", "script": "Guru", "block": 0x0A00, "fallback": "hi", "ui": "hi"},
    "mr": {"name": "Marathi", "native": "मराठी", "bcp47": "mr-IN", "script": "Deva", "block": 0x0900, "fallback": "hi", "ui": "hi"},
    "bn": {"name": "Bengali", "native": "বাংলা", "bcp47": "bn-IN", "script": "Beng", "block": 0x0980, "fallback": "en", "ui": "en"},
    "gu": {"name": "Gujarati", "native": "ગુજરાતી", "bcp47": "gu-IN", "script": "Gujr", "block": 0x0A80, "fallback": "hi", "ui": "hi"},
    "ta": {"name": "Tamil", "native": "தமிழ்", "bcp47": "ta-IN", "script": "Taml", "block": 0x0B80, "fallback": "en", "ui": "en"},
    "te": {"name": "Telugu", "native": "తెలుగు", "bcp47": "te-IN", "script": "Telu", "block": 0x0C00, "fallback": "en", "ui": "en"},
    "kn": {"name": "Kannada", "native": "ಕನ್ನಡ", "bcp47": "kn-IN", "script": "Knda", "block": 0x0C80, "fallback": "en", "ui": "en"},
    "ml": {"name": "Malayalam", "native": "മലയാളം", "bcp47": "ml-IN", "script": "Mlym", "block": 0x0D00, "fallback": "en", "ui": "en"},
    "or": {"name": "Odia", "native": "ଓଡ଼ିଆ", "bcp47": "or-IN", "script": "Orya", "block": 0x0B00, "fallback": "en", "ui": "en"},
    "as": {"name": "Assamese", "native": "অসমীয়া", "bcp47": "as-IN", "script": "Beng", "block": 0x0980, "fallback": "en", "ui": "en"},
}
CODES = tuple(LOCALES)
INDIC_BLOCKS = sorted({v["block"] for v in LOCALES.values() if v["block"] and v["block"] != 0x0900})


def is_supported(code: str) -> bool:
    return code in LOCALES


# ---- script normalisation (matching only; never shown to the citizen) -------
_SPECIAL = {
    "ੰ": "ं",  # Gurmukhi tippi -> anusvara
    "ੱ": "",        # Gurmukhi addak (gemination) -> drop
    "ৰ": "र",  # Assamese ra -> र
    "ৱ": "व",  # Assamese wa -> व
    "ൺ": "ण", "ൻ": "न", "ർ": "र", "ൽ": "ल", "ൾ": "ळ",  # Malayalam chillu
}


def to_devanagari(text: str) -> str:
    """Map parallel Indic scripts onto Devanagari code points and native digits onto ASCII digits."""
    out = []
    for ch in text:
        cp = ord(ch)
        if ch in _SPECIAL:
            out.append(_SPECIAL[ch])
            continue
        for b in INDIC_BLOCKS:
            if b <= cp < b + 0x80:
                off = cp - b
                if 0x66 <= off <= 0x6F:  # native digits
                    out.append(chr(ord("0") + off - 0x66))
                else:
                    out.append(chr(0x0900 + off))
                break
        else:
            if 0x0966 <= cp <= 0x096F:
                out.append(chr(ord("0") + cp - 0x0966))
            else:
                out.append(ch)
    return "".join(out)


# ---- lexicons (native script; normalised on load) ---------------------------
# nums: word -> value; mult: word -> multiplier; neg: negators; rel: relative day offsets; upi / elec: category words
LEX: dict[str, dict] = {
    "pa": {"nums": {"ਇੱਕ": 1, "ਇਕ": 1, "ਦੋ": 2, "ਤਿੰਨ": 3, "ਚਾਰ": 4, "ਪੰਜ": 5, "ਛੇ": 6, "ਸੱਤ": 7, "ਅੱਠ": 8, "ਨੌਂ": 9, "ਨੌ": 9, "ਦਸ": 10,
                    "ਪੰਦਰਾਂ": 15, "ਵੀਹ": 20, "ਪੱਚੀ": 25, "ਤੀਹ": 30, "ਚਾਲੀ": 40, "ਪੰਜਾਹ": 50, "ਸੱਠ": 60, "ਸੱਤਰ": 70, "ਅੱਸੀ": 80, "ਨੱਬੇ": 90},
           "mult": {"ਸੌ": 100, "ਹਜ਼ਾਰ": 1000, "ਹਜਾਰ": 1000, "ਲੱਖ": 100000},
           "cur": ["ਰੁਪਏ", "ਰੁਪਈਏ", "ਰੁਪਿਆ", "ਰੁਪਇਆ"], "neg": ["ਨਹੀਂ", "ਨਹੀ", "ਨਾ"],
           "rel": {"ਕੱਲ੍ਹ": -1, "ਕੱਲ": -1, "ਕਲ": -1, "ਪਰਸੋਂ": -2, "ਅੱਜ": 0},
           "upi": ["ਪੇਮੈਂਟ", "ਭੁਗਤਾਨ", "ਕੱਟੇ", "ਕੱਟ", "ਯੂਪੀਆਈ", "ਫ਼ੋਨਪੇ", "ਫੋਨਪੇ"], "elec": ["ਬਿਜਲੀ", "ਬਿੱਲ", "ਮੀਟਰ"]},
    "mr": {"nums": {"एक": 1, "दोन": 2, "तीन": 3, "चार": 4, "पाच": 5, "सहा": 6, "सात": 7, "आठ": 8, "नऊ": 9, "दहा": 10, "पंधरा": 15,
                    "वीस": 20, "पंचवीस": 25, "तीस": 30, "चाळीस": 40, "पन्नास": 50},
           "mult": {"शंभर": 100, "हजार": 1000, "लाख": 100000}, "cur": ["रुपये", "रुपयांचे", "रुपयांचा"], "neg": ["नाही", "नको"],
           "rel": {"काल": -1, "परवा": -2, "आज": 0}, "upi": ["पेमेंट", "कापले", "कापले गेले", "यूपीआय"], "elec": ["वीज", "बिल", "मीटर"]},
    "bn": {"nums": {"এক": 1, "দুই": 2, "তিন": 3, "চার": 4, "পাঁচ": 5, "ছয়": 6, "সাত": 7, "আট": 8, "নয়": 9, "দশ": 10, "পনেরো": 15,
                    "কুড়ি": 20, "বিশ": 20, "পঁচিশ": 25, "ত্রিশ": 30, "চল্লিশ": 40, "পঞ্চাশ": 50},
           "mult": {"শো": 100, "একশো": 100, "হাজার": 1000, "লাখ": 100000}, "cur": ["টাকা", "রুপি"], "neg": ["না", "নয়", "নেই"],
           "rel": {"গতকাল": -1, "কাল": -1, "পরশু": -2, "আজ": 0}, "upi": ["পেমেন্ট", "কেটে", "কাটা", "ইউপিআই"], "elec": ["বিদ্যুৎ", "বিল", "মিটার"]},
    "as": {"nums": {"এক": 1, "দুই": 2, "তিনি": 3, "চাৰি": 4, "পাঁচ": 5, "ছয়": 6, "সাত": 7, "আঠ": 8, "ন": 9, "দহ": 10,
                    "বিছ": 20, "ত্ৰিছ": 30, "চল্লিছ": 40, "পঞ্চাছ": 50},
           "mult": {"শ": 100, "এশ": 100, "হাজাৰ": 1000, "লাখ": 100000}, "cur": ["টকা"], "neg": ["নহয়", "নাই", "নহয়"],
           "rel": {"কালি": -1, "পৰহি": -2, "আজি": 0}, "upi": ["পেমেণ্ট", "কাটিলে", "ইউপিআই"], "elec": ["বিদ্যুৎ", "বিল", "মিটাৰ"]},
    "gu": {"nums": {"એક": 1, "બે": 2, "ત્રણ": 3, "ચાર": 4, "પાંચ": 5, "છ": 6, "સાત": 7, "આઠ": 8, "નવ": 9, "દસ": 10, "પંદર": 15,
                    "વીસ": 20, "પચ્ચીસ": 25, "ત્રીસ": 30, "ચાલીસ": 40, "પચાસ": 50},
           "mult": {"સો": 100, "હજાર": 1000, "લાખ": 100000}, "cur": ["રૂપિયા", "રૂપિયાનું"], "neg": ["નહીં", "ના", "નથી"],
           "rel": {"ગઈકાલે": -1, "કાલે": -1, "પરમદિવસે": -2, "આજે": 0}, "upi": ["પેમેન્ટ", "કપાયા", "કપાઈ", "યુપીઆઈ"], "elec": ["વીજળી", "બિલ", "મીટર"]},
    "ta": {"nums": {"ஒன்று": 1, "இரண்டு": 2, "மூன்று": 3, "நான்கு": 4, "ஐந்து": 5, "ஆறு": 6, "ஏழு": 7, "எட்டு": 8, "ஒன்பது": 9, "பத்து": 10,
                    "இருபது": 20, "முப்பது": 30, "நாற்பது": 40, "ஐம்பது": 50,
                    "இரண்டாயிரம்": 2000, "மூவாயிரம்": 3000, "ஐந்தாயிரம்": 5000, "பத்தாயிரம்": 10000, "இருபதாயிரம்": 20000},
           "mult": {"நூறு": 100, "ஆயிரம்": 1000, "லட்சம்": 100000}, "cur": ["ரூபாய்", "ரூபாய்க்கு"], "neg": ["இல்லை", "அல்ல"],
           "rel": {"நேற்று": -1, "முந்தாநேற்று": -2, "இன்று": 0}, "upi": ["பேமெண்ட்", "பணம்", "கழிக்கப்பட்டது", "யுபிஐ"], "elec": ["மின்சாரம்", "மின்", "பில்", "மீட்டர்"]},
    "te": {"nums": {"ఒకటి": 1, "రెండు": 2, "మూడు": 3, "నాలుగు": 4, "ఐదు": 5, "ఆరు": 6, "ఏడు": 7, "ఎనిమిది": 8, "తొమ్మిది": 9, "పది": 10,
                    "ఇరవై": 20, "ముప్పై": 30, "నలభై": 40, "యాభై": 50},
           "mult": {"వంద": 100, "వందల": 100, "వెయ్యి": 1000, "వేలు": 1000, "వేల": 1000, "లక్ష": 100000}, "cur": ["రూపాయలు", "రూపాయల"],
           "neg": ["కాదు", "లేదు"], "rel": {"నిన్న": -1, "మొన్న": -2, "ఈరోజు": 0}, "upi": ["పేమెంట్", "కట్", "యూపీఐ", "డబ్బులు"], "elec": ["కరెంట్", "విద్యుత్", "బిల్లు", "మీటర్"]},
    "kn": {"nums": {"ಒಂದು": 1, "ಎರಡು": 2, "ಮೂರು": 3, "ನಾಲ್ಕು": 4, "ಐದು": 5, "ಆರು": 6, "ಏಳು": 7, "ಎಂಟು": 8, "ಒಂಬತ್ತು": 9, "ಹತ್ತು": 10,
                    "ಇಪ್ಪತ್ತು": 20, "ಮೂವತ್ತು": 30, "ನಲವತ್ತು": 40, "ಐವತ್ತು": 50},
           "mult": {"ನೂರು": 100, "ಸಾವಿರ": 1000, "ಲಕ್ಷ": 100000}, "cur": ["ರೂಪಾಯಿ", "ರೂಪಾಯಿಗಳು"], "neg": ["ಅಲ್ಲ", "ಇಲ್ಲ"],
           "rel": {"ನಿನ್ನೆ": -1, "ಮೊನ್ನೆ": -2, "ಇಂದು": 0}, "upi": ["ಪೇಮೆಂಟ್", "ಕಟ್", "ಯುಪಿಐ", "ಹಣ"], "elec": ["ವಿದ್ಯುತ್", "ಕರೆಂಟ್", "ಬಿಲ್", "ಮೀಟರ್"]},
    "ml": {"nums": {"ഒന്ന്": 1, "രണ്ട്": 2, "മൂന്ന്": 3, "നാല്": 4, "അഞ്ച്": 5, "ആറ്": 6, "ഏഴ്": 7, "എട്ട്": 8, "ഒൻപത്": 9, "പത്ത്": 10,
                    "ഇരുപത്": 20, "മുപ്പത്": 30, "നാൽപത്": 40, "അമ്പത്": 50,
                    "രണ്ടായിരം": 2000, "മൂവായിരം": 3000, "അയ്യായിരം": 5000, "പതിനായിരം": 10000, "ഇരുപതിനായിരം": 20000},
           "mult": {"നൂറ്": 100, "ആയിരം": 1000, "ലക്ഷം": 100000}, "cur": ["രൂപ", "രൂപയുടെ"], "neg": ["അല്ല", "ഇല്ല"],
           "rel": {"ഇന്നലെ": -1, "മിനിഞ്ഞാന്ന്": -2, "ഇന്ന്": 0}, "upi": ["പേയ്മെന്റ്", "പണം", "യുപിഐ"], "elec": ["വൈദ്യുതി", "കറന്റ്", "ബിൽ", "മീറ്റർ"]},
    "or": {"nums": {"ଏକ": 1, "ଦୁଇ": 2, "ତିନି": 3, "ଚାରି": 4, "ପାଞ୍ଚ": 5, "ଛଅ": 6, "ସାତ": 7, "ଆଠ": 8, "ନଅ": 9, "ଦଶ": 10,
                    "କୋଡ଼ିଏ": 20, "କୋଡିଏ": 20, "ତିରିଶ": 30, "ଚାଳିଶ": 40, "ପଚାଶ": 50},
           "mult": {"ଶହେ": 100, "ହଜାର": 1000, "ଲକ୍ଷ": 100000}, "cur": ["ଟଙ୍କା"], "neg": ["ନାହିଁ", "ନୁହେଁ", "ନୁହଁ"],
           "rel": {"ଗତକାଲି": -1, "କାଲି": -1, "ପଅରଦିନ": -2, "ଆଜି": 0}, "upi": ["ପେମେଣ୍ଟ", "କଟିଗଲା", "ୟୁପିଆଇ"], "elec": ["ବିଦ୍ୟୁତ", "ବିଲ", "ମିଟର"]},
}


def normalised_lexicon() -> dict[str, dict]:
    """Every lexicon key passed through to_devanagari, so matching works on normalised text."""
    out: dict[str, dict] = {"nums": {}, "mult": {}, "cur": set(), "neg": set(), "rel": {}, "upi": set(), "elec": set()}
    for lex in LEX.values():
        for k in ("nums", "mult", "rel"):
            for w, v in lex[k].items():
                out[k][to_devanagari(w)] = v
        for k in ("cur", "neg", "upi", "elec"):
            out[k].update(to_devanagari(w) for w in lex[k])
    return out


def en_base(lang: str) -> bool:
    """For strings with only English/Hindi versions: does this language fall back to English?"""
    return lang == "en" or LOCALES.get(lang, {}).get("fallback") == "en"


def regional(lang: str) -> bool:
    return lang not in ("en", "hi") and lang in LOCALES
