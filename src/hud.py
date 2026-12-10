"""Immediate-mode 2D HUD: text, panels, top-down radar, calibration overlay."""

import math
from collections import OrderedDict

import pygame
from OpenGL.GL import (
    GL_LINE_LOOP,
    GL_LINE_STRIP,
    GL_LINEAR,
    GL_LINES,
    GL_POINTS,
    GL_QUADS,
    GL_RGBA,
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
    glLineWidth,
    glPointSize,
    glTexCoord2f,
    glTexImage2D,
    glTexParameteri,
    glVertex2f,
)

WHITE = (230, 237, 247)
MUTED = (140, 160, 182)
TEAL = (60, 218, 205)
ORANGE = (250, 160, 80)
RED = (235, 90, 90)
PANEL = (9, 14, 24)


class TextRenderer:
    """Render strings through pygame's font engine and cache them as textures."""

    def __init__(self):
        pygame.font.init()
        self._fonts = {}
        self._cache = OrderedDict()

    def reset(self):
        for texture, _, _ in self._cache.values():
            if texture:
                glDeleteTextures([texture])
        self._cache.clear()

    def measure(self, text: str, size: int):
        return self._font(size).size(text)

    def _font(self, size: int):
        if size not in self._fonts:
            self._fonts[size] = pygame.font.SysFont(
                "dejavusans,liberationsans,notosans,arial", size)
        return self._fonts[size]

    def _texture(self, text: str, size: int, color):
        key = (text, size, tuple(color))
        cached = self._cache.get(key)
        if cached is not None:
            self._cache.move_to_end(key)
            return cached
        surface = self._font(size).render(text, True, tuple(color))
        width, height = surface.get_size()
        data = pygame.image.tostring(surface, "RGBA", True)
        generated = glGenTextures(1)
        texture = int(generated[0]) if hasattr(generated, "__len__") else int(generated)
        glBindTexture(GL_TEXTURE_2D, texture)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, width, height, 0, GL_RGBA,
                     GL_UNSIGNED_BYTE, data)
        if len(self._cache) >= 96:
            _, (old_texture, _, _) = self._cache.popitem(last=False)
            glDeleteTextures([old_texture])
        self._cache[key] = (texture, width, height)
        return self._cache[key]

    def draw(self, text: str, x: float, y: float, size: int = 22,
             color=WHITE, anchor: str = "topleft", alpha: float = 1.0):
        if not text:
            return
        texture, width, height = self._texture(text, size, color)
        if anchor == "topright":
            x -= width
        elif anchor == "center":
            x -= width / 2
        elif anchor == "bottomcenter":
            x -= width / 2
            y -= height
        glEnable(GL_TEXTURE_2D)
        glBindTexture(GL_TEXTURE_2D, texture)
        glColor4f(1, 1, 1, alpha)
        glBegin(GL_QUADS)
        glTexCoord2f(0, 1)
        glVertex2f(x, y)
        glTexCoord2f(1, 1)
        glVertex2f(x + width, y)
        glTexCoord2f(1, 0)
        glVertex2f(x + width, y + height)
        glTexCoord2f(0, 0)
        glVertex2f(x, y + height)
        glEnd()
        glDisable(GL_TEXTURE_2D)


def panel(x, y, width, height, color=PANEL, alpha=.78, border=None):
    glColor4f(color[0] / 255, color[1] / 255, color[2] / 255, alpha)
    glBegin(GL_QUADS)
    glVertex2f(x, y)
    glVertex2f(x + width, y)
    glVertex2f(x + width, y + height)
    glVertex2f(x, y + height)
    glEnd()
    if border is not None:
        glColor4f(border[0] / 255, border[1] / 255, border[2] / 255, .9)
        glBegin(GL_LINE_LOOP)
        glVertex2f(x, y)
        glVertex2f(x + width, y)
        glVertex2f(x + width, y + height)
        glVertex2f(x, y + height)
        glEnd()


def progress_bar(text: TextRenderer, x, y, width, height, fraction, label):
    panel(x, y, width, height, (30, 40, 54), .95)
    fill = max(0.0, min(1.0, fraction))
    glColor4f(*[channel / 255 for channel in TEAL], .95)
    glBegin(GL_QUADS)
    glVertex2f(x, y)
    glVertex2f(x + width * fill, y)
    glVertex2f(x + width * fill, y + height)
    glVertex2f(x, y + height)
    glEnd()
    text.draw(label, x + width / 2, y - 30, 22, WHITE, "center")


def draw_calibration(text: TextRenderer, viewport, progress, message):
    width, height = viewport
    box_width = min(620, width - 80)
    box_height = 168
    x = (width - box_width) / 2
    y = (height - box_height) / 2 - 40
    panel(x, y, box_width, box_height, (8, 13, 22), .90, TEAL)
    text.draw("HOLD STILL  ·  AUTO-CALIBRATING", x + box_width / 2, y + 20, 26,
              TEAL, "center")
    text.draw(message, x + box_width / 2, y + 58, 20, MUTED, "center")
    progress_bar(text, x + 40, y + 108, box_width - 80, 12, progress,
                 f"{int(progress * 100)}%")


def draw_toast(text: TextRenderer, viewport, message, color=TEAL):
    width, height = viewport
    size = 24
    text_width, _ = text.measure(message, size)
    box_width = text_width + 48
    x = (width - box_width) / 2
    y = height - 110
    panel(x, y, box_width, 48, (8, 13, 22), .88, color)
    text.draw(message, width / 2, y + 12, size, color, "center")


def draw_radar(text: TextRenderer, eye, nominal, trail, x, y, width, height):
    panel(x, y, width, height, (8, 13, 22), .80, (40, 60, 78))
    text.draw("TOP-DOWN", x + 12, y + 8, 16, MUTED)
    text.draw(f"{nominal:.2f} m", x + width - 12, y + 8, 16, MUTED, "topright")

    left, right = x + 18, x + width - 18
    top, bottom = y + 38, y + height - 30
    centre_x = (left + right) / 2
    max_x = .45
    max_z = 1.2

    def project(eye_x, eye_z):
        eye_x = max(-max_x, min(max_x, eye_x))
        px = centre_x + (eye_x / max_x) * (right - left) / 2
        py = bottom - (max(0.0, min(max_z, eye_z)) / max_z) * (bottom - top)
        return px, py

    glLineWidth(1)
    glColor4f(.20, .32, .42, .85)
    glBegin(GL_LINES)
    glVertex2f(left, bottom)
    glVertex2f(right, bottom)
    glEnd()

    for distance in (.3, .6, .9):
        glColor4f(.18, .28, .38, .55)
        glBegin(GL_LINE_STRIP)
        steps = 40
        for step in range(steps + 1):
            angle = 2 * math.pi * step / steps
            px = centre_x + math.sin(angle) * (right - left) / 2 * (distance / max_x)
            py = bottom - math.cos(angle) * (bottom - top) * (distance / max_z)
            glVertex2f(px, py)
        glEnd()
        text.draw(f"{distance:.1f}", centre_x + 4, project(0, distance)[1] - 18, 13,
                  (90, 110, 130))

    glColor4f(.20, .32, .42, .85)
    glBegin(GL_LINES)
    glVertex2f(centre_x, bottom)
    glVertex2f(centre_x, bottom - 18)
    glVertex2f(centre_x - 10, bottom + 4)
    glVertex2f(centre_x + 10, bottom + 4)
    glEnd()
    text.draw("screen", centre_x, bottom + 8, 13, MUTED, "center")

    if trail:
        glLineWidth(2)
        glColor4f(*[channel / 255 for channel in ORANGE], .35)
        glBegin(GL_LINE_STRIP)
        for point in trail:
            glVertex2f(*project(point.x, point.z))
        glEnd()

    px, py = project(eye.x, eye.z)
    glPointSize(9)
    glColor4f(*[channel / 255 for channel in TEAL], 1.0)
    glBegin(GL_POINTS)
    glVertex2f(px, py)
    glEnd()
    glPointSize(1)
    text.draw(f"x {eye.x * 1000:+.0f}  z {eye.z * 1000:.0f} mm",
              x + width / 2, y + height - 20, 15, WHITE, "center")
