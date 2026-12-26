import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(os.path.dirname(__file__), "stills")
os.makedirs(OUT, exist_ok=True)
import cv2
from amkit.core import *
from amkit.core import cairo


def text(ctx, s, x, y, size=22, color=(.85, .85, .9)):
    ctx.select_font_face("Inter"); ctx.set_font_size(size)
    ctx.set_source_rgb(*color); ctx.move_to(x, y); ctx.show_text(s)


def save(surf, name):
    cv2.imwrite(os.path.join(OUT, name), to_np(surf)[:, :, :3], [cv2.IMWRITE_JPEG_QUALITY, 88])
