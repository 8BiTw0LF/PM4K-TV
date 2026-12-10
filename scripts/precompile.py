#!/usr/bin/env python3
"""
Precompile the APK's Python code (run by Kodi's packaging Makefile with the
native depends Python, which is the same version as the one in the APK).

Without this, Python compiles every module it imports the first time the app
starts after an install or update, which makes that start slow on TV boxes.

  python standard library  -> sourceless .pyc next to the module (.py removed:
                              smaller APK, nothing to compile, never edited)
  add-ons (PM4K etc.)      -> __pycache__/*.pyc next to the sources, which stay
                              for readable tracebacks

Both use unchecked-hash pycs: valid regardless of file times, which change when
Android unpacks the APK.

usage: precompile.py <python version, e.g. 3.11> <stdlib dir> <addons dir>

The .pyc format changes between Python versions, so this only runs with the
APK's exact major.minor version: it looks for that interpreter (PM4KTV_PYTHON,
the depends' native Python, pythonX.Y on PATH) and does nothing if none is found.
A wrong version would leave the app unable to start (0.1.16).
"""
import os
import py_compile
import sys

MODE = py_compile.PycInvalidationMode.UNCHECKED_HASH


def stdlib(root):
    done = failed = 0
    for base, _, files in os.walk(root):
        for name in files:
            if not name.endswith('.py'):
                continue
            src = os.path.join(base, name)
            try:
                py_compile.compile(src, cfile=src + 'c', dfile=os.path.relpath(src, root),
                                   doraise=True, invalidation_mode=MODE)
                os.remove(src)
                done += 1
            except py_compile.PyCompileError:
                failed += 1  # keep the source; Python reports the error if it is ever imported
    print('precompile: stdlib {} modules ({} left as source)'.format(done, failed))


def addons(root):
    done = failed = 0
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d != '__pycache__']
        for name in files:
            if not name.endswith('.py'):
                continue
            try:
                py_compile.compile(os.path.join(base, name), doraise=True, invalidation_mode=MODE)
                done += 1
            except py_compile.PyCompileError:
                failed += 1
    print('precompile: add-ons {} modules ({} not compilable)'.format(done, failed))


def find_python(want):
    import shutil
    import subprocess
    candidates = [os.environ.get('PM4KTV_PYTHON', ''), os.environ.get('NATIVEPREFIX', '') + '/bin/python3',
                  shutil.which('python' + want) or '']
    for exe in candidates:
        if not exe or not os.path.isfile(exe):
            continue
        try:
            out = subprocess.check_output([exe, '-c', 'import sys; print("%d.%d" % sys.version_info[:2])'])
        except Exception:
            continue
        if out.decode().strip() == want:
            return exe
    return None


if __name__ == '__main__':
    want, std_dir, addon_dir = sys.argv[1:4]
    have = '%d.%d' % sys.version_info[:2]
    if have != want:
        exe = os.environ.get('PM4KTV_PRECOMPILE_CHILD') is None and find_python(want)
        if not exe:
            print('precompile: no Python {} found (running {}), skipped'.format(want, have))
            sys.exit(0)
        os.environ['PM4KTV_PRECOMPILE_CHILD'] = '1'
        os.execv(exe, [exe, os.path.abspath(__file__)] + sys.argv[1:])
    print('precompile: Python {} (APK: {})'.format(sys.version.split()[0], want))
    stdlib(std_dir)
    addons(addon_dir)
