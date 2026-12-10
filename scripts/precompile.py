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

usage: precompile.py <stdlib dir> <addons dir>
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


if __name__ == '__main__':
    print('precompile: Python {}'.format(sys.version.split()[0]))
    stdlib(sys.argv[1])
    addons(sys.argv[2])
