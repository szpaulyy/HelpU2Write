"""Build and verify a deterministic HelpU2Write source archive from an explicit list."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path, PurePosixPath
import re
from shutil import copyfileobj
from stat import S_IFMT, S_IFREG
from tempfile import NamedTemporaryFile
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
FILE_LIST = 'tools/release-files.txt'
CHECKSUMS = 'SHA256SUMS'
LIMIT = 20 * 1024 * 1024
PATH_CHARS = re.compile(r'[a-zA-Z0-9._/-]+')
ICONS = {
    'desktop/inkisle.ico', 'inkisle-192.png', 'inkisle-512.png',
    'mobile/icon-192.png', 'mobile/icon-512.png',
}
PUBLIC_FIXTURES = {'engine/.env.example'}
SOURCE_EXTENSIONS = {
    '.css', '.cjs', '.cs', '.html', '.java', '.js', '.md', '.ps1', '.py', '.svg', '.txt',
    '.webmanifest', '.xml', '.yml',
}
EXCLUDED_PARTS = {
    '.git', '.venv', '__pycache__', 'outputs', 'private', 'uploads', '.agent_runs',
    'fonts', 'fontlab', 'node_modules',
}
CREDENTIAL_PATTERNS = [
    re.compile(rb'-----BEGIN (?:[\w]+ )?PRIVATE KEY-----'),
    re.compile(rb'(?:sk-proj-|sk-ant-(?:api\d{2}-)?|sk-)[A-Za-z0-9_-]{24,}'),
    re.compile(rb'gh[pousr]_[A-Za-z0-9]{30,}'),
]
PNG_SIGNATURE = bytes.fromhex('89504e470d0a1a0a')


def validate_path(name):
    """Accept relative POSIX names whose content class is distributable."""
    path = PurePosixPath(name)
    if (not PATH_CHARS.fullmatch(name) or not path.parts or path.is_absolute()
            or str(path) != name
            or '..' in path.parts):
        raise ValueError(f'invalid source path: {name!r}')
    if (name in {'website/ink2.png','website/ink3.png','website/ink4.png'} or name in ICONS or name in PUBLIC_FIXTURES or name in {'LICENSE', '.gitignore', 'android/.gitignore'}
            or name == 'engine/fonts/README.md'):
        return
    if (path.suffix not in SOURCE_EXTENSIONS or path.name.startswith(('.env', '.local-api-'))
            or any(part in EXCLUDED_PARTS for part in path.parts)
            or any(part.startswith('.') and part != '.github' for part in path.parts)):
        raise ValueError(f'unsupported source file: {name!r}')


def inventory():
    entries = []
    for entry in (ROOT / FILE_LIST).read_text(encoding='utf-8-sig').splitlines():
        name = entry.strip()
        if name and not name.startswith('#'):
            validate_path(name)
            entries.append(name)
    if len(entries) != len(set(x.casefold() for x in entries)):
        raise ValueError('the source list contains duplicate or case-colliding paths')
    if not {FILE_LIST, 'LICENSE', 'README.md', 'tools/package_source.py'} <= set(entries):
        raise ValueError('the source list is missing release documentation or tools')
    return sorted(entries)


def read_source(name):
    path = ROOT / name
    if any(item.is_symlink() for item in (path, *path.parents) if ROOT in item.parents):
        raise ValueError(f'symlink in source path: {name}')
    if not path.resolve().is_relative_to(ROOT) or not path.is_file():
        raise ValueError(f'missing or external source: {name}')
    if path.stat().st_size > LIMIT:
        raise ValueError(f'source file exceeds {LIMIT} bytes: {name}')
    data = path.read_bytes()
    validate_content(name, data)
    return data


def validate_content(name, data):
    if name == 'desktop/inkisle.ico':
        if not data.startswith(b'\0\0\1\0') or len(data) < 22:
            raise ValueError(f'wrong desktop icon type: {name}')
        return
    if name in {'website/ink2.png','website/ink3.png','website/ink4.png'}:
        if not data.startswith(PNG_SIGNATURE) or data[16:24] != bytes.fromhex('0000044c000001c4'):
            raise ValueError(f'wrong preview image size: {name}')
        return
    if name in ICONS:
        side = int(name.rsplit('-', 1)[-1].removesuffix('.png'))
        dim = side.to_bytes(4, 'big')
        if not data.startswith(PNG_SIGNATURE) or data[12:24] != b'IHDR' + dim + dim:
            raise ValueError(f'wrong icon type or size: {name}')
        return
    data.decode('utf-8-sig')
    if b'\x00' in data or any(pattern.search(data) for pattern in CREDENTIAL_PATTERNS):
        raise ValueError(f'credential-like or binary content in {name}')


def checksum_line(name, data):
    return f'{sha256(data).hexdigest()}  {name}\n'.encode('ascii')


def write_member(archive, name, data):
    entry = ZipInfo(name, date_time=(2000, 1, 1, 0, 0, 0))
    entry.create_system = 3
    entry.external_attr = 0o100644 << 16
    archive.writestr(entry, data, compress_type=ZIP_DEFLATED, compresslevel=9)


def make_archive(output, names):
    if output.suffix.lower() != '.zip' or output.exists() or output.is_symlink():
        raise ValueError('choose a new .zip output path')
    output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=output.parent, suffix='.zip', delete=False) as temp:
        staged = Path(temp.name)
    try:
        checksums = []
        with ZipFile(staged, 'w') as archive:
            for name in names:
                data = read_source(name)
                write_member(archive, name, data)
                checksums.append(checksum_line(name, data))
            write_member(archive, CHECKSUMS, b''.join(checksums))
        verify_archive(staged, names)
        # Exclusive creation avoids overwriting an archive created since the initial check.
        with output.open('xb') as target, staged.open('rb') as verified:
            copyfileobj(verified, target)
    finally:
        staged.unlink(missing_ok=True)


def verify_archive(path, names):
    with ZipFile(path) as archive:
        expected = {*names, CHECKSUMS}
        if len(archive.namelist()) != len(expected) or set(archive.namelist()) != expected:
            raise ValueError('archive contents differ from the source list')
        for item in archive.infolist():
            mode = S_IFMT(item.external_attr >> 16)
            if mode not in (0, S_IFREG):
                raise ValueError(f'archive member is not a regular file: {item.filename}')
            if item.file_size > LIMIT:
                raise ValueError(f'archive member exceeds the source size limit: {item.filename}')
        received = []
        for name in names:
            data = archive.read(name)
            validate_content(name, data)
            received.append(checksum_line(name, data))
        if archive.read(CHECKSUMS) != b''.join(received):
            raise ValueError('archive checksum mismatch')


def main():
    parser = ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--output', type=Path, help='write a new .zip archive')
    action.add_argument('--verify', type=Path, help='verify an existing archive')
    args = parser.parse_args()
    try:
        names = inventory()
        if args.output:
            make_archive(args.output, names)
        else:
            verify_archive(args.verify, names)
    except (BadZipFile, OSError, ValueError) as error:
        parser.exit(1, f'Source archive: {error}\n')
    print(f'Verified {len(names)} source files plus {CHECKSUMS}.')


if __name__ == '__main__':
    main()
