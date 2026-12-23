import struct


def cases():
    n = 2048

    for name, item in (
        ("integers", b"\x01"),
        ("bin", b"\xc4\x04data"),
        ("float32", b"\xca" + struct.pack(">f", 1.25)),
        ("pairs32", b"\x92" + (b"\xca" + struct.pack(">f", 1.25)) * 2),
        ("pairs64", b"\x92" + (b"\xcb" + struct.pack(">d", -2.5)) * 2),
        ("uint64", b"\xcf" + struct.pack(">Q", 2**63)),
        ("fixext1", b"\xd4\x0ax"),
        ("fixext2", b"\xd5\x0axy"),
        ("fixext4", b"\xd6\x0adata"),
        ("fixext8", b"\xd7\x0a" + b"data" * 2),
        ("fixext16", b"\xd8\x0a" + b"data" * 4),
        ("ext8", b"\xc7\x04\x0adata"),
        ("ext16", b"\xc8\0\x04\x0adata"),
        ("ext32", b"\xc9\0\0\0\x04\x0adata"),
        ("time32", b"\xd6\xff" + struct.pack(">I", 123)),
        ("time64", b"\xd7\xff" + struct.pack(">Q", (999 << 34) + 123)),
        ("time96", b"\xc7\x0c\xff" + struct.pack(">Iq", 999, -1)),
    ):
        yield name, b"\xdc" + struct.pack(">H", n) + item * n
    mixed = b"\x01\xcc\xfe\xd1\xff\xfe\xce\xff\xff\xff\xff"
    yield "mixed-ints", b"\xdc" + struct.pack(">H", n) + mixed * (n // 4)
    yield (
        "ext-tail",
        b"\xdc" + struct.pack(">H", n + 1) + b"\x01" * n + b"\xd4\x01x",
    )
