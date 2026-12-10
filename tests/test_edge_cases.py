import tempfile
import unittest
from pathlib import Path

from src.manifest_tool import build_manifest, hash_file, main, verify_manifest

NL = chr(10)


class EdgeCaseTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.addCleanup(self.temp_dir.cleanup)

    def test_empty_directory_writes_empty_manifest(self) -> None:
        out = self.root / 'manifest.txt'
        self.assertEqual(build_manifest(self.root, out), 0)
        self.assertEqual(out.read_text(encoding='utf-8'), '')
        self.assertEqual(verify_manifest(self.root, out), [])

    def test_duplicate_entry_is_reported(self) -> None:
        path = self.root / 'a.txt'
        path.write_text('alpha', encoding='utf-8')
        digest = hash_file(path)
        manifest = self.root / 'manifest.txt'
        manifest.write_text(f'{digest}  a.txt{NL}{digest}  a.txt{NL}', encoding='utf-8')
        problems = verify_manifest(self.root, manifest)
        self.assertIn('duplicate entry: a.txt', problems)

    def test_missing_build_directory_returns_two(self) -> None:
        missing = self.root / 'missing'
        out = self.root / 'manifest.txt'
        self.assertEqual(main(['build', str(missing), '--out', str(out)]), 2)

    def test_cli_reports_bad_manifest(self) -> None:
        manifest = self.root / 'manifest.txt'
        manifest.write_text('bad line' + NL, encoding='utf-8')
        self.assertEqual(main(['verify', str(manifest), '--directory', str(self.root)]), 1)


if __name__ == '__main__':
    unittest.main()
