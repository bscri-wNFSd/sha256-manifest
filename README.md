# sha256-manifest

sha256-manifest builds a SHA-256 manifest for a directory and checks the files again after a transfer. It is a small learning project, so the code stays close to the standard library and the CLI is easy to follow.

The tool has two subcommands. `build` scans a folder and writes one line per file. `verify` reads that file and reports missing files, extra files, duplicate entries, unsafe paths, and hash mismatches.

## Quick start

```sh
python -m src.manifest_tool build src/ --out manifest.txt
python -m src.manifest_tool verify manifest.txt --directory .
```

The first command prints a short summary:

```text
wrote 5 entries to manifest.txt
```

A manifest line contains the SHA-256 digest, two spaces, and the path relative to the scanned folder:

```text
6b86b273ff34fce19d6b804eff5a3f5747ada4eaa22f1d49c01e52ddb7875b4b  README.md
```

## Flags

| Command | Flag | Required | Meaning |
| --- | --- | --- | --- |
| build | directory | yes | Folder to scan |
| build | --out | yes | Manifest file to write |
| build | --exclude | no | Path to skip; repeatable |
| verify | manifest | yes | Manifest file to read |
| verify | --directory | no | Root folder to check; default `.` |

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | The command finished without problems |
| 1 | Verification found one or more problems |
| 2 | Input, path, or filesystem error |

When verification fails, each problem is printed on its own line:

```text
hash mismatch: README.md
verification failed: 1 problem(s)
```

## What gets checked

The builder skips symlinks and sorts paths before writing. The verifier also reports files that are present in the folder but missing from the manifest. It does not compare permissions, timestamps, or file owners.

## Tests

```sh
python -m unittest discover -s tests -v
```

The tests use temporary directories, so they do not touch project files.
