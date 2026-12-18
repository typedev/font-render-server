"""
Tests for variable-font instances in the client: fvar reading, matching, selection, requests
(font_render_client.instances, --instances).

    uv run pytest tests/test_instances.py -v
"""

import io
import sys

import pytest
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

from font_render_client import client, instances
from font_render_client.instances import InstanceError

AXES = [("wdth", 80, 100, 100, "Width"), ("wght", 200, 400, 800, "Weight")]
DEFAULT = [("Condensed", 80, 400), ("Regular", 100, 400), ("Bold", 100, 700)]


def make_font(insts=DEFAULT, variable=True) -> bytes:
    fb = FontBuilder(1000, isTTF=True)
    fb.setupGlyphOrder([".notdef", "A"])
    fb.setupCharacterMap({65: "A"})
    fb.setupGlyf({g: TTGlyphPen(None).glyph() for g in (".notdef", "A")})
    fb.setupHorizontalMetrics({".notdef": (500, 0), "A": (500, 0)})
    fb.setupHorizontalHeader()
    fb.setupNameTable({"familyName": "T", "styleName": "Regular"})
    if variable:
        fb.setupFvar(AXES, [{"stylename": n, "location": {"wdth": w, "wght": g}} for n, w, g in insts])
    fb.setupPost()
    buf = io.BytesIO()
    fb.save(buf)
    return buf.getvalue()


def test_read_instances():
    got = instances.read_instances(make_font())
    assert [i.name for i in got] == ["Condensed", "Regular", "Bold"]
    assert got[0].variations == "wdth=80,wght=400"
    assert got[0].title == "Condensed: wdth 80, wght 400"


def test_no_named_instances_is_the_default_location():
    assert [i.title for i in instances.read_instances(make_font([]))] == ["Default: wdth 100, wght 400"]


@pytest.mark.parametrize("data, text", [(make_font(variable=False), "not a variable font"),
                                        (b"garbage", "cannot read")])
def test_unusable_fonts(data, text):
    with pytest.raises(InstanceError, match=text):
        instances.read_instances(data)


def test_match_by_axis_values_not_by_order():
    a, b = (instances.read_instances(make_font(x)) for x in (DEFAULT, DEFAULT[::-1]))
    rows, warning = instances.match(["a", "b"], [a, b])
    assert not warning and [(x.name, y.name) for x, y in rows] == [(n, n) for n, *_ in DEFAULT]


def test_match_refuses_different_counts():
    a, b = (instances.read_instances(make_font(x)) for x in (DEFAULT, DEFAULT[:2]))
    with pytest.raises(InstanceError, match=r"different numbers of instances \(a: 3, b: 2\)"):
        instances.match(["a", "b"], [a, b])


def test_match_same_count_other_values_keeps_own_locations():
    other = [DEFAULT[0], DEFAULT[1], ("Bold", 100, 650)]
    a, b = (instances.read_instances(make_font(x)) for x in (DEFAULT, other))
    rows, warning = instances.match(["a", "b"], [a, b])
    assert "differ in 1 of 3" in warning
    assert [i.variations for i in rows[2]] == ["wdth=100,wght=700", "wdth=100,wght=650"]


def test_select():
    rows, _ = instances.match(["a"], [instances.read_instances(make_font())])
    pick = lambda spec: [(n, r[0].variations) for n, r in instances.select(rows, spec)]
    assert [n for n, _ in pick("all")] == [1, 2, 3]
    assert [n for n, _ in pick("2-3; bold")] == [2, 3]
    assert pick("wdth=85, wght=350;1") == [(0, "wdth=85,wght=350"), (1, "wdth=80,wght=400")]
    for bad in ("4", "0", "Black", "wdth=x", ";"):
        with pytest.raises(InstanceError):
            instances.select(rows, bad)


class _Resp:
    status_code, content, headers, text = 200, b"PNG", {}, ""

    def json(self):
        return {"status": "ok"}


def _run(monkeypatch, tmp_path, fonts, *argv):
    sent, paths = [], []
    for i, data in enumerate(fonts):
        p = tmp_path / f"v{i}" / "f.ttf"
        p.parent.mkdir()
        p.write_bytes(data)
        paths.append(str(p))
    monkeypatch.setattr(client.requests, "get", lambda *a, **k: _Resp())
    monkeypatch.setattr(client.requests, "post", lambda url, files, data, **k: sent.append((files, data)) or _Resp())
    monkeypatch.setattr(sys, "argv", ["font-render", *paths, "-o", str(tmp_path / "out"), *argv])
    client.main()
    return sent, sorted(p.name for p in (tmp_path / "out").glob("*"))


def test_cli_one_picture_per_instance(monkeypatch, tmp_path):
    sent, out = _run(monkeypatch, tmp_path, [make_font(), make_font()], "--instances", "all",
                     "--ppem", "9-32", "--zoom", "4")
    assert [d["variations"] for _, d in sent] == [";".join([v] * 2) for v in (
        "wdth=80,wght=400", "wdth=100,wght=400", "wdth=100,wght=700")]
    assert [f[1][0] for f in sent[0][0]] == [f"v{i}/f.ttf [Condensed: wdth 80, wght 400]" for i in (0, 1)]
    assert all(d["ppem"] == "9-32" and d["zoom"] == 4 for _, d in sent)
    assert len(out) == 3 and out[0].endswith("_v0_f_vs_v1_f_01_Condensed_chromium.png")


def test_cli_refuses_before_rendering(monkeypatch, tmp_path, capsys):
    with pytest.raises(SystemExit):
        _run(monkeypatch, tmp_path, [make_font(), make_font(DEFAULT[:1])], "--instances", "all")
    assert "different numbers of instances" in capsys.readouterr().out


def test_cli_without_instances_sends_no_variations(monkeypatch, tmp_path):
    sent, out = _run(monkeypatch, tmp_path, [make_font()])
    assert len(sent) == 1 and "variations" not in sent[0][1]
    assert out[0].endswith("_f_chromium.png")
