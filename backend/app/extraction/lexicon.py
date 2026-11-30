"""Hindi / Hinglish / English number words, months, and category lexicons."""
from __future__ import annotations

_HI_DEV = ("एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह तेरह चौदह पंद्रह सोलह सत्रह अठारह उन्नीस बीस इक्कीस बाईस तेईस चौबीस पच्चीस "
           "छब्बीस सत्ताईस अट्ठाईस उनतीस तीस इकतीस बत्तीस तैंतीस चौंतीस पैंतीस छत्तीस सैंतीस अड़तीस उनतालीस चालीस इकतालीस बयालीस तैंतालीस "
           "चौवालीस पैंतालीस छियालीस सैंतालीस अड़तालीस उनचास पचास इक्यावन बावन तिरपन चौवन पचपन छप्पन सत्तावन अट्ठावन उनसठ साठ इकसठ बासठ "
           "तिरसठ चौंसठ पैंसठ छियासठ सड़सठ अड़सठ उनहत्तर सत्तर इकहत्तर बहत्तर तिहत्तर चौहत्तर पचहत्तर छिहत्तर सतहत्तर अठहत्तर उनासी अस्सी "
           "इक्यासी बयासी तिरासी चौरासी पचासी छियासी सत्तासी अट्ठासी नवासी नब्बे इक्यानवे बानवे तिरानवे चौरानवे पचानवे छियानवे सत्तानवे "
           "अट्ठानवे निन्यानवे").split()
NUM: dict[str, float] = {w: i + 1 for i, w in enumerate(_HI_DEV)}
NUM.update({"पांच": 5, "छः": 6, "छे": 6, "पन्द्रह": 15, "अठाईस": 28, "डेढ़": 1.5, "ढाई": 2.5, "आधा": 0.5, "शून्य": 0, "सौ": 100})
_ROMAN = {"ek": 1, "do": 2, "teen": 3, "char": 4, "paanch": 5, "panch": 5, "pach": 5, "chhe": 6, "chhah": 6, "cheh": 6, "saat": 7, "sat": 7,
          "aath": 8, "ath": 8, "nau": 9, "das": 10, "dus": 10, "gyarah": 11, "barah": 12, "terah": 13, "chaudah": 14, "pandrah": 15, "solah": 16,
          "satrah": 17, "atharah": 18, "unnis": 19, "bees": 20, "bis": 20, "ikkis": 21, "baees": 22, "tees": 30, "tis": 30, "chalis": 40,
          "pachchis": 25, "pachis": 25, "paintis": 35, "paitis": 35, "pachas": 50, "paccas": 50, "saath": 60, "sattar": 70, "assi": 80, "nabbe": 90,
          "pachattar": 75, "pachpan": 55, "dedh": 1.5, "der": 1.5, "dhai": 2.5, "adha": 0.5}
NUM.update(_ROMAN)
_EN = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
       "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
       "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}
NUM.update(_EN)
MULT = {"sau": 100, "सौ": 100, "hundred": 100, "hazar": 1000, "hazaar": 1000, "hajar": 1000, "hajaar": 1000, "हज़ार": 1000, "हजार": 1000,
        "thousand": 1000, "lakh": 100000, "lac": 100000, "lakhs": 100000, "लाख": 100000, "crore": 10_000_000, "करोड़": 10_000_000, "k": 1000}
NUM.pop("सौ", None)

MONTHS = {}
for i, names in enumerate([
    "january jan janwari जनवरी", "february feb farwari फरवरी", "march मार्च", "april apr अप्रैल", "मई may mai", "june jun जून",
    "july jul julai जुलाई", "august aug agast अगस्त", "september sept sep sitambar सितंबर सितम्बर", "october oct aktubar अक्टूबर",
    "november nov navambar नवंबर नवम्बर", "december dec disambar दिसंबर दिसम्बर"], 1):
    for n in names.split():
        MONTHS[n] = i
AMBIGUOUS_MONTHS = {"may", "mar", "mai", "sat"}

CURRENCY = {"₹", "rs", "rs.", "rupees", "rupee", "rupaye", "rupay", "rupiye", "रुपये", "रुपए", "रूपये", "रुपया", "inr", "रु", "रु."}
UPI_APPS = {"phonepe": "PhonePe", "फोनपे": "PhonePe", "फोन पे": "PhonePe", "phone pe": "PhonePe", "paytm": "Paytm", "पेटीएम": "Paytm",
            "gpay": "Google Pay", "google pay": "Google Pay", "गूगल पे": "Google Pay", "जीपे": "Google Pay", "bhim": "BHIM", "भीम": "BHIM",
            "amazon pay": "Amazon Pay", "cred": "CRED"}

ELEC = r"bijli|बिजली|electric|vidyut|विद्युत|meter|मीटर|consumer|उपभोक्ता|units|यूनिट|discom|light bill|बिजली का बिल"
UPI = r"upi|यूपीआई|phonepe|paytm|gpay|google pay|bhim|फोनपे|पेटीएम|payment|पेमेंट|भुगतान|transaction|ट्रांजैक्शन|debit|डेबिट|paise kat|पैसे कट|paisa kat|पैसा कट|kat gaya|कट गया|कट गए|kate|कटे|deducted|transfer|ट्रांसफर"
P2P = r"friend|dost|दोस्त|bhai|भाई|beta|बेटा|family|relative|रिश्तेदार|someone|kisi ko|किसी को|person|bheja|bheje|भेजा|भेजे|sent money|send money|papa|mummy|पापा|मम्मी|behen|बहन"
SHOP = r"merchant|dukan|दुकान|दुकानदार|shop|store|restaurant|petrol|pump|mart|kirana|किराना|ढाबा|dhaba|hotel|होटल|medical|मेडिकल|pharmacy|bazaar|बाज़ार|cafe|swiggy|zomato"


# ---- relative days and the regional-language lexicons (app/i18n), normalised to Devanagari ----------------
import re as _re  # noqa: E402

from app.i18n import normalised_lexicon as _nl  # noqa: E402

REL = {"kal": -1, "कल": -1, "yesterday": -1, "parso": -2, "परसों": -2, "parson": -2, "aaj": 0, "आज": 0, "today": 0}
_X = _nl()
NUM.update(_X["nums"])
MULT.update(_X["mult"])
CURRENCY |= _X["cur"]
REL.update(_X["rel"])
REGIONAL_NEG = _X["neg"]
UPI = UPI + "|" + "|".join(_re.escape(w) for w in sorted(_X["upi"], key=len, reverse=True))
ELEC = ELEC + "|" + "|".join(_re.escape(w) for w in sorted(_X["elec"], key=len, reverse=True))
