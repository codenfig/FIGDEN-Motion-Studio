import ast
import re
import unittest
from pathlib import Path
from xml.etree import ElementTree
ROOT=Path(__file__).resolve().parents[1]
class RepositoryTests(unittest.TestCase):
    def test_python_syntax(self):
        for p in (ROOT/'figden_motion_studio').glob('*.py'):
            with self.subTest(file=p.name): ast.parse(p.read_text(),filename=str(p))
    def test_metadata(self):
        tree=ast.parse((ROOT/'figden_motion_studio/__init__.py').read_text())
        meta=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='bl_info' for t in n.targets))
        self.assertEqual(meta['author'],'Michael Baltazar Chambi')
        self.assertEqual(meta['version'],(1,0,0))
        self.assertEqual(meta['blender'],(4,5,0))
    def test_local_imports(self):
        for p in (ROOT/'figden_motion_studio').glob('*.py'):
            for n in ast.walk(ast.parse(p.read_text())):
                if isinstance(n,ast.ImportFrom) and n.level==1 and n.module:
                    self.assertTrue((p.parent/(n.module+'.py')).is_file(),n.module)
    def test_documentation_links(self):
        for p in [ROOT/'README.md',ROOT/'AUTHORS.md',*(ROOT/'docs').glob('*.md')]:
            for link in re.findall(r'\]\(([^)]+)\)',p.read_text()):
                if '://' not in link and not link.startswith('#'):
                    self.assertTrue((p.parent/link.split('#')[0]).exists(),f'{p}: {link}')
    def test_svg(self):
        for p in (ROOT/'docs/images').glob('*.svg'):
            self.assertTrue(ElementTree.parse(p).getroot().tag.endswith('svg'))
if __name__=='__main__': unittest.main()
