# Loaded at the start of enigma2: only the menu entry. ui.py is loaded when the plugin is opened.
from Plugins.Plugin import PluginDescriptor

from . import _


def main(session, **kwargs):
	from .ui import Mediathekviewweb

	def closed(again=False):
		if again:  # with another skin
			session.openWithCallback(closed, Mediathekviewweb)

	session.openWithCallback(closed, Mediathekviewweb)


def Plugins(**kwargs):
	return [PluginDescriptor(name="Mediathekviewweb", description=_("Programs of the public broadcasters"), where=[PluginDescriptor.WHERE_EXTENSIONSMENU, PluginDescriptor.WHERE_PLUGINMENU], icon="logo.png", needsRestart=False, fnc=main)]
