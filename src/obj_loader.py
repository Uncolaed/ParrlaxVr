"""Minimal OBJ/MTL loader for the vendored low-poly environment.

The renderer uses compatibility OpenGL, so the loader deliberately returns
plain Python vertex data that can be compiled into a display list. It handles
the subset used by KayKit: one material atlas per file, quads/ngons, and
optional normals or UVs.
"""

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class VertexRef:
    position: int
    texcoord: int | None
    normal: int | None


@dataclass(frozen=True)
class ObjMesh:
    positions: tuple[tuple[float, float, float], ...]
    texcoords: tuple[tuple[float, float], ...]
    normals: tuple[tuple[float, float, float], ...]
    triangles: tuple[tuple[VertexRef, VertexRef, VertexRef], ...]
    texture: Path | None
    bounds: tuple[float, float, float, float, float, float]

    @property
    def min_y(self) -> float:
        return self.bounds[1]

    @property
    def max_y(self) -> float:
        return self.bounds[4]


def _index(value: str, size: int) -> int | None:
    if not value:
        return None
    index = int(value)
    if index < 0:
        index += size
    else:
        index -= 1
    if not 0 <= index < size:
        raise ValueError(f"OBJ index {value} outside 0..{size - 1}")
    return index


def _parse_mtl(path: Path) -> Path | None:
    texture = None
    for line in path.read_text(errors="replace").splitlines():
        parts = line.strip().split(maxsplit=1)
        if len(parts) == 2 and parts[0] == "map_Kd":
            name = parts[1].strip()
            texture = Path(name)
            break
    if texture is None:
        return None
    if texture.is_absolute():
        return texture if texture.is_file() else None
    candidates = (path.parent / texture, path.parent.parent / "texture" / texture,
                  path.parent.parent / texture)
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def load_obj(path: Path) -> ObjMesh:
    positions = []
    texcoords = []
    normals = []
    triangles = []
    mtllib = None

    for raw_line in path.read_text(errors="replace").splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue
        parts = line.split()
        keyword = parts[0]
        if keyword == "v":
            positions.append((float(parts[1]), float(parts[2]), float(parts[3])))
        elif keyword == "vt":
            texcoords.append((float(parts[1]), float(parts[2])))
        elif keyword == "vn":
            normals.append((float(parts[1]), float(parts[2]), float(parts[3])))
        elif keyword == "mtllib" and len(parts) > 1:
            mtllib = line.split(maxsplit=1)[1].strip()
        elif keyword == "f":
            refs = []
            for token in parts[1:]:
                fields = token.split("/")
                position = _index(fields[0], len(positions))
                texcoord = _index(fields[1], len(texcoords)) if len(fields) > 1 else None
                normal = _index(fields[2], len(normals)) if len(fields) > 2 else None
                refs.append(VertexRef(position, texcoord, normal))
            for index in range(1, len(refs) - 1):
                triangles.append((refs[0], refs[index], refs[index + 1]))

    if not positions or not triangles:
        raise ValueError(f"OBJ contains no usable geometry: {path}")

    texture = None
    if mtllib:
        mtl_path = path.parent / mtllib
        if mtl_path.is_file():
            texture = _parse_mtl(mtl_path)

    xs = [value[0] for value in positions]
    ys = [value[1] for value in positions]
    zs = [value[2] for value in positions]
    bounds = (min(xs), min(ys), min(zs), max(xs), max(ys), max(zs))
    return ObjMesh(tuple(positions), tuple(texcoords), tuple(normals),
                   tuple(triangles), texture, bounds)
