# KayKit - Furniture Bits (CC0)

Source: https://github.com/KayKit-Game-Assets/KayKit-Furniture-Bits-1.0

Created by Kay Lousberg (https://www.kaylousberg.com). Licensed under
Creative Commons Zero 1.0 (CC0): https://creativecommons.org/publicdomain/zero/1.0/

The pack is free for personal, educational, and commercial use; crediting the
author is appreciated but not required. The `LICENSE.txt` file from the
upstream repository is included verbatim.

Vendored contents:

- `obj/*.obj`, `obj/*.mtl` - low-poly furniture meshes
- `texture/furniturebits_texture.png` - shared 1024x1024 gradient atlas
- `scene.json` - ParallaxVR room layout (our file, not part of the pack)

The meshes are loaded at runtime by `src/obj_loader.py` and compiled into
OpenGL display lists for the fixed-function renderer. No model files are
modified.
