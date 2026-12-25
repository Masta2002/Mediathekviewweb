from os import unlink
from os.path import exists, join
from re import search, sub

from enigma import eConsoleAppContainer
from twisted.internet.threads import deferToThread

from . import api

EXTENSIONS = ("mp4", "srt", "jpg", "txt")


def freeName(folder, name):
	"""Path without the extension, none of our files exists there yet."""
	name = sub(r'[\\/":*?<>|\x00-\x1f]', "", name).encode("utf-8")[:200].decode("utf-8", "ignore").strip()  # A file name has at most 255 bytes.
	path = join(folder, name)
	number = 0
	while any(exists(f"{path}.{x}") for x in EXTENSIONS):
		number += 1
		path = join(folder, f"{name}_({number})")
	return path


def saveExtras(program, path, cover, subtitles, description):
	"""The files beside the video, runs in a thread. A missing cover or subtitle does not stop the download."""
	def save(extension, load):
		try:
			data = load()
			if data:
				with open(f"{path}.{extension}", "wb") as f:
					f.write(data)
		except (OSError, SyntaxError, ValueError) as error:  # SyntaxError: xml
			print(f"[Mediathekviewweb] {extension}: {error}")

	if description:
		save("txt", lambda: program["description"].encode("utf-8"))
	if subtitles and program["subtitle"]:
		save("srt", lambda: api.toSrt(api.download(program["subtitle"])).encode("utf-8"))
	if cover and program["website"]:
		save("jpg", lambda: api.loadCover(program["website"], website=True, width=1080))


class Download:
	"""One download with ffmpeg."""

	def __init__(self, program, url, path, extras, onProgress, onFinished):
		self.program = program
		self.url = url
		self.path = path
		self.extras = extras
		self.duration = program["duration"]
		self.onProgress = onProgress
		self.onFinished = onFinished
		self.discarded = False  # Stopped or failed, a part of a video can not be played.
		self.container = eConsoleAppContainer()
		self.container.dataAvail.append(self.output)
		self.container.appClosed.append(self.finished)

	def start(self):
		if any(self.extras.values()):
			deferToThread(saveExtras, self.program, self.path, **self.extras).addBoth(self.extrasSaved)
		# Without a shell: the title in the file name comes from the internet.
		if self.container.execute("ffmpeg", "ffmpeg", "-y", "-user_agent", api.USER_AGENT, "-i", self.url, "-acodec", "copy", "-vcodec", "copy", f"{self.path}.mp4"):
			self.finished(-1)

	def output(self, data):
		if self.discarded:
			return
		text = data.decode("utf-8", "ignore")
		for name in ("Duration: ", "time="):
			found = search(rf"{name}([\d:.]+)", text)
			if found:
				seconds = api.toSeconds(found.group(1))
				if name != "time=":
					self.duration = seconds
				elif self.duration:
					self.onProgress(min(100, 100 * seconds / self.duration))

	def finished(self, result):
		if not self.discarded:
			if result != 0:
				self.discarded = True
				self.removeFiles()
			self.onFinished(result == 0)

	def extrasSaved(self, _result):
		if self.discarded:
			self.removeFiles()

	def stop(self):
		self.discarded = True
		self.container.sendCtrlC()
		self.removeFiles()

	def removeFiles(self):
		for extension in EXTENSIONS:
			if exists(f"{self.path}.{extension}"):
				unlink(f"{self.path}.{extension}")
