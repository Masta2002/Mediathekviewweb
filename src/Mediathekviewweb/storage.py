# Favorites, history, searches and positions, kept in one folder as JSON.
from json import dump, load
from os import makedirs, replace
from os.path import join
from time import time

FOLDER = "/etc/enigma2/Mediathekviewweb"
MAX_HISTORY = 100
MAX_SEARCHES = 50
MAX_POSITIONS = 200
MIN_POSITION = 30  # Seconds, a program that was only started is not remembered.
END = 60  # Seconds, who stops in the last minute has seen the program.


def read(name, default):
	try:
		with open(join(FOLDER, f"{name}.json"), encoding="utf-8") as f:
			data = load(f)
		return data if isinstance(data, type(default)) else default
	except FileNotFoundError:
		return default
	except (OSError, ValueError) as error:
		print(f"[Mediathekviewweb] {name}: {error}")
		return default


def write(name, data):
	path = join(FOLDER, f"{name}.json")
	try:
		makedirs(FOLDER, exist_ok=True)
		with open(f"{path}.tmp", "w", encoding="utf-8") as f:
			dump(data, f, ensure_ascii=False)
		replace(f"{path}.tmp", path)  # Never a half written file.
	except OSError as error:
		print(f"[Mediathekviewweb] {name}: {error}")


def programKey(program):
	return "|".join(str(program[x]) for x in ("channel", "topic", "title", "time", "duration"))


def favorites():
	return read("favorites", [])


def toggleFavorite(program):
	key = programKey(program)
	programs = favorites()
	others = [x for x in programs if programKey(x) != key]
	write("favorites", others if len(others) < len(programs) else [program, *programs])


def history():
	return read("history", [])


def addHistory(program):
	key = programKey(program)
	write("history", [program, *(x for x in history() if programKey(x) != key)][:MAX_HISTORY])


def searches():
	return read("searches", [])


def addSearch(search):
	write("searches", [search, *(x for x in searches() if x != search)][:MAX_SEARCHES])


def position(program):
	"""-> seconds, 0 = start at the beginning"""
	return read("positions", {}).get(programKey(program), [0])[0]


def setPosition(program, seconds, length):
	key = programKey(program)
	positions = read("positions", {})
	known = positions.pop(key, None)
	if seconds >= MIN_POSITION and (not length or seconds < length - END):
		positions[key] = [int(seconds), int(time())]
		for oldest in sorted(positions, key=lambda x: positions[x][1])[:-MAX_POSITIONS]:
			del positions[oldest]
	elif not known:
		return
	write("positions", positions)
