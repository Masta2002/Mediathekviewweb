ARD_IMAGES = "https://api.ardmediathek.de/image-service/images/urn:ard:image:"
WIKIMEDIA = "https://upload.wikimedia.org/wikipedia/commons/thumb/"  # Only some widths are allowed there, 330 is one of them.
ARTE = f"{ARD_IMAGES}f9195b8bcbeaecc9?ch=fa42703f1b4c20bc&w=360"

CHANNELS = [  # Name in the search of MediathekViewWeb, logo or ""
	("ARD", f"{ARD_IMAGES}cddcfbc2887edfac?ch=bb94ade5984b3b54&w=360"),
	("ZDF", f"{WIKIMEDIA}c/c1/ZDF_logo.svg/330px-ZDF_logo.svg.png"),
	("ZDFneo", f"{WIKIMEDIA}8/80/Neo_von_ARD_und_ZDF_Logo_11.2026.svg/330px-Neo_von_ARD_und_ZDF_Logo_11.2026.svg.png"),
	("ZDFinfo", f"{WIKIMEDIA}4/4f/Info_von_ARD_und_ZDF_Logo_11.2026.svg/330px-Info_von_ARD_und_ZDF_Logo_11.2026.svg.png"),
	("ZDF-tivi", f"{WIKIMEDIA}1/1c/ZDFtivi_logo.svg/330px-ZDFtivi_logo.svg.png"),
	("ARTE.DE", ARTE),
	("ONE", ""),
	("ARD-alpha", f"{WIKIMEDIA}4/4b/ARD_alpha.svg/330px-ARD_alpha.svg.png"),
	("tagesschau24", ""),
	("SWR", f"{ARD_IMAGES}aa24d7b7a46ac51c?ch=d6485202286d7033&w=360"),
	("NDR", f"{ARD_IMAGES}8d587d540cd01169?w=360"),
	("3Sat", f"{ARD_IMAGES}bdced2e15aab3c69?w=360&ch=b92f2ae35c4a1309"),
	("KiKA", f"{ARD_IMAGES}34a231a870f22c6d?w=360&ch=865612894cbd4d56"),
	("BR", f"{ARD_IMAGES}e73b862eee3232c4?ch=7560abc4cc794ac5&w=360"),
	("SR", f"{ARD_IMAGES}ff434ca6a62db52e?ch=542282531695b516&w=360"),
	("Radio Bremen TV", f"{ARD_IMAGES}7b4c72c6e85a6620?ch=468f72b78a0ed537&w=360"),
	("DW", f"{ARD_IMAGES}8d853ccf548a874f?ch=a285b4113c76fea4&w=360"),
	("HR", f"{ARD_IMAGES}10f8968f47d2528e?w=360&ch=393ec00d9f489f74"),
	("MDR", f"{ARD_IMAGES}68c2d007353ffcea?ch=dfd3a69469855178&w=360"),
	("WDR", f"{ARD_IMAGES}7a4016b5348d0a80?ch=a04121766f1f3d82&w=360"),
	("Funk.net", "https://www.funk.net/img/favicons/favicon-192x192.png"),
	("RBB", f"{ARD_IMAGES}0ed44c2fbb444e41?ch=a7ba657f549573d2&w=360"),
	("PHOENIX", f"{ARD_IMAGES}0740d8e76701b87c?ch=ac815bf512ad7d9b&w=360"),
	("RBTV", "https://www.butenunbinnen.de/static/img/favicons/apple-touch-icon-180.png"),  # Radio Bremen too
	("ORF", f"{WIKIMEDIA}d/dd/ORF_logo.svg/330px-ORF_logo.svg.png"),
	("SRF", f"{WIKIMEDIA}8/84/Schweizer_Radio_und_Fernsehen_Logo.svg/330px-Schweizer_Radio_und_Fernsehen_Logo.svg.png"),
	("ARTE.FR", ARTE),
	("ARTE.EN", ARTE),
	("ARTE.ES", ARTE),
	("ARTE.PL", ARTE),
	("ARTE.IT", ARTE)
]
