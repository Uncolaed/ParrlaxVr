import time

from src import tracker


def test_auto_camera_uses_first_working_device(monkeypatch):
    opened = []

    class Capture:
        def __init__(self, index):
            self.index = index
            opened.append(self)

        def isOpened(self):
            return True

        def read(self):
            return self.index == 1, None

        def release(self):
            self.released = True

    class Landmarker:
        def close(self):
            pass

    monkeypatch.setattr(tracker.cv2, "VideoCapture", Capture)
    monkeypatch.setattr(tracker.vision.FaceLandmarker, "create_from_options",
                        lambda options: Landmarker())
    face_tracker = tracker.FaceTracker("unused.task")
    assert face_tracker.camera_index == 1
    assert opened[0].released
    face_tracker.close()
    assert opened[1].released


def test_threaded_tracker_publishes_latest_result(monkeypatch):
    created = []

    class Fake:
        def __init__(self, *args, **kwargs):
            self.camera_index = 3
            self.closed = False
            self.index = 0
            created.append(self)

        def read(self):
            self.index += 1
            time.sleep(.005)
            return tracker.TrackResult(None, None, None, 1.0, self.index,
                                       time.monotonic())

        def close(self):
            self.closed = True

    monkeypatch.setattr(tracker, "FaceTracker", Fake)
    face_tracker = tracker.ThreadedFaceTracker("unused.task").start()
    face_tracker.wait_ready()
    for _ in range(100):
        if face_tracker.read() is not None:
            break
        time.sleep(.01)
    assert face_tracker.read() is not None
    assert face_tracker.camera_index == 3
    face_tracker.close()
    assert created[0].closed
