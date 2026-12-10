# References

Primary implementation and theory references:

- [Google AI Edge Face Landmarker Python guide](https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker/python) — Tasks API, VIDEO mode, model setup.
- [Official MediaPipe Face Landmarker sample](https://github.com/google-ai-edge/mediapipe-samples/tree/main/examples/face_landmarker/python) — Python integration example.
- [Pinned Google model bundle](https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task) — model downloaded by the setup script.
- [OpenCV solvePnP documentation](https://docs.opencv.org/4.x/d5/d1f/calib3d_solvePnP.html) — position and orientation from 3D/2D correspondences.
- G. Casiez, N. Roussel, and D. Vogel, [“1€ Filter: A Simple Speed-Based Low-Pass Filter for Noisy Input in Interactive Systems”](https://hal.inria.fr/hal-00670496), CHI 2012, pp. 2527–2530, doi: 10.1145/2207676.2208639 — adaptive noise versus responsiveness tradeoff.
- [Robert Kooima, Generalized Perspective Projection (2009)](https://csc.lsu.edu/~kooima/articles/genperspective/) — off-axis projection derivation.
- C. Ware, K. Arthur, and K. S. Booth, [“Fish Tank Virtual Reality”](https://scholars.unh.edu/ccom/178/), INTERCHI 1993, pp. 37–42, doi: 10.1145/169059.169066 — head coupled perspective research.
- [Pygame display documentation](https://www.pygame.org/docs/ref/display.html) — OpenGL window creation.
- [screeninfo](https://github.com/rr-/screeninfo) — optional cross-platform monitor geometry used outside Linux.
- [VESA EDID standard](https://glenwing.github.io/docs/VESA-EEDID-A2.pdf) — monitor name, physical size, and timing descriptors parsed on Linux.
- [KayKit Furniture Bits](https://github.com/KayKit-Game-Assets/KayKit-Furniture-Bits-1.0) — CC0 low-poly furniture pack used for the room environment.

Related projects for comparison, not copied into this repository:

- [VirtualWindow](https://github.com/royeverett/VirtualWindow)
- [HeadPoseDetector](https://github.com/Roots26Hz/HeadPoseDetector)

Review the original source and license before reusing any of their code or assets.

The report follows the [IEEE A4 conference Word template](https://cai.ieee.org/2025/manuscript-templates-for-conference-proceedings/), obtained from a [conference-hosted copy](https://iclist2027.fiet.kmutt.ac.th/downloads.html) when the main IEEE download was unavailable. Its guidance text was removed from the finished report.
