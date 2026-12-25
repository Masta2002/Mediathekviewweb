# The screens, loaded when the plugin is opened.
from collections import namedtuple
from datetime import datetime, timedelta
from os import unlink
from os.path import exists, isdir, join
from shutil import which

from enigma import ePicLoad, eTimer, gPixmapPtr
from twisted.internet.threads import deferToThread

from Components.ActionMap import HelpableActionMap
from Components.config import config, configfile
from Components.Label import Label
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

from . import PluginLanguageDomain, _, __version__, api, storage
from .channels import CHANNELS
from .download import Download, freeName
from .filters import cleanTitle, programFilter, shortTitle
from .player import Player
from .settings import AUDIO_DESCRIPTION, LANGUAGES, cfg
from .skins import IMAGES, readSkin

COVER = "/tmp/mediathekviewweb.jpg"
HOME_IMAGE = f"{IMAGES}home.png"
SEARCH_IMAGE = f"{IMAGES}search.png"
CHANNEL_IMAGE = f"{IMAGES}channel.png"
NEXT_IMAGE = f"{IMAGES}nextpage.png"
NO_COVER = f"{IMAGES}nocover.png"
QUALITY_NAMES = {"high": _("High"), "medium": _("Medium"), "low": _("Low")}
CATEGORY_NAMES = {"movies": _("Movies"), "series": _("Series"), "documentaries": _("Documentaries")}

# The skin shows "name" (1) and "duration" (5). A call of "action" with "data" opens the entry.
Entry = namedtuple("Entry", "action name data text image duration")


class View:
	"""One step of the way back: what is shown, and the position in it."""

	def __init__(self, title="", build=None, search=None):
		self.title = title
		self.build = build  # Function for the entries of a local list, called every time the list is shown.
		self.search = search  # Arguments of api.search()
		self.entries = None  # A search without entries has to be loaded.
		self.hidden = 0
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
		self["PluginName"] = Label()
		self["movielist"] = List()
		self["cover"] = Pixmap()
		self["handlung"] = ScrollLabel()
		self["progress"] = ProgressBar()
		self["progress"].hide()
		self["DownloadLabel"] = Label()
		self["key_red"] = StaticText(_("Close"))
		self["key_green"] = StaticText(_("Download"))
		self["key_yellow"] = StaticText()
		self["key_blue"] = StaticText(_("Start page"))
		self["key_info"] = StaticText()
		self["actions"] = HelpableActionMap(self, ["OkCancelActions", "ColorActions", "DirectionActions", "ChannelSelectBaseActions", "MenuActions", "InfoActions", "NumberActions"], {
			"ok": (self.openEntry, _("Open or play the selected entry")),
			"cancel": (self.back, _("Back")),
			"red": (self.leave, _("Close")),
			"green": (self.download, _("Start or stop a download")),
			"yellow": (self.toggleFavorite, _("Add or remove a favorite")),
			"blue": (self.home, _("Start page")),
			"info": (self.searchTmdb, _("Search the title in TMDb")),
			"1": (self.openFilter, _("Filter")),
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
		self.favorites = {storage.programKey(x) for x in storage.favorites()}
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
		if exists(COVER):
			unlink(COVER)

	# Views

	def home(self):
		self.views = []
		self.showView(View(build=self.startPage))

	def startPage(self):
		filters = f"{_('Audio description')}: {cfg.AudioDescription.getText()}\n{_('Language')}: {cfg.Language.getText()}"
		return [
			Entry(self.askText, _("Search in all channels"), "", "", SEARCH_IMAGE, ""),
			Entry(self.openSearch, _("Browse all channels"), {}, "", HOME_IMAGE, ""),
			Entry(self.openSearch, CATEGORY_NAMES["movies"], {"category": "movies"}, "", HOME_IMAGE, ""),
			Entry(self.openSearch, CATEGORY_NAMES["series"], {"category": "series"}, "", HOME_IMAGE, ""),
			Entry(self.openSearch, CATEGORY_NAMES["documentaries"], {"category": "documentaries"}, "", HOME_IMAGE, ""),
			Entry(self.openChannels, _("Search in a channel"), self.askText, "", SEARCH_IMAGE, ""),
			Entry(self.openChannels, _("Browse a channel"), self.browseChannel, "", CHANNEL_IMAGE, ""),
			Entry(self.openList, f"{_('Favorites')} ({len(self.favorites)})", self.favoriteEntries, _("The yellow key adds or removes a program."), HOME_IMAGE, ""),
			Entry(self.openList, f"{_('Last played')} ({len(storage.history())})", self.historyEntries, "", HOME_IMAGE, ""),
			Entry(self.openList, f"{_('Last searches')} ({len(storage.searches())})", self.searchEntries, "", SEARCH_IMAGE, ""),
			Entry(self.openFilter, _("Filter"), None, filters, SEARCH_IMAGE, "")
		]

	def openView(self, view):
		if view.build or view.entries is not None:
			self.showView(view)
		else:
			self.loadView(view)

	def showView(self, view):
		self.cancelRequest()
		if view in self.views:
			del self.views[self.views.index(view) + 1:]
		else:
			if self.views:
				self.views[-1].index = self["movielist"].getIndex()
			self.views.append(view)
		if view.build:
			view.entries = view.build()
		self.showTitle()
		self["movielist"].setList(view.entries)
		self["movielist"].setIndex(max(0, min(view.index, len(view.entries) - 1)))
		self.selectionChanged()

	def showTitle(self):
		title = self.views[-1].title if self.views else ""
		if title and self.views[-1].hidden:
			title = f"{title} ({_('%d hidden') % self.views[-1].hidden})"
		self["PluginName"].setText(_("Loading ...") if self.loading else title or f"MediathekViewWeb v{__version__}")

	def back(self):
		if self.loading:
			self.cancelRequest()
			self.showTitle()
		elif len(self.views) > 1:
			self.openView(self.views[-2])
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
		self.showView(View(title, lambda: [Entry(action, name, name, "", logo or CHANNEL_IMAGE, "") for name, logo in CHANNELS]))

	def browseChannel(self, channel):
		self.openSearch({"channel": channel})

	def askText(self, channel="", category=""):
		def entered(text):
			if text and text.strip():
				search = {"text": text.strip(), "channel": channel, "category": category}
				search = {key: value for key, value in search.items() if value}
				storage.addSearch(search)
				self.openSearch(search)

		place = channel or CATEGORY_NAMES.get(category)
		self.session.openWithCallback(entered, VirtualKeyBoard, title=_("Search in %s") % place if place else _("Search in all channels"))

	def askCategoryText(self, category):
		self.askText(category=category)

	def searchTitle(self, search):
		return " - ".join([x for x in (search.get("channel"), CATEGORY_NAMES.get(search.get("category")), search.get("text")) if x])

	def openSearch(self, search):
		self.loadView(View(self.searchTitle(search) or _("All channels"), search=search))

	def loadView(self, view):
		self.request += 1
		self.loading = True
		self.showTitle()
		request = self.request
		# Only the request runs in the thread, the callbacks are called in the main thread.
		visible = programFilter(cfg.AudioDescription.value, cfg.Language.value)
		deferred = deferToThread(api.search, future=cfg.FUTURE.value, visible=visible, foreign=cfg.Language.value != "all", **view.search)
		deferred.addCallbacks(self.searchLoaded, self.searchFailed, callbackArgs=(view, request), errbackArgs=(request,))
		deferred.addErrback(self.logFailure)

	def cancelRequest(self):
		self.request += 1
		self.loading = False

	def searchLoaded(self, result, view, request):
		if not self.alive or request != self.request:
			return
		programs, hidden, nextPage, pages = result
		category = view.search.get("category")
		entries = [self.programEntry(x, short=bool(category)) for x in programs]
		if nextPage:
			entries.append(Entry(self.openSearch, f"{_('Next page')} ({nextPage} / {pages})", {**view.search, "page": nextPage}, "", NEXT_IMAGE, ""))
		if entries:
			if category and "text" not in view.search and "page" not in view.search:
				entries.insert(0, Entry(self.askCategoryText, _("Search in %s") % CATEGORY_NAMES[category], category, "", SEARCH_IMAGE, ""))
			view.entries, view.hidden = entries, hidden
			self.showView(view)
		else:
			self.cancelRequest()
			if view in self.views[:-1]:  # A new filter hides everything on the way back: skip this step.
				self.views.remove(view)
			self.showTitle()
			self.showMessage(f"{_('No entries found.')}\n{_('%d hidden') % hidden}" if hidden else _("No entries found."))

	def searchFailed(self, failure, request):
		self.logFailure(failure)
		if self.alive and request == self.request:
			self.cancelRequest()
			self.showTitle()
			self.showMessage(_("MediathekViewWeb does not answer."), MessageBox.TYPE_ERROR)

	def logFailure(self, failure):
		print(f"[Mediathekviewweb] {failure.getErrorMessage()}")

	def programEntry(self, program, short=False):
		name = programName(program)
		notes = []
		if program["time"]:
			notes.append(datetime.fromtimestamp(program["time"]).strftime(f"{config.usage.date.daylong.value} {config.usage.time.short.value}"))
		if program["subtitle"]:
			notes.append(_("subtitles"))
		if any("cms-austria" in url for _quality, url in program["urls"]):
			notes.append(_("only in Austria"))
		duration = str(timedelta(seconds=program["duration"])) if program["duration"] else ""
		text = f"{name}\n\n{', '.join(notes)}\n{program['description']}"  # The name can be too long for the list.
		return Entry(self.play, f"[{program['channel']}] {shortTitle(program)}" if short else name, program, text, program["website"], duration)

	# Favorites, last played, last searches

	def openList(self, build):
		titles = {self.favoriteEntries: _("Favorites"), self.historyEntries: _("Last played"), self.searchEntries: _("Last searches")}
		if build():
			self.showView(View(titles[build], build))
		else:
			self.showMessage(_("This list is empty."))

	def favoriteEntries(self):
		return [self.programEntry(x) for x in storage.favorites()]

	def historyEntries(self):
		entries = [self.programEntry(x) for x in storage.history()]
		return entries and [*entries, self.clearEntry("history")]

	def searchEntries(self):
		entries = [Entry(self.openSearch, self.searchTitle(x), x, "", SEARCH_IMAGE, "") for x in storage.searches()]
		return entries and [*entries, self.clearEntry("searches")]

	def clearEntry(self, name):
		return Entry(self.clearList, _("Clear this list"), name, "", HOME_IMAGE, "")

	def clearList(self, name):
		def answered(answer):
			if answer:
				storage.write(name, [])
				self.home()

		self.session.openWithCallback(answered, MessageBox, _("Clear this list?"), MessageBox.TYPE_YESNO, default=False)

	def toggleFavorite(self):
		program = self.currentProgram()
		if program:
			storage.toggleFavorite(program)
			self.favorites = {storage.programKey(x) for x in storage.favorites()}
			view = self.views[-1]
			if view.build != self.favoriteEntries:
				self.showKeys()
			elif self.favorites:
				view.index = self["movielist"].getIndex()
				self.showView(view)
			else:
				self.back()

	def showKeys(self):
		program = self.currentProgram()
		self["key_info"].setText("INFO: TMDb" if program else "")
		if program:
			self["key_yellow"].setText(_("Remove favorite") if storage.programKey(program) in self.favorites else _("Add favorite"))
		else:
			self["key_yellow"].setText("")

	# Filter

	def openFilter(self, _data=None):
		def selected(answer):
			if answer:
				option, choices = answer[1]
				self.session.openWithCallback(lambda choice: chosen(option, choice), ChoiceBox, title=answer[0], list=[(name, value) for value, name in choices], selection=option.getIndex())

		def chosen(option, choice):
			if choice and choice[1] != option.value:
				option.value = choice[1]
				option.save()
				configfile.save()
				self.reload()

		self.session.openWithCallback(selected, ChoiceBox, title=_("Filter"), list=[
			(f"{_('Audio description')}: {cfg.AudioDescription.getText()}", (cfg.AudioDescription, AUDIO_DESCRIPTION)),
			(f"{_('Language')}: {cfg.Language.getText()}", (cfg.Language, LANGUAGES))
		])

	def reload(self):
		"""The filter was changed: load the searches of the way back again when they are shown, beginning with the first page."""
		self.views = [x for x in self.views if not (x.search and "page" in x.search)]
		for view in self.views:
			if view.search is not None:
				view.entries = None
				view.index = 0
		view = self.views[-1]
		if view.build:
			view.index = self["movielist"].getIndex()
		self.openView(view)

	# TMDb

	def searchTmdb(self):
		program = self.currentProgram()
		if not program:
			return
		title = cleanTitle(program["title"])
		try:
			from Plugins.Extensions.tmdb.tmdb import tmdbScreen
		except (ImportError, OSError):  # OSError: it writes its skin files to /tmp.
			try:
				from Plugins.Extensions.TMBD.plugin import TMBD
			except ImportError:
				self.showMessage(_("Please install the plugin TMDb."))
			else:
				self.session.open(TMBD, title, False)
		else:
			self.session.open(tmdbScreen, title)

	# Description and cover

	def selectionChanged(self):
		entry = self.current()
		if self.alive and entry:
			self["handlung"].setText(entry.text)
			self.showKeys()
			if entry.image != self.coverUrl:
				self.coverUrl = entry.image
				self.coverTimer.start(200, True)  # Not for every entry while scrolling.

	def loadCover(self):
		entry = self.current()
		url = self.coverUrl
		if not self["cover"].instance:  # A skin without a cover
			return
		if not entry or not url.startswith("http"):
			self.showCover(url or NO_COVER)
			return
		deferred = deferToThread(api.loadCover, url, website=entry.action == self.play, width=self["cover"].instance.size().width())
		deferred.addCallbacks(self.coverLoaded, self.coverFailed, callbackArgs=(url,), errbackArgs=(url,))
		deferred.addErrback(self.logFailure)

	def coverLoaded(self, data, url):
		if self.alive and url == self.coverUrl:
			if data:
				with open(COVER, "wb") as f:
					f.write(data)
			self.showCover(COVER if data else NO_COVER)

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

		if len(program["urls"]) == 1:  # ARTE only has one.
			callback(program, program["urls"][0][1])
			return
		self.session.openWithCallback(selected, ChoiceBox, title=title, list=[(QUALITY_NAMES[quality], url) for quality, url in program["urls"]])

	def play(self, program):
		if not program["urls"]:
			self.showMessage(_("There is no stream for this program."))
		elif cfg.AUTOPLAY.value:
			self.startPlayer(program, program["urls"][0][1])
		else:
			self.askQuality(program, _("Quality of the playback"), self.startPlayer)

	def startPlayer(self, program, url):
		storage.addHistory(program)
		self.session.open(Player, url, programName(program), program)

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
			if look != (cfg.SkinColor.value, cfg.INTSKIN.value):
				if not self.running:
					self.close(True)  # plugin.py opens the screen again with the new skin.
					return
				self.showMessage(_("A download is running. The new look is used the next time you open the plugin."))
			if search != (cfg.FUTURE.value, cfg.AudioDescription.value, cfg.Language.value):
				self.reload()

		look = (cfg.SkinColor.value, cfg.INTSKIN.value)
		search = (cfg.FUTURE.value, cfg.AudioDescription.value, cfg.Language.value)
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
