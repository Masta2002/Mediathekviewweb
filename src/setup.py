from setuptools import setup
import setup_translate

pkg = 'Extensions.Mediathekviewweb'
setup(name='enigma2-plugin-extensions-mediathekviewweb',
       version='3.0',
       description='Mediathekviewweb',
       package_dir={pkg: 'Mediathekviewweb'},
       packages=[pkg],
       package_data={pkg: ['images/*.png', '*.png', '*.xml', 'locale/*/LC_MESSAGES/*.mo', 'logo.png', 'skin_FHD.xml', 'skin_HD.xml', 'img/*.png']},
       cmdclass=setup_translate.cmdclass,  # for translation
      )
