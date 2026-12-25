from Components.config import ConfigDirectory, ConfigSelection, ConfigSubsection, ConfigYesNo, config

COLORS = [  # Screen of the skin file, colors of the background, the panels and the lines
	("glass,#40000000,#5a000000,#37cccccc", "Black Glass"),
	("glass,#5a082567,#5a000000,#37cccccc", "SapphireBlue Glass"),
	("glass,#5a080828,#5a000000,#37cccccc", "MagentaBlue Glass"),
	("glass,#e615d7b6,#5a000000,#37cccccc", "PaleGreen Glass"),
	("glass,#5aa0785a,#5a000000,#37cccccc", "Chamoisee Glass"),
	("transparent,#050a1232,#1502050e,#05192d7c", "DarkBlue Transparent"),
	("transparent,#05000000,#15000000,#606060", "BlackGrey Transparent"),
	("transparent,#05000000,#15000000,#ffff00", "BlackYellow Transparent"),
	("transparent,#1a104485,#3D104485,#1aC0C0C0", "BrightBlue Transparent"),
	("transparent,#1a746962,#1502050e,#1a746962", "BrownBlue Transparent"),
	("MiniTV,#104485,#0c366a,#C0C0C0", "BrightBlue MiniTV"),
	("MiniTV,#0a1232,#02050e,#192d7c", "DarkBlue MiniTV"),
	("MiniTV,#000000,#080808,#606060", "BlackGrey MiniTV"),
	("MiniTV,#000000,#080808,#ffff00", "BlackYellow MiniTV"),
	("MiniTV,#746962,#02050e,#746962", "BrownBlue MiniTV")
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
cfg.SaveResumePoint = ConfigYesNo(default=False)
