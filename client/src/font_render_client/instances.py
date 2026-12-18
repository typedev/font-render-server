"""Instances of variable fonts: read them from fvar, match two or more fonts, select by name.

The server draws an instance from the variable font itself (the `variations` field of /render):
DirectWrite applies gvar, cvar and the glyph programs at that location, so the hinting is the
font's own, not that of a static cut. Reading fvar needs fontTools: the `vf` extra of this
package (`font-render-client[vf]`); the server package has it anyway.
"""

import io
import re
from dataclasses import dataclass


class InstanceError(ValueError):
    """Shown to the user as is."""


@dataclass(frozen=True)
class Instance:
    name: str
    location: tuple[tuple[str, float], ...]  # (tag, value) in fvar axis order

    @property
    def variations(self) -> str:
        """One entry of the server's `variations` field: 'wdth=80,wght=700'."""
        return ",".join(f"{tag}={_num(v)}" for tag, v in self.location)

    @property
    def title(self) -> str:
        where = ", ".join(f"{tag} {_num(v)}" for tag, v in self.location)
        return f"{self.name}: {where}" if self.name else where

    @property
    def slug(self) -> str:
        return re.sub(r"[^\w.=-]+", "_", self.name or self.variations).strip("_")


Row = tuple[Instance, ...]  # one picture: an instance per font


def _num(v: float) -> str:
    return f"{v:.4f}".rstrip("0").rstrip(".")


def _open(data: bytes):
    try:
        from fontTools.ttLib import TTFont
    except ImportError:
        raise InstanceError("variable-font instances need fontTools: "
                            "install font-render-client[vf]") from None
    try:
        return TTFont(io.BytesIO(data), lazy=True, fontNumber=0)
    except Exception as e:  # fontTools raises many types on broken input
        raise InstanceError(f"cannot read the font ({type(e).__name__})") from e


def read_instances(data: bytes) -> list[Instance]:
    """Named instances in fvar order; the default location if the font names none."""
    font = _open(data)
    if "fvar" not in font:
        raise InstanceError("not a variable font")
    fvar, names = font["fvar"], font["name"]
    if not fvar.instances:
        return [Instance("Default", tuple((a.axisTag, a.defaultValue) for a in fvar.axes))]
    return [Instance(names.getDebugName(i.subfamilyNameID) or "",
                     tuple((a.axisTag, i.coordinates.get(a.axisTag, a.defaultValue)) for a in fvar.axes))
            for i in fvar.instances]


def _key(inst: Instance) -> tuple:
    return tuple(sorted((tag, round(v, 3)) for tag, v in inst.location))


def match(labels: list[str], fonts: list[list[Instance]]) -> tuple[list[Row], str]:
    """Same instance of every font -> one row per picture, in the first font's order, + a warning.

    Matched by axis values. If the counts agree but the values do not, the fonts are matched by
    position, each at its own location, and the warning says so. Different counts: InstanceError.
    """
    if len({len(f) for f in fonts}) > 1:
        counts = ", ".join(f"{label}: {len(f)}" for label, f in zip(labels, fonts))
        raise InstanceError(f"the fonts have different numbers of instances ({counts})")
    keyed = [{_key(i): i for i in f} for f in fonts]
    first = keyed[0]
    if all(len(k) == len(fonts[0]) and k.keys() == first.keys() for k in keyed):
        return [tuple(k[key] for k in keyed) for key in first], ""
    rows = list(zip(*fonts))
    differ = sum(len({_key(i) for i in row}) > 1 for row in rows)
    if not differ:  # duplicate locations inside a font, the same in all of them
        return rows, ""
    return rows, (f"axis values differ in {differ} of {len(rows)} instances: matched by position, "
                  "every font at its own location")


def select(rows: list[Row], spec: str) -> list[tuple[int, Row]]:
    """(1-based number, row) per item of 'all' or a ';'-separated list of numbers ('3', '1-6'),
    names of the first font ('Condensed Bold') and locations ('wdth=85,wght=350', number 0)."""
    out: dict[tuple[int, str], Row] = {}

    def add(n: int):
        out[n, ""] = rows[n - 1]

    for item in (x.strip() for x in spec.split(";")):
        if not item:
            continue
        if item.lower() == "all":
            for n in range(1, len(rows) + 1):
                add(n)
        elif m := re.fullmatch(r"(\d+)(?:\s*-\s*(\d+))?", item):
            a, b = int(m[1]), int(m[2] or m[1])
            if not 1 <= a <= b <= len(rows):
                raise InstanceError(f"no instance {item}: the font has 1-{len(rows)}")
            for n in range(a, b + 1):
                add(n)
        elif "=" in item:
            try:
                loc = tuple((tag.strip(), float(v)) for tag, v in (p.split("=") for p in item.split(",")))
            except ValueError:
                raise InstanceError(f"bad location {item!r}, expected like wdth=85,wght=350") from None
            inst = Instance("", loc)
            out[0, inst.variations] = (inst,) * len(rows[0])
        else:
            hits = [n for n, row in enumerate(rows, 1) if row[0].name.lower() == item.lower()]
            if not hits:
                raise InstanceError(f"no instance named {item!r} (see --list-instances)")
            for n in hits:
                add(n)
    if not out:
        raise InstanceError("no instances selected")
    return [(n, row) for (n, _), row in out.items()]
