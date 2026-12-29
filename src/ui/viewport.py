"""3D views (OpenGL 3.3): the plate being prepared, and the sliced toolpaths."""

from __future__ import annotations

import ctypes
import math

import numpy as np
from PySide6.QtCore import QPointF, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QSurfaceFormat
from PySide6.QtOpenGLWidgets import QOpenGLWidget

from slicer.project import COLORS
from ui import theme
from ui.gizmo import SIZE, Gizmo
from ui.widgets import label

try:
    import OpenGL
    OpenGL.ERROR_CHECKING = False
    from OpenGL import GL
except ImportError:  # shown as a message by the widget
    GL = None

_LIT_V = """#version 330 core
layout(location=0) in vec3 p; layout(location=1) in vec3 n; layout(location=2) in vec4 tint;
uniform mat4 mvp; uniform vec3 at; uniform mat3 turn; uniform vec3 pivot; out vec3 N; out float Z; out vec3 L; flat out vec4 T;
void main(){ vec3 q=turn*(p-pivot)+pivot+at; N=turn*n; L=p; T=tint; Z=q.z; gl_Position=mvp*vec4(q,1.0); }"""
_LIT_F = """#version 330 core
in vec3 N; in float Z; in vec3 L; flat in vec4 T; out vec4 o; uniform int tinted; uniform sampler2D touches; uniform int ntouches; uniform vec3 palette[16]; uniform vec3 bands[24]; uniform int nbands; uniform sampler2D dabs; uniform int ndabs; uniform vec3 block; uniform vec3 force; uniform vec3 seam; uniform vec3 color; uniform vec3 eye; uniform float hang; uniform vec3 mark; uniform float alpha;
void main(){ vec3 n=normalize(N); float l=0.42+0.38*max(dot(n,normalize(vec3(0.35,-0.5,0.8))),0.0)+0.20*max(dot(n,normalize(eye)),0.0);
 vec3 base=color;
 if(tinted>0){ base=T.rgb; if(T.a<0.5) for(int i=0;i<nbands;i++) if(L.z>=bands[i].x && L.z<bands[i].y) base=palette[int(bands[i].z+0.5)];
  for(int i=ntouches-1;i>=0;i--){ vec4 d=texelFetch(touches,ivec2((2*i)%512,(2*i)/512),0); vec4 q=texelFetch(touches,ivec2((2*i+1)%512,(2*i)/512),0);
   vec3 v=L-d.xyz; if(dot(v,v)<d.w*d.w && dot(n,q.xyz)>-0.2){ base=palette[int(q.w+0.5)]; break; } } }
 vec3 c=base; if(hang>0.0 && n.z < -hang && Z>0.3) c=mix(base,mark,0.75);
 for(int i=0;i<ndabs;i++){ vec4 d=texelFetch(dabs,ivec2(i%512,i/512),0); vec3 v=L-d.xyz; float r=mod(d.w,1000.0); if(dot(v,v)<r*r){ c=mix(base, d.w>2000.0?seam:d.w>1000.0?force:block, 0.8); } }
 o=vec4(c*l,alpha); }"""
_FLAT_V = """#version 330 core
layout(location=0) in vec3 p; uniform mat4 mvp; void main(){ gl_Position=mvp*vec4(p,1.0); }"""
_FLAT_F = """#version 330 core
out vec4 o; uniform vec4 color; void main(){ o=color; }"""
# One instance per toolpath segment, expanded into a rounded bar.
_PATH_V = """#version 330 core
layout(location=0) in vec3 c; layout(location=1) in vec3 cn;
layout(location=2) in vec3 a; layout(location=3) in vec3 b; layout(location=4) in vec2 wh; layout(location=5) in vec4 col;
uniform mat4 mvp; uniform int mask; uniform float thin; out vec3 N; out vec3 C;
void main(){
 int role=int(col.a*255.0+0.5);
 if(((mask>>role)&1)==0){ gl_Position=vec4(2.0,2.0,2.0,1.0); return; }
 vec3 d=b-a; float l=length(d); d = l>1e-6 ? d/l : vec3(1,0,0);
 vec3 s = abs(d.z)>0.999 ? vec3(1,0,0) : normalize(vec3(-d.y,d.x,0)); vec3 u=cross(d,s);
 float w = role>=13 ? thin : wh.x, h = role>=13 ? thin : wh.y;
 vec3 q = mix(a,b,c.x) + d*(c.x*2.0-1.0)*(role>=13?0.0:w*0.35) + s*c.y*w*0.5 + u*c.z*h*0.5 - (role>=13?vec3(0):vec3(0,0,h*0.5));
 N=normalize(s*cn.y+u*cn.z+d*cn.x); C=col.rgb; gl_Position=mvp*vec4(q,1.0); }"""
_PATH_F = """#version 330 core
in vec3 N; in vec3 C; out vec4 o; uniform vec3 eye;
void main(){ vec3 n=normalize(N); float l=0.50+0.35*max(dot(n,normalize(vec3(0.35,-0.5,0.8))),0.0)+0.22*max(dot(n,normalize(eye)),0.0); o=vec4(C*l,1.0); }"""


def surface_format() -> QSurfaceFormat:
    f = QSurfaceFormat()
    f.setVersion(3, 3)
    f.setProfile(QSurfaceFormat.OpenGLContextProfile.CoreProfile)
    f.setDepthBufferSize(24)
    f.setSamples(4)
    return f


def _rgb(name: str) -> tuple[float, float, float]:
    c = QColor(name)
    return c.redF(), c.greenF(), c.blueF()


def _bar() -> np.ndarray:
    """Unit bar with a six-sided section: x along the line, y across, z up."""
    ring = [(1, 0), (.62, 1), (-.62, 1), (-1, 0), (-.62, -1), (.62, -1)]
    out = []
    for i in range(6):
        (y0, z0), (y1, z1) = ring[i], ring[(i + 1) % 6]
        n0, n1 = (0, y0, z0 * 1.2), (0, y1, z1 * 1.2)
        for x, (y, z), n in ((0, (y0, z0), n0), (1, (y0, z0), n0), (1, (y1, z1), n1),
                             (0, (y0, z0), n0), (1, (y1, z1), n1), (0, (y1, z1), n1)):
            out.append((x, y, z, *n))
    for x, s in ((0, -1), (1, 1)):
        for i in range(1, 5):
            tri = [ring[0], ring[i], ring[i + 1]]
            out += [(x, y, z, s, 0, 0) for y, z in (tri if s > 0 else tri[::-1])]
    return np.array(out, np.float32)


class _GLBase(QOpenGLWidget):
    """Camera, bed and navigation shared by the two views."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFormat(surface_format())
        self.setMinimumSize(320, 240)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.bed, self._round = (220.0, 220.0, 250.0), False
        self.yaw, self.pitch, self.dist = -60.0, 32.0, 420.0
        self.center = np.array([110.0, 110.0, 0.0])
        self.failed = GL is None
        self._ready = False
        self._last = QPointF()
        self._fitted = None
        theme.manager().changed.connect(lambda *_: self.update())
        self.no_gl = label("The 3D view needs OpenGL 3.3, which this computer does not provide. "
                           "Import, settings and slicing still work.", "Muted", wrap=True)
        self.no_gl.setParent(self)
        self.no_gl.hide()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        QTimer.singleShot(1500, self, self._say_missing)         # the first drawing says whether it works

    def _say_missing(self) -> None:
        self.no_gl.setGeometry(80, 60, max(100, self.width() - 160), 60)
        self.no_gl.setVisible(self.failed or (self.isVisible() and not self.isValid()))

    # ---------------------------------------------------------------- camera
    def set_bed(self, x: float, y: float, z: float, round_: bool = False) -> None:
        if (x, y, z) != self.bed or round_ != self._round:
            self.bed, self._round = (x, y, z), round_
            self._bed_dirty = True
            self.home()

    def home(self) -> None:
        x, y, _z = self.bed
        self.center = np.array([x / 2, y / 2, 0.0])
        self.yaw, self.pitch, self.dist = -60.0, 32.0, 1.75 * max(x, y)
        self._fitted = None
        self.update()

    def look(self, name: str) -> None:
        self.yaw, self.pitch = {"top": (-90, 89.9), "front": (-90, 0), "right": (0, 0), "iso": (-60, 32)}[name]
        self.update()

    def frame(self, lo, hi) -> None:
        lo, hi = np.asarray(lo, float), np.asarray(hi, float)
        self.center = (lo + hi) / 2
        self.dist = max(20.0, 1.9 * float(np.linalg.norm(hi - lo)))
        self.update()

    def fit(self, lo, hi, keep: float = 0.0) -> None:
        """Whole box in sight, from the present side; again when the view changes size, until the user moves it."""
        lo, hi = np.asarray(lo, float), np.asarray(hi, float)
        self._fitted = lo, hi, keep
        self.center = (lo + hi) / 2
        right, up, f = self._basis()
        corners = np.array([[(lo, hi)[k >> n & 1][n] for n in range(3)] for k in range(8)]) - self.center
        t = 0.92 * math.tan(math.radians(17.5))
        wide = np.maximum(np.abs(corners @ right) * max(1, self.height()) / max(1, self.width()), np.abs(corners @ up)) / t
        self.dist = max(5.0, keep, float((wide - corners @ f).max()))
        self.update()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if self._fitted is not None:
            self.fit(*self._fitted)

    def _eye_dir(self) -> np.ndarray:
        a, b = math.radians(self.yaw), math.radians(self.pitch)
        return np.array([math.cos(a) * math.cos(b), math.sin(a) * math.cos(b), math.sin(b)])

    def _basis(self):
        f = -self._eye_dir()
        a = math.radians(self.yaw)
        r = np.array([-math.sin(a), math.cos(a), 0.0])
        return r, np.cross(r, f), f

    def matrix(self) -> np.ndarray:
        r, up, f = self._basis()
        eye = self.center - f * self.dist
        view = np.eye(4)
        view[0, :3], view[1, :3], view[2, :3] = r, up, -f
        view[:3, 3] = -view[:3, :3] @ eye
        near, far = max(0.5, self.dist * 0.02), self.dist * 4 + 3000
        k = 1 / math.tan(math.radians(17.5))
        asp = max(1, self.width()) / max(1, self.height())
        proj = np.zeros((4, 4))
        proj[0, 0], proj[1, 1] = k / asp, k
        proj[2, 2], proj[2, 3], proj[3, 2] = -(far + near) / (far - near), -2 * far * near / (far - near), -1
        return proj @ view

    def ray(self, pos) -> tuple[np.ndarray, np.ndarray]:
        r, up, f = self._basis()
        t = math.tan(math.radians(17.5))
        x = (2 * pos.x() / max(1, self.width()) - 1) * t * self.width() / max(1, self.height())
        y = (1 - 2 * pos.y() / max(1, self.height())) * t
        d = f + r * x + up * y
        return self.center - f * self.dist, d / np.linalg.norm(d)

    def on_plane(self, pos, z: float = 0.0) -> np.ndarray | None:
        o, d = self.ray(pos)
        if abs(d[2]) < 1e-6 or (z - o[2]) / d[2] <= 0:
            return None
        return o + d * (z - o[2]) / d[2]

    def _orbit(self, delta) -> None:
        self.yaw -= delta.x() * 0.4
        self.pitch = float(np.clip(self.pitch + delta.y() * 0.4, -89.9, 89.9))
        self.update()

    def _pan(self, delta) -> None:
        r, up, _ = self._basis()
        s = 2 * self.dist * math.tan(math.radians(17.5)) / max(1, self.height())
        self._fitted = None
        self.center = self.center - r * delta.x() * s + up * delta.y() * s
        self.update()

    def wheelEvent(self, event):  # noqa: N802
        step = event.angleDelta().y() / 120
        self.dist = float(np.clip(self.dist * 0.88 ** step, 5, 20000))
        self._fitted = None
        self.update()

    def mouseMoveEvent(self, event):  # noqa: N802
        delta, self._last = event.position() - self._last, event.position()
        if event.buttons() & (Qt.MouseButton.RightButton | Qt.MouseButton.MiddleButton):
            self._pan(delta)
        elif event.buttons() & Qt.MouseButton.LeftButton:
            self._orbit(delta)

    def mousePressEvent(self, event):  # noqa: N802
        self._last = event.position()

    # ---------------------------------------------------------------- GL
    def initializeGL(self):  # noqa: N802
        self._ready = False
        if GL is None:
            return
        try:
            self._prog = {k: self._program(v, f) for k, v, f in (
                ("lit", _LIT_V, _LIT_F), ("flat", _FLAT_V, _FLAT_F), ("path", _PATH_V, _PATH_F))}
        except RuntimeError:
            self.failed = True
            return
        self._bed_vao = self._bed_vbo = None
        self._bed_dirty = True
        self.context().aboutToBeDestroyed.connect(self._lost)
        self._ready = True
        self.on_gl_ready()

    def _lost(self) -> None:
        self._ready = False

    def on_gl_ready(self) -> None:
        pass

    @staticmethod
    def _program(vs: str, fs: str) -> int:
        prog = GL.glCreateProgram()
        for kind, src in ((GL.GL_VERTEX_SHADER, vs), (GL.GL_FRAGMENT_SHADER, fs)):
            sh = GL.glCreateShader(kind)
            GL.glShaderSource(sh, src)
            GL.glCompileShader(sh)
            if not GL.glGetShaderiv(sh, GL.GL_COMPILE_STATUS):
                raise RuntimeError(GL.glGetShaderInfoLog(sh))
            GL.glAttachShader(prog, sh)
        GL.glLinkProgram(prog)
        if not GL.glGetProgramiv(prog, GL.GL_LINK_STATUS):
            raise RuntimeError(GL.glGetProgramInfoLog(prog))
        return prog

    def _use(self, name: str, mvp: np.ndarray) -> int:
        p = self._prog[name]
        GL.glUseProgram(p)
        GL.glUniformMatrix4fv(GL.glGetUniformLocation(p, "mvp"), 1, GL.GL_TRUE, mvp.astype(np.float32))
        return p

    def _uniform(self, p: int, name: str, *v) -> None:
        loc = GL.glGetUniformLocation(p, name)
        if isinstance(v[0], int):
            GL.glUniform1i(loc, v[0])
        else:
            (GL.glUniform1f, None, GL.glUniform3f, GL.glUniform4f)[len(v) - 1](loc, *v)

    @staticmethod
    def _vbo(data: np.ndarray) -> int:
        b = GL.glGenBuffers(1)
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, b)
        GL.glBufferData(GL.GL_ARRAY_BUFFER, data.nbytes, data, GL.GL_STATIC_DRAW)
        return b

    @staticmethod
    def _attr(i: int, n: int, stride: int, offset: int, kind=None, norm=False, div=0) -> None:
        GL.glEnableVertexAttribArray(i)
        GL.glVertexAttribPointer(i, n, kind or GL.GL_FLOAT, GL.GL_TRUE if norm else GL.GL_FALSE, stride, ctypes.c_void_p(offset))
        GL.glVertexAttribDivisor(i, div)

    def _build_bed(self) -> None:
        x, y, z = self.bed
        lines = []
        def ends(at, across, along):             # of a line of the grid: shorter on a round bed
            if not self._round:
                return 0, along
            half = along / 2 * math.sqrt(max(0.0, 1 - (2 * at / across - 1) ** 2))
            return along / 2 - half, along / 2 + half
        for step, group in ((10, 0), (50, 1)):
            seg = []
            for k in range(int(x // step) + 1):
                if group or k * step % 50:
                    a, b = ends(k * step, x, y)
                    seg += [(k * step, a, 0), (k * step, b, 0)]
            for k in range(int(y // step) + 1):
                if group or k * step % 50:
                    a, b = ends(k * step, y, x)
                    seg += [(a, k * step, 0), (b, k * step, 0)]
            lines.append(seg)
        c = [(0, 0), (x, 0), (x, y), (0, y)]
        if self._round:
            c = [(x / 2 * (1 + math.cos(t)), y / 2 * (1 + math.sin(t))) for t in np.linspace(0, 2 * math.pi, 96, endpoint=False)]
        frame, vol, quad = [], [], []
        for i, a in enumerate(c):
            b = c[(i + 1) % len(c)]
            frame += [(*a, 0), (*b, 0)]
            vol += [(*a, z), (*b, z)]
            if i % (len(c) // 4) == 0:
                vol += [(*a, 0), (*a, z)]
            quad += [(*c[0], -.05), (*a, -.05), (*b, -.05)]
        self._bed_parts, data, at = [], [], 0
        for part in (quad, lines[0], lines[1], frame, vol):
            self._bed_parts.append((at, len(part)))
            data += part
            at += len(part)
        if self._bed_vao is None:
            self._bed_vao = GL.glGenVertexArrays(1)
        else:
            GL.glDeleteBuffers(1, [self._bed_vbo])
        GL.glBindVertexArray(self._bed_vao)
        self._bed_vbo = self._vbo(np.array(data, np.float32))
        self._attr(0, 3, 12, 0)
        self._bed_dirty = False

    def paintGL(self):  # noqa: N802
        t = theme.tokens()
        if not self._ready:
            return
        if self._bed_dirty:
            self._build_bed()
        GL.glClearColor(*_rgb(t.surface), 1)
        GL.glClear(GL.GL_COLOR_BUFFER_BIT | GL.GL_DEPTH_BUFFER_BIT)
        GL.glEnable(GL.GL_DEPTH_TEST)
        GL.glDisable(GL.GL_CULL_FACE)
        GL.glDisable(GL.GL_BLEND)
        mvp = self.matrix()
        p = self._use("flat", mvp)
        GL.glBindVertexArray(self._bed_vao)
        below = self.pitch < 0
        for (first, count), color, mode in zip(self._bed_parts, (t.bg, t.outline_variant, t.outline, t.fg, t.outline_variant),
                                               (GL.GL_TRIANGLES,) + (GL.GL_LINES,) * 4):
            if below and mode == GL.GL_TRIANGLES:
                continue
            self._uniform(p, "color", *_rgb(color), 1.0)
            GL.glDrawArrays(mode, first, count)
        self.draw(mvp)
        GL.glBindVertexArray(0)
        GL.glUseProgram(0)

    def draw(self, mvp) -> None:
        pass


VOLUME_COLORS = {"negative": "#D94A4A", "blocker": "#E08A2E", "enforcer": "#3D8BD9", "infill": "#8C4BC2", "tower": "#2BA59A"}
TOWER = "\0tower"                       # item id of the purge tower


class PlateView(_GLBase):
    """Objects of the current plate: select, drag, pick a face."""

    picked = Signal(object, bool)            # (item id, copy) or None, extend
    moved = Signal(float, float, bool)       # total offset since the press, finished
    face_picked = Signal(str, object)        # item id, normal
    context = Signal(object)                 # global position
    painted = Signal(str, object, bool, object, int)     # item id, point in the item, erase, normal, triangle
    tower_moved = Signal(float, float)
    paint_done = Signal()
    turned = Signal(int, float)              # axis of the bed, degrees
    sized = Signal(float)                    # factor along the three axes

    def __init__(self, parent=None):
        super().__init__(parent)
        self.objects: list[tuple] = []       # (item id, copy, triangles, x, y, z, kind)
        self.selection: set = set()
        self.pick_face = False
        self.painting = False
        self.on_click = None                 # a feature takes the clicks: called with (what pick() gives, position)
        self.marks: list[tuple] = []         # lines drawn over everything: (from, to)
        self.paint: dict[str, np.ndarray] = {}   # item id -> touches (kind, x, y, z, radius)
        self.palette: list[str] = []             # colors of the filaments; empty with a single one
        self.tints: dict[str, np.ndarray] = {}   # item id -> RGBA of every triangle, alpha 255 = painted face
        self.touches: dict[str, np.ndarray] = {}     # item id -> color brush (filament, x, y, z, radius, normal)
        self.bands: dict[str, list] = {}
        self._tint_buffers: dict[int, tuple] = {}
        self._tower = False
        self._stroke = False
        self.overhang_angle: float | None = None
        self._buffers: dict[int, tuple] = {}
        self._drag = None
        self._offset = (0.0, 0.0)
        self._moving = False
        self.handles = True                  # rings and corners around the selection
        self.gizmo = Gizmo(self)
        self.setMouseTracking(True)

    def update(self, *args) -> None:
        super().update(*args)
        if hasattr(self, "gizmo"):
            self.gizmo.layer.update()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if hasattr(self, "gizmo"):
            self.gizmo.layer.resize(self.size())

    def leaveEvent(self, event) -> None:  # noqa: N802
        super().leaveEvent(event)
        if self.gizmo.hot is not None and self.gizmo.drag is None:
            self.gizmo.hot = None
            self.gizmo.layer.update()

    def set_objects(self, objects: list[tuple], selection: set) -> None:
        self.objects, self.selection = objects, set(selection)
        self.update()

    def extents(self) -> tuple[np.ndarray, np.ndarray] | None:
        """Box around the objects shown."""
        boxes = [np.stack([p.min(0), p.max(0)]) + [x, y, z] for _i, _k, tri, x, y, z, _kind in self.objects if len(p := np.asarray(tri).reshape(-1, 3))]
        return (np.min(boxes, 0)[0], np.max(boxes, 0)[1]) if boxes else None

    def home(self) -> None:
        """The bed; and the whole object when it is larger than the bed."""
        super().home()
        box, size = self.extents() if hasattr(self, "objects") else None, np.array(self.bed, float)
        if box is None:
            return
        corners = np.array([[*(box[k >> n & 1][n] for n in range(3)), 1.0] for k in range(8)]) @ self.matrix().T
        hidden = (corners[:, 3] <= 0).any() or (np.abs(corners[:, :2]) > corners[:, 3:]).any()         # a tall part goes out by the top
        if hidden or (box[0] < -0.1 * size).any() or (box[1] > 1.1 * size).any():
            self.fit(np.minimum(box[0], 0), np.maximum(box[1], [size[0], size[1], 0]))

    def on_gl_ready(self) -> None:
        self._buffers.clear()
        self._tint_buffers.clear()
        self._paint_tex, self._touch_tex = (int(t) for t in GL.glGenTextures(2))
        for tex in (self._paint_tex, self._touch_tex):
            GL.glBindTexture(GL.GL_TEXTURE_2D, tex)
            for key in (GL.GL_TEXTURE_MIN_FILTER, GL.GL_TEXTURE_MAG_FILTER):
                GL.glTexParameteri(GL.GL_TEXTURE_2D, key, GL.GL_NEAREST)
        self._box_vao = GL.glGenVertexArrays(1)
        GL.glBindVertexArray(self._box_vao)
        self._box_vbo = GL.glGenBuffers(1)
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self._box_vbo)
        self._attr(0, 3, 12, 0)

    def _send_paint(self, p: int, item: str) -> None:
        """Touches as a texture: the thousands of the radius give the color."""
        d = self.paint.get(item)
        n = 0 if d is None else min(len(d), 512 * 512)
        self._uniform(p, "ndabs", n)
        if n:
            rows = (n + 511) // 512
            data = np.zeros((rows * 512, 4), np.float32)
            data[:n, :3], data[:n, 3] = d[:n, 1:4], (d[:n, 0] - 2) * 1000 + d[:n, 4]
            GL.glActiveTexture(GL.GL_TEXTURE0)
            GL.glBindTexture(GL.GL_TEXTURE_2D, self._paint_tex)
            GL.glPixelStorei(GL.GL_UNPACK_ALIGNMENT, 1)
            GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, GL.GL_RGBA32F, 512, rows, 0, GL.GL_RGBA, GL.GL_FLOAT, data)

    def _send_colors(self, p: int, item: str, tri: np.ndarray) -> None:
        """Filaments of an object: color of every triangle, height bands and touches of the brush."""
        tint = self.tints.get(item) if self.palette else None
        self._uniform(p, "tinted", int(tint is not None))
        if tint is None:
            return
        hit = self._tint_buffers.get(id(tri))
        if hit is None or hit[1] is not tint:
            if hit is not None:
                GL.glDeleteBuffers(1, [hit[0]])
            hit = self._tint_buffers[id(tri)] = (self._vbo(np.repeat(tint, 3, 0)), tint)
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, hit[0])
        self._attr(2, 4, 4, 0, GL.GL_UNSIGNED_BYTE, True)
        for k, c in enumerate(self.palette):
            GL.glUniform3f(GL.glGetUniformLocation(p, f"palette[{k}]"), *_rgb(c))
        bands = self.bands.get(item, [])[:24]
        self._uniform(p, "nbands", len(bands))
        for k, b in enumerate(bands):
            GL.glUniform3f(GL.glGetUniformLocation(p, f"bands[{k}]"), *map(float, b))
        d = self.touches.get(item)
        n = 0 if d is None else min(len(d), 256 * 512)
        self._uniform(p, "ntouches", n)
        if n:
            d, rows = d[-n:], (n + 255) // 256
            data = np.zeros((rows * 256, 8), np.float32)
            data[:n, :4], data[:n, 4:7], data[:n, 7] = d[:, 1:5], d[:, 5:8], d[:, 0]
            GL.glActiveTexture(GL.GL_TEXTURE1)
            GL.glBindTexture(GL.GL_TEXTURE_2D, self._touch_tex)
            GL.glPixelStorei(GL.GL_UNPACK_ALIGNMENT, 1)
            GL.glTexImage2D(GL.GL_TEXTURE_2D, 0, GL.GL_RGBA32F, 512, rows, 0, GL.GL_RGBA, GL.GL_FLOAT, data)
            GL.glActiveTexture(GL.GL_TEXTURE0)

    def _buffer(self, tri: np.ndarray):
        hit = self._buffers.get(id(tri))
        if hit is None:
            n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
            n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
            data = np.concatenate([tri, np.repeat(n[:, None], 3, 1)], axis=2).astype(np.float32).reshape(-1, 6)
            vao = GL.glGenVertexArrays(1)
            GL.glBindVertexArray(vao)
            vbo = self._vbo(data)
            self._attr(0, 3, 24, 0)
            self._attr(1, 3, 24, 12)
            hit = self._buffers[id(tri)] = (vao, vbo, len(data), tri)   # keeps tri alive: id() stays unique
        return hit

    def draw(self, mvp) -> None:
        t = theme.tokens()
        live = {id(o[2]) for o in self.objects}
        for key in [k for k in self._buffers if k not in live]:
            vao, vbo, _n, _t = self._buffers.pop(key)
            GL.glDeleteVertexArrays(1, [vao])
            GL.glDeleteBuffers(1, [vbo])
            if key in self._tint_buffers:
                GL.glDeleteBuffers(1, [self._tint_buffers.pop(key)[0]])
        normal = _rgb("#B4B4B4" if t.dark else "#C4C4C4")
        chosen = _rgb("#FFFFFF" if t.dark else "#4A4A4A")
        p = self._use("lit", mvp)
        self._uniform(p, "eye", *map(float, self._eye_dir()))
        self._uniform(p, "mark", *_rgb("#E08A2E"))
        self._uniform(p, "dabs", 0)
        self._uniform(p, "touches", 1)
        self._uniform(p, "force", *_rgb(VOLUME_COLORS["enforcer"]))
        self._uniform(p, "block", *_rgb(VOLUME_COLORS["negative"]))
        self._uniform(p, "seam", *_rgb("#8C4BC2"))
        self._uniform(p, "hang", 0.0 if self.overhang_angle is None else math.cos(math.radians(self.overhang_angle)))
        for item, copy, tri, x, y, z, kind in sorted(self.objects, key=lambda o: o[6] != "part"):
            vao, _vbo, n, _ = self._buffer(tri)
            sel = (item, copy) in self.selection
            dx, dy = self._offset if (item == TOWER if self._tower else sel) else (0, 0)
            GL.glBindVertexArray(vao)
            self._send_colors(p, item if kind == "part" else "", tri)
            self._send_paint(p, item if kind == "part" else "")
            if kind == "part":
                self._uniform(p, "alpha", 1.0)
                self._uniform(p, "color", *(chosen if sel and not self.painting else normal))
            else:                            # volumes: see-through, drawn last
                self._uniform(p, "hang", 0.0)
                self._uniform(p, "alpha", 0.65 if sel else 0.45)
                self._uniform(p, "color", *_rgb(VOLUME_COLORS.get(kind, "#808080")))
                GL.glEnable(GL.GL_BLEND)
                GL.glBlendFunc(GL.GL_SRC_ALPHA, GL.GL_ONE_MINUS_SRC_ALPHA)
                GL.glDepthMask(GL.GL_FALSE)
            self._uniform(p, "at", float(x + dx), float(y + dy), float(z))
            turn, pivot = (self.gizmo.shape(tri) if sel else None) or (np.eye(3), np.zeros(3))
            GL.glUniformMatrix3fv(GL.glGetUniformLocation(p, "turn"), 1, GL.GL_TRUE, turn.astype(np.float32))
            self._uniform(p, "pivot", *map(float, pivot))
            GL.glBindVertexArray(vao)
            GL.glDrawArrays(GL.GL_TRIANGLES, 0, n)
        GL.glDepthMask(GL.GL_TRUE)
        GL.glDisable(GL.GL_BLEND)
        p = self._use("flat", mvp)
        self._uniform(p, "color", *_rgb(t.fg), 1.0)
        GL.glBindVertexArray(self._box_vao)
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self._box_vbo)
        for item, copy, tri, x, y, z, _kind in self.objects:
            if (item, copy) in self.selection:
                off = [x, y, z] if self._tower else [x + self._offset[0], y + self._offset[1], z]
                lo, hi = self.gizmo.box(tri)
                c = np.array([[(lo, hi)[(k >> a) & 1][a] for a in range(3)] for k in range(8)])
                turn, pivot = self.gizmo.shape(tri) or (np.eye(3), np.zeros(3))
                c = ((c - pivot) @ turn.T + pivot + off).astype(np.float32)
                e = c[[0, 1, 1, 3, 3, 2, 2, 0, 4, 5, 5, 7, 7, 6, 6, 4, 0, 4, 1, 5, 2, 6, 3, 7]]
                GL.glBufferData(GL.GL_ARRAY_BUFFER, e.nbytes, e, GL.GL_STREAM_DRAW)
                GL.glDrawArrays(GL.GL_LINES, 0, 24)
        if self.marks:
            GL.glDisable(GL.GL_DEPTH_TEST)
            self._uniform(p, "color", *_rgb("#E08A2E"), 1.0)
            e = np.array(self.marks, np.float32).reshape(-1, 3)
            GL.glBufferData(GL.GL_ARRAY_BUFFER, e.nbytes, e, GL.GL_STREAM_DRAW)
            GL.glDrawArrays(GL.GL_LINES, 0, len(e))
            GL.glEnable(GL.GL_DEPTH_TEST)

    def pick(self, pos):
        """((item id, copy), normal, point, triangle) under the cursor, or None."""
        o, d = self.ray(pos)
        best = None
        for item, copy, tri, x, y, z, _kind in self.objects:
            a = tri[:, 0].astype(float) + [x, y, z]
            e1, e2 = (tri[:, 1] - tri[:, 0]).astype(float), (tri[:, 2] - tri[:, 0]).astype(float)
            h = np.cross(d, e2)
            det = np.einsum("ij,ij->i", e1, h)
            with np.errstate(divide="ignore", invalid="ignore"):
                s = o - a
                u = np.einsum("ij,ij->i", s, h) / det
                q = np.cross(s, e1)
                v = (q @ d) / det
                t = np.einsum("ij,ij->i", e2, q) / det
                ok = (np.abs(det) > 1e-12) & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 0)
            if ok.any():
                k = np.flatnonzero(ok)[np.argmin(t[ok])]
                if best is None or t[k] < best[0]:
                    n = np.cross(e1[k], e2[k])
                    best = (t[k], (item, copy), n / np.linalg.norm(n), o + d * t[k], int(k))
        return best[1:] if best else None

    def mousePressEvent(self, event):  # noqa: N802
        super().mousePressEvent(event)
        self._drag = None
        self._moving = False
        if event.button() != Qt.MouseButton.LeftButton:
            self._press = event.position()
            return
        if self.gizmo.press(event.position()):
            return
        hit = self.pick(event.position())
        if self.on_click is not None and hit is not None:
            self.on_click(hit, event.position())
            return
        if self.painting:                        # on a part: paints; in the void: turns the view
            self._stroke = hit is not None and self._touch(hit, event)
            return
        if self.pick_face:
            if hit:
                self.face_picked.emit(hit[0][0], hit[1])
            return
        extend = bool(event.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier))
        self._tower = bool(hit) and hit[0][0] == TOWER
        if self._tower:
            start = self.on_plane(event.position(), float(hit[2][2]))
            self._drag = None if start is None else (start, float(hit[2][2]))
        elif hit:
            if hit[0] not in self.selection or extend:
                self.picked.emit(hit[0], extend)
            start = self.on_plane(event.position(), float(hit[2][2]))
            if start is not None and hit[0] in self.selection:
                self._drag = (start, float(hit[2][2]))
        else:
            self._click = event.position()

    def _touch(self, hit, event) -> bool:
        (item, copy), normal, point, triangle = hit
        x, y, z, kind = next(o[3:7] for o in self.objects if o[0] == item and o[1] == copy)
        if kind == "part":
            self.painted.emit(item, point - [x, y, z], bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier), normal, triangle)
        return kind == "part"

    def mouseMoveEvent(self, event):  # noqa: N802
        if self.gizmo.drag is not None:
            self.gizmo.move(event.position(), bool(event.modifiers() & Qt.KeyboardModifier.ShiftModifier))
            self._last = event.position()
            return
        if not event.buttons():
            self.gizmo.hover(event.position())
        if self._stroke and event.buttons() & Qt.MouseButton.LeftButton:
            way = event.position() - self._last           # a quick move gives few points: the line between them is painted
            steps = min(40, max(1, round(way.manhattanLength() / 6)))
            for k in range(1, steps + 1):
                hit = self.pick(self._last + way * (k / steps))
                if hit:
                    self._touch(hit, event)
            self._last = event.position()
            return
        if self._drag and event.buttons() & Qt.MouseButton.LeftButton:
            now = self.on_plane(event.position(), self._drag[1])
            if now is not None:
                d = now - self._drag[0]
                if self._moving or np.hypot(d[0], d[1]) > 0.004 * self.dist:
                    self._moving = True
                    self._offset = (float(d[0]), float(d[1]))
                    if not self._tower:
                        self.moved.emit(*self._offset, False)
                    self.update()
            self._last = event.position()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):  # noqa: N802
        if self.gizmo.drag is not None and event.button() == Qt.MouseButton.LeftButton:
            done = self.gizmo.release()
            if done is not None:
                self.sized.emit(done[1]) if done[0] == SIZE else self.turned.emit(*done)
            self.gizmo.hover(event.position())
            return
        if event.button() == Qt.MouseButton.RightButton:
            if (event.position() - getattr(self, "_press", event.position())).manhattanLength() < 5:
                hit = self.pick(event.position())
                if hit and hit[0][0] != TOWER and hit[0] not in self.selection:
                    self.picked.emit(hit[0], False)
                self.context.emit(event.globalPosition().toPoint())
            return
        if self._stroke:
            self._stroke = False
            self.paint_done.emit()
            return
        if self._drag and self._moving:
            off, self._offset = self._offset, (0.0, 0.0)
            self._drag, self._moving = None, False
            if self._tower:
                self._tower = False
                self.tower_moved.emit(*off)
            else:
                self.moved.emit(*off, True)
        elif not self._drag and not self.pick_face and not self.painting and hasattr(self, "_click"):
            if (event.position() - self._click).manhattanLength() < 4:
                self.picked.emit(None, False)       # click in the void
            del self._click
        self._drag = None


# Functional colors of the line types: data, not decoration.
ROLE_COLORS = ("#E07B2C", "#E8C547", "#3458D6", "#8C4BC2", "#D94A4A", "#5C8FD6", "#A8443C", "#8E8E8E",
               "#4CAF6D", "#1F7F45", "#2BA59A", "#E58CB5", "#9A8F5A", "#6E7F96", "#D0D0D0", "#D0D0D0")
_RAMP = np.array([(68, 1, 84), (59, 82, 139), (33, 145, 140), (94, 201, 98), (253, 231, 37)], float)  # viridis


def ramp(v: np.ndarray) -> np.ndarray:
    v = np.clip(np.nan_to_num(v), 0, 1) * (len(_RAMP) - 1)
    i = np.minimum(v.astype(int), len(_RAMP) - 2)
    f = (v - i)[:, None]
    return _RAMP[i] * (1 - f) + _RAMP[i + 1] * f


class PathView(_GLBase):
    """Toolpaths of a sliced plate, between two layers and up to one move."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.moves = np.zeros((0, 13), np.float32)
        self.palette: list[str] = []         # colors of the filaments
        self.layers = np.zeros((0, 5), np.float32)
        self.range = (0, 0)
        self.until = 0                       # moves shown in the last layer
        self.hidden = {13, 14, 15}
        self.mode = "role"
        self.scale = (0.0, 0.0)
        self._dirty = False

    def set_data(self, moves: np.ndarray, layers: np.ndarray) -> None:
        self.moves, self.layers = moves, layers
        n = len(layers)
        self.range = (0, max(0, n - 1))
        self.until = int(layers[-1][4] - layers[-1][3]) if n else 0
        self._dirty = True
        self.update()

    def set_mode(self, mode: str) -> None:
        self.mode, self._dirty = mode, True
        self.update()

    def colors(self) -> np.ndarray:
        """RGBA8 per move; alpha carries the role for the shader mask."""
        m = self.moves
        role = m[:, 9].astype(int)
        rgb = np.array([[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in ROLE_COLORS], float)[role]
        self.scale = (0.0, 0.0)
        ext = role < 13
        if self.mode == "slot":
            slots = np.clip(m[:, 12].astype(int), 0, 63)
            known = (self.palette or ["#B4B4B4"]) + [COLORS[k % 16] for k in range(len(self.palette or [1]), 64)]
            rgb[ext] = np.array([[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in known], float)[slots[ext]]
        elif self.mode != "role" and ext.any():
            area = np.where(m[:, 6] > m[:, 7], (m[:, 6] - m[:, 7]) * m[:, 7] + math.pi / 4 * m[:, 7] ** 2, math.pi / 4 * m[:, 6] * m[:, 7])
            if self.mode == "layer_time":
                v = np.zeros(len(m))
                for _z, _h, t, a, b in self.layers:
                    v[int(a):int(b)] = t
            else:
                v = {"speed": m[:, 8], "flow": m[:, 8] * area, "width": m[:, 6], "height": m[:, 7], "fan": m[:, 10]}[self.mode]
            lo, hi = float(v[ext].min()), float(v[ext].max())
            self.scale = (lo, hi)
            rgb[ext] = ramp((v[ext] - lo) / (hi - lo) if hi > lo else np.zeros(int(ext.sum())))
        return np.c_[rgb, role].round().astype(np.uint8)

    def on_gl_ready(self) -> None:
        self._vao = GL.glGenVertexArrays(1)
        self._shape = self._vbo(_bar())
        self._geo_buf = self._col_buf = None
        self._dirty = True

    def _upload(self) -> None:
        if self._geo_buf is not None:
            GL.glDeleteBuffers(2, [self._geo_buf, self._col_buf])
        self._geo_buf = self._vbo(np.ascontiguousarray(self.moves[:, :8], np.float32)) if len(self.moves) else self._vbo(np.zeros(8, np.float32))
        self._col_buf = self._vbo(self.colors()) if len(self.moves) else self._vbo(np.zeros(4, np.uint8))
        self._dirty = False

    def shown(self) -> tuple[int, int]:
        """First move and number of moves drawn."""
        if not len(self.layers):
            return 0, 0
        lo, hi = self.range
        first = int(self.layers[lo][3])
        return first, int(self.layers[hi][3]) + self.until - first

    def draw(self, mvp) -> None:
        if self._dirty:
            self._upload()
        first, count = self.shown()
        if count <= 0:
            return
        p = self._use("path", mvp)
        self._uniform(p, "eye", *map(float, self._eye_dir()))
        self._uniform(p, "mask", sum(1 << r for r in range(16) if r not in self.hidden))
        self._uniform(p, "thin", max(0.06, self.dist * 0.0006))
        GL.glBindVertexArray(self._vao)
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self._shape)
        self._attr(0, 3, 24, 0)
        self._attr(1, 3, 24, 12)
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self._geo_buf)
        for i, n, off in ((2, 3, 0), (3, 3, 12), (4, 2, 24)):
            self._attr(i, n, 32, first * 32 + off, div=1)
        GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self._col_buf)
        self._attr(5, 4, 4, first * 4, GL.GL_UNSIGNED_BYTE, True, 1)
        GL.glDrawArraysInstanced(GL.GL_TRIANGLES, 0, 60, count)
