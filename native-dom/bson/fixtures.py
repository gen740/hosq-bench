import struct


def cases():
    n = 2048

    def doc(body):
        return struct.pack("<i", len(body) + 5) + body + b"\0"

    def bson_array(marker, payload, tail=False):
        body = b"".join(
            (bytes([marker]) + str(i).encode() + b"\0" + payload) for i in range(n)
        )
        return doc(
            b"\x04v\0" + doc(body) + (b"\x07id\0" + bytes(range(12)) if tail else b"")
        )

    for name, marker, payload in (
        ("integers", 16, struct.pack("<i", 123)),
        ("bin", 5, b"\x04\0\0\0\0data"),
        ("uuid", 5, b"\x10\0\0\0\x04" + bytes(range(16))),
        (
            "pairs64",
            4,
            doc(
                b"\x010\0"
                + struct.pack("<d", 1.0)
                + b"\x011\0"
                + struct.pack("<d", 2.0)
            ),
        ),
        ("old-bin", 5, b"\x08\0\0\0\x02\x04\0\0\0data"),
        ("object-id", 7, bytes(range(12))),
        ("datetime", 9, struct.pack("<q", -1)),
        ("timestamp", 17, struct.pack("<II", 123, 456)),
        ("decimal128", 19, bytes(range(16))),
    ):
        yield name, bson_array(marker, payload)
    yield "id-tail", bson_array(16, struct.pack("<i", 123), True)
