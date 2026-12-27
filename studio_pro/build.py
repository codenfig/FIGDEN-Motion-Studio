"""Pack the add-on into one installable file: python build.py"""
import re
import zipfile
from pathlib import Path

here = Path(__file__).parent
src = here / 'figden_motion_studio_pro'
version = '.'.join(re.search(r"'version': \((\d+), (\d+), (\d+)\)",
                             (src / '__init__.py').read_text()).groups())
out = here / 'dist' / f'figden_motion_studio_pro-{version}.zip'
out.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
    for f in sorted([*src.glob('*.py'), *src.glob('*.npz'), *src.glob('*.md'), *src.glob('*.txt'), *src.glob('*.pdf'), *src.glob('faces/*.webp'), *src.glob('tailoring/*.webp'), *src.glob('thumbnails/*.png')]):
        z.write(f, f'{src.name}/{f.relative_to(src).as_posix()}')
print(out)
