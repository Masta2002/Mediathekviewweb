from enigma import eServiceReference

from Screens import InfoBarGenerics
from Screens.InfoBar import MoviePlayer

from .settings import cfg


class Player(MoviePlayer):
	ENABLE_RESUME_SUPPORT = True

	def __init__(self, session, url, name):
		service = eServiceReference(4097, 0, url)
		service.setName(name)
		MoviePlayer.__init__(self, session, service)
		self.skinName = "MoviePlayer"

	def up(self):
		pass  # Would open the movie list.

	def down(self):
		pass  # Would open the movie list.

	def leavePlayer(self):
		if cfg.SaveResumePoint.value and hasattr(InfoBarGenerics, "setResumePoint"):
			InfoBarGenerics.setResumePoint(self.session)
		self.close()

	def leavePlayerOnExit(self):
		self.leavePlayer()

	def doEofInternal(self, playing):
		if playing and self.execing:
			self.close()
