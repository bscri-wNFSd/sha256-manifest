import hashlib
import tempfile
import unittest
from pathlib import Path

from src.manifest_tool import (
    ManifestError,
    build_manifest,
    hash_file,
    main,
    parse_manifest,
    verify_manifest,
)

NL = chr(10)


class ManifestToolTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.addCleanup(self.temp_dir.cleanup)

    def write(self, rel_path: str, text: str) -> Path:
        path = self.root / rel_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')
        return path

    def test_hash_file_matches_hashlib(self) -> None:
        path = self.write('sample.txt', 'abc')
        expected = hashlib.sha256(b'abc').hexdigest()
        self.assertEqual(hash_file(path), expected)

    def test_build_writes_sorted_entries_and_skips_output(self) -> None:
        self.write('b.txt', 'bravo')
        self.write('a.txt', 'alpha')
        out = self.root / 'manifest.txt'
        count = build_manifest(self.root, out)
        self.assertEqual(count, 2)
        lines = out.read_text(encoding='utf-8').splitlines()
        self.assertEqual([line.split('  ', 1)[1] for line in lines], ['a.txt', 'b.txt'])
        self.assertEqual(verify_manifest(self.root, out), [])

    def test_verify_reports_missing_and_changed_files(self) -> None:
        self.write('a.txt', 'alpha')
        self.write('b.txt', 'bravo')
        out = self.root / 'manifest.txt'
        build_manifest(self.root, out)
        self.write('a.txt', 'changed')
        (self.root / 'b.txt').unlink()
        problems = verify_manifest(self.root, out)
        self.assertIn('hash mismatch: a.txt', problems)
        self.assertIn('missing file: b.txt', problems)

    def test_verify_reports_extra_file(self) -> None:
        self.write('a.txt', 'alpha')
        out = self.root / 'manifest.txt'
        build_manifest(self.root, out)
        self.write('extra.txt', 'extra')
        self.assertEqual(verify_manifest(self.root, out), ['unexpected file: extra.txt'])

    def test_parse_rejects_invalid_digest(self) -> None:
        manifest = self.write('bad.txt', f'not-a-digest  a.txt{NL}')
        with self.assertRaises(ManifestError):
            parse_manifest(manifest)

    def test_verify_reports_unsafe_path(self) -> None:
        digest = '0' * 64
        manifest = self.write('manifest.txt', f'{digest}  ../outside.txt{NL}')
        problems = verify_manifest(self.root, manifest)
        self.assertTrue(any('unsafe manifest path' in problem for problem in problems))

    def test_cli_build_and_verify_exit_codes(self) -> None:
        self.write('a.txt', 'alpha')
        out = self.root / 'manifest.txt'
        self.assertEqual(main(['build', str(self.root), '--out', str(out)]), 0)
        self.assertEqual(main(['verify', str(out), '--directory', str(self.root)]), 0)
        self.write('a.txt', 'changed')
        self.assertEqual(main(['verify', str(out), '--directory', str(self.root)]), 1)


if __name__ == '__main__':
    unittest.main()
