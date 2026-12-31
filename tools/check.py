"""Run portable checks or full local regressions without an external provider."""
from argparse import ArgumentParser
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PORTABLE_TESTS = ('test_photo_x.py', 'test_portable_ink.py', 'test_real_ink.py')


def run(*args):
    print('+', *args, flush=True)
    subprocess.run(args, cwd=ROOT, check=True, env={
        **os.environ,
        'PYTHONPATH': str(ROOT / 'engine') + os.pathsep + str(ROOT),
        'PYTHONUTF8': '1',
        'PYTHONDONTWRITEBYTECODE': '1',
    })


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--full', action='store_true', help='include tests requiring the local Dragon workspace')
    args = parser.parse_args()
    node = shutil.which('node')
    if not node:
        parser.error('Node.js is required for browser module and API tests')
    scripts = sorted(path for path in ROOT.glob('*.js') if path.name != 'writer_catalog.js')
    scripts.extend(sorted((ROOT / 'mobile').glob('*.js')))
    for script in scripts:
        run(node, '--check', str(script.relative_to(ROOT)))
    tests = sorted((ROOT / 'tests').glob('test_*.js'))
    if not tests:
        parser.error('Node.js tests are missing')
    if not args.full:
        missing = [name for name in PORTABLE_TESTS if not (ROOT / 'tests' / name).is_file()]
        if missing:
            parser.error('portable test files are missing: ' + ', '.join(missing))
    run(node, '--test', *(str(path.relative_to(ROOT)) for path in tests))
    patterns = ('test_*.py',) if args.full else PORTABLE_TESTS
    for pattern in patterns:
        run(sys.executable, '-m', 'unittest', 'discover', '-s', 'tests', '-p', pattern, '-v')
    run(sys.executable, 'tools/test_package_source.py', '-v')
    run(sys.executable, 'tools/test_mobile_server.py', '-v')


if __name__ == '__main__':
    try:
        main()
    except subprocess.CalledProcessError as error:
        raise SystemExit(error.returncode) from None
