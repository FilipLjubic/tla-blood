#!/bin/sh
# Builds ttlab into OUT (default ./ttlab): build.sh [OUT] [blood build options..]
# The program gets a stack of 1 GB of address space, so that deep recursion in a specification fits.
set -e
here=$(cd "$(dirname "$0")" && pwd)
out=${1:-$here/ttlab}
[ $# -gt 0 ] && shift
[ $# -eq 0 ] && set -- --opt 3 --lto thin
blood build "$@" -o "$out" "$here"
[ "$(uname)" = Darwin ] || exit 0
python3 -I "$here/stack.py" "$out" 0x40000000
codesign --force --sign - "$out" 2>/dev/null
