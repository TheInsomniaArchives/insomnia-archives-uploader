"""set3d: one small set seen from two pinhole cameras. The lamp's cone, its pool, the board's cast shadow
and the sign must agree in both views; a camera standing just in front of a lamp head must not break the context."""
from _common import *
from amkit import set3d as S
from amkit.set3d import Pinhole, poly, seg, box, beam, cast, hull, on_plane


def scene(c, cam):
    c.set_source_rgb(.04, .05, .08); c.paint()
    poly(c, cam, [(-8, 0, -2), (8, 0, -2), (8, 0, 6), (-8, 0, 6)], (.12, .13, .15))           # floor
    poly(c, cam, [(-8, 0, 6), (8, 0, 6), (8, 6, 6), (-8, 6, 6)], (.18, .11, .10))             # back wall
    for k in range(10):
        seg(c, cam, (-8, .5 + k * .5, 5.99), (8, .5 + k * .5, 5.99), .02, (.10, .06, .05))
    lamp = (0, 4.2, -.5)
    seg(c, cam, (0, 0, -.5), lamp, .12, (.08, .08, .09))
    board = [(-.6, .15, 2.0), (.6, .15, 2.0), (.6, 2.1, 2.0), (-.6, 2.1, 2.0)]
    poly(c, cam, hull(cast(lamp, board[2:]) + [(-.6, 0, 2.0), (.6, 0, 2.0)]), (0, 0, .02), .6)
    box(c, cam, (2.5, 0, 3.5), (3.5, 1.0, 4.5), (.30, .35, .40))
    poly(c, cam, board, (.36, .40, .43), ink=(.05, .05, .06))
    with on_plane(c, cam, (-.5, 1.9, 1.99), (1, 0, 0), (0, -1, 0)) as ok:
        if ok:
            c.select_font_face("Anton"); c.set_font_size(.3); c.set_source_rgb(1, .9, .6)
            c.move_to(0, .4); c.show_text("SIGN")
    hit = S.ray_plane(lamp, (0, -2.0, 2.5), (0, 1, 2.0), (0, 0, -1))
    beam(c, cam, lamp, hit[0], .5, (1, .72, .38), .35, end_normal=(0, 0, -1))


if __name__ == "__main__":
    s, c = surface(2200, 1300); c.set_source_rgb(0, 0, 0); c.paint()
    views = [Pinhole((-3, 1.6, -5), (0, 1.2, 2), 50), Pinhole((4, 3, -3), (0, 1, 2), 55), Pinhole((0, 4.3, -.3), (0, 1, 2), 60)]
    for i, cam in enumerate(views):
        q, cc = surface()
        scene(cc, cam)
        assert cc.get_line_width() < 1000, "a near-camera stroke must not blow up the line width"
        cc.set_source_rgb(1, 0, 0); cc.rectangle(0, 0, 4, 4); cc.fill()          # the context still draws
        assert to_np(q)[1, 1, 2] > 200, "context went into an error state"
        c.save(); c.translate(20 + i * 730, 20); c.scale(.65, .65); c.set_source_surface(q); c.paint(); c.restore()
        text(c, ["road side", "high, from the right", "just in front of the lamp head"][i], 30 + i * 730, 1280)
    save(s, "set3d.jpg")
    print("set3d clean")
