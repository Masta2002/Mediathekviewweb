from Components.config import ConfigDirectory, ConfigSelection, ConfigSubsection, ConfigYesNo, config

from . import _

COLORS = [  # Screen of the skin file, colors of the background, the panels and the lines
	("glass,#40000000,#5a000000,#37cccccc", _("Black Glass")),
	("glass,#5a082567,#5a000000,#37cccccc", _("SapphireBlue Glass")),
	("glass,#5a080828,#5a000000,#37cccccc", _("MagentaBlue Glass")),
	("glass,#e615d7b6,#5a000000,#37cccccc", _("PaleGreen Glass")),
	("glass,#5aa0785a,#5a000000,#37cccccc", _("Chamoisee Glass")),
	("transparent,#050a1232,#1502050e,#05192d7c", _("DarkBlue Transparent")),
	("transparent,#05000000,#15000000,#606060", _("BlackGrey Transparent")),
	("transparent,#05000000,#15000000,#ffff00", _("BlackYellow Transparent")),
	("transparent,#1a104485,#3D104485,#1aC0C0C0", _("BrightBlue Transparent")),
	("transparent,#1a746962,#1502050e,#1a746962", _("BrownBlue Transparent")),
	("MiniTV,#104485,#0c366a,#C0C0C0", _("BrightBlue MiniTV")),
	("MiniTV,#0a1232,#02050e,#192d7c", _("DarkBlue MiniTV")),
	("MiniTV,#000000,#080808,#606060", _("BlackGrey MiniTV")),
	("MiniTV,#000000,#080808,#ffff00", _("BlackYellow MiniTV")),
	("MiniTV,#746962,#02050e,#746962", _("BrownBlue MiniTV"))
]

AUDIO_DESCRIPTION = [("all", _("all")), ("hide", _("without audio description")), ("only", _("only with audio description"))]
LANGUAGES = [
	("all", _("all")),
	("de", _("German")),
	("foreign", _("not German")),
	("en", _("English")),
	("fr", _("French")),
	("es", _("Spanish")),
	("it", _("Italian")),
	("pl", _("Polish"))
]

config.plugins.MVW = ConfigSubsection()
cfg = config.plugins.MVW
cfg.SkinColor = ConfigSelection(default=COLORS[0][0], choices=COLORS)
cfg.INTSKIN = ConfigYesNo(default=False)
cfg.savetopath = ConfigDirectory(default="/media/hdd/movie/")
cfg.UT_DL = ConfigYesNo(default=False)
cfg.COVER_DL = ConfigYesNo(default=False)
cfg.DESC = ConfigYesNo(default=False)
cfg.AUTOPLAY = ConfigYesNo(default=False)
cfg.FUTURE = ConfigYesNo(default=False)
cfg.Resume = ConfigSelection(default="ask", choices=[("no", _("no")), ("ask", _("ask")), ("auto", _("yes"))])
cfg.AudioDescription = ConfigSelection(default="all", choices=AUDIO_DESCRIPTION)
cfg.Language = ConfigSelection(default="all", choices=LANGUAGES)
