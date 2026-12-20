"""Fast Character 2-5 Gram + US Census Demographic-Prior Surname Origin Classifier.

Assigns every US Census surname to its actual ethnic/geographic country or region of origin
(never defaulting to "United States"), using:
1. Multinomial Naive Bayes over padded character 2-5 grams trained on 74 non-US national
   registries + curated South Asian origins + global phonetic/morphological seed lexicons.
2. Hard US Census demographic priors (pct_hispanic, pct_api, pct_aian, pct_white, pct_black).
3. Morphological suffix/prefix rules for unmistakable linguistic patterns.
4. Strict confidence threshold (< 0.35 -> "Origin Unknown").
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict

# Canonical origin classes -> human-readable origin name
ORIGIN_LABELS: dict[str, str] = {
    "ES": "Spain",
    "PT": "Portugal",
    "MX": "Mexico / Latin America",
    "IN": "India",
    "PK": "Pakistan",
    "BD": "Bangladesh",
    "CN": "China",
    "KR": "South Korea",
    "JP": "Japan",
    "VN": "Vietnam",
    "PH": "Philippines",
    "GB": "United Kingdom",
    "IE": "Ireland",
    "DE": "Germany",
    "FR": "France",
    "IT": "Italy",
    "PL": "Poland",
    "RU": "Russia",
    "UA": "Ukraine",
    "GR": "Greece",
    "NL": "Netherlands",
    "SE": "Sweden",
    "NO": "Norway",
    "DK": "Denmark",
    "FI": "Finland",
    "HU": "Hungary",
    "CZ": "Czech Republic",
    "RO": "Romania",
    "HR": "Croatia / Balkans",
    "TR": "Turkey",
    "AM": "Armenia",
    "GE": "Georgia",
    "LB": "Lebanon / Levant",
    "IR": "Iran",
    "IL": "Israel / Hebrew",
    "NG": "Nigeria / West Africa",
    "GH": "Ghana / West Africa",
    "ET": "Ethiopia / Horn of Africa",
    "IA": "Indigenous Americas",
    "XX": "Origin Unknown",
}

# Map auxiliary country codes from common-surnames-by-country.csv to canonical origin classes
COUNTRY_MERGE_MAP: dict[str, str] = {
    "AT": "DE",
    "CH": "DE",
    "BE": "FR",
    "LU": "FR",
    "AR": "ES",
    "CL": "ES",
    "CO": "ES",
    "CR": "ES",
    "CU": "ES",
    "DO": "ES",
    "GT": "ES",
    "PE": "ES",
    "PY": "ES",
    "SV": "ES",
    "BR": "PT",
    "BY": "RU",
    "BA": "HR",
    "ME": "HR",
    "MK": "HR",
    "RS": "HR",
    "SI": "HR",
    "AL": "HR",
    "XK": "HR",
    "BG": "RU",
    "SK": "CZ",
    "MD": "RO",
    "TW": "CN",
    "LK": "IN",
    "NP": "IN",
    "KH": "VN",
    "IS": "NO",
    "FO": "DK",
    "AU": "GB",
    "NZ": "GB",
    "CA": "GB",
    "EE": "FI",
    "LV": "PL",
    "LT": "PL",
    "AZ": "TR",
    "KZ": "RU",
}

HISPANIC_CLASSES = {"ES", "PT", "MX"}
API_CLASSES = {"IN", "PK", "BD", "CN", "KR", "JP", "VN", "PH"}
EUROPEAN_MENA_CLASSES = {
    "GB", "IE", "DE", "FR", "IT", "PL", "RU", "UA", "GR", "NL",
    "SE", "NO", "DK", "FI", "HU", "CZ", "RO", "HR", "ES", "PT",
    "TR", "AM", "GE", "LB", "IR", "IL",
}
AFRICAN_CLASSES = {"NG", "GH", "ET"}
AFRICAN_AND_DIASPORA_CLASSES = {"NG", "GH", "ET", "GB", "IE", "FR"}

# Curated seed surnames for classes underrepresented in common-surnames-by-country.csv
SEED_SURNAMES: dict[str, list[str]] = {
    "NG": [
        "okafor", "okonkwo", "okoro", "okeke", "okoye", "okoli", "okorie", "okpara",
        "nwosu", "nwachukwu", "nwankwo", "nnamdi", "chukwu", "chukwuma", "eze", "ezekiel",
        "adeyemi", "adebayo", "adeola", "adeleye", "adesina", "adewale", "adegoke", "adebiyi",
        "olawale", "oladipo", "olanrewaju", "olajide", "olusegun", "olufemi", "oluwaseun", "ogunleye",
        "ogundipe", "ogunbiyi", "balogun", "babatunde", "akinyemi", "akinola", "akinwale", "akindele",
        "oyedepo", "oyelade", "oyetunde", "onwuka", "onwuchekwa", "uzoma", "ugwu", "udoh",
        "ebong", "ekpo", "bassey", "effiong", "etuk", "ibekwe", "igwe", "ikpe", "ilori",
        "abubakar", "daniels", "suleiman", "lawal", "yusuf", "musa", "usman", "bello",
        "fashola", "falana", "ajayi", "alabi", "ayodele", "daramola", "folarin", "kalejaiye",
    ],
    "GH": [
        "mensah", "osei", "boateng", "owusu", "asante", "appiah", "amoah", "agyemang",
        "adjei", "opoku", "frimpong", "gyamfi", "kyei", "kwarteng", "boakye", "acheampong",
        "addo", "ankrah", "amponsah", "baffour", "dansoh", "duah", "kumi", "nkrumah",
        "nyarko", "quartey", "sarpong", "tetteh", "yeboah", "abrefa", "akufo", "antwi",
    ],
    "ET": [
        "tesfaye", "tadesse", "bekele", "kebede", "abebe", "getachew", "haile", "alemu",
        "mekonnen", "girma", "wolde", "gebre", "negash", "desta", "kassa", "ashenafi",
        "berhane", "gebremichael", "teshome", "mulugeta", "solomon", "yohannes", "dawit", "worku",
        "ayele", "belay", "chala", "demissie", "fisseha", "hagos", "kidane", "lemessa",
    ],
    "LB": [
        "haddad", "khoury", "mansour", "nassar", "farah", "saad", "salem", "karam",
        "chahine", "abou", "abdul", "alvarez", "elias", "fadel", "ghanem", "habib",
        "issa", "jaber", "khalil", "lahoud", "maaloof", "maalouf", "nader", "obeid",
        "rahme", "sarkis", "tabet", "wakim", "yazbeck", "zoghbi", "awad", "boulos",
        "daher", "eid", "fakhoury", "geagea", "harb", "ibrahim", "jemayel", "kanaan",
        "kassab", "moussa", "najjar", "rizk", "sabbagh", "saliba", "sleiman", "tannous",
    ],
    "IR": [
        "mohammadi", "hosseini", "ahmadi", "rezaei", "moradi", "karimi", "mousavi", "jafari",
        "sadeghi", "heydari", "ebrahimi", "ghasemi", "rahimi", "bagheri", "hashemi", "shirazi",
        "tehrani", "isfahani", "tabrizi", "khorasani", "farhadi", "rostami", "bahrami", "nouri",
        "kazemi", "amini", "zamani", "soltani", "taheri", "yazdani", "azizi", "parviz",
        "darvish", "esfandiari", "firooz", "golestan", "jamshidi", "kashani", "mahdavi", "nadiri",
    ],
    "PK": [
        "khan", "ahmed", "ali", "hussain", "shah", "malik", "iqbal", "butt",
        "chaudhry", "sheikh", "siddiqui", "qureshi", "mirza", "baig", "beg", "akhtar",
        "anwar", "arshad", "ashraf", "aslam", "awan", "azhar", "bhatti", "bilal",
        "cheema", "farooq", "gillani", "haider", "hamid", "hanif", "hashmi", "imran",
        "javed", "kamran", "khalid", "mahmood", "majeed", "masood", "mehmood", "memon",
        "nadeem", "naeem", "nasir", "nawaz", "niazi", "parvez", "rashid", "raza",
        "rehman", "rizvi", "saeed", "saleem", "salman", "sarwar", "shafi", "shahid",
        "sharif", "sohail", "tariq", "usmani", "waheed", "yousuf", "zafar", "zaidi", "zaman",
    ],
    "BD": [
        "rahman", "islam", "chowdhury", "ahmed", "hossain", "uddin", "alam", "begum",
        "akter", "miah", "sarkar", "mondal", "biswas", "das", "roy", "sen",
        "barua", "chakraborty", "dutta", "ghosh", "halder", "karim", "kabir", "khondoker",
        "mahmud", "majumdar", "mannan", "mazumdar", "mollah", "naha", "patwary", "prodhan",
        "quader", "rashid", "saha", "siddique", "sikder", "talukder", "tarafder", "zaman",
    ],
    "IN": [
        "patel", "sharma", "singh", "kumar", "gupta", "verma", "reddy", "rao",
        "nair", "menon", "iyer", "iyengar", "kulkarni", "deshmukh", "joshi", "bhatt",
        "trivedi", "pandya", "mehta", "shah", "desai", "parekh", "vora", "modi",
        "gandhi", "kapoor", "khanna", "malhotra", "bhatia", "arora", "chopra", "sethi",
        "agarwal", "aggarwal", "bansal", "goyal", "jain", "mittal", "singhal", "srivastava",
        "tiwari", "mishra", "pandey", "dubey", "shukla", "tripathi", "yadav", "thakur",
        "chauhan", "rajput", "rathore", "chatterjee", "mukherjee", "banerjee", "bhattacharya", "ganguly",
        "subramanian", "krishnan", "venkatesh", "ramachandran", "sundaram", "balasubramanian", "natarajan", "pillai",
        "hegde", "shetty", "kamath", "pai", "prabhu", "naik", "patil", "pawar", "shinde", "jadhav",
    ],
    "CN": [
        "wang", "li", "zhang", "liu", "chen", "yang", "huang", "zhao",
        "wu", "zhou", "xu", "sun", "ma", "zhu", "hu", "guo",
        "he", "lin", "gao", "luo", "zheng", "liang", "xie", "tang",
        "feng", "deng", "cao", "peng", "zeng", "xiao", "tian", "dong",
        "yuan", "pan", "yu", "jiang", "cai", "jia", "ding", "wei",
        "xue", "ye", "yan", "du", "dai", "xia", "zhong", "fang",
        "ren", "lu", "yao", "shen", "tan", "fan", "jin", "shi",
        "liao", "zou", "xiong", "meng", "qin", "qiu", "hou", "shao",
        "yin", "qian", "chang", "cheng", "chou", "hsieh", "hsu", "tsai",
        "tseng", "tung", "chuang", "chiang", "kuo", "wong", "chan", "cheung",
        "leung", "ho", "kwok", "lau", "ng", "tam", "yeung", "yuen",
    ],
    "KR": [
        "kim", "lee", "park", "choi", "jung", "kang", "cho", "yoon",
        "jang", "lim", "han", "oh", "seo", "shin", "kwon", "hwang",
        "ahn", "song", "jeon", "hong", "yoo", "moon", "bae", "baek",
        "heo", "nam", "shim", "noh", "ha", "kwak", "sung", "cha",
        "woo", "koo", "min", "jin", "ji", "um", "chae", "won",
        "chun", "byun", "ryu", "chung", "jeong", "choe", "suh", "yun",
        "hwangbo", "seong", "hyung", "kyung", "myung", "pyun", "sohn", "yi",
    ],
    "JP": [
        "sato", "suzuki", "takahashi", "tanaka", "watanabe", "ito", "yamamoto", "nakamura",
        "kobayashi", "kato", "yoshida", "yamada", "sasaki", "yamaguchi", "matsumoto", "inoue",
        "kimura", "hayashi", "shimizu", "yamazaki", "mori", "abe", "ikeda", "hashimoto",
        "yamashita", "ishikawa", "nakajima", "maeda", "fujita", "ogawa", "goto", "okada",
        "hasegawa", "murakami", "kondo", "ishii", "saito", "sakamoto", "endo", "aoki",
        "fujii", "nishimura", "fukuda", "ota", "miura", "fujiwara", "okamoto", "matsuda",
        "nakagawa", "nakano", "harada", "ono", "tamura", "takeuchi", "kaneko", "wada",
        "nakayama", "ishida", "ueda", "morita", "kojima", "shibata", "hara", "miyazaki",
        "sakai", "kudo", "yokoyama", "miyazawa", "uchida", "takagi", "ando", "taniguchi",
    ],
    "VN": [
        "nguyen", "tran", "le", "pham", "hoang", "huynh", "phan", "vu",
        "vo", "dang", "bui", "do", "ho", "ngo", "duong", "ly",
        "dinh", "doan", "truong", "trinh", "dao", "luong", "mai", "ta",
        "chau", "quach", "to", "ton", "tang", "thach", "la", "lam",
        "luu", "phung", "vuong", "cao", "chu", "ha", "kieu", "mac",
        "nghiem", "nhu", "nong", "quang", "thai", "tieu", "tong", "trieu",
    ],
    "PH": [
        "santos", "reyes", "cruz", "bautista", "ocampo", "garcia", "mendoza", "torres",
        "tomas", "andrada", "aquino", "ramos", "castillo", "rivera", "villanueva", "delacruz",
        "delos", "delrosario", "dizon", "soriano", "pascual", "tolentino", "mercado", "navarro",
        "aguilar", "salazar", "magbanua", "manalo", "magsaysay", "macapagal", "dimaculangan", "panganiban",
        "pangilinan", "evangelista", "concepcion", "deguzman", "deleon", "dejesus", "valdez", "padilla",
        "santiago", "corpuz", "alcantara", "marquez", "velasco", "enriquez", "buenaventura", "cabrera",
    ],
    "PL": [
        "nowak", "kowalski", "wisniewski", "wojcik", "kowalczyk", "kaminski", "lewandowski", "zielinski",
        "szymanski", "wozniak", "dabrowski", "kozlowski", "jankowski", "mazur", "kwiatkowski", "wojciechowski",
        "krawczyk", "kaczmarek", "piotrowski", "grabowski", "zajac", "pawlowski", "michalski", "krol",
        "wieczorek", "jablonski", "wrobel", "nowakowski", "majewski", "olszewski", "stepien", "malinowski",
        "jaworski", "adamczyk", "dudek", "nowicki", "pawlak", "gorski", "witkowski", "walczak",
    ],
    "IE": [
        "murphy", "kelly", "osullivan", "walsh", "obrien", "byrne", "ryan", "oconnor",
        "oneill", "oreilly", "doyle", "mccarthy", "gallagher", "doherty", "kennedy", "lynch",
        "murray", "quinn", "moore", "mclaughlin", "carroll", "connolly", "daly", "oconnell",
        "wilson", "dunne", "brennan", "burke", "collins", "campbell", "clarke", "johnston",
        "hughes", "farrell", "fitzgerald", "fitzpatrick", "flanagan", "kavanagh", "maher", "mcgrath",
    ],
    "GB": [
        "smith", "jones", "taylor", "brown", "williams", "wilson", "johnson", "davies",
        "robinson", "wright", "thompson", "evans", "walker", "white", "roberts", "green",
        "hall", "wood", "jackson", "clarke", "harris", "lewis", "martin", "thomas",
        "clark", "james", "king", "turner", "hill", "scott", "cooper", "morris",
        "ward", "moore", "watson", "parker", "bennett", "edwards", "collins", "stewart",
        "sanchez", "cook", "morgan", "bell", "bailey", "richardson", "cox", "howard",
        "brooks", "gray", "price", "hughes", "bennett", "foster", "sanders", "ross",
        "powell", "long", "patterson", "butler", "barnes", "fisher", "henderson", "coleman",
    ],
    "GR": [
        "papadopoulos", "vlachos", "angelopoulos", "nikolaidis", "georgiou", "petridis", "pappas", "dimitriou",
        "konstantinidis", "vasiliou", "papadakis", "oikonomou", "ioannidis", "christodoulou", "theodorou", "karagiannis",
        "markopoulos", "stavros", "giannakopoulos", "katsaros", "alexandrou", "panagiotopoulos", "athanasiou", "michailidis",
    ],
    "AM": [
        "sargsyan", "grigoryan", "harutyunyan", "hovhannisyan", "khachatryan", "hakobyan", "vardanyan", "petrosyan",
        "gevorgyan", "karapetyan", "mkrtchyan", "stepanyan", "avagyan", "baghdasaryan", "kardashian", "aznavourian",
        "krikorian", "manoukian", "melkonian", "nalbandian", "ohanian", "sahakian", "tashjian", "zakarian",
    ],
    "GE": [
        "beridze", "kapanadze", "gelashvili", "maisuradze", "giorgadze", "lomidze", "tsiklauri", "bolkvadze",
        "kvaratskhelia", "chikovani", "dadiani", "gogia", "javakhishvili", "kakhidze", "mchedlidze", "ninidze",
    ],
    "IL": [
        "cohen", "levi", "levy", "mizrahi", "peretz", "biton", "dahan", "avraham",
        "friedman", "goldstein", "shapiro", "katz", "rosenberg", "kaplan", "levine", "goldberg",
        "steinberg", "weinberg", "epstein", "feldman", "greenberg", "rubin", "schwartz", "weiss",
        "azoulay", "ben-david", "gabay", "hadad", "malka", "ohayon", "shaked", "tal",
    ],
}

# Unmistakable morphological suffix/prefix rules -> (class_code, log_boost)
SUFFIX_RULES: list[tuple[str, str, float]] = [
    ("opoulos", "GR", 7.0),
    ("akis", "GR", 5.5),
    ("idis", "GR", 5.5),
    ("iadis", "GR", 5.5),
    ("oglou", "GR", 5.5),
    ("shvili", "GE", 7.5),
    ("adze", "GE", 6.5),
    ("idze", "GE", 6.5),
    ("wski", "PL", 6.5),
    ("wicz", "PL", 6.5),
    ("czyk", "PL", 6.0),
    ("czak", "PL", 5.5),
    ("ski", "PL", 4.5),
    ("cki", "PL", 4.5),
    ("enko", "UA", 6.0),
    ("chuk", "UA", 5.5),
    ("iuk", "UA", 5.0),
    ("yuk", "UA", 5.0),
    ("ovich", "RU", 5.0),
    ("evich", "RU", 5.0),
    ("ovsky", "RU", 5.0),
    ("mann", "DE", 4.5),
    ("stein", "DE", 4.0),
    ("berg", "DE", 3.5),
    ("hoff", "DE", 4.5),
    ("baum", "DE", 4.5),
    ("bach", "DE", 4.0),
    ("schmidt", "DE", 6.0),
    ("meyer", "DE", 4.5),
    ("muller", "DE", 5.5),
    ("meier", "DE", 5.0),
    ("bauer", "DE", 4.5),
    ("egger", "DE", 4.5),
    ("otti", "IT", 5.0),
    ("etti", "IT", 5.0),
    ("ini", "IT", 4.0),
    ("lli", "IT", 4.0),
    ("cci", "IT", 4.5),
    ("oni", "IT", 3.5),
    ("eau", "FR", 5.0),
    ("eux", "FR", 5.0),
    ("ault", "FR", 5.0),
    ("ois", "FR", 4.0),
    ("gaard", "DK", 6.0),
    ("strom", "SE", 5.5),
    ("quist", "SE", 5.5),
    ("qvist", "SE", 5.5),
    ("holm", "SE", 4.5),
    ("lund", "SE", 4.0),
    ("nen", "FI", 6.0),
    ("escu", "RO", 6.5),
    ("eanu", "RO", 6.0),
    ("oglu", "TR", 6.5),
    ("ian", "AM", 3.5),
    ("yan", "AM", 4.5),
    ("uddin", "PK", 6.5),
    ("ullah", "PK", 6.5),
    ("zaman", "PK", 5.5),
    ("rahman", "BD", 5.0),
    ("hussain", "PK", 5.5),
    ("chowdhury", "BD", 6.5),
    ("patel", "IN", 6.5),
    ("sharma", "IN", 6.5),
    ("murthy", "IN", 6.5),
    ("swamy", "IN", 6.5),
    ("krishna", "IN", 6.5),
    ("subraman", "IN", 6.5),
    ("chatterjee", "IN", 6.5),
    ("mukherjee", "IN", 6.5),
    ("banerjee", "IN", 6.5),
    ("kulkarni", "IN", 6.5),
    ("deshmukh", "IN", 6.5),
    ("srivastava", "IN", 6.5),
    ("agarwal", "IN", 6.5),
    ("reddy", "IN", 6.0),
    ("nair", "IN", 5.5),
    ("menon", "IN", 5.5),
    ("wala", "IN", 5.5),
    ("bhai", "IN", 5.5),
    ("palli", "IN", 5.5),
    ("moto", "JP", 5.5),
    ("kawa", "JP", 5.5),
    ("yama", "JP", 5.5),
    ("taka", "JP", 4.5),
    ("saki", "JP", 5.5),
    ("mura", "JP", 5.5),
    ("hara", "JP", 5.0),
    ("zawa", "JP", 5.5),
    ("guchi", "JP", 6.0),
    ("shita", "JP", 5.5),
    ("waki", "JP", 5.5),
    ("uchi", "JP", 5.0),
    ("fuji", "JP", 5.5),
    ("tani", "JP", 4.5),
    ("kubo", "JP", 5.5),
    ("ez", "ES", 3.2),
]

PREFIX_RULES: list[tuple[str, str, float]] = [
    ("mc", "IE", 3.8),
    ("mac", "GB", 3.2),
    ("fitz", "IE", 5.0),
    ("van", "NL", 3.8),
    ("vander", "NL", 5.5),
    ("ver", "NL", 2.0),
    ("oka", "NG", 5.5),
    ("oko", "NG", 5.5),
    ("oke", "NG", 5.5),
    ("chukwu", "NG", 7.0),
    ("nw", "NG", 4.5),
    ("ade", "NG", 4.0),
    ("olu", "NG", 5.0),
    ("ogun", "NG", 6.0),
    ("akin", "NG", 5.0),
    ("oye", "NG", 5.5),
    ("baba", "NG", 4.0),
    ("papad", "GR", 6.0),
    ("al", "LB", 1.8),
    ("abou", "LB", 5.0),
    ("abdul", "PK", 4.0),
    ("dela", "PH", 4.5),
    ("delos", "PH", 4.5),
    ("mag", "PH", 2.5),
    ("nguy", "VN", 7.0),
    ("huyn", "VN", 6.5),
    ("truo", "VN", 6.0),
    ("phuo", "VN", 6.0),
    ("duon", "VN", 6.0),
    ("hoan", "VN", 5.5),
    ("kwa", "GH", 4.5),
    ("agye", "GH", 5.5),
    ("boak", "GH", 5.5),
    ("gebre", "ET", 6.5),
    ("tesf", "ET", 6.0),
    ("tade", "ET", 5.0),
    ("beke", "ET", 5.0),
]


def _extract_ngrams(name: str) -> list[str]:
    padded = f"^{name}$"
    length = len(padded)
    grams: list[str] = []
    for n in (2, 3, 4, 5):
        if length >= n:
            for i in range(length - n + 1):
                grams.append(padded[i : i + n])
    return grams


class SurnameOriginClassifier:
    """Fast pure-Python character 2-5 gram Naive Bayes + demographic-prior classifier."""

    def __init__(self, alpha: float = 0.35) -> None:
        self.alpha = alpha
        self.classes: list[str] = []
        self.ngram_log_prob: dict[str, dict[str, float]] = {}
        self.default_log_prob: dict[str, float] = {}
        self.class_log_prior: dict[str, float] = {}

    def fit(self, training_pairs: list[tuple[str, str]]) -> None:
        class_counts: Counter[str] = Counter()
        ngram_counts: dict[str, Counter[str]] = defaultdict(Counter)
        vocab: set[str] = set()

        # Include curated seed lexicons
        all_pairs = list(training_pairs)
        for cls, names in SEED_SURNAMES.items():
            for nm in names:
                all_pairs.append((nm, cls))

        for raw_name, raw_cc in all_pairs:
            name = raw_name.strip().lower()
            if not name or not name.isascii():
                continue
            cc = COUNTRY_MERGE_MAP.get(raw_cc, raw_cc)
            if cc not in ORIGIN_LABELS or cc in ("XX", "IA"):
                continue
            grams = _extract_ngrams(name)
            if not grams:
                continue
            class_counts[cc] += 1
            ngram_counts[cc].update(grams)
            vocab.update(grams)

        self.classes = sorted(class_counts.keys())
        vocab_size = max(len(vocab), 1)
        total_docs = sum(class_counts.values())

        for cls in self.classes:
            # Mildly damped prior so huge classes don't drown out smaller distinct origins
            self.class_log_prior[cls] = 0.25 * math.log(
                (class_counts[cls] + 1.0) / (total_docs + len(self.classes))
            )
            total_ngrams = sum(ngram_counts[cls].values())
            denom = total_ngrams + self.alpha * vocab_size
            self.default_log_prob[cls] = math.log(self.alpha / denom)
            self.ngram_log_prob[cls] = {
                g: math.log((cnt + self.alpha) / denom)
                for g, cnt in ngram_counts[cls].items()
            }

    def predict(
        self,
        name: str,
        *,
        pct_white: float | None = None,
        pct_black: float | None = None,
        pct_api: float | None = None,
        pct_aian: float | None = None,
        pct_hispanic: float | None = None,
        confidence_threshold: float = 0.35,
    ) -> tuple[str, str, float]:
        """Return `(country_code, origin_name, confidence_prob)`."""
        clean = "".join(ch for ch in name.strip().lower() if ch.isalpha())
        if len(clean) < 2:
            return "XX", ORIGIN_LABELS["XX"], 0.0

        # 1. Hard demographic prior: Indigenous Americas
        if pct_aian is not None and pct_aian >= 50.0:
            return "IA", ORIGIN_LABELS["IA"], 0.90

        # 2. Restrict allowed candidate classes using hard US Census demographic priors
        allowed: set[str] | None = None
        if pct_hispanic is not None and pct_hispanic >= 60.0:
            allowed = HISPANIC_CLASSES
        elif pct_api is not None and pct_api >= 60.0:
            allowed = API_CLASSES
        elif pct_white is not None and pct_white >= 70.0:
            allowed = EUROPEAN_MENA_CLASSES
        elif pct_black is not None and pct_black >= 70.0:
            allowed = AFRICAN_AND_DIASPORA_CLASSES

        candidates = [c for c in self.classes if allowed is None or c in allowed]
        if not candidates:
            return "XX", ORIGIN_LABELS["XX"], 0.0

        grams = _extract_ngrams(clean)
        inv_len = 1.0 / max(len(grams), 1)

        # Morphological rule boosts
        morph_boost: dict[str, float] = defaultdict(float)
        for suf, cls, boost in SUFFIX_RULES:
            if len(clean) > len(suf) + 1 and clean.endswith(suf):
                morph_boost[cls] += boost
        for pre, cls, boost in PREFIX_RULES:
            if len(clean) > len(pre) + 1 and clean.startswith(pre):
                morph_boost[cls] += boost

        # Score each candidate class (length-normalized log-likelihood + morphological boost)
        scores: dict[str, float] = {}
        for cls in candidates:
            lp_map = self.ngram_log_prob[cls]
            default_lp = self.default_log_prob[cls]
            ll = sum(lp_map.get(g, default_lp) for g in grams) * inv_len * 10.0
            scores[cls] = self.class_log_prior[cls] + ll + morph_boost.get(cls, 0.0)

        # Softmax posterior probability
        max_s = max(scores.values())
        exp_scores = {c: math.exp(s - max_s) for c, s in scores.items()}
        total_exp = sum(exp_scores.values())
        probs = {c: v / total_exp for c, v in exp_scores.items()}

        best_cls, best_prob = max(probs.items(), key=lambda item: item[1])

        # For Black-majority rows, require African morphology/score >= 0.35 or clear Anglo/Franco >= 0.55
        if pct_black is not None and pct_black >= 70.0 and best_cls not in AFRICAN_CLASSES:
            if best_prob < 0.55:
                return "XX", ORIGIN_LABELS["XX"], round(best_prob, 3)

        if best_prob < confidence_threshold:
            return "XX", ORIGIN_LABELS["XX"], round(best_prob, 3)

        return best_cls, ORIGIN_LABELS[best_cls], round(best_prob, 3)
