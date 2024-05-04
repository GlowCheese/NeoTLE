import os
import logging
import constants
import urllib.request

from io import BytesIO
from zipfile import ZipFile


logger = logging.getLogger(__name__)
_FONTS = [constants.CJK_BOLD, constants.CJK_REGULAR]
_URL_BASE = 'https://noto-website-2.storage.googleapis.com/pkgs/'


def _unzip(font, archive):
    with ZipFile(archive) as zipfile:
        if font not in zipfile.namelist():
            raise KeyError(f'Expected font file {
                           font} not present in downloaded zip archive.')
        zipfile.extract(font, constants.FONTS_DIR)


def _download(font_path):
    font = os.path.basename(font_path)
    logger.info(f'Downloading font `{font}`.')
    with urllib.request.urlopen(f'{_URL_BASE}{font}.zip') as resp:
        _unzip(font, BytesIO(resp.read()))


def maybe_download():
    for font_path in _FONTS:
        if not os.path.isfile(font_path):
            _download(font_path)
