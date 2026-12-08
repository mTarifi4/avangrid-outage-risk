"""Render the four SVG figures in docs/.

Outage coordinates are the capstone's real data. Risk tiers are an estimate, not the Gaussian
mixture model's output: an outage location is riskier the more bird-contact outages sit within
NEIGHBOR_RADIUS_KM of it, a stand-in for "near an active osprey nest and open water". As in the
capstone notebook, tiers are ranked within each utility. Basemaps are Natural Earth: the folder
must hold ne_50m_admin_1_states_provinces_lakes.geojson, ne_10m_admin_1_states_provinces_lakes.geojson
and ne_10m_lakes.geojson from https://github.com/nvkelso/natural-earth-vector/tree/master/geojson.

Usage, from the repository root: python scripts/make_figures.py data <natural_earth_dir> docs
"""

import csv
import json
import math
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from xml.sax.saxutils import escape

WIDTH, HEIGHT = 1760, 1100
NEIGHBOR_RADIUS_KM = 2.0
HIGH_QUANTILE, MEDIUM_QUANTILE = 0.90, 0.65
KM_PER_DEG_LAT = 110.57
SERVICE_STATES = {"New York", "Connecticut", "Maine"}
TEXT, MUTED = "#1d1d1f", "#5f6368"


@dataclass(frozen=True)
class Utility:
    key: str
    short: str
    name: str
    state: str


@dataclass(frozen=True)
class Tier:
    name: str
    color: str
    radius: float
    opacity: float
    meaning: str
    action: str


@dataclass(frozen=True)
class Outage:
    lon: float
    lat: float
    utility: str
    tier: str


UTILITIES = [
    Utility("cmp", "CMP", "Central Maine Power", "Maine"),
    Utility("nyseg", "NYSEG", "New York State Electric & Gas", "New York"),
    Utility("ui", "UI", "United Illuminating", "Connecticut"),
    Utility("rge", "RG&E", "Rochester Gas and Electric", "New York"),
]
TIERS = [  # Highest first; maps draw them in reverse so high risk ends up on top.
    Tier("High", "#d1343a", 4.4, 0.95, "Near water and a nest", "Retrofit first"),
    Tier("Medium", "#e8962e", 3.4, 0.85, "Near water or a nest", "Inspect and monitor"),
    Tier("Low", "#8a96a3", 2.4, 0.5, "Inland, away from nests", "Routine maintenance"),
]

STYLE = f"""
text{{font-family:system-ui,-apple-system,'Segoe UI',sans-serif;fill:{TEXT}}}
.water{{fill:#d9e5ee}}
.land{{fill-rule:evenodd;stroke-linejoin:round}}
.canada{{fill:#ecece8;stroke:#d3d5d8;stroke-width:1}}
.state{{fill:#f5f4f0;stroke:#c3c8ce;stroke-width:1}}
.service{{fill:#ffffff;stroke:#8a929b;stroke-width:1.5}}
.lake{{fill:#d9e5ee;stroke:#c3d3df;stroke-width:.8}}
.region{{font-size:19px;font-weight:600;letter-spacing:.22em;fill:#9aa0a6}}
.sea{{font-size:20px;font-style:italic;letter-spacing:.06em;fill:#6f8aa1}}
.town{{font-size:22px;font-weight:600;paint-order:stroke;stroke:#fff;stroke-width:5px;stroke-linejoin:round}}
.panel{{fill:#fff;fill-opacity:.95;stroke:#d9dbde;stroke-width:1.5}}
.card{{fill:#f6f6f4;stroke:#d9dbde;stroke-width:1.5}}
.h1{{font-size:44px;font-weight:650}}.h2{{font-size:32px;font-weight:650}}
.lead{{font-size:24px;fill:{MUTED}}}.small{{font-size:20px;fill:{MUTED}}}
.label{{font-size:24px}}.strong{{font-size:26px;font-weight:600}}
.num{{font-variant-numeric:tabular-nums}}.end{{text-anchor:end}}
.step{{font-size:17px;font-weight:600;letter-spacing:.08em;fill:{MUTED}}}
.flow{{stroke:#7d858e;stroke-width:3;marker-end:url(#arrow)}}
"""
ARROW = ('<marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" '
         'orient="auto"><path d="M0,0L10,5L0,10Z" fill="#7d858e"/></marker>')


# Data ---------------------------------------------------------------------------------------

def read_points(csv_path):
    points = []
    with open(csv_path, newline="") as f:
        for row in csv.DictReader(f):
            if "bird" not in row["CauseDesc"].lower():
                continue
            try:
                lat, lon = float(row["faultlatitude"]), float(row["faultlongitude"])
            except ValueError:
                continue
            if 38 < lat < 48 and -81 < lon < -66:  # Drop blank or swapped coordinates.
                points.append((lon, lat))
    return points


def neighbor_counts(points):
    """Count the outages within NEIGHBOR_RADIUS_KM of each point, using a grid of radius-sized cells."""
    km_per_deg_lon = 111.32 * math.cos(math.radians(43))
    xy = [(lon * km_per_deg_lon, lat * KM_PER_DEG_LAT) for lon, lat in points]
    cells = defaultdict(list)
    for i, (x, y) in enumerate(xy):
        cells[(int(x // NEIGHBOR_RADIUS_KM), int(y // NEIGHBOR_RADIUS_KM))].append(i)
    limit = NEIGHBOR_RADIUS_KM**2
    counts = []
    for x, y in xy:
        cx, cy = int(x // NEIGHBOR_RADIUS_KM), int(y // NEIGHBOR_RADIUS_KM)
        counts.append(sum(
            1
            for dx in (-1, 0, 1)
            for dy in (-1, 0, 1)
            for j in cells.get((cx + dx, cy + dy), ())
            if (xy[j][0] - x) ** 2 + (xy[j][1] - y) ** 2 <= limit
        ))
    return counts


def assign_tiers(counts):
    ranked = sorted(counts)
    high = ranked[int(len(ranked) * HIGH_QUANTILE)]
    medium = ranked[int(len(ranked) * MEDIUM_QUANTILE)]
    return ["High" if c >= high else "Medium" if c >= medium else "Low" for c in counts]


def load_outages(csv_dir):
    outages = []
    for utility in UTILITIES:
        points = read_points(csv_dir / f"{utility.key}.csv")
        tiers = assign_tiers(neighbor_counts(points))
        outages += [Outage(lon, lat, utility.key, tier) for (lon, lat), tier in zip(points, tiers)]
    return outages


# Map drawing --------------------------------------------------------------------------------

class Projection:
    """Equirectangular projection that fits a lon/lat box inside the canvas, centered."""

    def __init__(self, west, south, east, north):
        self.lat_scale = 1 / math.cos(math.radians((south + north) / 2))
        self.k = min(WIDTH / (east - west), HEIGHT / ((north - south) * self.lat_scale))
        self.x0, self.y0 = (west + east) / 2, (south + north) / 2 * self.lat_scale

    def __call__(self, lon, lat):
        return (WIDTH / 2 + (lon - self.x0) * self.k,
                HEIGHT / 2 - (lat * self.lat_scale - self.y0) * self.k)

    def px_per_km(self):
        return self.k * self.lat_scale / KM_PER_DEG_LAT


def clip_ring(ring, margin=20):
    """Sutherland-Hodgman clip of a projected ring to the canvas plus a margin."""
    lo_x, lo_y, hi_x, hi_y = -margin, -margin, WIDTH + margin, HEIGHT + margin

    def at_x(a, b, x):
        return x, a[1] + (x - a[0]) / (b[0] - a[0]) * (b[1] - a[1])

    def at_y(a, b, y):
        return a[0] + (y - a[1]) / (b[1] - a[1]) * (b[0] - a[0]), y

    edges = [
        (lambda p: p[0] >= lo_x, lambda a, b: at_x(a, b, lo_x)),
        (lambda p: p[0] <= hi_x, lambda a, b: at_x(a, b, hi_x)),
        (lambda p: p[1] >= lo_y, lambda a, b: at_y(a, b, lo_y)),
        (lambda p: p[1] <= hi_y, lambda a, b: at_y(a, b, hi_y)),
    ]
    for inside, cut in edges:
        source, ring = ring, []
        if not source:
            break
        previous = source[-1]
        for current in source:
            if inside(current):
                if not inside(previous):
                    ring.append(cut(previous, current))
                ring.append(current)
            elif inside(previous):
                ring.append(cut(previous, current))
            previous = current
    return ring


def simplify(ring, tolerance=0.8):
    kept = ring[:1]
    for point in ring[1:]:
        if math.dist(point, kept[-1]) >= tolerance:
            kept.append(point)
    return kept


def ring_path(rings, min_extent=3):
    parts = []
    for ring in rings:
        xs, ys = [p[0] for p in ring], [p[1] for p in ring]
        if len(ring) >= 3 and max(max(xs) - min(xs), max(ys) - min(ys)) >= min_extent:
            parts.append("M" + "L".join(f"{x:.1f},{y:.1f}" for x, y in ring) + "Z")
    return "".join(parts)


@lru_cache(maxsize=None)
def features(path):
    return json.loads(Path(path).read_text())["features"]


def projected_rings(feature, project):
    geometry = feature["geometry"]
    polygons = [geometry["coordinates"]] if geometry["type"] == "Polygon" else geometry["coordinates"]
    rings = (simplify(clip_ring([project(lon, lat) for lon, lat in ring])) for polygon in polygons for ring in polygon)
    return [ring for ring in rings if ring]


def basemap(project, ne_dir, scale):
    paths = []
    for feature in features(ne_dir / f"ne_{scale}_admin_1_states_provinces_lakes.geojson"):
        props = feature["properties"]
        if props["admin"] not in ("United States of America", "Canada"):
            continue
        css = ("canada" if props["admin"] == "Canada"
               else "service" if props["name"] in SERVICE_STATES else "state")
        d = ring_path(projected_rings(feature, project))
        if d:
            paths.append(f'<path class="land {css}" d="{d}"/>')
    for feature in features(ne_dir / "ne_10m_lakes.geojson"):
        d = ring_path(projected_rings(feature, project), min_extent=6)
        if d:
            paths.append(f'<path class="lake" d="{d}"/>')
    return f'<rect class="water" width="{WIDTH}" height="{HEIGHT}"/>' + "".join(paths)


def dots(project, outages, grow=1.0):
    layers = []
    for tier in reversed(TIERS):
        halo = ' stroke="#fff" stroke-width="1.2"' if tier.name == "High" else ""
        # Whole pixels keep outage positions at map scale; finer would publish near-exact pole locations.
        circles = "".join(
            f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{tier.radius * grow:.1f}"/>'
            for x, y in (project(o.lon, o.lat) for o in outages if o.tier == tier.name)
            if -10 < x < WIDTH + 10 and -10 < y < HEIGHT + 10
        )
        layers.append(f'<g fill="{tier.color}" fill-opacity="{tier.opacity}"{halo}>{circles}</g>')
    return "".join(layers)


def place_labels(project, labels, css):
    return "".join(
        f'<text x="{x:.0f}" y="{y:.0f}" class="{css}" text-anchor="middle">{text}</text>'
        for text, (x, y) in ((text, project(lon, lat)) for text, lon, lat in labels)
    )


def towns(project, places):
    offsets = {"start": (12, 8, "start"), "end": (-12, 8, "end"), "above": (0, -16, "middle")}
    out = []
    for name, lon, lat, position in places:
        x, y = project(lon, lat)
        dx, dy, anchor = offsets[position]
        out.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="5" fill="{TEXT}" stroke="#fff" stroke-width="2"/>'
                   f'<text x="{x + dx:.0f}" y="{y + dy:.0f}" class="town" text-anchor="{anchor}">{name}</text>')
    return "".join(out)


def title_panel(title, subtitle, width):
    return (f'<rect class="panel" x="40" y="40" width="{width}" height="118" rx="16"/>'
            f'<text x="72" y="94" class="h2">{escape(title)}</text>'
            f'<text x="72" y="132" class="small">{escape(subtitle)}</text>')


def legend(outages, x, y):
    counts = Counter(o.tier for o in outages)
    rows = "".join(
        f'<circle cx="{x + 36}" cy="{y + 92 + i * 40}" r="9" fill="{tier.color}"/>'
        f'<text x="{x + 58}" y="{y + 100 + i * 40}" class="label">{tier.name} risk</text>'
        f'<text x="{x + 332}" y="{y + 100 + i * 40}" class="label num end">{counts[tier.name]:,}</text>'
        for i, tier in enumerate(TIERS)
    )
    return (f'<rect class="panel" x="{x}" y="{y}" width="360" height="226" rx="16"/>'
            f'<text x="{x + 28}" y="{y + 50}" class="step">ESTIMATED RISK TIER</text>' + rows)


def scale_bar(project, km, x, y):
    length = km * project.px_per_km()
    return (f'<path d="M{x},{y - 8}V{y}H{x + length:.0f}V{y - 8}" fill="none" stroke="{TEXT}" stroke-width="2.5"/>'
            f'<text x="{x + length / 2:.0f}" y="{y - 16}" class="small" text-anchor="middle">{km} km</text>')


def svg(body, defs=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" '
            f'viewBox="0 0 {WIDTH} {HEIGHT}"><defs>{defs}</defs><style>{STYLE}</style>{body}</svg>')


# The four images ----------------------------------------------------------------------------

def overview(outages, ne_dir):
    project = Projection(-80.2, 40.75, -67.6, 46.35)
    regions = [("NEW YORK", -74.6, 43.95), ("MAINE", -69.0, 46.05), ("CONNECTICUT", -72.7, 41.6),
               ("PENNSYLVANIA", -77.6, 41.3), ("VT", -72.7, 44.05), ("NH", -71.55, 43.55),
               ("MA", -72.0, 42.35), ("QUÉBEC", -71.3, 46.0), ("ONTARIO", -77.0, 45.1)]
    seas = [("Lake Ontario", -77.75, 43.62), ("Lake Erie", -79.6, 42.55), ("Atlantic Ocean", -69.6, 42.4)]
    utilities = " · ".join(u.short for u in UTILITIES)
    return svg(
        basemap(project, ne_dir, "50m")
        + place_labels(project, regions, "region") + place_labels(project, seas, "sea")
        + dots(project, outages)
        + title_panel("Bird-contact outage risk", f"{len(outages):,} outage locations · {utilities}", 560)
        + legend(outages, WIDTH - 400, HEIGHT - 266)
        + scale_bar(project, 100, 60, HEIGHT - 50)
    )


def hotspot(outages, ne_dir):
    # Bounds hold every CMP high-risk cluster, with headroom so none sit under the title or legend.
    project = Projection(-70.85, 43.38, -68.85, 44.95)

    def visible(o):
        x, y = project(o.lon, o.lat)
        return 0 <= x <= WIDTH and 0 <= y <= HEIGHT

    in_view = [o for o in outages if o.utility == "cmp" and visible(o)]
    high = sum(o.tier == "High" for o in in_view)
    places = [("Portland", -70.2553, 43.6591, "start"), ("Brunswick", -69.9653, 43.9145, "start"),
              ("Lewiston", -70.2148, 44.1004, "above"), ("Augusta", -69.7795, 44.3106, "start"),
              ("Biddeford", -70.4533, 43.4926, "end"), ("Rockland", -69.1089, 44.1037, "end"),
              ("Waterville", -69.6317, 44.552, "start"), ("Rumford", -70.5509, 44.5537, "above")]
    seas = [("Casco Bay", -70.0, 43.68), ("Gulf of Maine", -69.4, 43.62), ("Penobscot Bay", -68.95, 43.98),
            ("Sebago Lake", -70.57, 43.80)]
    return svg(
        basemap(project, ne_dir, "10m")
        + place_labels(project, seas, "sea")
        + dots(project, outages, grow=1.3)
        + towns(project, places)
        + title_panel("Hotspots: southern and midcoast Maine",
                      f"CMP · {len(in_view):,} outage locations, {high} high risk", 660)
        + legend(in_view, WIDTH - 400, HEIGHT - 266)
        + scale_bar(project, 20, 60, HEIGHT - 50)
    )


def by_utility(outages):
    counts = Counter((o.utility, o.tier) for o in outages)
    totals = Counter(o.utility for o in outages)
    bar_x, bar_max, bar_h = 620, 840, 60
    px_per_outage = bar_max / max(totals.values())
    key = "".join(
        f'<rect x="{100 + i * 200}" y="250" width="22" height="22" rx="5" fill="{tier.color}"/>'
        f'<text x="{134 + i * 200}" y="269" class="label">{tier.name}</text>'
        for i, tier in enumerate(TIERS)
    )
    rows = []
    for i, utility in enumerate(sorted(UTILITIES, key=lambda u: -totals[u.key])):
        y = 390 + i * 180
        x = bar_x
        segments = []
        for tier in TIERS:
            n = counts[(utility.key, tier.name)]
            w = n * px_per_outage
            segments.append(f'<rect x="{x:.1f}" y="{y - bar_h / 2}" width="{w:.1f}" height="{bar_h}" fill="{tier.color}"/>')
            if tier.name != "High" and w > 80:  # High counts sit beside the total, for every row alike.
                segments.append(f'<text x="{x + w / 2:.1f}" y="{y + 8}" class="label num" text-anchor="middle" '
                                f'style="fill:#fff;font-weight:600">{n:,}</text>')
            x += w
        rows.append(
            f'<text x="100" y="{y - 6}" class="h2">{escape(utility.short)}</text>'
            f'<text x="100" y="{y + 28}" class="small">{escape(utility.name)} · {utility.state}</text>'
            f'<clipPath id="bar{i}"><rect x="{bar_x}" y="{y - bar_h / 2}" width="{x - bar_x:.1f}" height="{bar_h}" rx="10"/></clipPath>'
            f'<g clip-path="url(#bar{i})">{"".join(segments)}</g>'
            f'<text x="{x + 20:.1f}" y="{y + 9}" class="strong num">{totals[utility.key]:,}'
            f'<tspan class="small"> · {counts[(utility.key, "High")]:,} high</tspan></text>'
        )
    return svg(
        f'<rect width="{WIDTH}" height="{HEIGHT}" fill="#fff"/>'
        '<text x="100" y="150" class="h1">Outage locations by utility and risk tier</text>'
        '<text x="100" y="200" class="lead">Bird-contact outages in each Avangrid utility, '
        "with tiers ranked within each utility</text>"
        + key + "".join(rows)
    )


def scoring(outages):
    counts = Counter(o.tier for o in outages)
    top, bottom = 320, 890
    feature_h, tier_h = 240, 170
    feature_ys = [top, bottom - feature_h]
    tier_ys = [top + i * (tier_h + (bottom - top - 3 * tier_h) / 2) for i in range(3)]
    model_h, model_mid = 250, (top + bottom) / 2
    model_y = model_mid - model_h / 2

    waves = "".join(f'<path d="M-36,{y}q12,-10 24,0t24,0t24,0" fill="none" stroke="#4f86b3" stroke-width="4" '
                    'stroke-linecap="round"/>' for y in (-16, 0, 16))
    nest = ('<circle r="34" fill="none" stroke="#d1343a" stroke-width="3" stroke-dasharray="7 6"/>'
            '<circle r="9" fill="#d1343a"/>')

    def feature_card(y, icon, title, lines):
        return (f'<rect class="card" x="100" y="{y}" width="480" height="{feature_h}" rx="18"/>'
                f'<g transform="translate(170,{y + feature_h / 2})">{icon}</g>'
                f'<text x="250" y="{y + 92}" class="strong">{title}</text>'
                + "".join(f'<text x="250" y="{y + 134 + i * 32}" class="small">{t}</text>' for i, t in enumerate(lines)))

    def tier_card(y, tier):
        return (f'<rect class="card" x="1120" y="{y}" width="540" height="{tier_h}" rx="18"/>'
                f'<rect x="1120" y="{y}" width="12" height="{tier_h}" rx="6" fill="{tier.color}"/>'
                f'<text x="1160" y="{y + 70}" class="strong">{tier.name} · {tier.meaning}</text>'
                f'<text x="1160" y="{y + 114}" class="small">{tier.action}</text>'
                f'<text x="1630" y="{y + 112}" class="h2 num end">{counts[tier.name]:,}</text>')

    model = (f'<rect x="700" y="{model_y}" width="310" height="{model_h}" rx="18" fill="#fff" stroke="#8a929b" stroke-width="2"/>'
             + "".join(f'<text x="730" y="{model_y + 62 + i * 32}" class="strong">{t}</text>'
                       for i, t in enumerate(["Gaussian mixture", "model"]))
             + "".join(f'<text x="730" y="{model_y + 150 + i * 30}" class="small">{t}</text>'
                       for i, t in enumerate(["3 clusters on scaled", "features, with a", "probability per tier"])))

    def curve(x1, y1, x2, y2):
        mid = (x1 + x2) / 2
        return f'<path class="flow" d="M{x1},{y1}C{mid},{y1} {mid},{y2} {x2},{y2}" fill="none"/>'

    arrows = (curve(590, feature_ys[0] + feature_h / 2, 690, model_mid - 40)
              + curve(590, feature_ys[1] + feature_h / 2, 690, model_mid + 40)
              + "".join(curve(1020, model_mid, 1110, y + tier_h / 2) for y in tier_ys))
    return svg(
        f'<rect width="{WIDTH}" height="{HEIGHT}" fill="#fff"/>'
        '<text x="100" y="150" class="h1">How each location is scored</text>'
        '<text x="100" y="200" class="lead">Two spatial features per outage, clustered into three risk tiers</text>'
        f'<text x="100" y="{top - 30}" class="step">FEATURES</text>'
        f'<text x="700" y="{top - 30}" class="step">MODEL</text>'
        f'<text x="1120" y="{top - 30}" class="step">RISK TIERS · LOCATIONS</text>'
        + feature_card(feature_ys[0], waves, "Distance to water", ["From the outage to the nearest", "lake, river or coastline"])
        + feature_card(feature_ys[1], nest, "Near an osprey nest", ["Inside a 1 km buffer around", "a confirmed nest"])
        + model + arrows
        + "".join(tier_card(y, tier) for y, tier in zip(tier_ys, TIERS)),
        defs=ARROW,
    )


def main(csv_dir, ne_dir, out_dir):
    outages = load_outages(Path(csv_dir))
    ne_dir, out_dir = Path(ne_dir), Path(out_dir)
    images = {
        "risk-map.svg": overview(outages, ne_dir),
        "hotspot-maine.svg": hotspot(outages, ne_dir),
        "by-utility.svg": by_utility(outages),
        "scoring.svg": scoring(outages),
    }
    for name, content in images.items():
        (out_dir / name).write_text(content)
        print(f"{name}: {len(content) / 1024:.0f} KB")


if __name__ == "__main__":
    main(*sys.argv[1:])
