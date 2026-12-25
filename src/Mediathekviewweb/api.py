# Requests and conversions without screens. The requests are meant for a thread.
from functools import lru_cache
from html import unescape
from json import dumps
from re import fullmatch, search as reSearch, sub
from xml.etree.ElementTree import fromstring

import requests

API = "https://mediathekviewweb.de/api/query"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:122.0) Gecko/20100101 Firefox/122.0"
PAGE_SIZE = 100
QUALITIES = (("high", "url_video_hd"), ("medium", "url_video"), ("low", "url_video_low"))
TTML = "{http://www.w3.org/ns/ttml}"
MAX_TITLE = 300  # Keeps the patterns of the filters fast, whatever the server sends.
MIN_PROGRAMS = 30  # A filter hides programs: load more pages until there are enough for a list ...
MAX_PAGES = 4  # ... but not more than this.
FOREIGN_CHANNELS = ("ARTE.FR", "ARTE.EN", "ARTE.ES", "ARTE.PL", "ARTE.IT")
CATEGORIES = {  # There are no categories in the search. Field, words, minimum of minutes, pattern of the title
	"movies": ("topic", ("Spielfilm", "Fernsehfilm", "Filme", "Kinofilm"), 60, ""),
	"series": ("title", tuple(f"S{season:02d}" for season in range(1, 41)), 10, r"S\d\d/E\d"),  # Not S2026/E236, these are daily magazines.
	"documentaries": ("topic", ("Doku", "Dokumentation", "Dokus", "Reportage", "Reportagen"), 20, "")
}


def download(url):
	response = requests.get(url, headers={"User-Agent": USER_AGENT, "Accept-Language": "de,en;q=0.5"}, timeout=10)
	response.raise_for_status()
	return response.content


def toProgram(result):
	"""Only what the plugin needs, it can be saved as JSON."""
	urls = [(quality, result[key]) for quality, key in QUALITIES if result.get(key)]
	return {
		"channel": result.get("channel") or "",
		"topic": (result.get("topic") or "")[:MAX_TITLE],
		"title": (result.get("title") or "")[:MAX_TITLE],
		"description": result.get("description") or "",
		"time": int(result.get("timestamp") or 0),
		"duration": int(result.get("duration") or 0),
		"website": result.get("url_website") or "",
		"subtitle": result.get("url_subtitle") or "",
		"urls": urls
	}


def requestPage(session, queries, page, future, minutes):
	"""-> (results of the page, number of all pages)"""
	query = {"queries": queries, "sortBy": "timestamp", "sortOrder": "desc", "future": future, "offset": PAGE_SIZE * (page - 1), "size": PAGE_SIZE}
	if minutes:
		query["duration_min"] = minutes * 60
	response = session.post(API, data=dumps(query), headers={"User-Agent": USER_AGENT, "Content-Type": "text/plain"}, timeout=10)
	response.raise_for_status()
	answer = response.json()
	if not answer.get("result"):
		raise ValueError(answer.get("err") or "no result")
	result = answer["result"]
	return result["results"], (int(result["queryInfo"]["totalResults"]) + PAGE_SIZE - 1) // PAGE_SIZE


def belongs(program, channel, category, pattern, foreign):
	"""The search is not exact: "SR" also finds SRF, "ZDF" also finds ZDF-tivi."""
	if channel and program["channel"].lower() != channel.lower():
		return False
	return not category or ((foreign or program["channel"] not in FOREIGN_CHANNELS) and bool(reSearch(pattern, program["title"])))


def search(text="", channel="", category="", page=1, future=False, visible=None, foreign=False):
	"""-> (programs, number of hidden programs, next page or 0, number of all pages)

	visible: function of the filter, foreign: also show the foreign channels in a category."""
	queries = []  # Queries for the same fields are alternatives, the other ones have to match too.
	if text:
		queries.append({"fields": ["title", "topic"], "query": text})
	if channel:
		queries.append({"fields": ["channel"], "query": channel})
	field, words, minutes, pattern = CATEGORIES.get(category, ("", (), 0, ""))
	queries += [{"fields": [field], "query": word} for word in words]
	programs, hidden = [], 0
	with requests.Session() as session:  # One connection for all pages.
		for number in range(page, page + MAX_PAGES):
			results, pages = requestPage(session, queries, number, future, minutes)
			found = [x for x in map(toProgram, results) if x["title"] and belongs(x, channel, category, pattern, foreign)]
			shown = [x for x in found if visible(x)] if visible else found
			hidden += len(found) - len(shown)
			programs += shown
			if len(programs) >= MIN_PROGRAMS or number >= pages:
				break
	return programs, hidden, number + 1 if number < pages else 0, pages


def coverUrl(website, width):
	"""The picture on the website of a program."""
	page = download(website).decode("utf-8", "ignore")
	image = reSearch(r'src":"(https?://[^"]+)', page) or reSearch(r'image" content="(https?://[^"]+)', page)
	if not image:
		return ""
	url = unescape(image.group(1)).replace("{width}", str(width))
	if "kika.de" in url or "arte.tv" in url:
		url = url.split("?")[0]
		if "arte.tv" in url:
			url += ".jpg"
	if width < 1000:  # For the screen a small picture is enough, ZDF and ARTE give 1920x1080 otherwise.
		url = sub(r"~\d+x\d+", "~768x432", url).replace("/1920x1080.jpg", "/940x530.jpg")
	return url


@lru_cache(maxsize=16)  # Moving up and down in the list does not load the same website again.
def loadCover(url, website=False, width=360):
	if website:
		url = coverUrl(url, width)
	return download(url) if url else b""


def toSeconds(text):
	if fullmatch(r"[\d.]+s", text):
		return float(text[:-1])
	seconds = 0.0
	for part in text.replace(",", ".").split(":")[:3]:  # A fourth part is the number of a frame.
		seconds = seconds * 60 + float(part)
	return seconds


def toSrtTime(seconds):
	ms = round(max(0, seconds) * 1000)
	return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def readTtml(data):
	def text(element):
		parts = [element.text or ""]
		for child in element:
			parts += ["\n" if child.tag == f"{TTML}br" else text(child), child.tail or ""]
		return "".join(parts)

	for element in fromstring(data).iter(f"{TTML}p"):
		if element.get("begin") and element.get("end"):
			spans = element.findall(f"{TTML}span")
			lines = "\n".join([text(x) for x in spans]) if len(spans) > 1 else text(element)
			yield toSeconds(element.get("begin")), toSeconds(element.get("end")), lines


def readVtt(data):
	for block in data.decode("utf-8", "ignore").replace("\r", "").split("\n\n"):
		times = reSearch(r"([\d:.]+) --> ([\d:.]+).*\n?", block)
		if times:
			yield toSeconds(times.group(1)), toSeconds(times.group(2)), unescape(sub(r"<[^>]*>", "", block[times.end():]))


def toSrt(data):
	"""TTML or WebVTT -> SRT"""
	cues = list(readVtt(data) if data.lstrip(b"\xef\xbb\xbf \r\n").startswith(b"WEBVTT") else readTtml(data))
	offset = 36000 if cues and cues[0][0] >= 36000 else 0  # Some channels start at 10:00:00.
	blocks = []
	for start, end, text in cues:
		lines = [line.strip() for line in text.split("\n") if line.strip()]
		if lines:
			blocks.append("\n".join([str(len(blocks) + 1), f"{toSrtTime(start - offset)} --> {toSrtTime(end - offset)}", *lines]))
	return "\n\n".join(blocks) + "\n" if blocks else ""
