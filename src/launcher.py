"""In-app launch screen for choosing display, mode, preview, and input.

The UI is drawn on a fixed logical canvas and scaled to the real window, since
tiling compositors may ignore the requested window size.
"""

from dataclasses import dataclass

import pygame

from .display_geometry import Monitor

BACKGROUND = (8, 12, 20)
CARD = (16, 23, 35)
CARD_SELECTED = (20, 34, 44)
BORDER = (38, 52, 70)
TEAL = (60, 218, 205)
ORANGE = (250, 160, 80)
WHITE = (232, 239, 248)
MUTED = (142, 162, 184)
RED = (235, 95, 95)

WIDTH, HEIGHT = 1040, 700
MARGIN = 48


@dataclass(frozen=True)
class LaunchChoice:
    monitor: Monitor
    fullscreen: bool
    preview: bool
    mouse: bool


def _font(size: int):
    return pygame.font.SysFont("dejavusans,liberationsans,notosans,arial", size)


def _text(surface, text, x, y, size, color, anchor="left"):
    rendered = _font(size).render(text, True, color)
    rect = rendered.get_rect()
    if anchor == "right":
        rect.topright = (x, y)
    elif anchor == "center":
        rect.midtop = (x, y)
    else:
        rect.topleft = (x, y)
    surface.blit(rendered, rect)
    return rect


def _view_transform():
    window_width, window_height = pygame.display.get_window_size()
    scale = min(window_width / WIDTH, window_height / HEIGHT)
    if scale <= 0:
        scale = 1.0
    return scale, (window_width - WIDTH * scale) / 2, (window_height - HEIGHT * scale) / 2


def _to_canvas(position):
    scale, offset_x, offset_y = _view_transform()
    return ((position[0] - offset_x) / scale, (position[1] - offset_y) / scale)


def choose(monitors: list[Monitor], *, display_index: int = 0,
           fullscreen: bool = False, preview: bool = True,
           mouse: bool = False) -> LaunchChoice | None:
    """Show the launcher and return the user's selection, or None on quit."""
    if not monitors:
        raise RuntimeError("No displays reported by the OS")
    pygame.display.init()
    pygame.font.init()
    pygame.display.set_caption("ParallaxVR - setup")
    display = pygame.display.set_mode((WIDTH, HEIGHT), pygame.RESIZABLE)
    canvas = pygame.Surface((WIDTH, HEIGHT))
    clock = pygame.time.Clock()

    selected = next((i for i, monitor in enumerate(monitors)
                     if monitor.index == display_index), 0)
    row_height, gap = 66, 10
    rows_top = 172
    options_top = rows_top + len(monitors) * (row_height + gap) + 32
    start_rect = pygame.Rect(WIDTH - MARGIN - 210, HEIGHT - 96, 210, 56)
    quit_rect = pygame.Rect(MARGIN, HEIGHT - 96, 150, 56)

    def monitor_rect(index):
        return pygame.Rect(MARGIN, rows_top + index * (row_height + gap),
                           WIDTH - 2 * MARGIN, row_height)

    def option_rect(index):
        return pygame.Rect(MARGIN, options_top + index * 58, WIDTH - 2 * MARGIN, 48)

    choices = (("fullscreen", "Display mode"), ("preview", "Face preview"),
               ("mouse", "Input"))
    running = True
    result = None
    while running:
        pointer = _to_canvas(pygame.mouse.get_pos())
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.VIDEORESIZE:
                # Pygame resizes the software surface itself; only call
                # set_mode when the surface really did not follow the window.
                surface = pygame.display.get_surface()
                if surface is None or surface.get_size() != (event.w, event.h):
                    display = pygame.display.set_mode(
                        (max(480, event.w), max(360, event.h)), pygame.RESIZABLE)
                else:
                    display = surface
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key in (pygame.K_UP, pygame.K_DOWN):
                    step = -1 if event.key == pygame.K_UP else 1
                    selected = (selected + step) % len(monitors)
                elif pygame.K_1 <= event.key <= pygame.K_9:
                    candidate = event.key - pygame.K_1
                    if candidate < len(monitors):
                        selected = candidate
                elif event.key == pygame.K_f:
                    fullscreen = not fullscreen
                elif event.key == pygame.K_v:
                    preview = not preview
                elif event.key == pygame.K_m:
                    mouse = not mouse
                elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    result = LaunchChoice(monitors[selected], fullscreen, preview, mouse)
                    running = False
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                position = _to_canvas(event.pos)
                if start_rect.collidepoint(position):
                    result = LaunchChoice(monitors[selected], fullscreen, preview, mouse)
                    running = False
                if quit_rect.collidepoint(position):
                    running = False
                for index in range(len(monitors)):
                    if monitor_rect(index).collidepoint(position):
                        selected = index
                for index, (name, _) in enumerate(choices):
                    if option_rect(index).collidepoint(position):
                        if name == "fullscreen":
                            fullscreen = not fullscreen
                        elif name == "preview":
                            preview = not preview
                        else:
                            mouse = not mouse

        canvas.fill(BACKGROUND)
        _text(canvas, "ParallaxVR", MARGIN, 34, 52, WHITE)
        _text(canvas, "Head-tracked motion parallax virtual window",
              MARGIN, 96, 20, MUTED)

        _text(canvas, "1  ·  DISPLAY", MARGIN, 140, 16, TEAL)
        _text(canvas, "Always asked at launch", WIDTH - MARGIN, 140, 16, MUTED,
              "right")
        for index, monitor in enumerate(monitors):
            rect = monitor_rect(index)
            hovered = rect.collidepoint(pointer)
            active = index == selected
            pygame.draw.rect(canvas, CARD_SELECTED if active else CARD, rect,
                             border_radius=10)
            pygame.draw.rect(canvas, TEAL if active else BORDER, rect, 2 if active else 1,
                             border_radius=10)
            centre = (rect.x + 24, rect.centery)
            pygame.draw.circle(canvas, TEAL if active else BORDER, centre, 9, 2)
            if active:
                pygame.draw.circle(canvas, TEAL, centre, 4)
            _text(canvas, monitor.name, rect.x + 48, rect.y + 11, 22,
                  WHITE if (active or hovered) else (205, 216, 230))
            _text(canvas, f"PyGame display {monitor.index}", rect.x + 48, rect.y + 37,
                  15, MUTED)
            pixel_width, pixel_height = monitor.pixel_size
            _text(canvas, f"{pixel_width}x{pixel_height}", rect.right - 24,
                  rect.y + 11, 20, WHITE, "right")
            size_color = ORANGE if monitor.estimated else MUTED
            _text(canvas, f"{monitor.width_mm:.0f} x {monitor.height_mm:.0f} mm",
                  rect.right - 24, rect.y + 37, 15, size_color, "right")

        _text(canvas, "2  ·  OPTIONS", MARGIN, options_top - 32, 16, TEAL)
        values = (("Fullscreen" if fullscreen else "Windowed"),
                  ("On" if preview else "Off"),
                  ("Mouse (no camera)" if mouse else "Webcam"))
        for index, ((name, label), value) in enumerate(zip(choices, values)):
            rect = option_rect(index)
            hovered = rect.collidepoint(pointer)
            pygame.draw.rect(canvas, CARD_SELECTED if hovered else CARD, rect,
                             border_radius=8)
            pygame.draw.rect(canvas, BORDER, rect, 1, border_radius=8)
            _text(canvas, label, rect.x + 18, rect.y + 12, 20, WHITE)
            _text(canvas, value, rect.right - 18, rect.y + 12, 20,
                  ORANGE if name == "mouse" and mouse else TEAL, "right")

        _text(canvas, "Keys:  Up/Down or 1-9 display   F fullscreen   V preview   "
                      "M input   Enter start   Esc quit",
              MARGIN, HEIGHT - 132, 15, MUTED)

        start_hover = start_rect.collidepoint(pointer)
        pygame.draw.rect(canvas, (34, 160, 150) if start_hover else (26, 120, 112),
                         start_rect, border_radius=10)
        _text(canvas, "START", start_rect.centerx, start_rect.y + 15, 24, WHITE,
              "center")
        quit_hover = quit_rect.collidepoint(pointer)
        pygame.draw.rect(canvas, (46, 32, 40) if quit_hover else (30, 24, 30),
                         quit_rect, border_radius=10)
        pygame.draw.rect(canvas, (110, 60, 70), quit_rect, 1, border_radius=10)
        _text(canvas, "Quit", quit_rect.centerx, quit_rect.y + 16, 22,
              RED if quit_hover else (205, 150, 160), "center")

        scale, offset_x, offset_y = _view_transform()
        scaled = pygame.transform.smoothscale(
            canvas, (max(1, int(WIDTH * scale)), max(1, int(HEIGHT * scale))))
        display.fill(BACKGROUND)
        display.blit(scaled, (int(offset_x), int(offset_y)))
        pygame.display.flip()
        clock.tick(60)

    pygame.display.quit()
    return result
