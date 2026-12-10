"""KayKit furniture environment for the fixed-function renderer.

Static geometry is compiled into OpenGL display lists once, so the room and
its low-poly props cost one draw call per object instead of per-vertex Python
work every frame.
"""

import json
import math
from dataclasses import dataclass
from pathlib import Path

import pygame
from OpenGL.GL import (
    GL_AMBIENT,
    GL_AMBIENT_AND_DIFFUSE,
    GL_CLAMP_TO_EDGE,
    GL_COLOR_MATERIAL,
    GL_COMPILE,
    GL_CONSTANT_ATTENUATION,
    GL_DIFFUSE,
    GL_FOG,
    GL_FOG_COLOR,
    GL_FOG_END,
    GL_FOG_MODE,
    GL_FOG_START,
    GL_FRONT_AND_BACK,
    GL_LIGHT0,
    GL_LIGHT1,
    GL_LIGHT_MODEL_AMBIENT,
    GL_LIGHTING,
    GL_LINEAR,
    GL_LINEAR_ATTENUATION,
    GL_MODULATE,
    GL_NORMALIZE,
    GL_POSITION,
    GL_QUADRATIC_ATTENUATION,
    GL_QUADS,
    GL_RGBA,
    GL_SHININESS,
    GL_SMOOTH,
    GL_SPECULAR,
    GL_TEXTURE_2D,
    GL_TEXTURE_ENV,
    GL_TEXTURE_ENV_MODE,
    GL_TEXTURE_MAG_FILTER,
    GL_TEXTURE_MIN_FILTER,
    GL_TEXTURE_WRAP_S,
    GL_TEXTURE_WRAP_T,
    GL_TRIANGLES,
    GL_UNSIGNED_BYTE,
    glBegin,
    glBindTexture,
    glCallList,
    glColor3f,
    glColorMaterial,
    glDeleteLists,
    glDeleteTextures,
    glDisable,
    glEnable,
    glEnd,
    glEndList,
    glFogf,
    glFogfv,
    glFogi,
    glGenLists,
    glGenTextures,
    glLightf,
    glLightfv,
    glLightModelfv,
    glMaterialf,
    glMaterialfv,
    glNewList,
    glNormal3f,
    glPopMatrix,
    glPushMatrix,
    glRotatef,
    glScalef,
    glShadeModel,
    glTexCoord2f,
    glTexEnvi,
    glTexImage2D,
    glTexParameteri,
    glTranslatef,
    glVertex3f,
)

from .obj_loader import ObjMesh, load_obj

Color = tuple[float, float, float]


@dataclass(frozen=True)
class RoomSpec:
    width: float = 5.2
    depth: float = 5.0
    height: float = 2.8
    floor_y: float = -1.25
    floor_color: Color = (.23, .17, .13)
    wall_color: Color = (.30, .35, .43)
    ceiling_color: Color = (.62, .60, .57)
    trim_color: Color = (.13, .11, .10)
    window_x: float = 1.25
    window_y: float = .32
    window_width: float = 1.4
    window_height: float = 1.15


@dataclass(frozen=True)
class Placement:
    file: str
    position: tuple[float, float, float]
    rotation_y: float = 0.0
    scale: float = 1.0
    anchor: str = "floor"
    tint: Color = (1.0, 1.0, 1.0)
    art: tuple[Color, Color] | None = None


@dataclass(frozen=True)
class SceneSpec:
    room: RoomSpec
    objects: tuple[Placement, ...]


def _color(value, fallback: Color) -> Color:
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        return fallback
    return tuple(float(channel) for channel in value)


def load_scene(path: Path) -> SceneSpec:
    data = json.loads(path.read_text())
    room_data = data.get("room", {})
    default = RoomSpec()
    room = RoomSpec(
        width=float(room_data.get("width", default.width)),
        depth=float(room_data.get("depth", default.depth)),
        height=float(room_data.get("height", default.height)),
        floor_y=float(room_data.get("floor_y", default.floor_y)),
        floor_color=_color(room_data.get("floor_color"), default.floor_color),
        wall_color=_color(room_data.get("wall_color"), default.wall_color),
        ceiling_color=_color(room_data.get("ceiling_color"), default.ceiling_color),
        trim_color=_color(room_data.get("trim_color"), default.trim_color),
        window_x=float(room_data.get("window_x", default.window_x)),
        window_y=float(room_data.get("window_y", default.window_y)),
        window_width=float(room_data.get("window_width", default.window_width)),
        window_height=float(room_data.get("window_height", default.window_height)),
    )
    if (not all(math.isfinite(value) for value in (
            room.width, room.depth, room.height, room.floor_y,
            room.window_x, room.window_y, room.window_width,
            room.window_height))
            or min(room.width, room.depth, room.height, room.window_width,
                   room.window_height) <= 0):
        raise ValueError("Room dimensions must be finite and positive")
    objects = []
    for item in data.get("objects", ()):
        position = item.get("position", item.get("pos", (0, 0, 0)))
        if len(position) != 3:
            raise ValueError(f"Object position must have 3 values: {item}")
        position = tuple(float(value) for value in position)
        if not all(math.isfinite(value) for value in position):
            raise ValueError(f"Object position must be finite: {item}")
        scale = float(item.get("scale", 1.0))
        rotation = float(item.get("rotation_y", item.get("rot_y", 0.0)))
        if not math.isfinite(scale) or scale <= 0:
            raise ValueError(f"Object scale must be positive: {item}")
        if not math.isfinite(rotation):
            raise ValueError(f"Object rotation must be finite: {item}")
        art = None
        art_data = item.get("art")
        if art_data is not None:
            if (len(art_data) != 2 or any(len(colors) != 3 for colors in art_data)):
                raise ValueError(f"Art must be two RGB colors: {item}")
            art = (tuple(float(channel) for channel in art_data[0]),
                   tuple(float(channel) for channel in art_data[1]))
        objects.append(Placement(
            file=str(item["file"]),
            position=position,
            rotation_y=rotation,
            scale=scale,
            anchor=str(item.get("anchor", "floor")),
            tint=_color(item.get("tint"), (1.0, 1.0, 1.0)),
            art=art,
        ))
    return SceneSpec(room, tuple(objects))


def _normal(mesh: ObjMesh, triangle) -> tuple[float, float, float]:
    p0 = mesh.positions[triangle[0].position]
    p1 = mesh.positions[triangle[1].position]
    p2 = mesh.positions[triangle[2].position]
    ux, uy, uz = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
    vx, vy, vz = (p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2])
    nx = uy * vz - uz * vy
    ny = uz * vx - ux * vz
    nz = ux * vy - uy * vx
    length = math.sqrt(nx * nx + ny * ny + nz * nz)
    if length <= 1e-9:
        return (0.0, 1.0, 0.0)
    return (nx / length, ny / length, nz / length)


def _emit_mesh(mesh: ObjMesh):
    glBegin(GL_TRIANGLES)
    for triangle in mesh.triangles:
        face_normal = _normal(mesh, triangle)
        for ref in triangle:
            if ref.texcoord is not None:
                glTexCoord2f(*mesh.texcoords[ref.texcoord])
            if ref.normal is not None:
                glNormal3f(*mesh.normals[ref.normal])
            else:
                glNormal3f(*face_normal)
            glVertex3f(*mesh.positions[ref.position])
    glEnd()


def _quad(points, color: Color, normal: tuple[float, float, float]):
    glColor3f(*color)
    glNormal3f(*normal)
    glBegin(GL_QUADS)
    for point in points:
        glVertex3f(*point)
    glEnd()


class Environment:
    def __init__(self, asset_root: Path, scene_path: Path | None = None):
        self.asset_root = Path(asset_root)
        self.scene = load_scene(scene_path or self.asset_root / "scene.json")
        self._textures: dict[Path, int] = {}
        self._lists: list[int] = []
        self.objects = []
        self.room_list = self._compile_room()
        self._load_objects()

    def _load_objects(self):
        for placement in self.scene.objects:
            path = self.asset_root / "obj" / f"{placement.file}.obj"
            if not path.is_file():
                print(f"Environment: missing mesh {path.name}; skipping")
                continue
            try:
                mesh = load_obj(path)
            except Exception as exc:
                print(f"Environment: cannot load {path.name} ({exc}); skipping")
                continue
            try:
                texture = self._texture(mesh.texture) if mesh.texture else 0
            except Exception as exc:
                print(f"Environment: cannot load texture for {path.name} ({exc})")
                texture = 0
            list_id = glGenLists(1)
            glNewList(list_id, GL_COMPILE)
            _emit_mesh(mesh)
            glEndList()
            self._lists.append(list_id)
            self.objects.append((list_id, texture, mesh, placement))

    def reload(self):
        """Rebuild GPU resources after an OpenGL context recreation."""
        try:
            self.close()
        except Exception:
            pass
        self._textures = {}
        self._lists = []
        self.objects = []
        self.room_list = self._compile_room()
        self._load_objects()

    def _compile_room(self):
        list_id = glGenLists(1)
        glNewList(list_id, GL_COMPILE)
        self._emit_room()
        glEndList()
        self._lists.append(list_id)
        return list_id

    def _emit_room(self):
        room = self.scene.room
        half_width = room.width / 2
        back = -room.depth
        floor = room.floor_y
        ceiling = floor + room.height

        strips = 12
        for index in range(strips):
            x0 = -half_width + room.width * index / strips
            x1 = -half_width + room.width * (index + 1) / strips
            shade = .90 + .10 * (index % 2)
            color = tuple(channel * shade for channel in room.floor_color)
            _quad([(x0, floor, 0), (x1, floor, 0), (x1, floor, back),
                   (x0, floor, back)], color, (0, 1, 0))

        _quad([(-half_width, floor, back), (half_width, floor, back),
               (half_width, ceiling, back), (-half_width, ceiling, back)],
              room.wall_color, (0, 0, 1))
        _quad([(-half_width, floor, 0), (-half_width, floor, back),
               (-half_width, ceiling, back), (-half_width, ceiling, 0)],
              room.wall_color, (1, 0, 0))
        _quad([(half_width, floor, back), (half_width, floor, 0),
               (half_width, ceiling, 0), (half_width, ceiling, back)],
              room.wall_color, (-1, 0, 0))
        _quad([(-half_width, ceiling, 0), (-half_width, ceiling, back),
               (half_width, ceiling, back), (half_width, ceiling, 0)],
              room.ceiling_color, (0, -1, 0))

        trim = room.trim_color
        for x in (-half_width + .02, half_width - .02):
            _quad([(x, floor, 0), (x, floor, back), (x, floor + .09, back),
                   (x, floor + .09, 0)], trim, (1 if x < 0 else -1, 0, 0))
        _quad([(-half_width, floor, back + .02), (half_width, floor, back + .02),
               (half_width, floor + .09, back + .02),
               (-half_width, floor + .09, back + .02)], trim, (0, 0, 1))

    def _draw_window(self):
        room = self.scene.room
        z = -room.depth + .02
        x = room.window_x
        y = room.window_y
        width = room.window_width
        height = room.window_height

        glDisable(GL_LIGHTING)
        glDisable(GL_TEXTURE_2D)
        glDisable(GL_FOG)
        glBegin(GL_QUADS)
        glColor3f(.30, .52, .82)
        glVertex3f(x - width / 2, y + height / 2, z)
        glVertex3f(x + width / 2, y + height / 2, z)
        glColor3f(1.0, .80, .58)
        glVertex3f(x + width / 2, y - height / 2, z)
        glVertex3f(x - width / 2, y - height / 2, z)
        glEnd()

        # A low sun disk makes the window read as a light source.
        glColor3f(1.0, .95, .72)
        glBegin(GL_TRIANGLES)
        cx, cy, radius = x + .30, y + .22, .18
        for step in range(24):
            a0 = 2 * math.pi * step / 24
            a1 = 2 * math.pi * (step + 1) / 24
            glVertex3f(cx, cy, z + .001)
            glVertex3f(cx + math.cos(a0) * radius, cy + math.sin(a0) * radius, z + .001)
            glVertex3f(cx + math.cos(a1) * radius, cy + math.sin(a1) * radius, z + .001)
        glEnd()

        frame = (.12, .10, .09)
        border = .07
        zf = z + .01
        _quad([(x - width / 2 - border, y + height / 2 + border, zf),
               (x + width / 2 + border, y + height / 2 + border, zf),
               (x + width / 2 + border, y + height / 2, zf),
               (x - width / 2 - border, y + height / 2, zf)], frame, (0, 0, 1))
        _quad([(x - width / 2 - border, y - height / 2, zf),
               (x + width / 2 + border, y - height / 2, zf),
               (x + width / 2 + border, y - height / 2 - border, zf),
               (x - width / 2 - border, y - height / 2 - border, zf)],
              frame, (0, 0, 1))
        for side in (-1, 1):
            edge = x + side * width / 2
            _quad([(edge - border, y - height / 2 - border, zf),
                   (edge, y - height / 2 - border, zf),
                   (edge, y + height / 2 + border, zf),
                   (edge - border, y + height / 2 + border, zf)],
                  frame, (0, 0, 1))
        _quad([(x - .035, y - height / 2, zf + .002),
               (x + .035, y - height / 2, zf + .002),
               (x + .035, y + height / 2, zf + .002),
               (x - .035, y + height / 2, zf + .002)],
              frame, (0, 0, 1))
        _quad([(x - width / 2, y - .025, zf + .002),
               (x + width / 2, y - .025, zf + .002),
               (x + width / 2, y + .025, zf + .002),
               (x - width / 2, y + .025, zf + .002)],
              frame, (0, 0, 1))
        glEnable(GL_LIGHTING)
        glEnable(GL_FOG)

    def _texture(self, path: Path) -> int:
        cached = self._textures.get(path)
        if cached is not None:
            return cached
        image = pygame.image.load(str(path))
        try:
            image = image.convert_alpha()
        except pygame.error:
            pass
        width, height = image.get_size()
        data = pygame.image.tostring(image, "RGBA", True)
        generated = glGenTextures(1)
        texture = int(generated[0]) if hasattr(generated, "__len__") else int(generated)
        glBindTexture(GL_TEXTURE_2D, texture)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE)
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, width, height, 0, GL_RGBA,
                     GL_UNSIGNED_BYTE, data)
        self._textures[path] = texture
        return texture

    def setup_lights(self):
        glLightModelfv(GL_LIGHT_MODEL_AMBIENT, (.52, .54, .60, 1))
        glLightfv(GL_LIGHT0, GL_POSITION, (1.2, .2, -4.6, 1))
        glLightfv(GL_LIGHT0, GL_DIFFUSE, (.95, .78, .60, 1))
        glLightfv(GL_LIGHT0, GL_AMBIENT, (.10, .08, .06, 1))
        glLightfv(GL_LIGHT1, GL_POSITION, (-.65, .5, -4.8, 1))
        glLightfv(GL_LIGHT1, GL_DIFFUSE, (.48, .60, .78, 1))
        glLightfv(GL_LIGHT1, GL_AMBIENT, (.08, .10, .14, 1))
        for light in (GL_LIGHT0, GL_LIGHT1):
            glLightfv(light, GL_SPECULAR, (0, 0, 0, 1))
            glLightf(light, GL_CONSTANT_ATTENUATION, 1.0)
            glLightf(light, GL_LINEAR_ATTENUATION, .12)
            glLightf(light, GL_QUADRATIC_ATTENUATION, .015)
        glEnable(GL_LIGHTING)
        glEnable(GL_LIGHT0)
        glEnable(GL_LIGHT1)
        glEnable(GL_COLOR_MATERIAL)
        glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE)
        glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR, (0, 0, 0, 1))
        glMaterialf(GL_FRONT_AND_BACK, GL_SHININESS, 0)
        glEnable(GL_NORMALIZE)
        glShadeModel(GL_SMOOTH)
        glEnable(GL_FOG)
        glFogi(GL_FOG_MODE, GL_LINEAR)
        glFogf(GL_FOG_START, 3.2)
        glFogf(GL_FOG_END, 8.5)
        glFogfv(GL_FOG_COLOR, (.015, .025, .055, 1))
        glTexEnvi(GL_TEXTURE_ENV, GL_TEXTURE_ENV_MODE, GL_MODULATE)

    def _draw_art(self):
        glDisable(GL_TEXTURE_2D)
        glDisable(GL_LIGHTING)
        glDisable(GL_FOG)
        for _, _, _, placement in self.objects:
            if placement.art is None:
                continue
            top, bottom = placement.art
            glPushMatrix()
            glTranslatef(*placement.position)
            glRotatef(placement.rotation_y, 0, 1, 0)
            glScalef(placement.scale, placement.scale, placement.scale)
            glBegin(GL_QUADS)
            glColor3f(*top)
            glVertex3f(-.36, .45, .205)
            glVertex3f(.36, .45, .205)
            glColor3f(*bottom)
            glVertex3f(.36, -.45, .205)
            glVertex3f(-.36, -.45, .205)
            glEnd()
            glPopMatrix()
        glEnable(GL_LIGHTING)

    def draw(self):
        glDisable(GL_TEXTURE_2D)
        glColor3f(1, 1, 1)
        glCallList(self.room_list)
        self._draw_window()

        glEnable(GL_TEXTURE_2D)
        for list_id, texture, mesh, placement in self.objects:
            if texture:
                glBindTexture(GL_TEXTURE_2D, texture)
            else:
                glDisable(GL_TEXTURE_2D)
            glColor3f(*placement.tint)
            y = placement.position[1]
            if placement.anchor == "floor":
                y += self.scene.room.floor_y - mesh.min_y * placement.scale
            glPushMatrix()
            glTranslatef(placement.position[0], y, placement.position[2])
            glRotatef(placement.rotation_y, 0, 1, 0)
            glScalef(placement.scale, placement.scale, placement.scale)
            glCallList(list_id)
            glPopMatrix()
            if not texture:
                glEnable(GL_TEXTURE_2D)

        self._draw_art()
        glDisable(GL_TEXTURE_2D)
        glDisable(GL_LIGHTING)
        glDisable(GL_COLOR_MATERIAL)
        glDisable(GL_FOG)
        glDisable(GL_NORMALIZE)

    def close(self):
        for list_id in self._lists:
            glDeleteLists(list_id, 1)
        self._lists.clear()
        for texture in self._textures.values():
            glDeleteTextures([texture])
        self._textures.clear()
        self.objects.clear()
