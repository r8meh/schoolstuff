"""
Rocket builder for Blender.

HOW TO USE
1. In Blender, open the Scripting workspace (tab at the top).
2. Click "Open" in the text editor and pick this file (or paste it in with New).
3. Press the Play button (or Alt+P) with the mouse over the text editor.

The rocket appears at the 3D cursor, standing on the Z axis with its base at
the origin. It is 4 m tall and 1 m wide, and one object with 4 material slots:
white body, red nose and fins, dark metal nozzle, blue glass window.
Change the numbers in build_geometry() to reshape it.
"""
import math

try:
    import bpy
except ImportError:  # lets the geometry be checked outside Blender
    bpy = None

SEGMENTS = 48  # how round the body is

# name, base colour, metallic, roughness, transmission
MATERIALS = [
    ("Rocket_White", (0.92, 0.92, 0.95, 1.0), 0.0, 0.35, 0.0),
    ("Rocket_Red",   (0.85, 0.08, 0.06, 1.0), 0.0, 0.30, 0.0),
    ("Rocket_Metal", (0.18, 0.18, 0.20, 1.0), 0.9, 0.35, 0.0),
    ("Rocket_Glass", (0.45, 0.75, 1.00, 1.0), 0.0, 0.05, 0.6),
]
WHITE, RED, METAL, GLASS = 0, 1, 2, 3


class Builder:
    """Collects vertices and faces as plain Python lists."""

    def __init__(self):
        self.verts = []
        self.faces = []
        self.face_mat = []
        self.face_smooth = []
        self.groups = []  # (name, first_face, last_face_plus_one)

    # ---- helpers -------------------------------------------------------
    def _add_face(self, idx, mat, smooth):
        self.faces.append(tuple(idx))
        self.face_mat.append(mat)
        self.face_smooth.append(smooth)

    def _normal(self, face):
        nx = ny = nz = 0.0
        for i in range(len(face)):
            x1, y1, z1 = self.verts[face[i]]
            x2, y2, z2 = self.verts[face[(i + 1) % len(face)]]
            nx += (y1 - y2) * (z1 + z2)
            ny += (z1 - z2) * (x1 + x2)
            nz += (x1 - x2) * (y1 + y2)
        return nx, ny, nz

    def _centre_of(self, face):
        pts = [self.verts[i] for i in face]
        return tuple(sum(p[k] for p in pts) / len(pts) for k in range(3))

    # ---- shapes --------------------------------------------------------
    def add_lathe(self, name, profile, mat, segments=SEGMENTS, smooth=True,
                  transform=None):
        """Spin a list of (radius, height) points around the Z axis.
        A radius of 0 makes a single point (a flat cap or a pointed tip)."""
        tf = transform or (lambda p: p)
        first = len(self.faces)
        rings = []
        for r, z in profile:
            if r == 0:
                self.verts.append(tf((0.0, 0.0, z)))
                rings.append([len(self.verts) - 1])
            else:
                ring = []
                for i in range(segments):
                    a = 2 * math.pi * i / segments
                    self.verts.append(tf((r * math.cos(a), r * math.sin(a), z)))
                    ring.append(len(self.verts) - 1)
                rings.append(ring)
        for lo, hi in zip(rings[:-1], rings[1:]):
            if len(lo) == 1 and len(hi) == 1:
                continue
            for i in range(segments):
                j = (i + 1) % segments
                if len(lo) == 1:
                    face = (lo[0], hi[j], hi[i])
                elif len(hi) == 1:
                    face = (lo[i], lo[j], hi[0])
                else:
                    face = (lo[i], lo[j], hi[j], hi[i])
                self._add_face(face, mat, smooth)
        self.groups.append((name, first, len(self.faces)))

    def add_prism(self, name, outline, thickness, angle, mat):
        """Extrude a flat (x, z) outline into a slab, then turn it around Z."""
        first = len(self.faces)
        c, s = math.cos(angle), math.sin(angle)
        n = len(outline)
        start = len(self.verts)
        for side in (-thickness, thickness):
            for x, z in outline:
                self.verts.append((x * c - side * s, x * s + side * c, z))
        front = list(range(start, start + n))
        back = list(range(start + n, start + 2 * n))
        faces = [tuple(front), tuple(reversed(back))]
        for i in range(n):
            j = (i + 1) % n
            faces.append((front[i], front[j], back[j], back[i]))
        pts = self.verts[start:start + 2 * n]
        centre = tuple(sum(p[k] for p in pts) / len(pts) for k in range(3))
        for f in faces:
            nrm = self._normal(f)
            fc = self._centre_of(f)
            dot = sum(nrm[k] * (fc[k] - centre[k]) for k in range(3))
            if dot < 0:
                f = tuple(reversed(f))
            self._add_face(f, mat, False)
        self.groups.append((name, first, len(self.faces)))


def build_geometry():
    b = Builder()

    # Engine nozzle (dark metal): flares out at the bottom
    b.add_lathe("nozzle", [(0, 0), (0.36, 0), (0.28, 0.30),
                           (0.40, 0.42), (0.50, 0.55)], METAL)
    # Main body (white)
    b.add_lathe("body", [(0.50, 0.55), (0.50, 2.60)], WHITE)
    # Nose cone (red), curved to a point
    b.add_lathe("nose", [(0.50, 2.60), (0.47, 2.95), (0.38, 3.30),
                         (0.24, 3.62), (0.10, 3.88), (0.0, 4.00)], RED)

    # Four swept-back fins (red): outline is (distance from body, height)
    fin = [(0.45, 0.55), (1.15, 0.00), (1.15, 0.40), (0.45, 1.45)]
    for k in range(4):
        b.add_prism("fin%d" % k, fin, 0.03, k * math.pi / 2, RED)

    # Porthole window: turn the lathe so it points out of the -Y side
    def to_window(p):
        return (p[0], -p[2] - 0.47, p[1] + 2.0)

    b.add_lathe("rim", [(0, -0.05), (0.22, -0.05), (0.22, 0.05), (0, 0.05)],
                METAL, segments=32, smooth=False, transform=to_window)
    b.add_lathe("glass", [(0, -0.06), (0.17, -0.06), (0.17, 0.06), (0, 0.06)],
                GLASS, segments=32, smooth=False, transform=to_window)
    return b


def _set_input(bsdf, names, value):
    for n in names:
        sock = bsdf.inputs.get(n)
        if sock is not None:
            sock.default_value = value
            return


def make_material(name, color, metallic, roughness, transmission):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = color
    try:
        mat.use_nodes = True
    except Exception:
        pass
    if mat.node_tree:
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            _set_input(bsdf, ("Base Color",), color)
            _set_input(bsdf, ("Metallic",), metallic)
            _set_input(bsdf, ("Roughness",), roughness)
            _set_input(bsdf, ("Transmission Weight", "Transmission"), transmission)
    return mat


def create_rocket():
    b = build_geometry()
    mesh = bpy.data.meshes.new("Rocket")
    mesh.from_pydata(b.verts, [], b.faces)
    mesh.update()
    for poly, m, s in zip(mesh.polygons, b.face_mat, b.face_smooth):
        poly.material_index = m
        poly.use_smooth = s
    for spec in MATERIALS:
        mesh.materials.append(make_material(*spec))

    obj = bpy.data.objects.new("Rocket", mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = bpy.context.scene.cursor.location
    for o in list(bpy.context.selected_objects):
        o.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    return obj


if bpy is not None and __name__ == "__main__":
    create_rocket()
