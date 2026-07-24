'''Build and verify SHA-256 manifests for directory trees.'''
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path, PurePosixPath
from typing import Iterable, List, Sequence, Tuple

CHUNK_SIZE = 1024 * 1024
SEPARATOR = '  '
NEWLINE = chr(10)
CARRIAGE_RETURN = chr(13)
HEX_DIGITS = set('0123456789abcdef')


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


def format_entry(digest: str, rel_path: str) -> str:
    '''Format one manifest line.'''
    if NEWLINE in rel_path or CARRIAGE_RETURN in rel_path:
        raise ManifestError(f'path contains a newline: {rel_path!r}')
    return f'{digest}{SEPARATOR}{rel_path}{NEWLINE}'


def build_manifest(
    root: Path,
    out: Path,
    exclude: Sequence[Path] | None = None,
) -> int:
    '''Write a manifest for root and return the number of entries.'''
    resolved_root = root.resolve()
    if not resolved_root.is_dir():
        raise ManifestError(f'not a directory: {root}')
    resolved_out = out.resolve()
    excluded = list(exclude or [])
    if resolved_out.is_relative_to(resolved_root):
        excluded.append(resolved_out)
    lines: List[str] = []
    for path in iter_files(resolved_root, excluded):
        rel_path = path.relative_to(resolved_root).as_posix()
        lines.append(format_entry(hash_file(path), rel_path))
    resolved_out.parent.mkdir(parents=True, exist_ok=True)
    resolved_out.write_text(''.join(lines), encoding='utf-8')
    return len(lines)


def parse_manifest(path: Path) -> List[Tuple[str, str]]:
    '''Read manifest entries as digest and relative path pairs.'''
    entries: List[Tuple[str, str]] = []
    with path.open('r', encoding='utf-8') as handle:
        for line_number, raw_line in enumerate(handle, start=1):
            line = raw_line.rstrip(CARRIAGE_RETURN + NEWLINE)
            if not line:
                continue
            if SEPARATOR not in line:
                raise ManifestError(f'line {line_number}: missing separator')
            digest, rel_path = line.split(SEPARATOR, 1)
            if len(digest) != 64 or any(char not in HEX_DIGITS for char in digest):
                raise ManifestError(f'line {line_number}: invalid digest')
            if not rel_path:
                raise ManifestError(f'line {line_number}: empty path')
            entries.append((digest, rel_path))
    return entries


def safe_relative(rel_path: str) -> Path:
    '''Convert a manifest path to a local path without allowing escapes.'''
    candidate = PurePosixPath(rel_path)
    if candidate.is_absolute() or '..' in candidate.parts or not candidate.parts:
        raise ManifestError(f'unsafe manifest path: {rel_path}')
    return Path(*candidate.parts)


def verify_manifest(root: Path, manifest: Path) -> List[str]:
    '''Return human-readable problems found while checking manifest.'''
    resolved_root = root.resolve()
    resolved_manifest = manifest.resolve()
    try:
        entries = parse_manifest(resolved_manifest)
    except (OSError, ManifestError) as exc:
        return [str(exc)]

    problems: List[str] = []
    seen = set()
    for digest, rel_path in entries:
        if rel_path in seen:
            problems.append(f'duplicate entry: {rel_path}')
            continue
        seen.add(rel_path)
        try:
            target = resolved_root / safe_relative(rel_path)
        except ManifestError as exc:
            problems.append(str(exc))
            continue
        if target.is_symlink() or not target.is_file():
            problems.append(f'missing file: {rel_path}')
            continue
        if hash_file(target) != digest:
            problems.append(f'hash mismatch: {rel_path}')

    excluded = [resolved_manifest] if resolved_manifest.is_relative_to(resolved_root) else []
    for path in iter_files(resolved_root, excluded):
        rel_path = path.relative_to(resolved_root).as_posix()
        if rel_path not in seen:
            problems.append(f'unexpected file: {rel_path}')
    return problems


def build_command(args: argparse.Namespace) -> int:
    '''Run the build subcommand.'''
    try:
        count = build_manifest(
            Path(args.directory),
            Path(args.out),
            [Path(path) for path in args.exclude],
        )
    except (OSError, ManifestError) as exc:
        print(f'manifest: {exc}', file=sys.stderr)
        return 2
    print(f'wrote {count} entries to {args.out}')
    return 0


def verify_command(args: argparse.Namespace) -> int:
    '''Run the verify subcommand.'''
    try:
        problems = verify_manifest(Path(args.directory), Path(args.manifest))
    except OSError as exc:
        print(f'manifest: {exc}', file=sys.stderr)
        return 2
    if problems:
        for problem in problems:
            print(problem, file=sys.stderr)
        print(f'verification failed: {len(problems)} problem(s)', file=sys.stderr)
        return 1
    print('manifest ok')
    return 0


def build_parser() -> argparse.ArgumentParser:
    '''Create the command-line parser.'''
    parser = argparse.ArgumentParser(
        prog='manifest',
        description='Build and verify SHA-256 manifests for directory transfer checks.',
    )
    subparsers = parser.add_subparsers(dest='command', required=True)

    build = subparsers.add_parser('build', help='write a manifest for a directory')
    build.add_argument('directory', help='folder to scan')
    build.add_argument('--out', required=True, help='manifest file to write')
    build.add_argument(
        '--exclude',
        action='append',
        default=[],
        help='path to skip; may be repeated',
    )
    build.set_defaults(func=build_command)

    verify = subparsers.add_parser('verify', help='check files against a manifest')
    verify.add_argument('manifest', help='manifest file to read')
    verify.add_argument(
        '--directory',
        default='.',
        help='root folder to check (default: current directory)',
    )
    verify.set_defaults(func=verify_command)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    '''Run the CLI and return an exit code.'''
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == '__main__':
    raise SystemExit(main())
