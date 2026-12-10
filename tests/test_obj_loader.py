from pathlib import Path

import pytest

from src.obj_loader import load_obj

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "Assets" / "environment" / "kaykit"


def _write_triangle(tmp_path):
    (tmp_path / "atlas.png").write_bytes(b"not-a-real-png")
    (tmp_path / "test.mtl").write_text(
        "newmtl material\nKd 1 1 1\nmap_Kd atlas.png\n")
    (tmp_path / "test.obj").write_text(
        "\n".join([
            "mtllib test.mtl",
            "o triangle",
            "v 0 0 0",
            "v 1 0 0",
            "v 0 1 0",
            "v 1 1 0",
            "vt 0 0",
            "vt 1 0",
            "vt 0 1",
            "vt 1 1",
            "vn 0 0 1",
            "usemtl material",
            "f 1/1/1 2/2/1 3/3/1 4/4/1",
        ]) + "\n")


def test_obj_loader_reads_quad_and_texture(tmp_path):
    _write_triangle(tmp_path)
    mesh = load_obj(tmp_path / "test.obj")
    assert len(mesh.positions) == 4
    assert len(mesh.triangles) == 2
    assert len(mesh.texcoords) == 4
    assert len(mesh.normals) == 1
    assert mesh.bounds == (0, 0, 0, 1, 1, 0)
    assert mesh.texture == tmp_path / "atlas.png"


def test_all_vendored_meshes_load():
    files = sorted((ASSETS / "obj").glob("*.obj"))
    assert len(files) >= 50
    for path in files:
        mesh = load_obj(path)
        assert mesh.triangles
        assert mesh.texture is not None and mesh.texture.is_file()


def test_scene_references_existing_meshes():
    from src.environment import load_scene

    scene = load_scene(ASSETS / "scene.json")
    assert scene.room.width > 0
    assert scene.objects
    for placement in scene.objects:
        assert (ASSETS / "obj" / f"{placement.file}.obj").is_file()


def test_scene_rejects_bad_position(tmp_path):
    from src.environment import load_scene

    scene = tmp_path / "scene.json"
    scene.write_text('{"objects": [{"file": "x", "position": [1, 2]}]}')
    with pytest.raises(ValueError):
        load_scene(scene)


def test_scene_rejects_nonpositive_scale(tmp_path):
    from src.environment import load_scene

    scene = tmp_path / "scene.json"
    scene.write_text('{"objects": [{"file": "x", "position": [0, 0, 0], "scale": 0}]}')
    with pytest.raises(ValueError):
        load_scene(scene)
