import os
import logging
import urllib.request

from io import BytesIO
from zipfile import ZipFile

# local imports
import core.constants as constants

logger = logging.getLogger(__name__)

URL_BASE = 'https://noto-website-2.storage.googleapis.com/pkgs/'
FONTS = [constants.CJK_BOLD, constants.CJK_REGULAR]



def _unzip(font, archive):
    with ZipFile(archive) as zipfile:
        if font not in zipfile.namelist():
            raise KeyError(f'Expected font file {font} not present in downloaded zip archive.')
        zipfile.extract(font, constants.FONTS_DIR)

def _download(font_path):
    font = os.path.basename(font_path)
    logger.info(f'Downloading font `{font}`.')
    with urllib.request.urlopen(f'{URL_BASE}{font}.zip') as resp:
        _unzip(font, BytesIO(resp.read()))

def maybe_download():
    for font_path in FONTS:
        if not os.path.isfile(font_path):
            _download(font_path)