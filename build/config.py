"""Settings and task definitions. Fixed before any score was computed."""
UA = "lead-check-build/1.0 (static benchmark demo)"
N_TASKS = 40
MIN_ROWS, MAX_ROWS = 8, 20      # gold table size, small enough to fit in the top 20 passages
POOL = 300                      # passages per task, true rows plus same-category distractors
TOP_K = 20
PASSAGE_CHARS = 700
RRF_K = 60
SEED = 7
EMBEDDER = "sentence-transformers/all-MiniLM-L6-v2"
LLM_REPO = "Qwen/Qwen3-4B-GGUF"
LLM_FILE = "Qwen3-4B-Q4_K_M.gguf"

# Q482994 is album, Q208569 is studio album, Q11424 is film, Q5 is human, Q3624078 is sovereign state.
# {Name} is resolved to a Wikidata id through the English Wikipedia page title.
YEAR, NUM, TEXT = "year", "number", "text"

def attr(key, label, kind, pattern):
    return dict(key=key, label=label, kind=kind, pattern=pattern)

BORN = attr("birth_year", "birth year", YEAR, "?item wdt:P569 ?v.")
RELEASED = attr("release_year", "release year", YEAR, "?item wdt:P577 ?v.")

def nobel(field, page, country):
    prize = "{Nobel Prize in %s}" % field if field != "Economics" else "{Nobel Memorial Prize in Economic Sciences}"
    if field == "Peace": prize = "{Nobel Peace Prize}"
    return dict(family="nobel", id=f"nobel-{field}-{country}".lower().replace(" ", "-"),
        question=f"Find every winner of the Nobel Prize in {field} who was born in what is now {country}." if field != "Peace"
                 else f"Find every winner of the Nobel Peace Prize who was born in what is now {country}.",
        gold="?item wdt:P166 %s; wdt:P31 wd:Q5; wdt:P19/wdt:P17 {%s}." % (prize, page),
        attrs=[BORN, attr("prize_year", "year they won that prize", YEAR, "?item p:P166 [ps:P166 %s; pq:P585 ?v]." % prize)])

def film(director):
    return dict(family="film", id="film-" + director.lower().replace(" ", "-"),
        question=f"Find every film directed by {director}.",
        gold="?item wdt:P57 {%s}; wdt:P31 wd:Q11424." % director,
        attrs=[RELEASED, attr("lead_actor", "one actor in the main cast", TEXT, "?item wdt:P161 ?v.")])

def album(artist, page=None):
    return dict(family="album", id="album-" + artist.lower().replace(" ", "-").replace(".", ""),
        question=f"Find every studio album by {artist}.",
        gold="?item wdt:P175 {%s}; wdt:P7937 wd:Q208569; wdt:P31 wd:Q482994." % (page or artist),
        attrs=[RELEASED, attr("label", "record label", TEXT, "?item wdt:P264 ?v.")])

def office(name, page):
    return dict(family="office", id="office-" + name.lower().replace(" ", "-"),
        question=f"Find every person who has served as {name}.",
        gold="?item wdt:P39 {%s}; wdt:P31 wd:Q5." % page,
        attrs=[BORN, attr("start_year", "year they first took that office", YEAR, "?item p:P39 [ps:P39 {%s}; pq:P580 ?v]." % page)])

def novel(author):
    return dict(family="novel", id="novel-" + author.lower().replace(" ", "-"),
        question=f"Find every novel written by {author}.",
        gold="?item wdt:P50 {%s}. {?item wdt:P7937 {Novel}.} UNION {?item wdt:P31 {Novel}.} UNION {?item wdt:P136 {Novel}.}" % author,
        attrs=[RELEASED])

def element(slug, phrase, lo, hi):
    return dict(family="element", id="element-" + slug, question=f"Find every chemical element {phrase}.",
        gold="?item wdt:P31 {Chemical element}; wdt:P1086 ?z. FILTER(?z >= %d && ?z <= %d)" % (lo, hi),
        attrs=[attr("symbol", "chemical symbol", TEXT, "?item wdt:P246 ?v."), attr("atomic_number", "atomic number", NUM, "?item wdt:P1086 ?v.")])

def country(slug, phrase, gold):
    return dict(family="country", id="country-" + slug, question=f"Find every country {phrase}.",
        gold="?item wdt:P31 wd:Q3624078. FILTER NOT EXISTS {?item wdt:P576 ?gone.} " + gold,
        attrs=[attr("capital", "capital city", TEXT, "?item wdt:P36 ?v.")])

MEMBER = "?item p:P463 ?m. ?m ps:P463 {%s}. FILTER NOT EXISTS {?m pq:P582 ?end.}"

CANDIDATES = [
    nobel("Physics", "Netherlands", "the Netherlands"), nobel("Literature", "France", "France"),
    nobel("Medicine", "Germany", "Germany"), nobel("Chemistry", "France", "France"),
    nobel("Physics", "Japan", "Japan"), nobel("Medicine", "France", "France"),
    nobel("Physics", "France", "France"), nobel("Peace", "United States", "the United States"),
    nobel("Chemistry", "Canada", "Canada"), nobel("Chemistry", "Japan", "Japan"),
    nobel("Literature", "United States", "the United States"), nobel("Physics", "Italy", "Italy"),

    film("Christopher Nolan"), film("Stanley Kubrick"), film("Quentin Tarantino"), film("David Fincher"),
    film("Wes Anderson"), film("Paul Thomas Anderson"), film("Denis Villeneuve"),
    film("Andrei Tarkovsky"), film("Satyajit Ray"), film("Bong Joon-ho"),

    album("Radiohead"), album("Pink Floyd"), album("Metallica"), album("Coldplay"), album("Led Zeppelin"),
    album("Queen", "Queen (band)"), album("U2"), album("R.E.M."), album("Iron Maiden"), album("Depeche Mode"),

    office("Prime Minister of India", "Prime Minister of India"), office("President of India", "President of India"),
    office("President of Ireland", "President of Ireland"), office("Taoiseach of Ireland", "Taoiseach"),
    office("President of Finland", "President of Finland"), office("Prime Minister of Israel", "Prime Minister of Israel"),
    office("President of South Korea", "President of South Korea"),

    novel("Charles Dickens"), novel("Thomas Hardy"), novel("Virginia Woolf"), novel("Toni Morrison"),
    novel("Kurt Vonnegut"), novel("Haruki Murakami"), novel("Kazuo Ishiguro"), novel("Cormac McCarthy"),

    element("lanthanide", "in the lanthanide series, from lanthanum to lutetium", 57, 71),
    element("actinide", "in the actinide series, from actinium to lawrencium", 89, 103),
    element("period-4", "in period 4 of the periodic table", 19, 36),
    element("period-5", "in period 5 of the periodic table", 37, 54),

    country("south-america", "in South America", "?item wdt:P30 {South America}. FILTER NOT EXISTS {?item wdt:P30 {Europe}.}"),
    country("asean", "that is a member of ASEAN", MEMBER % "ASEAN"),
    country("landlocked-africa", "in Africa that has no coastline", "?item wdt:P31 {Landlocked country}; wdt:P30 {Africa}."),
    country("sadc", "that is a member of the Southern African Development Community", MEMBER % "Southern African Development Community"),
]

# Extra same-category entities used only as distractors.
POOL_EXTRA = {
    "nobel": ["?item wdt:P166 ?p; wdt:P31 wd:Q5. VALUES ?p {{Nobel Prize in Physics} {Nobel Prize in Chemistry} {Nobel Prize in Physiology or Medicine} {Nobel Prize in Literature} {Nobel Peace Prize}}"],
    "film": ["?item wdt:P57 ?d; wdt:P31 wd:Q11424. VALUES ?d {{Steven Spielberg} {Martin Scorsese} {Alfred Hitchcock} {Ridley Scott} {Francis Ford Coppola} {Akira Kurosawa} {Spike Lee} {Clint Eastwood}}"],
    "album": ["?item wdt:P175 ?a; wdt:P7937 wd:Q208569; wdt:P31 wd:Q482994. VALUES ?a {{Black Sabbath} {David Bowie} {Bob Dylan} {The Rolling Stones} {Genesis (band)} {Deep Purple} {The Cure} {Rush (band)} {AC/DC}}"],
    "office": ["?item wdt:P39 ?o; wdt:P31 wd:Q5. VALUES ?o {{President of the United States} {Prime Minister of the United Kingdom} {Prime Minister of Australia} {Prime Minister of Canada} {President of France} {Prime Minister of Japan} {Prime Minister of Pakistan}}"],
    "novel": ["?item wdt:P50 ?a. {?item wdt:P7937 {Novel}.} UNION {?item wdt:P31 {Novel}.} VALUES ?a {{Agatha Christie} {Stephen King} {Philip K. Dick} {John Steinbeck} {Ernest Hemingway} {Jules Verne} {Ian McEwan} {Philip Roth} {Graham Greene}}"],
    "element": ["?item wdt:P31 {Chemical element}; wdt:P1086 ?z. FILTER(?z <= 118)"],
    "country": ["?item wdt:P31 wd:Q3624078. FILTER NOT EXISTS {?item wdt:P576 ?gone.}"],
}
