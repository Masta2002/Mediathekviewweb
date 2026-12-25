# Requests and conversions without screens. The requests are meant for a thread.
from html import unescape
from json import dumps
from re import findall, fullmatch, search as reSearch, sub
from xml.etree.ElementTree import fromstring

import requests

API = "https://mediathekviewweb.de/api/query"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:122.0) Gecko/20100101 Firefox/122.0"
PAGE_SIZE = 100
QUALITIES = (("high", "url_video_hd"), ("medium", "url_video"), ("low", "url_video_low"))
TTML = "{http://www.w3.org/ns/ttml}"


def download(url):
	response = requests.get(url, headers={"User-Agent": USER_AGENT, "Accept-Language": "de,en;q=0.5"}, timeout=10)
	response.raise_for_status()
	return response.content


def toProgram(result):
	"""Only what the plugin needs, it can be saved as JSON."""
	urls = [(quality, result[key]) for quality, key in QUALITIES if result.get(key)]
	return {
		"channel": result.get("channel") or "",
		"topic": result.get("topic") or "",
		"title": result.get("title") or "",
		"description": result.get("description") or "",
		"time": int(result.get("timestamp") or 0),
		"duration": int(result.get("duration") or 0),
		"website": result.get("url_website") or "",
		"subtitle": result.get("url_subtitle") or "",
		"urls": urls
	}


def search(text="", channel="", page=1, future=False):
	"""-> (programs of the page, number of all results)"""
	queries = []
	if text:
		queries.append({"fields": ["title", "topic"], "query": text})
	if channel:
		queries.append({"fields": ["channel"], "query": channel})
	query = {"queries": queries, "sortBy": "timestamp", "sortOrder": "desc", "future": future, "offset": PAGE_SIZE * (page - 1), "size": PAGE_SIZE}
	response = requests.post(API, data=dumps(query), headers={"User-Agent": USER_AGENT, "Content-Type": "text/plain"}, timeout=10)
	response.raise_for_status()
	answer = response.json()
	if not answer.get("result"):
		raise ValueError(answer.get("err") or "no result")
	result = answer["result"]
	return [toProgram(x) for x in result["results"] if x.get("title")], int(result["queryInfo"]["totalResults"])


def coverUrl(website, width):
	"""The picture on the website of a program."""
	page = download(website).decode("utf-8", "ignore")
	images = findall(r'src":"(https?://[^"]+)', page) or findall(r'image" content="(https?://[^"]+)', page)
	if not images:
		return ""
	url = unescape(images[0]).replace("{width}", str(width))
	if "kika.de" in url or "arte.tv" in url:
		url = url.split("?")[0]
		if "arte.tv" in url:
			url += ".jpg"
	return url


def loadCover(url, website=False, width=360):
	if website:
		url = coverUrl(url, width)
	return download(url) if url else b""


def toSeconds(text):
	if fullmatch(r"[\d.]+s", text):
		return float(text[:-1])
	seconds = 0.0
	for part in text.replace(",", ".").split(":"):
		seconds = seconds * 60 + float(part)
	return seconds


def toSrtTime(seconds):
	ms = round(max(0, seconds) * 1000)
	return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def readTtml(data):
	def text(element):
		parts = [element.text or ""]
		for child in element:
			parts.append("\n" if child.tag == f"{TTML}br" else text(child))
			parts.append(child.tail or "")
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
			yield toSeconds(times.group(1)), toSeconds(times.group(2)), sub(r"<[^>]*>", "", block[times.end():])


def toSrt(data):
	"""TTML or WebVTT -> SRT"""
	cues = list(readVtt(data) if data.lstrip(b"\xef\xbb\xbf \r\n").startswith(b"WEBVTT") else readTtml(data))
	offset = 36000 if cues and cues[0][0] >= 36000 else 0  # Some channels start at 10:00:00.
	blocks = []
	for start, end, text in cues:
		lines = [line.strip() for line in text.split("\n") if line.strip()]
		if lines:
			blocks.append("\n".join([str(len(blocks) + 1), f"{toSrtTime(start - offset)} --> {toSrtTime(end - offset)}"] + lines))
	return "\n\n".join(blocks) + "\n" if blocks else ""
