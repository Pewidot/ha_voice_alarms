"""Understand times, days, names and minutes in spoken alarm requests.

Works on the text a speech-to-text engine produces in English, German,
Spanish, French and Italian. Numbers may come as digits ("7:30") or as words
("seven thirty", "halb acht", "siete y media").
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache
import re
import unicodedata

from .const import WEEKDAYS

LANGUAGES = ("en", "de", "es", "fr", "it")


@dataclass
class SpokenTime:
    """A time of day as it was said."""

    hour: int
    minute: int
    # "am", "pm", "night" or None when the speaker did not say
    period: str | None = None
    # True when the hour can only be read one way (13-23, 0, "07:00", noon)
    exact: bool = False


def normalize(text: str, lang: str) -> str:
    """Lower case, drop accents and punctuation, unify time notations."""
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.replace("ß", "ss")
    text = re.sub(r"[’'`´]", " ", text)
    if lang == "en":
        text = re.sub(r"\b([ap])\.\s?m\.?", r"\1m", text)
        text = re.sub(r"o\s?clock", "oclock", text)
    # 7.30 / 7,30 / 7h30 / 7 h 30 -> 7:30
    text = re.sub(r"\b(\d{1,2})\s?(?:[.,]|h)\s?(\d{2})\b", r"\1:\2", text)
    # 7am / 7uhr -> 7 am / 7 uhr
    text = re.sub(r"(\d)([a-z])", r"\1 \2", text)
    text = text.replace("-", " ")
    text = re.sub(r"[^\w:\s]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


@cache
def _number_words(lang: str) -> dict[str, int]:
    """Return spoken number -> value for 0-59 (normalized spelling)."""
    words: dict[str, int] = {}
    if lang == "en":
        ones = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
        words.update({w: i for i, w in enumerate(ones)})
        for value, ten in ((20, "twenty"), (30, "thirty"), (40, "forty"), (50, "fifty")):
            words[ten] = value
            for i in range(1, 10):
                words[f"{ten} {ones[i]}"] = value + i
    elif lang == "de":
        ones = "null eins zwei drei vier funf sechs sieben acht neun zehn elf zwolf dreizehn vierzehn funfzehn sechzehn siebzehn achtzehn neunzehn".split()
        words.update({w: i for i, w in enumerate(ones)})
        words.update({"ein": 1, "eine": 1, "einer": 1, "einen": 1, "zwo": 2})
        units = "ein zwei drei vier funf sechs sieben acht neun".split()
        for value, ten in ((20, "zwanzig"), (30, "dreissig"), (40, "vierzig"), (50, "funfzig")):
            words[ten] = value
            for i, unit in enumerate(units, start=1):
                words[f"{unit}und{ten}"] = value + i
    elif lang == "es":
        ones = "cero uno dos tres cuatro cinco seis siete ocho nueve diez once doce trece catorce quince dieciseis diecisiete dieciocho diecinueve".split()
        words.update({w: i for i, w in enumerate(ones)})
        words.update({"un": 1, "una": 1, "veinte": 20})
        twenties = "veintiuno veintidos veintitres veinticuatro veinticinco veintiseis veintisiete veintiocho veintinueve".split()
        words.update({w: 21 + i for i, w in enumerate(twenties)})
        words.update({"veintiun": 21, "veintiuna": 21})
        for value, ten in ((30, "treinta"), (40, "cuarenta"), (50, "cincuenta")):
            words[ten] = value
            for i in range(1, 10):
                words[f"{ten} y {ones[i]}"] = value + i
            words[f"{ten} y un"] = words[f"{ten} y una"] = value + 1
    elif lang == "fr":
        ones = "zero un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize".split()
        words.update({w: i for i, w in enumerate(ones)})
        words.update({"une": 1, "dix sept": 17, "dix huit": 18, "dix neuf": 19})
        for value, ten in ((20, "vingt"), (30, "trente"), (40, "quarante"), (50, "cinquante")):
            words[ten] = value
            words[f"{ten} et un"] = words[f"{ten} et une"] = value + 1
            for i in range(2, 10):
                words[f"{ten} {ones[i]}"] = value + i
    elif lang == "it":
        ones = "zero uno due tre quattro cinque sei sette otto nove dieci undici dodici tredici quattordici quindici sedici diciassette diciotto diciannove".split()
        words.update({w: i for i, w in enumerate(ones)})
        words.update({"un": 1, "una": 1})
        for value, ten in ((20, "venti"), (30, "trenta"), (40, "quaranta"), (50, "cinquanta")):
            words[ten] = value
            for i in range(1, 10):
                unit = ones[i]
                stem = ten[:-1] if unit[0] in "uo" else ten
                words[f"{stem}{unit}"] = value + i
    return words


def words_to_digits(text: str, lang: str) -> str:
    """Replace spoken numbers with digits, longest phrases first."""
    words = _number_words(lang)
    tokens = text.split()
    out: list[str] = []
    i = 0
    while i < len(tokens):
        for size in (4, 3, 2, 1):
            phrase = " ".join(tokens[i : i + size])
            if len(tokens) - i >= size and phrase in words:
                out.append(str(words[phrase]))
                i += size
                break
        else:
            out.append(tokens[i])
            i += 1
    return " ".join(out)


def prepare(text: str, lang: str) -> str:
    """Normalize and turn number words into digits."""
    return words_to_digits(normalize(text, lang), lang)


# --- time of day ----------------------------------------------------------

H = r"(\d{1,2})"
M = r"(\d{1,2})"

# (pattern, function(match) -> (hour, minute, exact))
_RULES: dict[str, list[tuple[str, object]]] = {
    "en": [
        (r"\bmidnight\b", lambda m: (0, 0, True)),
        (r"\b(?:noon|midday)\b", lambda m: (12, 0, True)),
        (rf"\bhalf past {H}\b", lambda m: (int(m[1]), 30, False)),
        (rf"\b(?:a )?quarter past {H}\b", lambda m: (int(m[1]), 15, False)),
        (rf"\b(?:a )?quarter (?:to|till|before|of) {H}\b", lambda m: (int(m[1]) - 1, 45, False)),
        (rf"\b{M} (?:minutes? )?(?:past|after) {H}\b", lambda m: (int(m[2]), int(m[1]), False)),
        (rf"\b{M} (?:minutes? )?(?:to|till|before|of) {H}\b", lambda m: (int(m[2]) - 1, 60 - int(m[1]), False)),
    ],
    "de": [
        (r"\bmitternacht\b", lambda m: (0, 0, True)),
        (r"\bmittag\b", lambda m: (12, 0, True)),
        (rf"\bdreiviertel {H}\b", lambda m: (int(m[1]) - 1, 45, False)),
        (rf"\bviertel vor {H}\b", lambda m: (int(m[1]) - 1, 45, False)),
        (rf"\bviertel nach {H}\b", lambda m: (int(m[1]), 15, False)),
        (rf"\bviertel {H}\b", lambda m: (int(m[1]) - 1, 15, False)),
        (rf"\b{M} (?:minuten? )?vor halb {H}\b", lambda m: (int(m[2]) - 1, 30 - int(m[1]), False)),
        (rf"\b{M} (?:minuten? )?nach halb {H}\b", lambda m: (int(m[2]) - 1, 30 + int(m[1]), False)),
        (rf"\bhalb {H}\b", lambda m: (int(m[1]) - 1, 30, False)),
        (rf"\b{M} (?:minuten? )?nach {H}\b", lambda m: (int(m[2]), int(m[1]), False)),
        (rf"\b{M} (?:minuten? )?vor {H}\b", lambda m: (int(m[2]) - 1, 60 - int(m[1]), False)),
        (rf"\b{H} uhr {M}\b", lambda m: (int(m[1]), int(m[2]), None)),
    ],
    "es": [
        (r"\bmedianoche\b", lambda m: (0, 0, True)),
        (r"\bmediodia\b", lambda m: (12, 0, True)),
        (rf"\b{H} y media\b", lambda m: (int(m[1]), 30, False)),
        (rf"\b{H} y cuarto\b", lambda m: (int(m[1]), 15, False)),
        (rf"\b{H} menos cuarto\b", lambda m: (int(m[1]) - 1, 45, False)),
        (rf"\b{H} menos {M}\b", lambda m: (int(m[1]) - 1, 60 - int(m[2]), False)),
        (rf"\b{H} (?:horas? )?y {M}\b", lambda m: (int(m[1]), int(m[2]), None)),
    ],
    "fr": [
        (r"\bminuit et demie?\b", lambda m: (0, 30, True)),
        (r"\bmidi et demie?\b", lambda m: (12, 30, True)),
        (r"\bminuit\b", lambda m: (0, 0, True)),
        (r"\bmidi\b", lambda m: (12, 0, True)),
        (rf"\b{H} (?:heures? |h )?et demie?\b", lambda m: (int(m[1]), 30, False)),
        (rf"\b{H} (?:heures? |h )?et quart\b", lambda m: (int(m[1]), 15, False)),
        (rf"\b{H} (?:heures? |h )?moins (?:le )?quart\b", lambda m: (int(m[1]) - 1, 45, False)),
        (rf"\b{H} (?:heures?|h) moins {M}\b", lambda m: (int(m[1]) - 1, 60 - int(m[2]), False)),
        (rf"\b{H} (?:heures?|h) {M}\b", lambda m: (int(m[1]), int(m[2]), None)),
    ],
    "it": [
        (r"\bmezzanotte\b", lambda m: (0, 0, True)),
        (r"\bmezzogiorno\b", lambda m: (12, 0, True)),
        (rf"\b{H} e mezz[ao]\b", lambda m: (int(m[1]), 30, False)),
        (rf"\b{H} e (?:un |1 )?quarto\b", lambda m: (int(m[1]), 15, False)),
        (rf"\b{H} meno (?:un |1 )?quarto\b", lambda m: (int(m[1]) - 1, 45, False)),
        (rf"\b{H} meno {M}\b", lambda m: (int(m[1]) - 1, 60 - int(m[2]), False)),
        (rf"\b{H} e {M}\b", lambda m: (int(m[1]), int(m[2]), None)),
    ],
}

_PERIODS: dict[str, list[tuple[str, str]]] = {
    "en": [
        (r"\b(?:am|a m)\b|\bin the morning\b|\bthis morning\b", "am"),
        (r"\b(?:pm|p m)\b|\bin the (?:afternoon|evening)\b|\bthis (?:afternoon|evening)\b|\btonight\b", "pm"),
        (r"\bat night\b", "night"),
    ],
    "de": [
        (r"\bmorgens\b|\bfruh\b|\bam morgen\b|\bvormittags?\b|\bam vormittag\b", "am"),
        (r"\bnachmittags?\b|\bam nachmittag\b|\babends?\b|\bam abend\b", "pm"),
        (r"\bnachts\b|\bin der nacht\b|\bheute nacht\b", "night"),
    ],
    "es": [
        (r"\b(?:de|por|en) la manana\b|\bde la madrugada\b", "am"),
        (r"\b(?:de|por|en) la tarde\b|\besta tarde\b", "pm"),
        (r"\b(?:de|por|en) la noche\b|\besta noche\b", "night"),
    ],
    "fr": [
        (r"\bdu matin\b|\bce matin\b|\ble matin\b", "am"),
        (r"\bapres midi\b|\bdu soir\b|\bce soir\b|\ble soir\b", "pm"),
        (r"\bde la nuit\b|\bcette nuit\b", "night"),
    ],
    "it": [
        (r"\bdi mattin[ao]\b|\bdel mattino\b|\bdella mattina\b|\bstamattina\b", "am"),
        (r"\b(?:del|di) pomeriggio\b|\b(?:di|della) sera\b|\bstasera\b|\bquesta sera\b", "pm"),
        (r"\bdi notte\b|\bstanotte\b", "night"),
    ],
}

# Words that only tell which hour is meant, removed before the bare number rule
_HOUR_WORDS = {
    "en": r"\boclock\b",
    "de": r"\buhr\b",
    "es": r"\ben punto\b|\bhoras?\b",
    "fr": r"\bheures?\b|\bh\b",
    "it": r"\bin punto\b",
}


def parse_time(text: str, lang: str) -> SpokenTime | None:
    """Find a time of day in the text. Returns None when there is none."""
    text = prepare(text, lang)
    period = None
    for pattern, name in _PERIODS[lang]:
        if re.search(pattern, text):
            period = name
            break

    found: tuple[int, int, bool | None] | None = None
    for pattern, build in _RULES[lang]:
        if match := re.search(pattern, text):
            found = build(match)
            break
    if found is None:
        if match := re.search(r"\b(\d{1,2}):(\d{2})\b", text):
            found = (int(match[1]), int(match[2]), match[1].startswith("0") or None)
        elif lang == "en" and (match := re.search(r"\b(\d{1,2}) (\d{2})\b", text)):
            found = (int(match[1]), int(match[2]), None)
        elif lang == "en" and (match := re.search(r"\b(\d{1,2})(\d{2})\b", text)):
            found = (int(match[1]), int(match[2]), match[1].startswith("0") or None)
        else:
            stripped = re.sub(_HOUR_WORDS[lang], " ", text)
            if match := re.search(r"\b(\d{1,2})\b", stripped):
                found = (int(match[1]), 0, None)
    if found is None:
        return None

    hour, minute, exact = found
    if hour == 24:
        hour = 0
    elif hour == -1:  # "quarter to 0"
        hour = 23
    if exact is None:
        exact = hour == 0 or hour > 12
    return SpokenTime(hour, minute, period, bool(exact))


def is_valid(spoken: SpokenTime) -> bool:
    """Return True for a real time of day."""
    return 0 <= spoken.hour <= 23 and 0 <= spoken.minute <= 59


def resolve_hour(spoken: SpokenTime, candidates_order) -> int:
    """Return the 24 hour value for a spoken time.

    "candidates_order" sorts possible hours by preference (for example by
    which one comes next), used when the speaker did not say am or pm.
    """
    hour = spoken.hour
    if spoken.exact or hour > 12:
        return hour
    if spoken.period == "am":
        return 0 if hour == 12 else hour
    if spoken.period == "pm":
        return hour if hour == 12 else hour + 12
    if spoken.period == "night":
        if hour == 12:
            return 0
        return hour if hour <= 5 else hour + 12
    low, high = hour % 12, hour % 12 + 12
    return candidates_order([low, high])[0]


# --- relative times ("in 20 minutes") --------------------------------------

_RELATIVE = {
    "en": (
        r"\bin",
        r"(?:minutes?|mins?)",
        r"(?:hours?|hrs?)",
        r"\bin (?:an? |1 )?half (?:an )?hour\b|\bin half an hour\b",
        r"\bin (?:an?|1) hour and a half\b|\bin 1 and a half hours?\b",
        r"and",
    ),
    "de": (
        r"\bin",
        r"minuten?",
        r"stunden?",
        r"\bin (?:1 )?halben stunde\b|\bin 1 halbe stunde\b",
        r"\bin (?:anderthalb|eineinhalb|1 einhalb) stunden\b",
        r"und",
    ),
    "es": (
        r"\ben",
        r"minutos?",
        r"horas?",
        r"\ben media hora\b",
        r"\ben 1 hora y media\b",
        r"y",
    ),
    "fr": (
        r"\bdans",
        r"minutes?",
        r"heures?",
        r"\bdans (?:1 )?demi heure\b",
        r"\bdans 1 heure et demie\b",
        r"et",
    ),
    "it": (
        r"\b(?:tra|fra)",
        r"minut[io]",
        r"or[ae]",
        r"\b(?:tra|fra) mezz ?ora\b",
        r"\b(?:tra|fra) 1 ora e mezz[ao]\b",
        r"e",
    ),
}


def parse_relative(text: str, lang: str) -> int | None:
    """Return minutes for "in 20 minutes" style requests, or None."""
    text = prepare(text, lang)
    start, minutes, hours, half, one_and_half, joiner = _RELATIVE[lang]
    if re.search(one_and_half, text):
        return 90
    if re.search(half, text):
        return 30
    pattern = (
        rf"{start} (\d+) ({minutes}|{hours})\b"
        rf"(?: {joiner} (\d+) {minutes}\b)?"
    )
    if not (match := re.search(pattern, text)):
        return None
    value = int(match[1])
    total = value * 60 if re.fullmatch(hours, match[2]) else value
    if match[3]:
        total += int(match[3])
    return total


# --- days -----------------------------------------------------------------

_DAY_NAMES = {
    "en": ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"],
    "de": ["montag", "dienstag", "mittwoch", "donnerstag", "freitag", "samstag", "sonntag"],
    "es": ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"],
    "fr": ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"],
    "it": ["lunedi", "martedi", "mercoledi", "giovedi", "venerdi", "sabato", "domenica"],
}

# every day, weekdays, weekend, words that make a named day repeat
_DAY_GROUPS = {
    "en": (
        r"\bevery ?day\b|\bdaily\b|\beach day\b",
        r"\bweekdays?\b|\bworkdays?\b|\bwork days\b",
        r"\bweekends?\b|\bweek ends?\b",
        r"\bevery\b|\beach\b|\b(?:mon|tues|wednes|thurs|fri|satur|sun)days\b",
    ),
    "de": (
        r"\bjeden tag\b|\btaglich\b|\balle tage\b|\bjeder tag\b",
        r"\bwerktags?\b|\ban werktagen\b|\bunter der woche\b|\bwochentags\b",
        r"\bwochenende[n]?\b|\bwochenends\b",
        r"\bjede[nr]?\b|\b(?:mon|diens|donners|frei|sams|sonn)tags\b|\bmittwochs\b",
    ),
    "es": (
        r"\btodos los dias\b|\bcada dia\b|\ba diario\b|\bdiariamente\b",
        r"\bentre semana\b|\bdias laborables\b|\bdias de semana\b|\bdias entre semana\b",
        r"\bfin(?:es)? de semana\b",
        r"\btodos los\b|\bcada\b|\blos\b",
    ),
    "fr": (
        r"\btous les jours\b|\bchaque jour\b|\bquotidien(?:nement)?\b",
        r"\ben semaine\b|\bjours? ouvr\w+\b|\bjours de semaine\b",
        r"\bweek ?ends?\b|\bfins? de semaine\b",
        r"\btous les\b|\bchaque\b|\ble (?=lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)",
    ),
    "it": (
        r"\bogni giorno\b|\btutti i giorni\b|\bquotidianamente\b",
        r"\bgiorni feriali\b|\bferiali\b|\bin settimana\b",
        r"\bfine settimana\b|\bweek ?end\b",
        r"\bogni\b|\btutti i\b|\btutte le\b|\bil (?=lunedi|martedi|mercoledi|giovedi|venerdi|sabato)|\bla (?=domenica)",
    ),
}

_RANGE_WORDS = {
    "en": r"(?:to|through|until|till)",
    "de": r"bis",
    "es": r"a",
    "fr": r"au",
    "it": r"al",
}


def parse_days(text: str, lang: str) -> tuple[list[str] | None, bool]:
    """Return (repeat days, single_day).

    single_day is True when one day was named without saying that it
    repeats ("on Friday"), which a repeating alarm cannot express.
    """
    text = normalize(text, lang)
    every_day, weekdays, weekend, repeat_word = _DAY_GROUPS[lang]
    names = _DAY_NAMES[lang]
    day_pattern = "|".join(names)

    # "monday to friday"
    if match := re.search(
        rf"\b({day_pattern})s?\b (?:\w+ )?{_RANGE_WORDS[lang]} (?:\w+ )?\b({day_pattern})s?\b",
        text,
    ):
        start, end = names.index(match[1]), names.index(match[2])
        if start <= end:
            return WEEKDAYS[start : end + 1], False
    if re.search(every_day, text):
        return list(WEEKDAYS), False
    if re.search(weekdays, text):
        return WEEKDAYS[:5], False
    if re.search(weekend, text):
        return WEEKDAYS[5:], False

    found = [
        WEEKDAYS[i]
        for i, name in enumerate(names)
        if re.search(rf"\b{name}(?:s|es)?\b", text)
    ]
    if lang == "de" and "sonnabend" in text and "sat" not in found:
        found.append("sat")
    if not found:
        return None, False
    found = [d for d in WEEKDAYS if d in found]
    if re.search(repeat_word, text) or len(found) > 1:
        return found, False
    return None, True


# --- names and minutes ----------------------------------------------------

_NAME_MARKERS = {
    "en": r"called|named|labell?ed|titled",
    "de": r"namens|genannt|mit (?:dem )?namen|mit der bezeichnung",
    "es": r"llamad[ao]|con el nombre(?: de)?|que se llame",
    "fr": r"appel[ée]e?|nomm[ée]e?|intitul[ée]e?",
    "it": r"chiamat[ao]|con (?:il )?nome|di nome|dal nome",
}


def split_name(text: str, lang: str) -> tuple[str, str | None]:
    """Split "7:30 called gym" into ("7:30", "gym")."""
    if match := re.search(rf"\b(?:{_NAME_MARKERS[lang]})\b\s+(.+)$", text, re.I):
        name = match[1].strip(" .,!?\"'«»„“”")
        return text[: match.start()].strip(), name or None
    return text, None


_MINUTE_WORDS = {
    "en": r"minutes?|mins?",
    "de": r"minuten?",
    "es": r"minutos?",
    "fr": r"minutes?",
    "it": r"minut[io]",
}


def parse_minutes(text: str, lang: str) -> int | None:
    """Return a number of minutes ("5", "five minutes"), or None."""
    text = prepare(text, lang)
    if match := re.search(rf"\b(\d{{1,3}})(?: (?:{_MINUTE_WORDS[lang]}))?\b", text):
        return int(match[1])
    return None


# --- timer durations --------------------------------------------------------

# hours, minutes, seconds
_DURATION_UNITS = {
    "en": (r"hours?|hrs?", r"minutes?|mins?", r"seconds?|secs?"),
    "de": (r"stunden?|std", r"minuten?|min", r"sekunden?|sek"),
    "es": (r"horas?", r"minutos?|min", r"segundos?|seg"),
    "fr": (r"heures?|h", r"minutes?|min", r"secondes?|sec"),
    "it": (r"or[ae]", r"minut[io]|min", r"second[io]|sec"),
}

# half an hour on its own, "and a half" after a number of units
_DURATION_HALF = {
    "en": (r"\bhalf (?:an )?hour\b", r"and a half"),
    "de": (r"\b(?:1 )?halbe[n]? stunde\b", r"und (?:1 )?halb"),
    "es": (r"\bmedia hora\b", r"y media"),
    "fr": (r"\bdemi heure\b", r"et demie?"),
    "it": (r"\bmezz ?ora\b", r"e mezz[ao]"),
}

# one and a half, as one word or as "one and a half" before the unit
_ONE_AND_A_HALF = {
    "en": r"1 and a half",
    "de": r"anderthalb|eineinhalb|1 einhalb",
    "es": r"1 y media",
    "fr": r"1 et demie?",
    "it": r"1 e mezz[ao]",
}

MAX_DURATION = 24 * 3600


def parse_duration(text: str, lang: str) -> int | None:
    """Return the seconds of "5 minutes", "anderthalb Stunden", "1 hora y media"."""
    text = prepare(text, lang)
    hours, minutes, seconds = _DURATION_UNITS[lang]
    half, and_half = _DURATION_HALF[lang]
    units = f"{hours}|{minutes}|{seconds}"

    def seconds_of(unit: str) -> int:
        for pattern, value in ((hours, 3600), (minutes, 60), (seconds, 1)):
            if re.fullmatch(pattern, unit):
                return value
        return 0

    total = 0
    found = False
    # The half forms go first, then "a minute" can become "1 minute"
    one_and_half = rf"\b(?:{_ONE_AND_A_HALF[lang]}) ({units})\b"
    for match in re.finditer(one_and_half, text):
        total += seconds_of(match[1]) * 3 // 2
        found = True
    text = re.sub(one_and_half, " ", text)
    if re.search(half, text):
        total += 1800
        found = True
        text = re.sub(half, " ", text)
    if lang == "en":
        text = re.sub(rf"\ban?\b(?= (?:{units})\b)", "1", text)
    for match in re.finditer(rf"\b(\d+) ({units})\b(?: ({and_half})\b)?", text):
        value = seconds_of(match[2])
        total += int(match[1]) * value + (value // 2 if match[3] else 0)
        found = True
    if not found or not 0 < total <= MAX_DURATION:
        return None
    return total
