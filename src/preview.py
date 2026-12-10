"""Annotated camera preview and its OpenGL picture-in-picture texture."""

import cv2
import numpy as np
from OpenGL.GL import (
    GL_LINE_LOOP,
    GL_LINEAR,
    GL_QUADS,
    GL_RGB,
    GL_TEXTURE_2D,
    GL_TEXTURE_MAG_FILTER,
    GL_TEXTURE_MIN_FILTER,
    GL_UNSIGNED_BYTE,
    glBegin,
    glBindTexture,
    glColor4f,
    glDeleteTextures,
    glDisable,
    glEnable,
    glEnd,
    glGenTextures,
    glTexCoord2f,
    glTexImage2D,
    glTexParameteri,
    glVertex2f,
)

from .head_pose import LANDMARK_IDS

AXIS_COLORS = ((40, 40, 235), (60, 210, 90), (235, 150, 40))  # BGR x, y, z


def annotate(frame_bgr, landmarks, pose, lines, status: str, valid: bool) -> np.ndarray:
    """Draw landmarks, the solvePnP points, axes, eye and diagnostics on a frame."""
    image = frame_bgr.copy()
    height, width = image.shape[:2]
    scale = max(.45, min(1.6, width / 1280))
    thickness = max(1, int(round(scale * 1.5)))

    if landmarks:
        for x, y in landmarks:
            cv2.circle(image, (int(x * width), int(y * height)), max(1, int(scale)),
                       (95, 95, 95), -1)
        for index in LANDMARK_IDS:
            if index < len(landmarks):
                x, y = landmarks[index]
                cv2.circle(image, (int(x * width), int(y * height)),
                           int(round(4 * scale)), (40, 190, 255), -1,
                           lineType=cv2.LINE_AA)

    if pose is not None and pose.axes_px:
        origin = tuple(int(round(value)) for value in pose.axes_px[0])
        for point, color in zip(pose.axes_px[1:], AXIS_COLORS):
            cv2.line(image, origin, tuple(int(round(value)) for value in point),
                     color, thickness + 1, cv2.LINE_AA)
        eye = tuple(int(round(value)) for value in pose.eye_px)
        color = (60, 220, 120) if valid else (40, 40, 235)
        cv2.drawMarker(image, eye, color, cv2.MARKER_CROSS, int(24 * scale),
                       max(1, thickness), cv2.LINE_AA)
        cv2.circle(image, eye, int(7 * scale), color, max(1, thickness), cv2.LINE_AA)

    status_color = (60, 200, 110) if valid else (45, 45, 225)
    banner = f" {status} "
    (text_width, text_height), baseline = cv2.getTextSize(
        banner, cv2.FONT_HERSHEY_SIMPLEX, scale, thickness)
    cv2.rectangle(image, (8, 8), (8 + text_width + 8, 8 + text_height + baseline + 10),
                  (12, 14, 18), -1)
    cv2.putText(image, banner, (12, 8 + text_height + 4), cv2.FONT_HERSHEY_SIMPLEX,
                scale, status_color, thickness, cv2.LINE_AA)

    if lines:
        line_height = int(round(18 * scale)) + 5
        panel_height = line_height * len(lines) + 12
        overlay = image.copy()
        cv2.rectangle(overlay, (0, height - panel_height), (width, height),
                      (10, 12, 16), -1)
        cv2.addWeighted(overlay, .72, image, .28, 0, image)
        for row, line in enumerate(lines):
            y = height - panel_height + 8 + (row + 1) * line_height - 4
            cv2.putText(image, line, (10, y), cv2.FONT_HERSHEY_SIMPLEX,
                        scale * .78, (228, 235, 245), max(1, thickness - 1),
                        cv2.LINE_AA)

    return cv2.cvtColor(image, cv2.COLOR_BGR2RGB)


class PreviewTexture:
    """One RGB texture reused for each annotated camera frame."""

    def __init__(self):
        self._texture = 0
        self.size = (0, 0)

    def reset(self):
        if self._texture:
            glDeleteTextures([self._texture])
            self._texture = 0
            self.size = (0, 0)

    def upload(self, rgb: np.ndarray | None):
        if rgb is None:
            return
        height, width = rgb.shape[:2]
        data = np.ascontiguousarray(rgb, dtype=np.uint8)
        if not self._texture:
            generated = glGenTextures(1)
            self._texture = int(generated[0]) if hasattr(generated, "__len__") else int(generated)
        glBindTexture(GL_TEXTURE_2D, self._texture)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGB, width, height, 0, GL_RGB,
                     GL_UNSIGNED_BYTE, data)
        self.size = (width, height)

    def draw(self, x: float, y: float, width: float, height: float | None = None):
        if not self._texture:
            return
        texture_width, texture_height = self.size
        if not texture_height:
            return
        if height is None:
            height = width * texture_height / texture_width
        glBindTexture(GL_TEXTURE_2D, self._texture)
        glColor4f(1, 1, 1, 1)
        glEnable(GL_TEXTURE_2D)
        glBegin(GL_QUADS)
        glTexCoord2f(0, 0)
        glVertex2f(x, y)
        glTexCoord2f(1, 0)
        glVertex2f(x + width, y)
        glTexCoord2f(1, 1)
        glVertex2f(x + width, y + height)
        glTexCoord2f(0, 1)
        glVertex2f(x, y + height)
        glEnd()
        glDisable(GL_TEXTURE_2D)
        glColor4f(.2, .85, .8, 1)
        glBegin(GL_LINE_LOOP)
        glVertex2f(x, y)
        glVertex2f(x + width, y)
        glVertex2f(x + width, y + height)
        glVertex2f(x, y + height)
        glEnd()
