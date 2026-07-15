'''Build SHA-256 manifests for directory trees.'''
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path
from typing import Iterable, List, Sequence

CHUNK_SIZE = 1024 * 1024
SEPARATOR = '  '
NEWLINE = chr(10)


class ManifestError(Exception):
    '''Raised when a manifest or directory cannot be processed.'''


def iter_files(root: Path, exclude: Iterable[Path] | None = None) -> List[Path]:
    '''Return regular files below root in sorted order.'''
    resolved_root = root.resolve()
    excluded = {path.resolve() for path in (exclude or [])}
    files: List[Path] = []
    for path in sorted(resolved_root.rglob('*')):
        if path.is_symlink() or not path.is_file():
            continue
        if path.resolve() in excluded:
            continue
        files.append(path)
    return files


def hash_file(path: Path) -> str:
    '''Return the lowercase SHA-256 digest for path.'''
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(CHUNK_SIZE), b''):
            digest.update(chunk)
    return digest.hexdigest()


def build_manifest(root: Path, out: Path) -> int:
    '''Write a manifest for root and return the number of entries.'''
    resolved_root = root.resolve()
    if not resolved_root.is_dir():
        raise ManifestError(f'not a directory: {root}')
    resolved_out = out.resolve()
    excluded = [resolved_out] if resolved_out.is_relative_to(resolved_root) else []
    lines: List[str] = []
    for path in iter_files(resolved_root, excluded):
        rel_path = path.relative_to(resolved_root).as_posix()
        lines.append(f'{hash_file(path)}{SEPARATOR}{rel_path}{NEWLINE}')
    resolved_out.parent.mkdir(parents=True, exist_ok=True)
    resolved_out.write_text(''.join(lines), encoding='utf-8')
    return len(lines)


def build_command(args: argparse.Namespace) -> int:
    '''Run the build subcommand.'''
    try:
        count = build_manifest(Path(args.directory), Path(args.out))
    except (OSError, ManifestError) as exc:
        print(f'manifest: {exc}', file=sys.stderr)
        return 2
    print(f'wrote {count} entries to {args.out}')
    return 0


def build_parser() -> argparse.ArgumentParser:
    '''Create the command-line parser.'''
    parser = argparse.ArgumentParser(prog='manifest')
    subparsers = parser.add_subparsers(dest='command', required=True)
    build = subparsers.add_parser('build')
    build.add_argument('directory')
    build.add_argument('--out', required=True)
    build.set_defaults(func=build_command)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    '''Run the CLI and return an exit code.'''
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == '__main__':
    raise SystemExit(main())
