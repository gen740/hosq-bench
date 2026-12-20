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
        yield name, array([item] * n)
    yield "root-string", b'"' + b"plain text " * n + b'"'
    yield "root-escaped", b'"' + b"a\\nb\\t" * n + b'"'
    yield "root-bool", b" true "
    yield "root-null", b"null"
    yield "root-number", b"-1.25e-3"
    yield "root-int64", b"-9223372036854775808"
    yield "root-uint64", b"18446744073709551615"
