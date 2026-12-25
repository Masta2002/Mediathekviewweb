from re import search
from setuptools import setup
import setup_translate

pkg = 'Extensions.Mediathekviewweb'
with open('Mediathekviewweb/__init__.py', encoding='utf-8') as f:
    version = search(r'__version__ = "([^"]+)"', f.read()).group(1)  # The version is only kept there.

setup(name='enigma2-plugin-extensions-mediathekviewweb',
       version=version,
       description="Search and play the programs of the German, Austrian and Swiss public broadcasters",
       package_dir={pkg: 'Mediathekviewweb'},
       packages=[pkg],
       package_data={pkg: ['*.png', '*.xml', 'img/*.png', 'locale/*/LC_MESSAGES/*.mo']},
       cmdclass=setup_translate.cmdclass,  # for translation
      )
