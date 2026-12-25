from os.path import exists, join
from xml.etree.ElementTree import ParseError, parse, tostring

from enigma import addFont, getDesktop

from skin import AttributeParser

from . import PLUGINPATH
from .settings import cfg

IMAGES = join(PLUGINPATH, "img/")
FONT = "/usr/share/fonts/LiberationSans-Regular.ttf"

addFont(FONT if exists(FONT) else "/usr/share/fonts/nmsbd.ttf", "SRegular", 100, False)


def readSkin():
	"""The screen with the colors that are chosen in the settings."""
	name, background, panel, line = cfg.SkinColor.value.split(",")
	height = getDesktop(0).size().height()  # Asked every time, the resolution can change while enigma2 runs.
	size = "WQHD" if height > 1080 else "FHD" if height > 720 else "HD"
	try:
		screen = parse(join(PLUGINPATH, f"skin_{size}.xml")).getroot().find(f"screen[@name='{name}']")
	except (OSError, ParseError) as error:
		print(f"[Mediathekviewweb] skin: {error}")
		return ""
	skin = tostring(screen, encoding="unicode").strip()
	if hasattr(AttributeParser, "scrollbarForegroundColor"):
		skin = skin.replace("scrollbarSliderForegroundColor", "scrollbarForegroundColor")
	for key, value in (("col1", background), ("col2", panel), ("col3", line), ("picpath", IMAGES)):
		skin = skin.replace(f"{{{key}}}", value)
	return skin
