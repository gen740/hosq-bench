def cases():
    n = 2048

    def array(values):
        return b"[" + b",".join(values) + b"]"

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
        yield name, b"v = " + array([item] * n)
    yield "table-array", b"[[rows]]\nkey = 'text'\nvalue = 0o755\n" * 512
    yield "date-tail", b"v = " + array([b"123"] * n) + b"\nt = 2024-02-29"
    yield (
        "escaped-date-tail",
        b"v = " + array([b'"a\\tb"'] * n) + b"\nt = 2024-02-29",
    )
    yield "table-date", b"[table]\nv = " + array([b"2024-02-29"] * n)
