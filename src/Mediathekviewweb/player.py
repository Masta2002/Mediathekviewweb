from inspect import signature

from enigma import eServiceReference, eTimer

from Screens.InfoBar import MoviePlayer
from Screens.MessageBox import MessageBox

from . import _, storage
from .settings import cfg

SAVE_INTERVAL = 300  # Seconds, the position is also there after a crash.
SEEK_TIMEOUT = 45  # Seconds until a stream has to be ready for a jump.


class Player(MoviePlayer):
	ENABLE_RESUME_SUPPORT = False  # That of enigma2 asks before a stream can be searched. The position is kept here.

	def __init__(self, session, url, name, program):
		service = eServiceReference(4097, 0, url)
		service.setName(name)
		if "fromMovieSelection" in signature(MoviePlayer.__init__).parameters:
			MoviePlayer.__init__(self, session, service, fromMovieSelection=False)  # Keeps the "last movie played" of openATV.
		else:
			MoviePlayer.__init__(self, session, service)
		self.skinName = "MoviePlayer"
		self.program = program
		self.remember = cfg.Resume.value != "no" and program["duration"] > 0  # not for a livestream
		self.resumeAt = storage.position(program) if self.remember else 0
		self.waited = 0
		self.waitTimer = eTimer()
		self.waitTimer.callback.append(self.waitForSeek)
		self.saveTimer = eTimer()
		self.saveTimer.callback.append(self.savePosition)
		if self.resumeAt:
			self.waitTimer.start(1000, False)
		else:
			self.saveTimer.start(SAVE_INTERVAL * 1000, False)

	def getSeekable(self):
		service = self.session.nav.getCurrentService()
		return service and service.seek()

	def waitForSeek(self):
		self.waited += 1
		seek = self.getSeekable()
		if seek and seek.isCurrentlySeekable() and self.execing:
			self.waitTimer.stop()
			if cfg.Resume.value == "auto":
				self.resume(True)
			else:
				minutes, seconds = divmod(self.resumeAt, 60)
				text = _("Continue at %s?") % f"{minutes // 60}:{minutes % 60:02d}:{seconds:02d}"
				self.session.openWithCallback(self.resume, MessageBox, text, MessageBox.TYPE_YESNO, timeout=15, default=True)
		elif self.waited >= SEEK_TIMEOUT:
			self.waitTimer.stop()  # The old position is kept.

	def resume(self, answer):
		if answer:
			self.doSeek(self.resumeAt * 90000)
		self.resumeAt = 0  # From now on the position is saved.
		self.saveTimer.start(SAVE_INTERVAL * 1000, False)

	def savePosition(self):
		if self.remember and not self.resumeAt:
			seek = self.getSeekable()
			failed, position = seek.getPlayPosition() if seek else (True, 0)
			if not failed:
				storage.setPosition(self.program, position // 90000, self.program["duration"])

	def close(self, *args):
		self.waitTimer.stop()
		self.saveTimer.stop()
		self.savePosition()  # The stream still runs here.
		self.remember = False
		MoviePlayer.close(self, *args)

	def showMovies(self, *_args):
		"""No movie list here, the position of another movie would be saved for this program."""

	up = down = showMovies  # These keys open the movie list too.

	def leavePlayer(self):
		self.close()

	def leavePlayerOnExit(self):
		self.close()

	def doEofInternal(self, playing):
		if playing and self.execing:
			if self.remember:
				storage.setPosition(self.program, 0, 0)
				self.remember = False
			self.close()
