"""Synthetic handoff and scoped sync tests; no real project assets."""
import csv
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import update_readme
import sync_skill
spec = importlib.util.spec_from_file_location('delivery', ROOT / 'skills/fls-ios-ui-spec/scripts/validate_delivery.py')
delivery = importlib.util.module_from_spec(spec)
spec.loader.exec_module(delivery)


def prop(value, unit='pt', basis='measured'):
    return dict(value=value, unit=unit, basis=basis, evidence='Synthetic fixture, not a real design measurement')


def save_parameters(root, data):
    (root / '参数/元素.json').write_text(json.dumps(data, ensure_ascii=False))
    with (root / '参数/元素.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=delivery.FIELDS)
        writer.writeheader()
        for element in data['elements']:
            writer.writerow({k: json.dumps(v) if isinstance(v, dict) else v for k, v in element.items()})
    (root / '参数/元素.md').write_text('\n'.join(json.dumps(e, ensure_ascii=False) for e in data['elements']))


def manifest(root):
    target = root / '证据/文件校验.json'
    target.write_text(json.dumps({str(p.relative_to(root)): delivery.sha(p) for p in root.rglob('*') if p.is_file() and p != target}))


def fixture(root, popup=False):
    for folder in ['原图', '标注图', '参数', '提示词', '资源', '参考代码', '证据']:
        (root / folder).mkdir(parents=True)
    for path in ['README.md', '页面测量规范.md', '验收记录.md', '提示词/SwiftUI开发提示词.md', '提示词/标注复现与验收提示词.md', '证据/测量方法.md', '参考代码/说明.md']:
        (root / path).write_text('Synthetic test fixture; no native or visual validation performed.')
    svg = '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32"><rect width="32" height="32" fill="#123456"/></svg>'
    for path in ['原图/source.svg', '标注图/annotation.svg', '资源/icon.svg']:
        (root / path).write_text(svg)
    (root / '交付查看器.html').write_text('<img src="标注图/annotation.svg"><a href="参数/元素.md">Parameters</a>')
    element = dict(id='popup' if popup else 'nav-back', name='Synthetic popup' if popup else 'Back', state='default', coordinate_space='container', geometry={'layout_rect': prop([16, 10, 32, 32])}, typography={'not_applicable': 'No text in fixture icon'}, appearance={'fill': prop('#123456', 'sRGB HEX')}, constraints={'leading': prop(16)}, interaction={'hit_size': prop([44, 44], basis='recommended')})
    if popup:
        element['geometry'] = {'width': prop(300), 'maximum_height': prop(480), 'height_mode': prop('content up to maximum', 'layout rule', 'recommended')}
        element['interaction']['overflow'] = prop('body scrolls after maximum height', 'rule', 'recommended')
    data = dict(schema_version=1, scope='adaptive popup' if popup else 'navigation only', image=dict(width_px=750, height_px=1624, scale=2, scale_basis='Synthetic @2x fixture'), elements=[element])
    save_parameters(root, data)
    (root / '参数/资源映射.json').write_text(json.dumps([dict(name='synthetic_icon', action='new', files=[dict(path='资源/icon.svg', sha256=delivery.sha(root / '资源/icon.svg'), scale=1, width_px=32, height_px=32)])]))
    manifest(root)
    return data


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'handoff'
        self.data = fixture(self.root)

    def test_navigation_and_popup_handoffs(self):
        self.assertEqual(delivery.validate(self.root)['elements'], 1)
        other = Path(self.temp.name) / 'popup'
        fixture(other, popup=True)
        self.assertEqual(delivery.validate(other)['visual_validation'], 'not_performed_by_this_script')

    def test_zip_roundtrip_and_unsafe_entry(self):
        archive = Path(self.temp.name) / 'handoff.zip'
        with zipfile.ZipFile(archive, 'w') as z:
            for p in self.root.rglob('*'):
                if p.is_file():
                    z.write(p, str(p.relative_to(self.root.parent)))
        self.assertEqual(delivery.validate(self.root, archive)['checks'], 'passed')
        with zipfile.ZipFile(archive, 'a') as z:
            z.writestr('../escape', 'no')
        with self.assertRaisesRegex(ValueError, 'Unsafe'):
            delivery.validate(self.root, archive)

    def test_csv_mismatch(self):
        p = self.root / '参数/元素.csv'
        p.write_text(p.read_text().replace('nav-back', 'wrong-id'))
        with self.assertRaisesRegex(ValueError, 'CSV/JSON mismatch'):
            delivery.validate(self.root)

    def test_duplicate_ids(self):
        self.data['elements'].append(self.data['elements'][0].copy())
        save_parameters(self.root, self.data)
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            delivery.validate(self.root)

    def test_unknown_requires_null(self):
        self.data['elements'][0]['geometry']['layout_rect']['basis'] = 'unknown'
        save_parameters(self.root, self.data)
        with self.assertRaisesRegex(ValueError, 'Unknown property'):
            delivery.validate(self.root)

    def test_missing_unit(self):
        del self.data['elements'][0]['geometry']['layout_rect']['unit']
        save_parameters(self.root, self.data)
        with self.assertRaisesRegex(ValueError, 'Missing evidence'):
            delivery.validate(self.root)

    def test_resource_integrity(self):
        (self.root / '资源/icon.svg').write_text('changed bytes')
        with self.assertRaisesRegex(ValueError, 'Resource missing'):
            delivery.validate(self.root)

    def test_manifest_integrity(self):
        (self.root / 'README.md').write_text('modified after checksum')
        with self.assertRaisesRegex(ValueError, 'Manifest'):
            delivery.validate(self.root)

    def test_remote_render_dependency(self):
        (self.root / '交付查看器.html').write_text('<script src="https://example.invalid/app.js"></script>')
        with self.assertRaisesRegex(ValueError, 'Nonlocal viewer dependency'):
            delivery.validate(self.root)

    def test_escape_link(self):
        (self.root / '交付查看器.html').write_text('<img src="../outside.svg">')
        with self.assertRaisesRegex(ValueError, 'Unsafe'):
            delivery.validate(self.root)


class RepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.name = 'fls-fixture'
        self.folder = self.root / 'skills' / self.name
        self.folder.mkdir(parents=True)
        self.meta = dict(name=self.name, display_name='FLS Fixture', description='Synthetic test', version='1.0.0', updated='2026-12-07', changes='Initial')
        self.write_meta()
        (self.folder / 'SKILL.md').write_text('---\nname: fls-fixture\ndescription: Synthetic test\n---\n\nTest instructions.\n')
        (self.root / 'CHANGELOG.md').write_text('Synthetic changelog')
        (self.root / 'README.md').write_text(update_readme.render(self.root))
        subprocess.run(['git', 'init', '-b', 'main', str(self.root)], check=True, capture_output=True)
        self.git('remote', 'add', 'origin', 'https://github.com/YFCasually/FLS-Skills.git')

    def write_meta(self):
        (self.folder / 'skill.json').write_text(json.dumps(self.meta))

    def git(self, *args):
        return sync_skill.git(self.root, *args)

    def test_readme_index_tracks_metadata(self):
        self.assertEqual(update_readme.render(self.root), (self.root / 'README.md').read_text())
        self.meta['version'] = '1.1.0'
        self.meta['changes'] = 'New | behavior'
        self.write_meta()
        output = update_readme.render(self.root)
        self.assertIn('1.1.0', output)
        self.assertIn('New &#124; behavior', output)
        self.assertNotEqual(output, (self.root / 'README.md').read_text())

    def test_scoped_preflight_is_readonly(self):
        before = {str(p.relative_to(self.root)): p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        self.assertEqual(sync_skill.preflight(self.root, self.name), ['skills/fls-fixture', 'README.md', 'CHANGELOG.md'])
        after = {str(p.relative_to(self.root)): p.read_bytes() for p in self.root.rglob('*') if p.is_file()}
        self.assertEqual(before, after)

    def test_preserves_other_staged_work(self):
        (self.root / 'unrelated.txt').write_text('Unrelated work')
        self.git('add', 'unrelated.txt')
        with self.assertRaisesRegex(ValueError, 'Staging area'):
            sync_skill.preflight(self.root, self.name)
        self.assertEqual(self.git('diff', '--cached', '--name-only'), 'unrelated.txt')

    def test_wrong_origin(self):
        self.git('remote', 'set-url', 'origin', 'https://example.invalid/other.git')
        with self.assertRaisesRegex(ValueError, 'Origin'):
            sync_skill.preflight(self.root, self.name)

    def test_credentials_and_private_binary(self):
        target = self.folder / 'private.txt'
        target.write_text('ghp_' + 'a' * 30)
        with self.assertRaisesRegex(ValueError, 'Possible credential'):
            sync_skill.preflight(self.root, self.name)
        target.unlink()
        (self.folder / 'private.zip').write_bytes(b'fake binary')
        with self.assertRaisesRegex(ValueError, 'Binary/private'):
            sync_skill.preflight(self.root, self.name)

    def test_malformed_frontmatter(self):
        (self.folder / 'SKILL.md').write_text('---\nname: fls-fixture\ndescription: broken without end')
        with self.assertRaisesRegex(ValueError, 'frontmatter'):
            sync_skill.preflight(self.root, self.name)

    def test_symlink_and_invalid_name(self):
        (self.folder / 'external').symlink_to(self.root / 'CHANGELOG.md')
        with self.assertRaisesRegex(ValueError, 'Symlink'):
            sync_skill.preflight(self.root, self.name)
        with self.assertRaisesRegex(ValueError, 'lowercase'):
            sync_skill.preflight(self.root, '../outside')


if __name__ == '__main__':
    unittest.main()
