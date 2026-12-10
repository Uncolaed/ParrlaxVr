# Assets

`environment/kaykit/` contains the low-poly furniture room added for the final
version. It is the **KayKit Furniture Bits** pack by Kay Lousberg, licensed
CC0. The meshes, MTL files, shared texture atlas, upstream license, source URL,
and our room layout (`scene.json`) are vendored so the scene works offline.
See [`environment/kaykit/README.md`](environment/kaykit/README.md) for details.

The room layout is data, not code: edit `environment/kaykit/scene.json` to move
furniture, change colors, or adjust the window. `src/environment.py` compiles
the static meshes into OpenGL display lists; `src/obj_loader.py` parses the OBJ
and MTL files. If the directory is missing, the renderer falls back to the
procedural scene in `src/scenes.py`.

Webcam mode still requires Google's Face Landmarker task bundle. `setup.sh` or
`setup.bat` downloads it to `models/face_landmarker.task` from the pinned URL in
`scripts/download_models.py`. The model is excluded from Git and the submission
archive; the recipient must run setup with internet access. Review the model's
upstream distribution terms before redistributing it separately.
