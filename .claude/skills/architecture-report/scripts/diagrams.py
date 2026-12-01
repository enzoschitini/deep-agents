"""Draws class, flow and sequence diagrams as inline SVG from plain dictionaries.

How to test, from this folder (standard library only, no cost):
    python diagrams.py

Checks: a small grid is routed without lines over boxes or over each other.
Expected last line: "diagrams: ok".
"""

import html
import itertools
import textwrap
from dataclasses import dataclass, field

CHAR = 7.3
BOLD_CHAR = 8.3
LINE = 17
LANE = 14
H_GUTTER = 46
V_GUTTER = 44
MARGIN = 14
SIDES = ("top", "bottom", "left", "right")
RELATION_STYLE = {
    "inherits": ("", "", "tri"),
    "implements": ("dashed", "", "tri"),
    "composes": ("", "dia", ""),
    "aggregates": ("", "odia", ""),
    "uses": ("dashed", "", "arr"),
    "creates": ("dashed", "", "fil"),
    "flow": ("", "", "fil"),
}
_serial = itertools.count(1)


class DiagramError(Exception):
    """The diagram cannot be drawn. Parameters: message."""


@dataclass
class Box:
    """A node placed on a grid cell.

    Parameters:
        id: unique name.
        row, col: grid cell.
        width, height: size in pixels.
        diamond: True when the shape is a diamond.
    """

    id: str
    row: int
    col: int
    width: float
    height: float
    x: float = 0
    y: float = 0
    diamond: bool = False


@dataclass
class Link:
    """A line between two boxes.

    Parameters:
        source, target: box ids.
        kind: key of RELATION_STYLE.
        label: text shown on the line.
        out_side, in_side: sides used; empty means automatic.
    """

    source: str
    target: str
    kind: str
    label: str = ""
    out_side: str = ""
    in_side: str = ""
    gutters: list = field(default_factory=list)
    start: tuple = (0, 0)
    end: tuple = (0, 0)
    points: list = field(default_factory=list)
    direct: bool = False


class GridRouter:
    """Places boxes on a grid and routes orthogonal lines through the gutters.

    Parameters:
        boxes: list of Box.
        links: list of Link.
        flow: True to use flowchart conventions when choosing sides.
    """

    def __init__(self, boxes, links, flow=False):
        """Indexes the boxes and normalizes the grid."""
        if not boxes:
            raise DiagramError("the diagram has no nodes")
        rows = {value: index for index, value in enumerate(sorted({b.row for b in boxes}))}
        cols = {value: index for index, value in enumerate(sorted({b.col for b in boxes}))}
        self.boxes = {b.id: b for b in boxes}
        self.links = links
        self.flow = flow
        self.rows, self.cols = len(rows), len(cols)
        self.cells = {}
        for box in boxes:
            box.row, box.col = rows[box.row], cols[box.col]
            if (box.row, box.col) in self.cells:
                raise DiagramError(f"{box.id} and {self.cells[box.row, box.col]} share the same cell")
            self.cells[box.row, box.col] = box.id
        for link in links:
            for end in (link.source, link.target):
                if end not in self.boxes:
                    raise DiagramError(f"a line refers to the unknown node {end}")
        self.lanes = {}
        self.lane_count = {}
        self.gutter_pos = {}
        self.width = self.height = 0

    def run(self):
        """Computes every position and returns the list of layout warnings."""
        for link in self.links:
            self._choose_sides(link)
            self._choose_gutters(link)
        for link in self.links:
            for gutter in link.gutters:
                self.lane_count[gutter] = self.lane_count.get(gutter, 0) + 1
        for _ in range(6):
            self._place()
            self._ports()
            counts = self._assign_lanes()
            if counts == self.lane_count:
                break
            self.lane_count = counts
        self._place()
        self._ports()
        self._assign_lanes()
        self._trace()
        return self._warnings()

    def _clear(self, row_a, row_b, col_a, col_b):
        """Tells whether every cell in the inclusive range is empty."""
        return all(
            (row, col) not in self.cells
            for row in range(row_a, row_b + 1)
            for col in range(col_a, col_b + 1)
        )

    def _choose_sides(self, link):
        """Picks the sides a line leaves from and arrives at."""
        a, b = self.boxes[link.source], self.boxes[link.target]
        if a is b:
            out, into = "right", "bottom"
        elif a.row == b.row:
            low, high = sorted((a.col, b.col))
            if self._clear(a.row, a.row, low + 1, high - 1):
                out, into = ("right", "left") if b.col > a.col else ("left", "right")
            else:
                out, into = "bottom", "bottom"
        elif b.row > a.row:
            out, into = "bottom", "top"
        elif self.flow:
            side = "left" if a.col == 0 and b.col == 0 else ("right" if b.col >= a.col else "left")
            out, into = side, side if a.col == b.col else ("left" if side == "right" else "right")
        else:
            out, into = "top", "bottom"
        link.out_side = link.out_side or out
        link.in_side = link.in_side or into
        for side in (link.out_side, link.in_side):
            if side not in SIDES:
                raise DiagramError(f"unknown side {side}")

    def _elbow_clear(self, a, b):
        """Tells whether one turn is enough to go sideways from a and down into b."""
        cols = range(a.col + 1, b.col + 1) if b.col > a.col else range(b.col, a.col)
        return all((a.row, col) not in self.cells for col in cols) and self._clear(
            a.row + 1, b.row - 1, b.col, b.col
        )

    @staticmethod
    def _gutter(box, side):
        """Returns the gutter next to one side of a box."""
        return {
            "top": ("H", box.row),
            "bottom": ("H", box.row + 1),
            "left": ("V", box.col),
            "right": ("V", box.col + 1),
        }[side]

    def _choose_gutters(self, link):
        """Picks the gutters a line runs through."""
        a, b = self.boxes[link.source], self.boxes[link.target]
        first, last = self._gutter(a, link.out_side), self._gutter(b, link.in_side)
        if (
            link.out_side in ("left", "right")
            and link.in_side == "top"
            and b.row > a.row
            and b.col != a.col
            and (b.col > a.col) == (link.out_side == "right")
            and self._elbow_clear(a, b)
            and self._sole_arrival(link)
        ):
            link.direct = True
            return
        if first == last:
            link.gutters = [first]
            return
        if first[0] != last[0]:
            link.gutters = [first, last]
            return
        low, high = sorted((first[1], last[1]))
        opposite = link.out_side != link.in_side
        if first[0] == "H":
            if opposite and self._clear(low, high - 1, a.col, a.col):
                link.gutters = [last]
            elif opposite and self._clear(low, high - 1, b.col, b.col):
                link.gutters = [first]
            else:
                options = sorted({a.col, a.col + 1, b.col, b.col + 1})
                link.gutters = [first, ("V", self._cheapest("V", options, a.col, b.col)), last]
            return
        if opposite and self._clear(a.row, a.row, low, high - 1):
            link.gutters = [last]
        elif opposite and self._clear(b.row, b.row, low, high - 1):
            link.gutters = [first]
        else:
            options = sorted({a.row, a.row + 1, b.row, b.row + 1})
            link.gutters = [first, ("H", self._cheapest("H", options, a.row, b.row)), last]

    def _sole_arrival(self, link):
        """Tells whether no other line arrives at the same top side by one turn."""
        return not any(other.direct and other.target == link.target for other in self.links if other is not link)

    def _cheapest(self, axis, options, start, end):
        """Returns the connecting gutter with the shortest detour and the lightest load."""

        def cost(index):
            """Scores one option."""
            load = sum((axis, index) in link.gutters for link in self.links)
            return abs(index - 0.5 - start) + abs(index - 0.5 - end) + 0.3 * load

        return min(options, key=cost)

    def _gutter_size(self, axis, index, outer):
        """Returns the size of a gutter given its lanes and labels."""
        lanes = self.lane_count.get((axis, index), 0)
        if outer and not lanes:
            return MARGIN
        size = max(24 if outer else (H_GUTTER if axis == "H" else V_GUTTER), 26 + lanes * LANE)
        for link in self.links:
            if not link.label:
                continue
            if axis == "V" and link.gutters and link.gutters[0] == (axis, index):
                size = max(size, len(link.label) * 6.8 + 40)
            if axis == "V" and link.direct:
                a, b = self.boxes[link.source], self.boxes[link.target]
                if index == (a.col + 1 if b.col > a.col else a.col):
                    size = max(size, len(link.label) * 6.8 + 30)
            if axis == "H" and link.gutters and link.gutters[0] == (axis, index):
                size = max(size, 52)
        return size

    def _place(self):
        """Positions boxes and gutters."""
        col_w = [0.0] * self.cols
        row_h = [0.0] * self.rows
        for box in self.boxes.values():
            col_w[box.col] = max(col_w[box.col], box.width)
            row_h[box.row] = max(row_h[box.row], box.height)
        x = 0.0
        for index in range(self.cols + 1):
            size = self._gutter_size("V", index, index in (0, self.cols))
            self.gutter_pos["V", index] = (x, size)
            x += size
            if index < self.cols:
                for box in self.boxes.values():
                    if box.col == index:
                        box.x = x + (col_w[index] - box.width) / 2
                x += col_w[index]
        y = 0.0
        for index in range(self.rows + 1):
            size = self._gutter_size("H", index, index in (0, self.rows))
            self.gutter_pos["H", index] = (y, size)
            y += size
            if index < self.rows:
                for box in self.boxes.values():
                    if box.row == index:
                        box.y = y + (row_h[index] - box.height) / 2
                y += row_h[index]
        self.width, self.height = x, y

    def _ports(self):
        """Spreads the line ends along the sides of each box."""
        sides = {}
        for link in self.links:
            sides.setdefault((link.source, link.out_side), []).append((link, "start"))
            sides.setdefault((link.target, link.in_side), []).append((link, "end"))
        for (box_id, side), ends in sides.items():
            box = self.boxes[box_id]
            vertical = side in ("left", "right")

            def position(item):
                """Orders line ends by where the other end is."""
                other = self.boxes[item[0].target if item[1] == "start" else item[0].source]
                middle_x, middle_y = other.x + other.width / 2, other.y + other.height / 2
                return (middle_y, middle_x) if vertical else (middle_x, middle_y)

            ends.sort(key=position)
            for index, (link, which) in enumerate(ends, start=1):
                share = index / (len(ends) + 1)
                if vertical:
                    point = (box.x if side == "left" else box.x + box.width, box.y + box.height * share)
                else:
                    shift = 0 if len(ends) == 1 else (-4 if side == "top" else 4)
                    point = (box.x + box.width * share + shift, box.y if side == "top" else box.y + box.height)
                setattr(link, which, self._touch(box, side, point))
        for link in self.links:
            if len(link.gutters) == 1 and link.out_side != link.in_side:
                self._align(link, 0 if link.gutters[0][0] == "H" else 1, sides)

    @staticmethod
    def _touch(box, side, point):
        """Moves a line end from the bounding box onto the edge of a diamond."""
        if not box.diamond:
            return point
        x, y = point
        if side in ("left", "right"):
            inset = box.width / 2 * abs(2 * (y - box.y) / box.height - 1)
            return (x + inset if side == "left" else x - inset, y)
        inset = box.height / 2 * abs(2 * (x - box.x) / box.width - 1)
        return (x, y + inset if side == "top" else y - inset)

    def _align(self, link, axis, sides):
        """Makes a line straight when one of its ends is free to move."""
        a, b = self.boxes[link.source], self.boxes[link.target]
        if a.diamond or b.diamond:
            return
        if len(sides[link.source, link.out_side]) == 1:
            moved, value, box = "start", link.end[axis], a
        elif len(sides[link.target, link.in_side]) == 1:
            moved, value, box = "end", link.start[axis], b
        else:
            return
        low = (box.x, box.y)[axis] + 12
        if not low <= value <= low + (box.width, box.height)[axis] - 24:
            return
        point = list(getattr(link, moved))
        point[axis] = value
        setattr(link, moved, tuple(point))

    def _span(self, link, position):
        """Returns the interval a line covers inside one of its gutters."""
        along = 0 if link.gutters[position][0] == "H" else 1

        def middle(gutter):
            """Returns the center of a crossing gutter."""
            start, size = self.gutter_pos[gutter]
            return start + size / 2

        last = len(link.gutters) - 1
        begin = link.start[along] if position == 0 else middle(link.gutters[position - 1])
        finish = link.end[along] if position == last else middle(link.gutters[position + 1])
        return min(begin, finish), max(begin, finish)

    def _assign_lanes(self):
        """Gives each line its own lane where lines would overlap; returns lane counts."""
        counts, usage, chosen = {}, {}, {}
        for link in self.links:
            for position, gutter in enumerate(link.gutters):
                usage.setdefault(gutter, []).append((self._span(link, position), link))
        for gutter, items in usage.items():
            items.sort(key=lambda item: (item[0][0], -item[0][1]))
            lane_ends = []
            for (low, high), link in items:
                for index, end in enumerate(lane_ends):
                    if low > end + 10:
                        lane_ends[index] = high
                        break
                else:
                    index = len(lane_ends)
                    lane_ends.append(high)
                chosen[id(link), gutter] = index
            counts[gutter] = len(lane_ends)
        self.lanes = {}
        for (key, gutter), index in chosen.items():
            start, size = self.gutter_pos[gutter]
            self.lanes[key, gutter] = start + size / 2 + (index - (counts[gutter] - 1) / 2) * LANE
        return counts

    def _trace(self):
        """Builds the points of every line."""
        for link in self.links:
            x, y = link.start
            points = [(x, y)]
            if link.direct:
                points += [(link.end[0], y), link.end]
            for gutter in link.gutters:
                lane = self.lanes[id(link), gutter]
                if gutter[0] == "H":
                    y = lane
                else:
                    x = lane
                points.append((x, y))
            if link.gutters:
                points.append((link.end[0], y) if link.gutters[-1][0] == "H" else (x, link.end[1]))
                points.append(link.end)
            link.points = self._simplify(points)

    @staticmethod
    def _simplify(points):
        """Removes repeated and collinear points."""
        clean = []
        for point in points:
            if clean and abs(point[0] - clean[-1][0]) < 0.5 and abs(point[1] - clean[-1][1]) < 0.5:
                continue
            clean.append(point)
        index = 1
        while index < len(clean) - 1:
            (x0, y0), (x1, y1), (x2, y2) = clean[index - 1 : index + 2]
            same_x = abs(x0 - x1) < 0.5 and abs(x1 - x2) < 0.5
            same_y = abs(y0 - y1) < 0.5 and abs(y1 - y2) < 0.5
            if same_x or same_y:
                del clean[index]
            else:
                index += 1
        return clean

    def segments(self):
        """Lists every straight piece as (link, start, end)."""
        return [(link, start, end) for link in self.links for start, end in itertools.pairwise(link.points)]

    def _warnings(self):
        """Reports lines over boxes and lines over lines."""
        found = []
        pieces = self.segments()
        for link, (x1, y1), (x2, y2) in pieces:
            for box in self.boxes.values():
                if box.diamond and box.id in (link.source, link.target):
                    continue
                inside_x = min(x1, x2) < box.x + box.width - 2 and max(x1, x2) > box.x + 2
                inside_y = min(y1, y2) < box.y + box.height - 2 and max(y1, y2) > box.y + 2
                if inside_x and inside_y:
                    found.append(f"line {link.source} -> {link.target} crosses box {box.id}")
        for (first, a1, a2), (second, b1, b2) in itertools.combinations(pieces, 2):
            if first is second:
                continue
            for axis in (0, 1):
                other = 1 - axis
                flat = abs(a1[axis] - a2[axis]) < 0.5 and abs(b1[axis] - b2[axis]) < 0.5
                if flat and abs(a1[axis] - b1[axis]) < 3:
                    low = max(min(a1[other], a2[other]), min(b1[other], b2[other]))
                    high = min(max(a1[other], a2[other]), max(b1[other], b2[other]))
                    if high - low > 6:
                        found.append(
                            f"line {first.source} -> {first.target} overlaps {second.source} -> {second.target}"
                        )
        return sorted(set(found))


def _label_spots(router, link):
    """Lists possible label positions as (cost, x, y, anchor)."""
    spots = []
    size = len(link.label) * 6.8
    for order, ((x1, y1), (x2, y2)) in enumerate(itertools.pairwise(link.points)):
        length = abs(x1 - x2) + abs(y1 - y2)
        early = order * (14 if router.flow else 3)
        if abs(y1 - y2) < 0.5:
            fit = 0 if length > size + 8 else 25
            for dy in (-6, 14):
                spots.append((early + fit - length / 50, (x1 + x2) / 2, y1 + dy, "middle"))
        else:
            for share in (0.5, 0.3, 0.7):
                y = y1 + (y2 - y1) * share + 4
                spots.append((early + 4 - length / 50, x1 + 7, y, "start"))
                spots.append((early + 6 - length / 50, x1 - 7, y, "end"))
    return spots


def _place_labels(router, warnings):
    """Chooses a spot for every label, avoiding boxes, lines and other labels; adds to warnings."""
    taken = [(b.x - 2, b.y - 2, b.x + b.width + 2, b.y + b.height + 2) for b in router.boxes.values()]
    pieces = router.segments()
    placed = []
    for link in router.links:
        if not link.label:
            continue
        size = len(link.label) * 6.8
        best = None
        for cost, x, y, anchor in _label_spots(router, link):
            hits = 0
            left = x - size / 2 if anchor == "middle" else (x if anchor == "start" else x - size)
            area = (left, y - 11, left + size, y + 3)
            for x0, y0, x1, y1 in taken:
                if area[0] < x1 and area[2] > x0 and area[1] < y1 and area[3] > y0:
                    hits += 100
            for other, (x1, y1), (x2, y2) in pieces:
                hit_x = min(x1, x2) < area[2] and max(x1, x2) > area[0]
                hit_y = min(y1, y2) < area[3] and max(y1, y2) > area[1]
                if hit_x and hit_y:
                    hits += 5 if other is link else 12
            if area[0] < 0 or area[2] > router.width:
                hits += 60
            if best is None or cost + hits < best[0]:
                best = (cost + hits, x, y, anchor, area, hits)
        _, x, y, anchor, area, hits = best
        taken.append(area)
        if hits >= 12:
            warnings.append(f"label '{link.label}' of {link.source} -> {link.target} sits on a line, box or label")
        text = html.escape(link.label)
        placed.append(f'<text class="lb" x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}">{text}</text>')
    return placed


def _markers(prefix):
    """Returns the arrow heads, with ids unique to one diagram."""

    def marker(name, width, height, ref_x, ref_y, shape):
        """Returns one arrow head."""
        return (
            f'<marker id="{prefix}{name}" viewBox="0 0 {width} {height}" refX="{ref_x}" refY="{ref_y}" '
            f'markerWidth="{width}" markerHeight="{height}" markerUnits="userSpaceOnUse" orient="auto">{shape}</marker>'
        )

    diamond = "M1 5L8 1L15 5L8 9Z"
    return (
        "<defs>"
        + marker("arr", 10, 10, 9, 5, '<path class="mk-line" d="M0 0L9 5L0 10"/>')
        + marker("fil", 10, 10, 9, 5, '<path class="mk-fill" d="M0 0L10 5L0 10Z"/>')
        + marker("tri", 14, 14, 13, 7, '<path class="mk-hollow" d="M1 1L13 7L1 13Z"/>')
        + marker("dia", 16, 10, 1, 5, f'<path class="mk-fill" d="{diamond}"/>')
        + marker("odia", 16, 10, 1, 5, f'<path class="mk-hollow" d="{diamond}"/>')
        + "</defs>"
    )


def _draw_lines(router, prefix, warnings):
    """Returns the SVG of every line and label; adds to warnings."""
    parts = []
    for link in router.links:
        dash, tail, head = RELATION_STYLE[link.kind]
        path = "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in link.points)
        tail_ref = f' marker-start="url(#{prefix}{tail})"' if tail else ""
        head_ref = f' marker-end="url(#{prefix}{head})"' if head else ""
        parts.append(f'<path class="ln {dash}" d="{path}"{tail_ref}{head_ref}/>')
    return parts + _place_labels(router, warnings)


def _svg(width, height, label, body):
    """Wraps body in an accessible SVG."""
    return (
        f'<svg viewBox="0 0 {width:.0f} {height:.0f}" width="{width:.0f}" height="{height:.0f}" '
        f'role="img" aria-label="{html.escape(label)}">{"".join(body)}</svg>'
    )


def signature(method):
    """Returns a method as name(params): returns."""
    params = []
    for param in method.get("params", []):
        text = param["name"]
        if param.get("type"):
            text += f": {param['type']}"
        if param.get("default") is not None:
            text += f" = {param['default']}"
        params.append(text)
    returns = method.get("returns")
    return f"{method['name']}({', '.join(params)})" + (f": {returns}" if returns else "")


def attribute_text(attribute):
    """Returns an attribute as name: type = default."""
    text = attribute["name"]
    if attribute.get("type"):
        text += f": {attribute['type']}"
    if attribute.get("default") is not None:
        text += f" = {attribute['default']}"
    return text


def _wrap_member(text, visibility):
    """Breaks a long member in lines, indenting the continuation."""
    return textwrap.wrap(
        f"{visibility} {text}", width=50, subsequent_indent="    ", break_long_words=False, break_on_hyphens=False
    )


def class_diagram(classes, relations, label):
    """Draws a UML class diagram; returns (svg, warnings)."""
    prefix = f"d{next(_serial)}"
    boxes, content = [], {}
    for item in classes:
        title = item["name"] + item.get("generic", "")
        attributes = [
            line
            for a in item.get("attributes", [])
            for line in _wrap_member(attribute_text(a), a.get("visibility", "-"))
        ]
        methods = [
            line for m in item.get("methods", []) for line in _wrap_member(signature(m), m.get("visibility", "+"))
        ]
        stereotype = f"«{item['stereotype']}»" if item.get("stereotype") else ""
        widths = [len(line) * CHAR for line in attributes + methods]
        longest = max(widths + [len(title) * BOLD_CHAR, len(stereotype) * 6.8])
        head = 44 if stereotype else 30
        height = head + sum(len(lines) * LINE + 12 for lines in (attributes, methods) if lines)
        boxes.append(Box(item["name"], item["row"], item["col"], max(150, longest + 26), height))
        content[item["name"]] = (item, title, stereotype, head, attributes, methods)
    links = []
    for r in relations:
        text = " ".join(part for part in (r.get("label"), r.get("multiplicity")) if part)
        links.append(Link(r["from"], r["to"], r["kind"], text, r.get("from_side", ""), r.get("to_side", "")))
    router = GridRouter(boxes, links)
    warnings = router.run()
    body = [_markers(prefix)]
    for box in boxes:
        body += _class_box(box, *content[box.id])
    body += _draw_lines(router, prefix, warnings)
    return _svg(router.width, router.height, label, body), warnings


def _class_box(box, item, title, stereotype, head, attributes, methods):
    """Returns the SVG of one class."""
    center = box.x + box.width / 2
    style = "bx ext" if item.get("existing") else "bx"
    size = f'x="{box.x:.1f}" y="{box.y:.1f}" width="{box.width:.1f}" height="{box.height:.1f}"'
    body = [f'<a href="#class-{html.escape(box.id)}">', f'<rect class="{style}" {size}/>']
    body.append(
        f'<rect class="hd" x="{box.x + 1:.1f}" y="{box.y + 1:.1f}" width="{box.width - 2:.1f}" height="{head - 1}"/>'
    )
    y = box.y + 18
    if stereotype:
        body.append(f'<text class="st" x="{center:.1f}" y="{y:.1f}" text-anchor="middle">{html.escape(stereotype)}</text>')
        y += 17
    body.append(f'<text class="nm" x="{center:.1f}" y="{y + 1:.1f}" text-anchor="middle">{html.escape(title)}</text>')
    y = box.y + head
    for lines in (attributes, methods):
        if not lines:
            continue
        body.append(f'<line class="sp" x1="{box.x:.1f}" y1="{y:.1f}" x2="{box.x + box.width:.1f}" y2="{y:.1f}"/>')
        for index, line in enumerate(lines):
            indent = (len(line) - len(line.lstrip())) * CHAR
            text = html.escape(line.lstrip())
            body.append(f'<text x="{box.x + 11 + indent:.1f}" y="{y + 18 + index * LINE:.1f}">{text}</text>')
        y += len(lines) * LINE + 12
    return body + ["</a>"]


def flow_diagram(nodes, edges, label):
    """Draws a flowchart; returns (svg, warnings)."""
    prefix = f"d{next(_serial)}"
    boxes, content = [], {}
    for node in nodes:
        kind = node["kind"]
        lines = textwrap.wrap(node["text"], width=20 if kind == "decision" else 28) or [""]
        longest = max(len(line) for line in lines) * 7.0
        width, height = longest + 34, len(lines) * LINE + 22
        if kind == "decision":
            width, height = longest * 1.4 + 64, len(lines) * LINE * 1.6 + 44
        boxes.append(Box(node["id"], node["row"], node["col"], max(width, 110), height, diamond=kind == "decision"))
        content[node["id"]] = (kind, lines)
    links = [
        Link(e["from"], e["to"], "flow", e.get("label", ""), e.get("from_side", ""), e.get("to_side", "")) for e in edges
    ]
    by_id = {b.id: b for b in boxes}
    for link in links:
        if content.get(link.source, ("",))[0] == "decision":
            _decision_sides(link, links, by_id)
    router = GridRouter(boxes, links, flow=True)
    warnings = router.run()
    body = [_markers(prefix)]
    for box in boxes:
        kind, lines = content[box.id]
        cx, cy = box.x + box.width / 2, box.y + box.height / 2
        right, bottom = box.x + box.width, box.y + box.height
        if kind == "decision":
            path = f"M{cx:.1f} {box.y:.1f}L{right:.1f} {cy:.1f}L{cx:.1f} {bottom:.1f}L{box.x:.1f} {cy:.1f}Z"
            body.append(f'<path class="fl decision" d="{path}"/>')
        else:
            radius = box.height / 2 if kind in ("start", "end", "fail") else 6
            size = f'x="{box.x:.1f}" y="{box.y:.1f}" width="{box.width:.1f}" height="{box.height:.1f}"'
            body.append(f'<rect class="fl {kind}" {size} rx="{radius:.1f}"/>')
        top = cy - (len(lines) - 1) * LINE / 2 + 4
        for index, line in enumerate(lines):
            body.append(
                f'<text class="ft" x="{cx:.1f}" y="{top + index * LINE:.1f}" text-anchor="middle">{html.escape(line)}</text>'
            )
    body += _draw_lines(router, prefix, warnings)
    return _svg(router.width, router.height, label, body), warnings


def _decision_sides(link, links, boxes):
    """Gives each exit of a decision its own corner of the diamond."""
    if link.out_side or link.source not in boxes or link.target not in boxes:
        return
    a, b = boxes[link.source], boxes[link.target]
    used = {other.out_side for other in links if other is not link and other.source == link.source}
    used |= {other.in_side for other in links if other.target == link.source}
    if b.col == a.col:
        wanted = ["bottom", "left", "right"] if b.row > a.row else ["left", "right", "bottom"]
    else:
        near = "right" if b.col > a.col else "left"
        wanted = [near, "bottom", "left" if near == "right" else "right"]
    link.out_side = next((side for side in wanted if side not in used), "")


def sequence_diagram(participants, messages, fragments, label):
    """Draws a sequence diagram; returns its svg."""
    prefix = f"d{next(_serial)}"
    index = {name: position for position, name in enumerate(participants)}
    for message in messages:
        for end in (message["from"], message["to"]):
            if end not in index:
                raise DiagramError(f"message refers to the unknown participant {end}")
    widths = [max(110, len(name) * BOLD_CHAR + 28) for name in participants]
    gaps = [(widths[i] + widths[i + 1]) / 2 + 40 for i in range(len(participants) - 1)]
    for message in messages:
        a, b = index[message["from"]], index[message["to"]]
        need = len(message["text"]) * CHAR + 44
        if a == b:
            if a < len(gaps):
                gaps[a] = max(gaps[a], need + 46)
            continue
        low, high = sorted((a, b))
        missing = need - sum(gaps[low:high])
        for position in range(low, high):
            gaps[position] += max(0, missing) / (high - low)
    xs = [MARGIN + widths[0] / 2]
    for gap in gaps:
        xs.append(xs[-1] + gap)
    right = xs[-1] + widths[-1] / 2
    for message in messages:
        if message["from"] == message["to"]:
            right = max(right, xs[index[message["from"]]] + 70 + len(message["text"]) * CHAR)
    top = 46
    ys = [top + 44 + position * 46 for position in range(len(messages))]
    bottom = (ys[-1] if ys else top) + 40
    body = [_markers(prefix)]
    for name, x, width in zip(participants, xs, widths):
        body.append(f'<line class="life" x1="{x:.1f}" y1="{top}" x2="{x:.1f}" y2="{bottom - 10:.1f}"/>')
        body.append(f'<rect class="bx" x="{x - width / 2:.1f}" y="12" width="{width:.1f}" height="34"/>')
        body.append(f'<text class="nm" x="{x:.1f}" y="34" text-anchor="middle">{html.escape(name)}</text>')
    for fragment in fragments:
        y1, y2 = ys[fragment["start"] - 1] - 34, ys[fragment["end"] - 1] + 14
        body.append(
            f'<rect class="frag" x="{MARGIN / 2:.1f}" y="{y1:.1f}" width="{right:.1f}" height="{y2 - y1:.1f}"/>'
        )
        body.append(f'<text class="st" x="{right:.1f}" y="{y1 + 13:.1f}" text-anchor="end">{html.escape(fragment["label"])}</text>')
    for number, (message, y) in enumerate(zip(messages, ys), start=1):
        a, b = xs[index[message["from"]]], xs[index[message["to"]]]
        dash = "dashed" if message.get("kind") == "return" else ""
        text = html.escape(f"{number} {message['text']}")
        if a == b:
            path = f"M{a:.1f} {y - 12:.1f}H{a + 34:.1f}V{y + 8:.1f}H{a + 1:.1f}"
            text_x, text_y = a + 42, y + 2
        else:
            path = f"M{a:.1f} {y:.1f}H{b:.1f}"
            text_x, text_y = min(a, b) + 10, y - 7
        body.append(f'<path class="ln {dash}" d="{path}" marker-end="url(#{prefix}fil)"/>')
        body.append(f'<text class="lb big" x="{text_x:.1f}" y="{text_y:.1f}">{text}</text>')
    return _svg(right + MARGIN, bottom, label, body)


if __name__ == "__main__":
    demo = [
        {"name": "A", "row": 0, "col": 0, "methods": [{"name": "run", "params": [{"name": "x", "type": "int"}]}]},
        {"name": "B", "row": 0, "col": 2},
        {"name": "C", "row": 1, "col": 1},
        {"name": "D", "row": 2, "col": 0},
    ]
    ties = [
        {"from": "A", "to": "B", "kind": "uses", "label": "calls"},
        {"from": "A", "to": "C", "kind": "composes"},
        {"from": "D", "to": "A", "kind": "inherits"},
        {"from": "C", "to": "D", "kind": "creates"},
    ]
    drawing, problems = class_diagram(demo, ties, "demo")
    assert drawing.startswith("<svg") and not problems, problems
    chart, problems = flow_diagram(
        [
            {"id": "s", "kind": "start", "text": "start", "row": 0, "col": 0},
            {"id": "q", "kind": "decision", "text": "valid?", "row": 1, "col": 0},
            {"id": "e", "kind": "end", "text": "done", "row": 2, "col": 0},
            {"id": "f", "kind": "fail", "text": "rejected", "row": 2, "col": 1},
        ],
        [
            {"from": "s", "to": "q"},
            {"from": "q", "to": "e", "label": "yes"},
            {"from": "q", "to": "f", "label": "no"},
        ],
        "demo",
    )
    assert "decision" in chart and not problems, problems
    assert "<svg" in sequence_diagram(["A", "B"], [{"from": "A", "to": "B", "text": "run()"}], [], "demo")
    print("diagrams: ok")
