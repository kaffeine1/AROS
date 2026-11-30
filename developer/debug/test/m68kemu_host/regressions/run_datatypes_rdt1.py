#!/usr/bin/env python3
"""Run the production datatypes.library thunks and BOOPSI stand-in code (RDT1) on IBrowse's ordinary ILBM calls."""
# Copyright (C) 2026, The AROS Development Team. All rights reserved.
# The thunks, the stand-in code (m68k_object_of and the class helpers it uses, forget_object, value_to_m68k) and
# DTM_PROCLAYOUT come verbatim from m68kemu_boopsi.c, the memory accessors from m68kemu_intern.h; datatypes, the
# shadow table, the heap and the CPU registers are fixture doubles.
import argparse
import importlib.util
import os
from pathlib import Path
import re
import shlex
import subprocess  # nosec B404 - the developer explicitly selects a compiler
import tempfile

ACCESSORS = ('m68k_in_mem', 'm68k_read16', 'm68k_read32', 'm68k_write_allowed', 'm68k_write16',
             'm68k_write32', 'm68k_to_host', 'm68k_to_host_or_shadow')
DEFINES = ('O_HEADER', 'O_BODY', 'CL_SIZE', 'CL_ENTRY', 'CL_ID', 'SHADOW_BOBJ', 'SHADOW_BCLASS', 'SHADOW_DTBITMAP')
BOOPSI = ('native_to_m68k', 'bobj_of', 'class_slot', 'class_rec', 'mirror_free', 'class_body', 'm68k_class_of', 'm68k_object_of',
          'dt_forget', 'forget_object', 'value_to_m68k', 'dt_retire', 'dt_proclayout', 'dt_native', 'dt_log', 'dt_bitmap_out', 'dt_bmh_out',
          'dt_pens_out', 'thunk_dt_NewDTObjectA', 'thunk_dt_DisposeDTObject', 'dt_raw_userdata', 'thunk_dt_SetDTAttrsA',
          'thunk_dt_GetDTAttrsA')


def run(args, output):
    here = Path(__file__).resolve().parent
    spec = importlib.util.spec_from_file_location('openlibrary_test_functions', here / 'run_openlibrary_versions.py')
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    boopsi = (args.source_root / 'rom/m68kemu/m68kemu_boopsi.c').read_text()
    intern = (args.source_root / 'rom/m68kemu/m68kemu_intern.h').read_text()
    output.mkdir(parents=True, exist_ok=True)
    (output / 'rdt1_access.inc').write_text(''.join(helper.extract_function(intern, n, 'm68kemu_intern.h') for n in ACCESSORS))
    defines = []
    for n in DEFINES:
        m = re.search(r'(?m)^#define ' + re.escape(n) + r'\b.*$', boopsi)
        if not m:
            raise ValueError('#define %s not found' % n)
        defines.append(m[0] + '\n')
    (output / 'rdt1.inc').write_text(''.join(defines) + ''.join(helper.extract_function(boopsi, n, 'm68kemu_boopsi.c') for n in BOOPSI))
    if args.prepare_only:
        return
    sanitizer = ['-fsanitize=address,undefined', '-fno-sanitize-recover=all'] if args.sanitize else []
    command = shlex.split(args.cc) + ['-std=c99', '-Wall', '-Wextra', '-Werror', '-Wno-unused-function', '-Wno-unused-parameter', '-g', '-O1',
                                       '-I' + str(output), str(here / 'test_datatypes_rdt1.c'), '-o', str(output / 'test_datatypes_rdt1')] + sanitizer
    subprocess.run(command, check=True)  # nosec B603 - developer-selected compiler argv
    env = os.environ.copy()
    env.setdefault('ASAN_OPTIONS', 'detect_leaks=0')
    subprocess.run([str(output / 'test_datatypes_rdt1')], check=True, env=env)  # nosec B603 - binary built above


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, default=Path(__file__).resolve().parents[5])
    parser.add_argument('--build-dir', type=Path)
    parser.add_argument('--cc', default=os.environ.get('CC', 'cc'))
    parser.add_argument('--sanitize', action='store_true')
    parser.add_argument('--prepare-only', action='store_true')
    args = parser.parse_args()
    if args.build_dir:
        run(args, args.build_dir.resolve())
    else:
        with tempfile.TemporaryDirectory(prefix='m68kemu-datatypes-rdt1-') as path:
            run(args, Path(path))


if __name__ == '__main__':
    main()
