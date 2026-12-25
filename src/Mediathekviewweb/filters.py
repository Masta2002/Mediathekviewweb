# MediathekViewWeb has no field for the language or for audio description. Both are recognized by words in
# the topic, the title and the description. Detection and title cleaning by adolar01.
from re import IGNORECASE, compile as reCompile

AUDIO_DESCRIPTION = reCompile(r"audio-?\s?des[ck]ription|h(?:ö|oe)r(?:fassung|film)|\bmit AD\b", IGNORECASE)
AUDIO_DESCRIPTION_TAG = reCompile(r"\bAD\b")
ORIGINAL = reCompile(r"\(\s*(?:OV|OmU|OmeU|OmdU)\s*\)|\boriginal(?:version|fassung|ton)\b|\bOmU\b|\bin originalsprache\b", IGNORECASE)
CHANNELS = {"arte.fr": "fr", "arte.en": "en", "arte.es": "es", "arte.pl": "pl", "arte.it": "it"}
NAMES = {"en": "englisch|english", "fr": "französisch|fran[cç]ais|french", "es": "spanisch|español|spanish", "it": "italienisch|italiano|italian", "pl": "polnisch|polski|polish"}
TAGS = {language: reCompile(rf"[(\[]\s*(?:(?:OV|OmU)[ ,/-]*)?(?:in |auf )?(?:{names})\s*(?:[ ,/-]*(?:OV|OmU))?\s*[)\]]", IGNORECASE) for language, names in NAMES.items()}
WORD = reCompile(r"[^\W\d_]+")
COMMON_WORDS = {
	"de": set("der die das und ist nicht ein eine mit von für auf den dem zu sich auch wie im wird hat sind als aus bei nach über zum zur dass werden wurde".split()),
	"en": set("the and of with that are this from they his her their which have you your been would there what about".split()),
	"fr": set("les est une et pour dans pas qui sur avec sont mais cette vous nous ont fait aux ses leur".split()),
	"es": set("los las del una por con para que sus pero como esta está más sobre también entre desde".split()),
	"it": set("gli della che non sono nel anche come più alla delle dei questo essere suo loro".split()),
	"pl": set("nie jest się na że jak ale po przez oraz tego który które jego".split())
}

COUNTRY = "Deutschland|Österreich|Schweiz|USA|Frankreich|Großbritannien|England|Schottland|Irland|Italien|Spanien|Portugal|Kanada|Australien|Neuseeland|Japan|China|Hongkong|Südkorea|Indien|Dänemark|Schweden|Norwegen|Finnland|Island|Niederlande|Belgien|Luxemburg|Polen|Tschechien|Tschechoslowakei|Slowakei|Ungarn|Rumänien|Bulgarien|Russland|Sowjetunion|UdSSR|Ukraine|Türkei|Israel|Griechenland|Serbien|Kroatien|Slowenien|Jugoslawien|Estland|Lettland|Litauen|Mexiko|Brasilien|Argentinien|Südafrika|DDR|BRD|UK|GB|US|CH|D|A|F|I"
GENRE = "Spielfilm|Fernsehfilm|Kinofilm|Dokumentarfilm|Dokumentation|Familienfilm|Heimatfilm|Liebesfilm|Filmdrama|Actionfilm|Horrorfilm|Komödie|Tragikomödie|Krimi|Drama|Thriller|Mystery|Western|Musical|Satire|Romanze|Science[- ]Fiction|Fantasy|Abenteuer|Film"
# The end of a title that only has genre, countries and year: " - Spielfilm, Deutschland/USA 2019"
DETAILS = reCompile(rf"\s*[,;|/–—-]\s*(?:{GENRE}|{COUNTRY}|(?:19|20)\d\d)(?:[\s,;|/&–—-]+(?:{GENRE}|{COUNTRY}|(?:19|20)\d\d))*\s*$")
BRACKETS = reCompile(r"[(\[{][^)\]}]*[)\]}]")
NOTES = reCompile(r"\b(?:Audiodeskription|Hörfassung|Gebärdensprache|Untertitel|OmU|Original(?:fassung|version)|Trailer)\b", IGNORECASE)
EPISODE = reCompile(r"^\s*(?:folge|episode|teil|staffel|kapitel|ausgabe)\b", IGNORECASE)


def isAudioDescription(program):
	head = f"{program['title']} {program['topic']}"
	return bool(AUDIO_DESCRIPTION.search(head) or AUDIO_DESCRIPTION_TAG.search(head) or any(AUDIO_DESCRIPTION.search(x[1]) for x in program["urls"]))


def language(program):
	"""-> de, en, fr, es, it, pl or "original" (another language, but not known which one)"""
	channel = CHANNELS.get(program["channel"].lower())
	if channel:
		return channel
	head = f"{program['title']} {program['topic']}"
	for name, tag in TAGS.items():
		if tag.search(head):
			return name
	words = WORD.findall(f"{head} {program['description'][:600]}".lower())
	counts = {name: sum(word in common for word in words) for name, common in COMMON_WORDS.items()}
	best = max((name for name in counts if name != "de"), key=counts.get)
	if counts[best] >= 3 and counts[best] > 2 * counts["de"]:
		return best
	return "original" if ORIGINAL.search(head) else "de"


def programFilter(audioDescription, wanted):
	"""-> function that tells if a program is shown, None without a filter"""
	def visible(program):
		if audioDescription != "all" and isAudioDescription(program) != (audioDescription == "only"):
			return False
		if wanted == "foreign":
			return language(program) != "de"
		return wanted == "all" or language(program) == wanted

	return None if audioDescription == wanted == "all" else visible


def cleanTitle(title):
	"""'Heat (Audiodeskription) - Spielfilm, USA 1995' -> 'Heat'"""
	text = NOTES.sub(" ", BRACKETS.sub(" ", title))
	text = " ".join(text.split()).strip(" -–—:|,")
	text = DETAILS.sub("", text).strip(" -–—:|,")
	return text or title.strip()


def shortTitle(program):
	"""For a list of one category. "Folge 3" alone says nothing, there the topic is needed."""
	return f"{program['topic']} - {program['title']}" if program["topic"] and EPISODE.match(program["title"]) else program["title"]
