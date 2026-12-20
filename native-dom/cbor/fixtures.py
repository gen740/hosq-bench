import struct


def cases():
    n = 2048

    for name, item in (
        ("integers", b"\x01"),
        ("float16", b"\xf9\x3c\x00"),
        ("float32", b"\xfa\x3f\x80\0\0"),
        ("pairs32", b"\x82" + (b"\xfa" + struct.pack(">f", 1.25)) * 2),
        ("pairs64", b"\x82" + (b"\xfb" + struct.pack(">d", -2.5)) * 2),
        ("uint64", b"\x1b" + struct.pack(">Q", 2**63)),
        ("undefined", b"\xf7"),
        ("wrapped", b"\xd9\xd9\xf7\xc1\x01"),
        ("indef-map", b"\xbf\x61k\x9f\x01\xff\xff"),
        ("nested-typed", b"\xd8\x55\x48" + struct.pack("<ff", 1.25, -1.25)),
    ):
        yield name, b"\x99" + struct.pack(">H", n) + item * n
    yield "indef-array", b"\x9f" + b"\x01" * n + b"\xff"
    mixed = b"\x01\x18\xfe\x39\x12\x34\x1a\xff\xff\xff\xff"
    yield "mixed-ints", b"\x99" + struct.pack(">H", n) + mixed * (n // 4)
    yield (
        "typed-tail",
        b"\x99" + struct.pack(">H", n + 1) + b"\x01" * n + b"\xd8\x40\x42ab",
    )
    # All supported RFC 8746 tags, including big and little endian forms.
    # 76 is reserved. HOSQ does not accept the two binary128 tags.
    for tag in range(64, 88):
        if tag in (76, 83, 87):
            continue
        code = ("BHIQ" if tag < 72 else "bhiq" if tag < 80 else "efd")[tag & 3]
        value = (2**63 if code == "Q" else 7) if tag < 72 else -12 if tag < 80 else 1.25
        payload = struct.pack(("<" if tag & 4 else ">") + code, value) * n
        yield (
            f"typed-{tag}",
            bytes([0xD8, tag, 0x59]) + struct.pack(">H", len(payload)) + payload,
        )
