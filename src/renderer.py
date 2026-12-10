"""Pygame window and fixed-function OpenGL virtual window with 2D HUD."""

import time

import pygame
from OpenGL.GL import (
    GL_BLEND,
    GL_COLOR_BUFFER_BIT,
    GL_DEPTH_BUFFER_BIT,
    GL_DEPTH_TEST,
    GL_MODELVIEW,
    GL_ONE_MINUS_SRC_ALPHA,
    GL_PROJECTION,
    GL_SRC_ALPHA,
    GL_TEXTURE_2D,
    GL_VIEWPORT,
    glBlendFunc,
    glClear,
    glClearColor,
    glDisable,
    glEnable,
    glFrustum,
    glGetIntegerv,
    glLoadIdentity,
    glMatrixMode,
    glOrtho,
    glPopMatrix,
    glPushMatrix,
    glTranslatef,
    glViewport,
)

from .display_geometry import Monitor, default_window_size, screen_geometry
from .hud import TextRenderer, draw_calibration, draw_radar, draw_toast, panel
from .preview import PreviewTexture
from .projection import frustum, swapped_depth_eye
from .scenes import draw_scene as draw_procedural_scene

MARGIN = 14


class Renderer:
    def __init__(self, monitor: Monitor, fullscreen: bool = False,
                 window_px: tuple[int, int] | None = None):
        self.monitor = monitor
        self.fullscreen = fullscreen
        self.window_px = window_px
        self.window = None
        self.environment = None
        pygame.init()
        self.text = TextRenderer()
        self.preview = PreviewTexture()
        self._create_window()
        self._configure_gl()

    def _create_window(self):
        if self.fullscreen:
            self.flags = pygame.DOUBLEBUF | pygame.OPENGL | pygame.FULLSCREEN
            if self.monitor.x_px is not None and self.monitor.y_px is not None:
                # SDL/Wayland fullscreen follows the monitor containing the window.
                # A tiny pre-window keeps the monitor selection flash unobtrusive.
                pygame.display.set_mode((320, 200),
                                        pygame.DOUBLEBUF | pygame.OPENGL
                                        | pygame.RESIZABLE,
                                        display=self.monitor.index)
                try:
                    from pygame._sdl2 import video
                    window = video.Window.from_display_module()
                    self.window = window
                    window.position = (self.monitor.x_px, self.monitor.y_px)
                    time.sleep(.40)
                    window.set_fullscreen(True)
                    time.sleep(.50)
                    expected = self.monitor.logical_size or self.monitor.pixel_size
                    if any(abs(actual - want) > 4 for actual, want
                           in zip(self._viewport_size(), expected)):
                        window.set_fullscreen(False)
                        time.sleep(.25)
                        window.position = (self.monitor.x_px, self.monitor.y_px)
                        time.sleep(.40)
                        window.set_fullscreen(True)
                        time.sleep(.50)
                except Exception:
                    pygame.display.set_mode(self.monitor.pixel_size, self.flags,
                                            display=self.monitor.index)
            else:
                pygame.display.set_mode(self.monitor.pixel_size, self.flags,
                                        display=self.monitor.index)
        else:
            self.flags = pygame.DOUBLEBUF | pygame.OPENGL | pygame.RESIZABLE
            requested = self.window_px or default_window_size(self.monitor)
            pygame.display.set_mode(requested, self.flags,
                                    display=self.monitor.index)
        self.size = self._viewport_size()
        self.geometry = screen_geometry(self.monitor, self.size)

    @staticmethod
    def _viewport_size():
        viewport = glGetIntegerv(GL_VIEWPORT)
        width, height = int(viewport[2]), int(viewport[3])
        if width <= 0 or height <= 0:
            width, height = pygame.display.get_window_size()
        return width, height

    def _configure_gl(self):
        glViewport(0, 0, *self.size)
        glClearColor(.015, .025, .055, 1)
        glEnable(GL_DEPTH_TEST)

    def _after_context_change(self):
        self.text.reset()
        self.preview.reset()
        if self.environment is not None:
            try:
                self.environment.reload()
            except Exception:
                self.environment = None
        glViewport(0, 0, *self.size)
        glEnable(GL_DEPTH_TEST)

    def handle_event(self, event) -> bool:
        """Handle resize events; returns True when the context was rebuilt."""
        if event.type == pygame.VIDEORESIZE and not self.fullscreen:
            size = (max(640, event.w), max(400, event.h))
            if size == self.size:
                return False
            pygame.display.set_mode(size, self.flags,
                                    display=self.monitor.index)
            self.size = self._viewport_size()
            self.geometry = screen_geometry(self.monitor, self.size)
            self._after_context_change()
            return True
        return False

    @property
    def width_m(self) -> float:
        return self.geometry.width_m

    @property
    def height_m(self) -> float:
        return self.geometry.height_m

    def draw_scene(self, eye, nominal_depth: float | None = None):
        if nominal_depth is not None:
            eye = swapped_depth_eye(eye, nominal_depth)
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        glMatrixMode(GL_PROJECTION)
        glLoadIdentity()
        glFrustum(*frustum(eye, self.width_m, self.height_m))
        glMatrixMode(GL_MODELVIEW)
        glLoadIdentity()
        if self.environment is not None:
            self.environment.setup_lights()
        glTranslatef(-eye.x, -eye.y, -eye.z)
        glEnable(GL_DEPTH_TEST)
        if self.environment is not None:
            self.environment.draw()
        else:
            draw_procedural_scene()

    def begin_2d(self):
        width, height = self.size
        glMatrixMode(GL_PROJECTION)
        glPushMatrix()
        glLoadIdentity()
        glOrtho(0, width, height, 0, -1, 1)
        glMatrixMode(GL_MODELVIEW)
        glPushMatrix()
        glLoadIdentity()
        glDisable(GL_DEPTH_TEST)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)

    def end_2d(self):
        glDisable(GL_TEXTURE_2D)
        glDisable(GL_BLEND)
        glEnable(GL_DEPTH_TEST)
        glMatrixMode(GL_PROJECTION)
        glPopMatrix()
        glMatrixMode(GL_MODELVIEW)
        glPopMatrix()

    def preview_rect(self):
        width, _ = self.size
        panel_width = max(240, min(700, int(width * .30)))
        texture_width, texture_height = self.preview.size
        aspect = (texture_height / texture_width) if texture_width and texture_height else .75
        panel_height = int(panel_width * aspect)
        return (width - MARGIN - panel_width, MARGIN, panel_width, panel_height)

    def draw_preview(self, rgb=None):
        rect = self.preview_rect()
        if rgb is not None:
            self.preview.upload(rgb)
        self.preview.draw(*rect)
        return rect

    def draw_preview_placeholder(self, title, subtitle=""):
        x, y, width, height = self.preview_rect()
        panel(x, y, width, height, (10, 16, 26), .85, (40, 60, 78))
        self.text.draw(title, x + width / 2, y + height / 2 - 18, 20, (200, 214, 232),
                       "center")
        if subtitle:
            self.text.draw(subtitle, x + width / 2, y + height / 2 + 10, 16,
                           (135, 155, 178), "center")
        return (x, y, width, height)

    def draw_radar(self, eye, nominal, trail):
        width, height = self.size
        _, preview_y, preview_width, preview_height = self.preview_rect()
        radar_width = preview_width
        radar_height = max(150, min(200, int(height * .2)))
        x = width - MARGIN - radar_width
        y = preview_y + preview_height + 10
        if y + radar_height > height - MARGIN:
            y = height - MARGIN - radar_height
        draw_radar(self.text, eye, nominal, trail, x, y, radar_width, radar_height)

    def draw_calibration(self, progress, message):
        draw_calibration(self.text, self.size, progress, message)

    def draw_toast(self, message, color=None):
        if color is None:
            draw_toast(self.text, self.size, message)
        else:
            draw_toast(self.text, self.size, message, color)

    def draw_status(self, mode: str, fps: float, eye, detail: str | None = None):
        label = (f"{mode}  ·  {fps:.0f} FPS  ·  "
                 f"eye {eye.x:+.2f} {eye.y:+.2f} {eye.z:.2f} m")
        self.text.draw(label, MARGIN + 6, MARGIN, 18, (225, 234, 246), alpha=.9)
        if detail:
            self.text.draw(detail, MARGIN + 6, MARGIN + 23, 15, (148, 168, 190),
                           alpha=.9)

    def draw_hint(self, text):
        width, height = self.size
        self.text.draw(text, width / 2, height - 34, 17, (190, 205, 222), "center",
                       alpha=.85)

    def present(self):
        pygame.display.flip()

    def close(self):
        try:
            if self.environment is not None:
                self.environment.close()
                self.environment = None
            self.preview.reset()
            self.text.reset()
        except Exception:
            pass
        pygame.quit()
