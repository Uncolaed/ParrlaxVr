"""Simple fixed portal scene with near and far objects for visible parallax."""

from OpenGL.GL import GL_LINES, GL_QUADS, glBegin, glColor3f, glEnd, glVertex3f


def _box(x, y, z, sx, sy, sz, color):
    glColor3f(*color)
    vertices = [(x + dx * sx / 2, y + dy * sy / 2, z + dz * sz / 2)
                for dx, dy, dz in ((-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),
                                   (-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1))]
    glBegin(GL_QUADS)
    for face in ((0,1,2,3),(4,7,6,5),(0,4,5,1),(3,2,6,7),(1,5,6,2),(0,3,7,4)):
        for index in face:
            glVertex3f(*vertices[index])
    glEnd()


def draw_scene():
    # All geometry stays behind the physical screen plane (z <= 0).
    glBegin(GL_LINES)
    glColor3f(.10, .42, .55)
    for i in range(-10, 11):
        x = i * .2
        glVertex3f(x, -.48, -.05)
        glVertex3f(x, -.48, -4)
    for i in range(21):
        z = -.05 - i * .2
        glVertex3f(-2, -.48, z)
        glVertex3f(2, -.48, z)
    glEnd()
    _box(-.14, -.12, -.52, .16, .22, .16, (.98, .42, .19))
    _box(.16, .02, -1.15, .28, .28, .28, (.17, .77, .85))
    _box(-.05, .11, -2.4, .5, .42, .20, (.38, .37, .82))
    for x in (-.43, .43):
        _box(x, 0, -.04, .014, .82, .015, (.18, .85, .79))
    for y in (-.4, .4):
        _box(0, y, -.04, .87, .014, .015, (.18, .85, .79))
