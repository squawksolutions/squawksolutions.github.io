"""The Squawk Solutions logo video: the toucan says the name, and it lands.

Two files are read: images/squawky.png, the logo, which is puffed up into a
rounded toy bird, and Avenir Next, the font the site's headings use, which comes
with macOS. Everything else, the sound included, is made here, so no one else's
license applies to it.

Run it through scripts/make-logo-video.sh, which also encodes the result. It
runs inside Blender (5.0 or later), whose Python includes numpy:

  blender -b --factory-startup --python scripts/logo-video.py -- \
      --out DIR [--frames 0-191 | --frames 30,60] [--percent 50] [--samples 16]
  blender -b --factory-startup --python scripts/logo-video.py -- --sound FILE.wav
"""
import argparse
import math
import os
import random
import sys
import wave

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ---------------------------------------------------------------- timeline
# Picture and sound both read these, so they can't drift apart. In frames.

FPS = 24
LAST = 191

# What the bird says: the letters each opening of the beak sends out, the frame
# it opens, how long it stays open, and how wide.
SAY = [("Squawk", 30, 17, 1.00),
       ("So", 64, 8, 0.72),
       ("lu", 75, 8, 0.66),
       ("tions", 86, 13, 0.88)]
LINES = ["Squawk", "Solutions"]
TRAVEL = 25           # each letter's flight from the beak to its place
PULL = (24, 76)       # the camera draws back from the bird's head
BLINKS = (13, 58, 134)
GLINT = (124, 156)    # a light passes along the finished name

# ---------------------------------------------------------------- layout
# The finished picture is 16 wide and 9 high, with (0, 0) at its centre. The
# camera looks along +y.

FONT = "/System/Library/Fonts/Avenir Next.ttc"
TEXT_SIZE = 3.2
TEXT_LEFT = -7.15
BASELINES = [0.42, -2.38]
BIRD_TOP, BIRD_RIGHT, BIRD_HEIGHT = 3.92, 7.15, 7.75

INK = "#262322"       # the page's text colour
BEAK = "#f58220"      # the toucan's orange
BACKDROP = ("#ffffff", "#e9e2d8")   # centre, edges


def linear(hex_color):
    c = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c) + (1,)


def span(f, a, b):
    return (f - a) / (b - a)


def ease_in_out(t):
    t = max(0.0, min(1.0, t))
    return t * t * t * (t * (6 * t - 15) + 10)


def ease_out(t):
    return 1 - (1 - max(0.0, min(1.0, t))) ** 3


def beak_open(f):
    """0 is shut, 1 is as wide as it goes."""
    return max(size * ease_out((f - at) / 3) * (1 - ease_in_out((f - at - length + 4) / 5))
               for _, at, length, size in SAY)


def departures():
    """The frame each letter leaves the beak, in reading order."""
    return [at + 1 + i * (length - 4) / len(letters)
            for letters, at, length, _ in SAY for i in range(len(letters))]


# ---------------------------------------------------------------- the logo

def blur(a, sigma):
    r = math.ceil(3 * sigma)
    k = np.exp(-np.arange(-r, r + 1) ** 2 / (2 * sigma * sigma))
    k = (k / k.sum()).astype(np.float32)
    for axis in (0, 1):
        pad = [(0, 0), (0, 0)]
        pad[axis] = (r, r)
        p = np.pad(a, pad)
        n = a.shape[axis]
        a = sum(w * (p[i:i + n] if axis == 0 else p[:, i:i + n]) for i, w in enumerate(k))
    return a


def grow(mask, steps):
    for _ in range(steps):
        p = np.pad(mask, 1)
        mask = p[1:-1, 1:-1] | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]
    return mask


def shrink(mask, steps):
    return ~grow(~np.pad(mask, 1), steps)[1:-1, 1:-1]


class Logo:
    """images/squawky.png, sorted into the bird's parts by colour and place."""

    TAIL_TOP = 1005   # the first row of pixels where all of the tail shows
    SHARPER = 3       # its edges are hard steps, so they are redrawn this much finer

    def __init__(self):
        img = bpy.data.images.load(os.path.join(ROOT, "images/squawky.png"))
        w, h = img.size
        px = np.empty(w * h * 4, np.float32)
        img.pixels.foreach_get(px)
        px = (px.reshape(h, w, 4)[::-1] * 255).round().astype(int)
        bpy.data.images.remove(img)
        rows, cols = np.where(px[..., 3] > 0)
        px = px[rows.min():rows.max() + 1, cols.min():cols.max() + 1]
        self.h, self.w = px.shape[:2]
        self.code = np.where(px[..., 3] > 0, px[..., 0] << 16 | px[..., 1] << 8 | px[..., 2], -1)
        self.scale = BIRD_HEIGHT / self.h
        y, x = np.mgrid[:self.h, :self.w]

        def has(*codes):
            return np.isin(self.code, codes)

        solid = self.code >= 0
        self.upper = has(0xF7922D, 0xFDB953, 0xF15A29, 0xF68B42, 0xF89B5C, 0x2C2825) & (y < 260)
        self.lower = has(0xF26724, 0xEF4225) & (y < 360)
        self.eye = (x - 704) ** 2 + (y - 207) ** 2 < 30 ** 2
        self.branch = has(0x792315, 0x51140C)
        self.feet = has(0x00446B, 0x006497, 0x0079B5)
        black = has(0x000000, 0x030000)
        self.wings = black & (y > 480)
        self.tail = has(0x443E3C, 0x282422, 0x120B09) | (has(0x27211F) & (y > 972))
        self.body = solid & ~(self.upper | self.lower | self.branch | self.feet | self.wings | self.tail)
        self.bird = self.body | self.upper | self.lower
        # The tail carries on up behind the branch, and the wings behind the body.
        self.tail[:self.TAIL_TOP] = False
        self.tail[940:self.TAIL_TOP] = self.tail[self.TAIL_TOP]
        self.tail = shrink(grow(self.tail, 4), 4)
        self.wings = shrink(grow(self.wings | grow(self.wings, 40) & shrink(self.body, 8), 6), 6)

        # The body and feet hide some of the branch, so fill in what they hide.
        at = np.where(self.branch.any(0))[0]
        top = np.array([np.argmax(self.branch[:, c]) for c in at], float)
        bottom = np.array([self.h - 1 - np.argmax(self.branch[::-1, c]) for c in at], float)
        clear = np.array([not (self.body | self.feet)[int(t) - 3:int(t), c].any() for c, t in zip(at, top)])
        free = np.array([not self.feet[int(b) + 1:int(b) + 4, c].any() for c, b in zip(at, bottom)])
        top = np.interp(at, at[clear], top[clear])
        bottom = np.interp(at, at[free], bottom[free])
        for c, t, b in zip(at, top, bottom):
            self.branch[int(round(t)):int(round(b)) + 1, c] = True

    def place(self, x, y):
        """Pixels to the picture's own units."""
        return (BIRD_RIGHT - (self.w - x) * self.scale, BIRD_TOP - y * self.scale)

    def artwork(self, name, without_eye=False):
        """The logo redrawn finer, with colour carried past its edges."""
        n = self.SHARPER
        code = self.code
        if without_eye:
            code = np.where(grow(self.eye, 3), 0x90AEBE, code)
        shape = (self.h * n, self.w * n)
        best = np.zeros(shape, np.float32)
        out = np.ones(shape + (4,), np.float32)
        out[..., :3] = 0.14                # what is hidden behind other parts
        codes, counts = np.unique(code[code >= 0], return_counts=True)
        for c in codes[counts > 100]:
            here = code == c
            rows, cols = np.where(here)
            pad = 6
            y0, y1 = max(0, rows.min() - pad), min(self.h, rows.max() + pad)
            x0, x1 = max(0, cols.min() - pad), min(self.w, cols.max() + pad)
            big = here[y0:y1, x0:x1].repeat(n, 0).repeat(n, 1).astype(np.float32)
            score = blur(big, 1.3 * n)
            box = (slice(y0 * n, y1 * n), slice(x0 * n, x1 * n))
            wins = score > best[box]
            best[box][wins] = score[wins]
            out[box][wins, :3] = [(c >> 16 & 255) / 255, (c >> 8 & 255) / 255, (c & 255) / 255]
        img = bpy.data.images.new(name, shape[1], shape[0])
        img.pixels.foreach_set(out[::-1].ravel())
        img.pack()
        return img


def roundness(mask, flat):
    """How far each pixel of a shape bulges, in pixels, if it is blown up like a
    balloon. (Solves for a stretched skin pinned at the outline.)"""
    guess = None
    for step in (8, 4, 2):
        m = mask[::step, ::step]
        m = np.pad(m, 1)
        y, x = np.mgrid[:m.shape[0], :m.shape[1]]
        checks = [m & ((x + y) % 2 == k) for k in (0, 1)]
        u = np.zeros(m.shape, np.float32)
        if guess is not None:
            g = guess[1:-1, 1:-1].repeat(2, 0).repeat(2, 1)
            hh, ww = min(g.shape[0], m.shape[0] - 2), min(g.shape[1], m.shape[1] - 2)
            u[1:1 + hh, 1:1 + ww] = g[:hh, :ww]
            u *= m
        for _ in range({8: 260, 4: 140, 2: 90}[step]):
            for c in checks:
                near = np.zeros_like(u)
                near[1:-1, 1:-1] = (u[:-2, 1:-1] + u[2:, 1:-1] + u[1:-1, :-2] + u[1:-1, 2:] + step * step) / 4
                u = np.where(c, u + 1.85 * (near - u), u)
        guess = u
    u = blur(u[1:-1, 1:-1], 1.2)
    inside = blur(mask.astype(np.float32), 1.3)

    def at(x, y):
        gx = np.clip(np.asarray(x, float) / 2, 0, u.shape[1] - 1.001)
        gy = np.clip(np.asarray(y, float) / 2, 0, u.shape[0] - 1.001)
        ix, iy = gx.astype(int), gy.astype(int)
        fx, fy = gx - ix, gy - iy
        v = (u[iy, ix] * (1 - fx) + u[iy, ix + 1] * fx) * (1 - fy) + (u[iy + 1, ix] * (1 - fx) + u[iy + 1, ix + 1] * fx) * fy
        edge = inside[np.clip(np.round(y).astype(int), 0, mask.shape[0] - 1),
                      np.clip(np.round(x).astype(int), 0, mask.shape[1] - 1)] < 0.8
        return np.where(edge, 0, flat * np.sqrt(2 * np.maximum(v, 0)))
    return at


def outlines(mask, step=3.0):
    """The smooth closed curves around a shape, as lists of points."""
    f = np.pad(blur(np.pad(mask, 4).astype(np.float32), 1.3), 1)
    b = f > 0.5
    kind = b[:-1, :-1] * 1 + b[:-1, 1:] * 2 + b[1:, 1:] * 4 + b[1:, :-1] * 8
    # For each arrangement of corners: which sides the curve enters and leaves by.
    routes = {1: "LT", 2: "TR", 3: "LR", 4: "RB", 5: "LTRB", 6: "TB", 7: "LB", 8: "BL",
              9: "BT", 10: "TRBL", 11: "BR", 12: "RL", 13: "RT", 14: "TL"}
    follow = {}

    def side(y, x, s):
        return {"T": (y, x, 0), "B": (y + 1, x, 0), "L": (y, x, 1), "R": (y, x + 1, 1)}[s]

    for y, x in zip(*np.where((kind > 0) & (kind < 15))):
        r = routes[int(kind[y, x])]
        for i in range(0, len(r), 2):
            follow[side(y, x, r[i])] = side(y, x, r[i + 1])
    curves = []
    while follow:
        start, nxt = follow.popitem()
        loop = [start]
        while nxt != start:
            loop.append(nxt)
            nxt = follow.pop(nxt)
        pts = []
        for y, x, down in loop:
            a, c = f[y, x], f[y + down, x + 1 - down]
            t = (0.5 - a) / (c - a)
            pts.append((x + t * (1 - down) - 5, y + t * down - 5))
        pts = np.array(pts)
        if len(pts) < 24:
            continue
        ring = np.vstack([pts, pts[:1]])
        along = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(ring, axis=0).T))])
        want = np.linspace(0, along[-1], max(8, int(along[-1] / step)), endpoint=False)
        curves.append(np.column_stack([np.interp(want, along, ring[:, i]) for i in (0, 1)]))
    return curves


# ---------------------------------------------------------------- materials

def surface(name, color=None, image=None, rough=0.4, own_light=0.0, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    n = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
    n.inputs["Roughness"].default_value = rough
    n.inputs["Coat Weight"].default_value = coat
    n.inputs["Coat Roughness"].default_value = 0.12
    n.inputs["Emission Strength"].default_value = own_light
    if image:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = image
        nt.links.new(tex.outputs["Color"], n.inputs["Base Color"])
        nt.links.new(tex.outputs["Color"], n.inputs["Emission Color"])
    else:
        n.inputs["Base Color"].default_value = linear(color)
        n.inputs["Emission Color"].default_value = linear(color)
    return m


def link(name, data, parent=None):
    o = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(o)
    o.parent = parent
    return o


# ---------------------------------------------------------------- the bird

def make_part(logo, name, mask, bulge, skin, inside, pivot, depth=0.0, lift=None, paint_from=0):
    """A rounded solid with the mask's outline. pivot is in pixels; the object
    turns about it. lift raises the front to sit on another surface. Above the
    row paint_from, that row's colours are carried upwards."""
    curves = outlines(mask)
    near = shrink(mask, 2) & ~shrink(mask, 14)
    far = shrink(mask, 14)
    y, x = np.mgrid[:logo.h, :logo.w]
    fill = (near & (x % 4 == 0) & (y % 4 == 0)) | (far & (x % 11 == 0) & (y % 11 == 0))
    rings, pts = [], []
    for c in curves:
        rings.append(list(range(len(pts), len(pts) + len(c))))
        pts += [tuple(p) for p in c]
    pts += [(float(a), float(b)) for b, a in zip(*np.where(fill))]
    flat, _, tris, *_ = delaunay_2d_cdt([Vector(p) for p in pts], [], rings, 1, 0.01)
    flat = np.array([tuple(p) for p in flat])
    high = bulge(flat[:, 0], flat[:, 1]) * logo.scale
    base = lift(flat[:, 0], flat[:, 1]) * logo.scale if lift else 0

    px, pz = logo.place(*pivot)
    wx, wz = logo.place(flat[:, 0], flat[:, 1])
    n = len(flat)
    front = np.column_stack([wx - px, -high - base, wz - pz])
    back = np.column_stack([wx - px, high - base, wz - pz])
    # Where the outline is a cut through the bird, not its edge, close the side.
    count = {}
    for t in tris:
        for a, b in zip(t, t[1:] + t[:1]):
            count.setdefault((min(a, b), max(a, b)), []).append((a, b))
    cuts = [e[0] for e in count.values() if len(e) == 1 and max(high[e[0][0]], high[e[0][1]]) > 0.004]
    verts = np.vstack([front, back] + [np.array([front[a], front[b], back[b], back[a]]) for a, b in cuts])
    faces = [tuple(t) for t in tris] + [tuple(n + i for i in reversed(t)) for t in tris]
    faces += [tuple(2 * n + 4 * i + k for k in range(4)) for i in range(len(cuts))]

    me = bpy.data.meshes.new(name)
    me.from_pydata(verts.tolist(), [], faces)
    me.materials.append(skin)
    me.materials.append(inside)
    uv = me.uv_layers.new(name="UV")
    paint = np.column_stack([flat[:, 0], np.maximum(flat[:, 1], paint_from)])
    where = np.vstack([paint, paint, np.zeros((4 * len(cuts), 2))])
    loops = np.empty(len(me.loops), int)
    me.loops.foreach_get("vertex_index", loops)
    uv.data.foreach_set("uv", np.column_stack([(where[loops, 0] + 0.5) / logo.w,
                                               1 - (where[loops, 1] + 0.5) / logo.h]).ravel())
    for i, p in enumerate(me.polygons):
        p.use_smooth = i < 2 * len(tris)
        p.material_index = int(i >= 2 * len(tris))
    bm = bmesh.new()
    bm.from_mesh(me)
    outer = [v for v in bm.verts if v.index < 2 * n]
    bmesh.ops.remove_doubles(bm, verts=outer, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    o = link(name, me)
    o.location = (px, depth, pz)
    return o


def make_bird():
    logo = Logo()
    art = surface("Logo", image=logo.artwork("Logo"), rough=0.38, own_light=0.22, coat=0.35)
    skin = surface("Logo without eye", image=logo.artwork("Logo without eye", True), rough=0.42, own_light=0.22, coat=0.2)
    mouth = surface("Mouth", "#8c1f14", rough=0.5, own_light=0.15)
    dark = surface("Throat", "#1a1413", rough=0.6)

    # Each half of the beak carries on inside the head, so no gap opens when it turns.
    def tucked(half):
        out = half.copy()
        for i in range(4, 72, 4):
            out |= np.pad(half, ((int(i * 0.36), 0), (i, 0)))[:logo.h, :logo.w] & logo.body
        return out

    whole = roundness(logo.bird, 0.62)
    collar = np.minimum(1, 2 * blur(logo.body.astype(np.float32), 16))

    def beak(x, y):                        # sits a little under the head's edge
        near = collar[np.clip(np.round(y).astype(int), 0, logo.h - 1), np.clip(np.round(x).astype(int), 0, logo.w - 1)]
        return whole(x, y) * (1 - 0.2 * near)

    hinge = (588, 250)
    feet = (700, 950)
    perch = link("Perch", None)            # leans about the feet
    perch.location = (*logo.place(*feet)[:1], 0, logo.place(*feet)[1])
    parts = {
        "perch": perch,
        "body": make_part(logo, "Body", logo.body, whole, skin, dark, feet),
        "upper": make_part(logo, "Upper beak", tucked(logo.upper), beak, art, mouth, hinge),
        "lower": make_part(logo, "Lower beak", tucked(logo.lower), beak, art, mouth, hinge),
        "eye": make_part(logo, "Eye", logo.eye, roundness(logo.eye, 0.45), art, dark, (704, 207), lift=whole),
        "tail": make_part(logo, "Tail", logo.tail, roundness(logo.tail, 0.4), art, dark, (704, 940), 0.75,
                          paint_from=logo.TAIL_TOP + 3),
    }
    parts["wings"] = make_part(logo, "Wings", logo.wings, roundness(logo.wings, 0.7),
                               surface("Wing", "#0b0807", rough=0.42, own_light=0.1, coat=0.2), dark, feet, 0.2)
    make_part(logo, "Branch", logo.branch, roundness(logo.branch, 0.9), art, dark, feet, 0.42)
    make_part(logo, "Feet", logo.feet, roundness(logo.feet, 0.9), art, dark, feet, 0.12)
    for k in ("body", "upper", "lower", "eye", "wings"):
        o = parts[k]
        o.location = o.location - perch.location
        o.parent = perch
    parts["mouth"] = Vector((logo.place(330, 205)[0], 0, logo.place(330, 205)[1]))
    parts["head"] = Vector((logo.place(440, 215)[0], 0, logo.place(440, 215)[1]))
    return parts


# ---------------------------------------------------------------- the name

def make_letters():
    """[(object, resting place)] in reading order. Each letter's origin is its
    own middle, so it turns about itself."""
    font = bpy.data.fonts.load(FONT)
    ink = surface("Ink", INK, rough=0.3, coat=0.5)
    side = surface("Side", BEAK, rough=0.4, own_light=0.25)

    def text(body):
        c = bpy.data.curves.new(body, "FONT")
        c.font, c.size, c.body = font, TEXT_SIZE, body
        return c

    def extent(body):
        o = link("measure", text(body))
        bpy.context.view_layer.update()
        xs = [corner[0] for corner in o.bound_box]
        bpy.data.objects.remove(o)
        return min(xs), max(xs)

    letters = []
    for word, base in zip(LINES, BASELINES):
        start = extent(word)[0]
        for i, ch in enumerate(word):
            lo, hi = extent(ch)
            middle = extent(word[:i + 1])[1] - start - (hi - lo) / 2
            c = text(ch)
            c.extrude, c.bevel_depth, c.bevel_resolution, c.resolution_u = 0.22, 0.04, 3, 24
            c.offset = -0.016              # the bevel would otherwise fatten it
            tmp = link("tmp", c)
            bpy.context.view_layer.update()
            me = bpy.data.meshes.new_from_object(tmp.evaluated_get(bpy.context.evaluated_depsgraph_get()))
            bpy.data.objects.remove(tmp)
            mid = 0.35 * TEXT_SIZE
            for v in me.vertices:          # stand it up, facing the camera
                x, y, z = v.co
                v.co = (x - (lo + hi) / 2, -z, y - mid)
            me.update()
            me.materials.clear()
            me.materials.append(ink)
            me.materials.append(side)
            for p in me.polygons:
                p.material_index = 0 if p.normal.y < -0.75 else 1
            letters.append((link("Letter " + ch, me), Vector((TEXT_LEFT + middle, 0, base + mid))))
    return letters


# ---------------------------------------------------------------- picture

def area_light(name, at, to, size, power, color=(1, 1, 1)):
    d = bpy.data.lights.new(name, "AREA")
    d.shape, d.size, d.energy, d.color = "DISK", size, power, color
    d.use_shadow_jitter = True
    o = link(name, d)
    o.location = at
    o.rotation_euler = (Vector(to) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    return o


def build(percent, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.fps = FPS
    s.frame_start, s.frame_end = 0, LAST
    s.render.resolution_x, s.render.resolution_y = 1920, 1080
    s.render.resolution_percentage = percent
    s.render.image_settings.file_format = "PNG"
    s.render.engine = "BLENDER_EEVEE"
    s.eevee.taa_render_samples = samples
    s.eevee.use_shadows = True
    s.eevee.shadow_ray_count, s.eevee.shadow_step_count = 3, 8
    s.eevee.use_raytracing = True          # contact shade, and light bounced between parts
    s.render.use_motion_blur = True
    s.render.motion_blur_shutter = 0.45
    s.view_settings.view_transform = "Standard"      # keeps the logo's own colours

    world = s.world = bpy.data.worlds.new("Room")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (1, 0.98, 0.95, 1)
    bg.inputs[1].default_value = 0.34

    # --- backdrop: a wall close behind, so the bird and the name throw shadows on it
    wall = surface("Wall", BACKDROP[0], rough=0.9, own_light=0.36)
    nt = wall.node_tree
    bsdf = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Specular IOR Level"].default_value = 0
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    dist = nt.nodes.new("ShaderNodeVectorMath")
    dist.operation = "DISTANCE"
    dist.inputs[1].default_value = (0.5, 2.6, 0.6)
    ramp = nt.nodes.new("ShaderNodeMapRange")
    ramp.interpolation_type = "SMOOTHSTEP"
    ramp.inputs["From Min"].default_value, ramp.inputs["From Max"].default_value = 2, 13
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["A"].default_value, mix.inputs["B"].default_value = map(linear, BACKDROP)
    nt.links.new(geo.outputs["Position"], dist.inputs[0])
    nt.links.new(dist.outputs["Value"], ramp.inputs["Value"])
    nt.links.new(ramp.outputs["Result"], mix.inputs["Factor"])
    for name in ("Base Color", "Emission Color"):
        nt.links.new(mix.outputs["Result"], bsdf.inputs[name])
    me = bpy.data.meshes.new("Wall")
    me.from_pydata([(-60, 2.6, -40), (60, 2.6, -40), (60, 2.6, 40), (-60, 2.6, 40)], [], [(0, 1, 2, 3)])
    me.materials.append(wall)
    link("Wall", me)

    # --- light
    area_light("Key", (-4, -18, 7), (0.5, 0, 0), 6, 1950, (1, 0.97, 0.93))
    area_light("Fill", (11, -15, 1), (1, 0, 0), 9, 500, (0.92, 0.96, 1))
    area_light("Rim", (10, 1.6, 9), (4.5, 0, 1), 2.5, 420, (1, 0.93, 0.85))
    # Only seen as a reflection, so it slides over the letters and not the wall.
    glint = area_light("Glint", (0, -6, 0), (0, 0, 0), 0.9, 0)
    glint.data.shape, glint.data.size_y = "RECTANGLE", 9
    glint.data.diffuse_factor = 0
    glint.data.use_shadow = False

    bird = make_bird()
    letters = make_letters()

    cam_data = bpy.data.cameras.new("Camera")
    cam_data.lens, cam_data.sensor_width = 50, 36
    cam_data.dof.use_dof = True
    cam = link("Camera", cam_data)
    s.camera = cam
    far, near = 16 / (36 / 50), 8.6

    # --- motion: worked out for every frame, so nothing is left to curve handles
    leaves = departures()
    rng = random.Random(4)
    spins = [Vector((rng.uniform(-1.6, 1.6), rng.uniform(-1.2, 1.2), rng.uniform(1.6, 3.4) * rng.choice((-1, 1))))
             for _ in letters]
    perch = bird["perch"]
    for f in range(-1, LAST + 2):
        def key(o, *paths):
            for p in paths:
                o.keyframe_insert(p, frame=f)

        pull = ease_in_out(span(f, *PULL))
        d = near * (far / near) ** pull * (1.03 - 0.03 * f / LAST)
        yaw = math.radians(-13 * (1 - pull) - 2.5 * (1 - f / LAST) * pull)
        rise = math.radians(5 * (1 - pull))
        look = bird["head"].lerp(Vector((0, 0, 0)), pull)
        cam.location = look + d * Vector((math.sin(yaw) * math.cos(rise), -math.cos(yaw) * math.cos(rise), math.sin(rise)))
        cam.rotation_euler = (look - cam.location).to_track_quat("-Z", "Y").to_euler()
        key(cam, "location", "rotation_euler")
        cam_data.dof.focus_distance = d - 0.3
        cam_data.dof.aperture_fstop = 0.5 + 0.9 * pull
        cam_data.dof.keyframe_insert("focus_distance", frame=f)
        cam_data.dof.keyframe_insert("aperture_fstop", frame=f)

        # The bird draws back before each word, then throws itself into it.
        gape = beak_open(f)
        wind = sum(math.exp(-((f - at + 5) / 3.2) ** 2) * size for _, at, _, size in (SAY[0], SAY[1]))
        sway = 0.5 * math.sin(2 * math.pi * f / 70)
        perch.rotation_euler = (0, math.radians(3.0 * wind - 4.0 * gape + sway), 0)
        perch.scale = (1, 1, 1 + 0.012 * wind - 0.010 * gape + 0.003 * math.sin(2 * math.pi * f / 48))
        key(perch, "rotation_euler", "scale")
        bird["upper"].rotation_euler = (0, math.radians(6) * gape, 0)
        bird["lower"].rotation_euler = (0, math.radians(-17) * gape, 0)
        key(bird["upper"], "rotation_euler")
        key(bird["lower"], "rotation_euler")
        bird["tail"].rotation_euler = (0, math.radians(-2.2 * wind + 3.2 * gape - 0.7 * sway), 0)
        key(bird["tail"], "rotation_euler")
        shut = max(max(0, 1 - abs(f - b) / 2.2) for b in BLINKS)
        bird["eye"].scale = (1, 1, 1 - 0.98 * min(1, 1.6 * shut))
        key(bird["eye"], "scale")

        for (o, home), leave, spin in zip(letters, leaves, spins):
            raw = (f - leave) / TRAVEL
            t = ease_out(raw)
            start = bird["mouth"]
            # Out past the tip of the beak, then over the top for the first word, or
            # down and under the first for the second.
            out = start + Vector((-3.0, -1.9, 0.7 if home.z > 0 else 0.2))
            on = out if home.z > 0 else Vector((1.9, -1.5, -2.1))
            o.location = (start * (1 - t) ** 3 + out * (3 * t * (1 - t) ** 2)
                          + on * (3 * t * t * (1 - t)) + home * t ** 3)
            o.rotation_euler = spin * (1 - t) ** 1.6
            bump = 0.10 * math.sin(math.pi * max(0, min(1, (raw - 0.72) / 0.5)))
            o.scale = [max(0.001, min(1, 0.10 + 1.6 * t) * (1 + bump))] * 3
            o.hide_render = raw <= 0
            key(o, "location", "rotation_euler", "scale", "hide_render")

        k = span(f, *GLINT)
        glint.location = (-11 + 22 * k, -6, 0)
        glint.rotation_euler = (math.radians(90), math.radians(14), 0)
        glint.data.energy = 300 * min(1, 4 * k, 4 * (1 - k)) if 0 < k < 1 else 0
        key(glint, "location", "rotation_euler")
        glint.data.keyframe_insert("energy", frame=f)
    return s


# ---------------------------------------------------------------- sound

def sound(path):
    rate = 48000
    total = (LAST + 1) / FPS
    n = int(total * rate)
    t = np.arange(n) / rate
    rng = np.random.default_rng(3)
    mix = np.zeros((n, 2))

    def add(sig, at, gain, pan=0.0):
        a = int(at * rate)
        sig = sig[:max(0, n - a)]
        angle = (pan + 1) * math.pi / 4
        mix[a:a + len(sig), 0] += sig * gain * math.cos(angle)
        mix[a:a + len(sig), 1] += sig * gain * math.sin(angle)

    def shaped(sig, curve):
        """Turn each pitch in a sound up or down."""
        return np.fft.irfft(np.fft.rfft(sig) * curve(np.fft.rfftfreq(len(sig), 1 / rate)), len(sig))

    def hiss(seconds, low, high):
        sig = shaped(rng.standard_normal(int(seconds * rate)),
                     lambda hz: 1 / (1 + (low / np.maximum(hz, 1)) ** 4) / (1 + (hz / high) ** 4))
        return sig / np.abs(sig).max()

    def pluck(hz, seconds):
        """A wooden bar, struck: a marimba, more or less."""
        u = np.arange(int(seconds * rate)) / rate
        sig = (np.sin(2 * math.pi * hz * u) * np.exp(-u * 5 / seconds)
               + 0.35 * np.sin(2 * math.pi * hz * 3.93 * u) * np.exp(-u * 16 / seconds)
               + 0.10 * np.sin(2 * math.pi * hz * 9.2 * u) * np.exp(-u * 40 / seconds))
        return sig * np.minimum(1, u / 0.002)

    def croak(seconds, pitch, bend):
        """A bird's voice: a buzzing pitch that jumps up and falls, roughened,
        then coloured by the size of its throat."""
        m = int(seconds * rate)
        u = np.linspace(0, 1, m)
        hz = pitch * (1 + bend * np.sin(math.pi * np.minimum(1, u * 1.5)) - 0.30 * u ** 2)
        hz *= 1 + 0.025 * np.sin(2 * math.pi * 31 * np.arange(m) / rate)
        phase = np.cumsum(hz) / rate
        buzz = sum(np.sin(2 * math.pi * phase * k) / k ** 0.8 for k in range(1, 15))
        rasp = 0.62 + 0.38 * np.sin(2 * math.pi * 43 * np.arange(m) / rate + 2 * np.sin(2 * math.pi * 7 * u))
        sig = buzz * rasp + 0.5 * hiss(seconds, 900, 5000)
        sig = shaped(sig, lambda f: 0.12 + sum(g * np.exp(-((f - c) / w) ** 2)
                                               for c, w, g in ((1150, 330, 1), (2350, 450, .8), (3600, 700, .4))))
        sig = np.tanh(1.5 * sig / np.abs(sig).max())
        return sig * np.minimum(1, u * seconds / 0.012) * np.minimum(1, (1 - u) * seconds / 0.07) ** 1.5

    # The words, one croak for each opening of the beak.
    for (_, at, length, size), pitch, bend in zip(SAY, (560, 500, 590, 520), (.50, .25, .30, .42)):
        add(croak((length + 1) / FPS, pitch, bend), at / FPS, .17 * (0.6 + 0.4 * size), .35)

    # A quiet warm chord underneath, moving once as the second word starts.
    second, landed = SAY[1][1] / FPS, (departures()[-1] + TRAVEL * 0.8) / FPS
    for start, end, chord in ((0, second + .3, (130.81, 196, 329.63)), (second - .3, landed + .2, (174.61, 220, 349.23))):
        rise = np.interp(t, [start, start + .8, end - .5, end], [0, 1, 1, 0]) * np.interp(t, [0, landed], [.5, 1])
        for i, hz in enumerate(chord):
            add((np.sin(2 * math.pi * hz * t) + .3 * np.sin(4 * math.pi * hz * t)) * rise, 0, .035, (i - 1) * .5)

    # Air behind each word as its letters fly.
    for at, length in ((SAY[0][1], 34), (SAY[1][1], 52)):
        m = int(length / FPS * rate)
        add(hiss(length / FPS, 500, 3500) * np.sin(math.pi * np.linspace(0, 1, m) ** .7) ** 2, at / FPS, .055, -.2)

    # A struck note as each letter lands, climbing, from where it lands.
    scale = [261.63, 293.66, 329.63, 392, 440]
    place = [i / max(1, len(w) - 1) for w in LINES for i in range(len(w))]
    for i, (leave, across) in enumerate(zip(departures(), place)):
        add(pluck(scale[i % 5] * 2 ** (i // 5), .9), (leave + TRAVEL * .8) / FPS, .10, across * 1.2 - .9)

    # The name is complete: a soft thump and a chord that rings out.
    v = np.arange(int(1.0 * rate)) / rate
    add(np.sin(2 * math.pi * (52 * v + 40 * (1 - np.exp(-v * 18)) / 18)) * np.exp(-v * 6) * np.minimum(1, v / .004), landed + .08, .34)
    for i, hz in enumerate((130.81, 261.63, 392, 523.25, 659.26, 783.99)):
        add(pluck(hz, 2.6), landed + .08 + i * .035, .10, (i - 2.5) * .25)

    # A shimmer with the light that passes along the name.
    a, b = GLINT[0] / FPS, GLINT[1] / FPS
    for i, hz in enumerate((1567.98, 2093, 2637.02, 3135.96)):
        add(pluck(hz, 1.2), a + (b - a) * (i + 1) / 6, .022, -.8 + i * .4)

    # A small room: decaying hiss, different in each ear.
    size = int(1.3 * rate)
    m = 2 ** math.ceil(math.log2(n + size))
    wet = np.zeros_like(mix)
    for ear in (0, 1):
        room = hiss(1.3, 200, 5000) * np.exp(-np.arange(size) / rate * 5)
        room /= np.sqrt((room ** 2).sum())
        wet[:, ear] = np.fft.irfft(np.fft.rfft(mix[:, ear], m) * np.fft.rfft(room, m), m)[:n]
    mix = mix + .22 * wet
    mix *= np.interp(t, [0, .02, total - .4, total], [0, 1, 1, 0])[:, None]
    mix = np.tanh(mix / np.abs(mix).max() * 1.1) / np.tanh(1.1) * .66

    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes((mix * 32767).astype("<i2").tobytes())


# ---------------------------------------------------------------- command line

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--frames", default="0-%d" % LAST, help="a range, or a comma-separated list")
    p.add_argument("--out")
    p.add_argument("--percent", type=int, default=100)
    p.add_argument("--samples", type=int, default=64)
    p.add_argument("--sound")
    args = p.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if args.sound:
        sound(args.sound)
    if args.out:
        scene = build(args.percent, args.samples)
        if "-" in args.frames:
            first, last = map(int, args.frames.split("-"))
            frames = range(first, last + 1)
        else:
            frames = map(int, args.frames.split(","))
        for f in frames:
            scene.frame_set(f)
            scene.render.filepath = os.path.join(args.out, "%04d.png" % f)
            bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
