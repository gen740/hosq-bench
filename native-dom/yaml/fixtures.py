def cases():
    n = 2048

    def array(values):
        return b"[" + b",".join(values) + b"]"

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
        yield name, array([item] * n)
    yield "tag-tail", array([b"123"] * n + [b"!!str 123"])
    yield "aliases", b"base: &base [1, 2]\nv: " + array([b"*base"] * n)
    yield (
        "map-aliases",
        b"base: &base {a: value, b: 2}\nv: " + array([b"*base"] * n),
    )
    yield "scalar-aliases", b"base: &base value\nv: " + array([b"*base"] * n)
    yield "block", b"- |\n  a\n  b\n" * n
