"""Use wire spellings a generic DOM writer may never choose."""

import struct


def cases():
    n = 2048

    def array(values):
        return b"[" + b",".join(values) + b"]"

    for name, item in (
        ("integers", b"123"),
        ("numbers", b"-1.23456789e-12"),
        ("strings", b'"text"'),
        ("surrogates", b'"\\ud83c\\udf0d"'),
        ("primitives", b"true,false,null"),
    ):
        yield "json", name, array([item] * n)
    yield "json", "root-string", b'"' + b"plain text " * n + b'"'
    yield "json", "root-escaped", b'"' + b"a\\nb\\t" * n + b'"'
    yield "json", "root-bool", b" true "
    yield "json", "root-null", b"null"
    yield "json", "root-number", b"-1.25e-3"
    yield "json", "root-int64", b"-9223372036854775808"
    yield "json", "root-uint64", b"18446744073709551615"

    for name, item in (
        ("integers", b"123"),
        ("strings", b'"text"'),
        ("literal", b"'text'"),
        ("multiline", b"'''first\nsecond'''"),
        ("hex", b"0xFE_ED"),
        ("groups", b"1_000_000"),
        ("wide-groups", b"0b" + b"_".join([b"1"] * 63)),
        ("unicode", b'"a\\u2603b"'),
        ("basic-multiline", b'"""first\\n\nsecond"""'),
        ("date", b"2024-02-29"),
        ("time", b"17:43:20.001"),
        ("local", b"2024-02-29 17:43:20"),
        ("offset", b"2024-02-29T17:43:20-00:00"),
    ):
        yield "toml", name, b"v = " + array([item] * n)
    yield "toml", "table-array", b"[[rows]]\nkey = 'text'\nvalue = 0o755\n" * 512
    yield "toml", "date-tail", b"v = " + array([b"123"] * n) + b"\nt = 2024-02-29"
    yield (
        "toml",
        "escaped-date-tail",
        b"v = " + array([b'"a\\tb"'] * n) + b"\nt = 2024-02-29",
    )
    yield "toml", "table-date", b"[table]\nv = " + array([b"2024-02-29"] * n)

    for name, item in (
        ("integers", b"123"),
        ("float", b"1.25"),
        ("tag-bool", b"!!bool True"),
        ("tag-null", b"!!null ~"),
        ("tag-map", b"!!map {a: 1}"),
        ("tag-int", b"!!int 123"),
        ("tag-str", b"!!str 123"),
        ("tag-quoted", b'!!float "1.25"'),
        ("tag-seq", b"!!seq [1, 2]"),
        ("implicit-pairs", b"key: 123"),
    ):
        yield "yaml", name, array([item] * n)
    yield "yaml", "tag-tail", array([b"123"] * n + [b"!!str 123"])
    yield "yaml", "aliases", b"base: &base [1, 2]\nv: " + array([b"*base"] * n)
    yield (
        "yaml",
        "map-aliases",
        b"base: &base {a: value, b: 2}\nv: " + array([b"*base"] * n),
    )
    yield "yaml", "scalar-aliases", b"base: &base value\nv: " + array([b"*base"] * n)
    yield "yaml", "block", b"- |\n  a\n  b\n" * n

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
        yield "cbor", name, b"\x99" + struct.pack(">H", n) + item * n
    yield "cbor", "indef-array", b"\x9f" + b"\x01" * n + b"\xff"
    mixed = b"\x01\x18\xfe\x39\x12\x34\x1a\xff\xff\xff\xff"
    yield "cbor", "mixed-ints", b"\x99" + struct.pack(">H", n) + mixed * (n // 4)
    yield (
        "cbor",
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
            "cbor",
            f"typed-{tag}",
            bytes([0xD8, tag, 0x59]) + struct.pack(">H", len(payload)) + payload,
        )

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
        yield "msgpack", name, b"\xdc" + struct.pack(">H", n) + item * n
    mixed = b"\x01\xcc\xfe\xd1\xff\xfe\xce\xff\xff\xff\xff"
    yield "msgpack", "mixed-ints", b"\xdc" + struct.pack(">H", n) + mixed * (n // 4)
    yield (
        "msgpack",
        "ext-tail",
        b"\xdc" + struct.pack(">H", n + 1) + b"\x01" * n + b"\xd4\x01x",
    )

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
        yield "bson", name, bson_array(marker, payload)
    yield "bson", "id-tail", bson_array(16, struct.pack("<i", 123), True)
