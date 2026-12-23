"""Sets the size of the main stack in a Mach-O program: stack.py PROGRAM SIZE"""
import struct
import sys

LC_MAIN = 0x80000028
path, size = sys.argv[1], int(sys.argv[2], 0)
with open(path, "r+b") as f:
    head = f.read(32)
    count = struct.unpack_from("<I", head, 16)[0]
    at = 32
    for _ in range(count):
        f.seek(at)
        kind, length = struct.unpack("<II", f.read(8))
        if kind == LC_MAIN:
            f.seek(at + 16)
            f.write(struct.pack("<Q", size))
            break
        at += length
    else:
        sys.exit("no LC_MAIN in " + path)
