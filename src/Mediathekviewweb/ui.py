# The screens, loaded when the plugin is opened.
from collections import namedtuple
from datetime import datetime, timedelta
from os import makedirs
from os.path import dirname, isdir, join
from shutil import which

from enigma import ePicLoad, eTimer, gPixmapPtr
from twisted.internet.threads import deferToThread

from Components.ActionMap import HelpableActionMap
from Components.config import config
from Components.Pixmap import Pixmap
from Components.ProgressBar import ProgressBar
from Components.ScrollLabel import ScrollLabel
from Components.Sources.List import List
from Components.Sources.StaticText import StaticText
from Screens.ChoiceBox import ChoiceBox
from Screens.Console import Console
from Screens.HelpMenu import HelpableScreen
from Screens.LocationBox import MovieLocationBox
from Screens.MessageBox import MessageBox
from Screens.Screen import Screen
from Screens.Setup import Setup
from Screens.VirtualKeyBoard import VirtualKeyBoard
from Tools.Notifications import AddPopup

from . import PluginLanguageDomain, _, __version__, api
from .channels import CHANNELS
from .download import Download, freeName
from .player import Player
from .settings import cfg
from .skins import IMAGES, readSkin

COVER = "/tmp/cover/bild.jpg"
QUALITY_NAMES = {"high": _("High"), "medium": _("Medium"), "low": _("Low")}

# The skin shows "name" (1) and "duration" (5). A call of "action" with "data" opens the entry.
Entry = namedtuple("Entry", "action name data text image duration")


class View:
	"""One step of the way back: what is shown, and the position in it."""

	def __init__(self, title="", entries=None, **search):
		self.title = title
		self.entries = entries or []
		self.search = search
		self.index = 0


def programName(program):
	return f"[{program['channel']}] {program['topic']} - {program['title']}"


class Mediathekviewweb(Screen, HelpableScreen):
	alive = False  # Also valid after the screen was closed, enigma2 removes the attributes of the instance.

	def __init__(self, session):
		Screen.__init__(self, session)
		HelpableScreen.__init__(self)
		self.skin = readSkin()
		self.skinName = "Mediathekviewweb_org" if cfg.INTSKIN.value else "Mediathekviewweb"
		self.setTitle("MediathekViewWeb")
		self["PluginName"] = ScrollLabel()
		self["movielist"] = List()
		self["cover"] = Pixmap()
		self["handlung"] = ScrollLabel()
		self["progress"] = ProgressBar()
		self["progress"].hide()
		self["DownloadLabel"] = ScrollLabel()
		self["key_red"] = StaticText(_("Close"))
		self["key_green"] = StaticText(_("Download"))
		self["key_yellow"] = StaticText()
		self["key_blue"] = StaticText(_("Start page"))
		self["actions"] = HelpableActionMap(self, ["OkCancelActions", "ColorActions", "DirectionActions", "ChannelSelectBaseActions", "MenuActions"], {
			"ok": (self.openEntry, _("Open or play the selected entry")),
			"cancel": (self.back, _("Back")),
			"red": (self.leave, _("Close")),
			"green": (self.download, _("Start or stop a download")),
			"blue": (self.home, _("Start page")),
			"menu": (self.openSettings, _("Settings")),
			"up": (self["movielist"].up, _("Move up a line")),
			"down": (self["movielist"].down, _("Move down a line")),
			"left": (self["movielist"].pageUp, _("Move up a screen")),
			"right": (self["movielist"].pageDown, _("Move down a screen")),
			"nextBouquet": (self["handlung"].pageUp, _("Description: page up")),
			"prevBouquet": (self["handlung"].pageDown, _("Description: page down"))
		}, prio=-1)
		self.alive = True
		self.views = []  # The way back, the last one is shown.
		self.request = 0  # Number of the running request, an answer to an older one is ignored.
		self.loading = False
		self.running = None  # Download
		self.coverUrl = None
		self.coverTimer = eTimer()
		self.coverTimer.callback.append(self.loadCover)
		self["movielist"].onSelectionChanged.append(self.selectionChanged)
		self.onLayoutFinish.append(self.home)
		self.onClose.append(self.closed)

	def closed(self):
		self.alive = False
		self.coverTimer.stop()
		if self.running:
			self.running.stop()

	# Views

	def home(self):
		self.views = []
		self.showView(View(entries=self.startPage()))

	def startPage(self):
		return [
			Entry(self.askText, _("Search in all channels"), "", "", f"{IMAGES}suche.png", ""),
			Entry(self.openSearch, _("Browse all channels"), {}, "", f"{IMAGES}home.png", ""),
			Entry(self.openChannels, _("Search in a channel"), self.askText, "", f"{IMAGES}suche.png", ""),
			Entry(self.openChannels, _("Browse a channel"), self.browseChannel, "", f"{IMAGES}sender.png", "")
		]

	def showView(self, view):
		self.cancelRequest()
		if view not in self.views:
			if self.views:
				self.views[-1].index = self["movielist"].getIndex()
			self.views.append(view)
		self.showTitle()
		self["movielist"].setList(view.entries)
		self["movielist"].setIndex(max(0, min(view.index, len(view.entries) - 1)))
		self.selectionChanged()

	def showTitle(self):
		title = self.views[-1].title if self.views else ""
		self["PluginName"].setText(_("Loading ...") if self.loading else title or f"MediathekViewWeb v{__version__}")

	def back(self):
		if self.loading:
			self.cancelRequest()
			self.showTitle()
		elif len(self.views) > 1:
			self.views.pop()
			self.showView(self.views[-1])
		else:
			self.leave()

	def current(self):
		return self["movielist"].getCurrent()

	def currentProgram(self):
		entry = self.current()
		return entry.data if entry and entry.action == self.play else None

	def openEntry(self):
		entry = self.current()
		if entry:
			entry.action(entry.data)

	# Search

	def openChannels(self, action):
		title = _("Search in a channel") if action == self.askText else _("Browse a channel")
		self.showView(View(title, [Entry(action, name, name, "", logo, "") for name, logo in CHANNELS]))

	def browseChannel(self, channel):
		self.openSearch({"channel": channel})

	def askText(self, channel):
		def entered(text):
			if text and text.strip():
				self.openSearch({"text": text.strip(), "channel": channel})

		self.session.openWithCallback(entered, VirtualKeyBoard, title=_("Search in %s") % channel if channel else _("Search in all channels"))

	def openSearch(self, search):
		view = View(" - ".join([x for x in (search.get("channel"), search.get("text")) if x]), **search)
		self.request += 1
		self.loading = True
		self.showTitle()
		request = self.request
		# Only the request runs in the thread, the callbacks are called in the main thread.
		deferred = deferToThread(api.search, future=cfg.FUTURE.value, **search)
		deferred.addCallbacks(self.searchLoaded, self.searchFailed, callbackArgs=(view, request), errbackArgs=(request,))
		deferred.addErrback(self.logFailure)

	def cancelRequest(self):
		self.request += 1
		self.loading = False

	def searchLoaded(self, result, view, request):
		if not self.alive or request != self.request:
			return
		programs, total = result
		view.entries = [self.programEntry(x) for x in programs]
		page = view.search.get("page", 1)
		pages = (total + api.PAGE_SIZE - 1) // api.PAGE_SIZE
		if page < pages:
			view.entries.append(Entry(self.openSearch, f"{_('Next page')} ({page + 1} / {pages})", {**view.search, "page": page + 1}, "", f"{IMAGES}nextpage.png", ""))
		if view.entries:
			self.showView(view)
		else:
			self.cancelRequest()
			self.showTitle()
			self.showMessage(_("No entries found."))

	def searchFailed(self, failure, request):
		self.logFailure(failure)
		if self.alive and request == self.request:
			self.cancelRequest()
			self.showTitle()
			self.showMessage(_("MediathekViewWeb does not answer."), MessageBox.TYPE_ERROR)

	def logFailure(self, failure):
		print(f"[Mediathekviewweb] {failure.getErrorMessage()}")

	def programEntry(self, program):
		notes = []
		if program["time"]:
			notes.append(datetime.fromtimestamp(program["time"]).strftime("%d.%m.%Y %H:%M"))
		if program["subtitle"]:
			notes.append(_("subtitles"))
		if any("cms-austria" in url for _quality, url in program["urls"]):
			notes.append(_("only in Austria"))
		duration = str(timedelta(seconds=program["duration"])) if program["duration"] else ""
		return Entry(self.play, programName(program), program, f"{', '.join(notes)}\n{program['description']}", program["website"], duration)

	# Description and cover

	def selectionChanged(self):
		entry = self.current()
		if self.alive and entry:
			self["handlung"].setText(entry.text)
			if entry.image != self.coverUrl:
				self.coverUrl = entry.image
				self.coverTimer.start(200, True)  # Not for every entry while scrolling.

	def loadCover(self):
		entry = self.current()
		url = self.coverUrl
		if not entry or not url.startswith("http"):
			self.showCover(url or f"{IMAGES}nocover.png")
			return
		deferred = deferToThread(api.loadCover, url, website=entry.action == self.play)
		deferred.addCallbacks(self.coverLoaded, self.coverFailed, callbackArgs=(url,), errbackArgs=(url,))
		deferred.addErrback(self.logFailure)

	def coverLoaded(self, data, url):
		if self.alive and url == self.coverUrl:
			if data:
				makedirs(dirname(COVER), exist_ok=True)
				with open(COVER, "wb") as f:
					f.write(data)
			self.showCover(COVER if data else f"{IMAGES}nocover.png")

	def coverFailed(self, failure, url):
		self.logFailure(failure)
		self.coverLoaded(b"", url)

	def showCover(self, path):
		size = self["cover"].instance.size()
		loader = ePicLoad()
		loader.setPara((size.width(), size.height(), 1, 1, False, 1, "#FF000000"))
		self["cover"].instance.setPixmap(gPixmapPtr())
		if loader.startDecode(path, 0, 0, False) == 0:
			picture = loader.getData()
			if picture is not None:
				self["cover"].instance.setPixmap(picture)
				self["cover"].show()

	# Playback and download

	def askQuality(self, program, title, callback):
		def selected(answer):
			if answer:
				callback(program, answer[1])

		self.session.openWithCallback(selected, ChoiceBox, title=title, list=[(QUALITY_NAMES[quality], url) for quality, url in program["urls"]])

	def play(self, program):
		if not program["urls"]:
			self.showMessage(_("There is no stream for this program."))
		elif cfg.AUTOPLAY.value:
			self.startPlayer(program, program["urls"][0][1])
		else:
			self.askQuality(program, _("Quality of the playback"), self.startPlayer)

	def startPlayer(self, program, url):
		self.session.open(Player, url, programName(program))

	def download(self):
		program = self.currentProgram()
		if self.running:
			self.session.openWithCallback(self.stopDownload, MessageBox, _("Stop the download?"), MessageBox.TYPE_YESNO, default=False)
		elif program and not which("ffmpeg"):
			self.session.openWithCallback(self.installFfmpeg, MessageBox, _("Downloads need ffmpeg. Install it now?"), MessageBox.TYPE_YESNO)
		elif program and not isdir(cfg.savetopath.value):
			self.showMessage(_("The download folder does not exist:\n%s") % cfg.savetopath.value, MessageBox.TYPE_ERROR)
		elif program and program["urls"]:
			self.askQuality(program, _("Quality of the download"), self.startDownload)

	def installFfmpeg(self, answer):
		if answer:
			self.session.open(Console, title=_("Installation of ffmpeg"), cmdlist=["opkg update && opkg install ffmpeg"])

	def startDownload(self, program, url):
		extras = {"cover": cfg.COVER_DL.value, "subtitles": cfg.UT_DL.value, "description": cfg.DESC.value}
		self["progress"].setValue(0)
		self["progress"].show()
		self["DownloadLabel"].setText("")
		self["DownloadLabel"].show()
		self.running = Download(program, url, freeName(cfg.savetopath.value, programName(program)), extras, self.downloadProgress, self.downloadFinished)
		self.running.start()

	def stopDownload(self, answer):
		if answer and self.running:  # It may be finished in the meantime.
			self.running.stop()
			self.downloadEnded()

	def downloadProgress(self, percent):
		self["progress"].setValue(int(percent))
		self["DownloadLabel"].setText(f"{percent:.1f} %")

	def downloadFinished(self, success):
		self.downloadEnded()
		if success:
			self.showMessage(_("The download is finished."))
		else:
			self.showMessage(_("The download failed."), MessageBox.TYPE_ERROR)

	def downloadEnded(self):
		self.running = None
		self["progress"].hide()
		self["DownloadLabel"].hide()

	# Other screens

	def showMessage(self, text, messageType=MessageBox.TYPE_INFO):
		if self.session.in_exec:
			self.session.open(MessageBox, text, messageType, timeout=5)
		else:  # Just between two screens, a message about a download can come at any time.
			AddPopup(text, messageType, 5)

	def openSettings(self):
		def closed(*_args):
			if look != (cfg.SkinColor.value, cfg.INTSKIN.value) and not self.running:
				self.close(True)  # plugin.py opens the screen again with the new skin.

		look = (cfg.SkinColor.value, cfg.INTSKIN.value)
		self.session.openWithCallback(closed, MediathekviewwebSetup)

	def leave(self):
		def answered(answer):
			if answer:
				self.close()

		if self.running:
			self.session.openWithCallback(answered, MessageBox, _("A download is running. Stop it and close the plugin?"), MessageBox.TYPE_YESNO, default=False)
		else:
			self.close()


class MediathekviewwebSetup(Setup):
	def __init__(self, session):
		# The language domain without a keyword: updatepot.sh searches the sources for its assignment.
		Setup.__init__(self, session, "Mediathekviewweb", "Extensions/Mediathekviewweb", PluginLanguageDomain)

	def keySelect(self):
		if self.getCurrentItem() == config.plugins.MVW.savetopath:
			self.session.openWithCallback(self.folderSelected, MovieLocationBox, _("Select the download folder"), cfg.savetopath.value)
		else:
			Setup.keySelect(self)

	def folderSelected(self, folder):
		if folder:
			cfg.savetopath.value = join(folder, "")
			self["config"].invalidateCurrent()
