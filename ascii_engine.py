from __future__ import annotations

import sys

sys.dont_write_bytecode = True

import argparse
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from itachi_scene import ItachiSequence
from scene_data import load_scene
from timing import (DURATION, PORTAL_START, VALLEY_START, VALLEY_EXIT,
                    ITACHI_START, ROCK_REVEAL)

VALLEY_INK = .965
TAU = math.tau
EYE_X, EYE_Y = .5992, .4324
EYE_ASPECT = 9 / 16
VALLEY_FRAME_SCALE = 1.06
ROCK_X, ROCK_Y = .474, .646
ROCK_RADIUS = .0105


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def mix(a, b, t):
    return a * (1.0 - t) + b * t


def face_scale(t):
    pos_t = max(0.0, float(t))
    approach = max(0.0, pos_t - 3.35)
    travel = approach - .60 * (1 - math.exp(-approach / .60))
    return 1.24 * math.exp(.028 * pos_t + .80 * travel)


def pupil_radius(t):
    return .0042 * (1 + .45 * float(smooth(PORTAL_START, 7.8, max(0.0, t))))


def portal_screen_radius(t):
    return pupil_radius(t) * .875 * face_scale(t)


def valley_scale(t):
    diameter = 2 * portal_screen_radius(min(t, VALLEY_START + 3.0)) / EYE_ASPECT
    base = diameter / (1 + (diameter / VALLEY_FRAME_SCALE) ** 4) ** .25
    glide = 1 + .048 * (1 - math.exp(-max(0., t - PORTAL_START) / 4.2))
    return base * glide


class AsciiEngine:
    def __init__(self):
        self.portrait = self._load("madara")
        self.valley = self._load("valley")
        self.itachi = ItachiSequence()
        self._grid_key = None
        self._atlas_cache = {}
        self._render_time = 0.0
        self._font = self._font_path()
        self.glyph_bands = (
            ".,:`", ":;!i", "il1!", "tjr7", "+xv2", "nuc3",
            "oea5", "Zs04", "qdb6", "pkh9", "MW8#", "@%B&",
        )
        self.chars = "".join(self.glyph_bands) + "/\\|-"
        self.edge_offset = sum(map(len, self.glyph_bands))

    @staticmethod
    def _load(name):
        with load_scene(name) as image:
            return np.asarray(image.convert("RGB"), dtype=np.float32) / 255.0

    @staticmethod
    def _font_path():
        for path in (
            "C:/Windows/Fonts/consolab.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
            "/System/Library/Fonts/Menlo.ttc",
        ):
            if Path(path).exists():
                return path
        return None

    @staticmethod
    def scene_label(t):
        t = t % DURATION
        if t < 3.5:
            return "01  /  EL DESPERTAR"
        if t < VALLEY_START:
            return "02  /  DENTRO DEL OJO"
        if t < ITACHI_START:
            return "03  /  EL VALLE DEL FIN"
        return "04  /  " + ItachiSequence.label(t - ITACHI_START)

    def _grid(self, rows, cols):
        if self._grid_key != (rows, cols):
            x = (np.arange(cols, dtype=np.float32) + 0.5) / cols
            y = (np.arange(rows, dtype=np.float32) + 0.5) / rows
            self.x, self.y = np.meshgrid(x, y)
            self.hash = np.mod(np.sin(self.x * 4371.7 + self.y * 8934.3) * 43758.5453, 1)
            self._grid_key = (rows, cols)
        return self.x, self.y

    @staticmethod
    def _sample(image, u, v):
        h, w = image.shape[:2]
        px = np.clip(u, 0, 1) * (w - 1)
        py = np.clip(v, 0, 1) * (h - 1)
        x0, y0 = px.astype(np.int32), py.astype(np.int32)
        x1, y1 = np.minimum(x0 + 1, w - 1), np.minimum(y0 + 1, h - 1)
        fx = (px - x0.astype(np.float32))[..., None]
        fy = (py - y0.astype(np.float32))[..., None]
        return (image[y0, x0] * (1 - fx) * (1 - fy)
                + image[y0, x1] * fx * (1 - fy)
                + image[y1, x0] * (1 - fx) * fy
                + image[y1, x1] * fx * fy).astype(np.float32)

    @staticmethod
    def _face_camera(t, pointer):
        pos_t = max(0.0, float(t))
        scale = face_scale(pos_t)
        center_t = float(smooth(3.35, 6.6, pos_t))
        wave = TAU * float(t) / DURATION
        breath_x = .0024 * math.sin(wave * 16.0) * (1 - center_t)
        breath_y = .0018 * math.cos(wave * 12.0) * (1 - center_t)
        cx = mix(0.535 + breath_x, EYE_X, center_t)
        cy = mix(0.515 + breath_y, EYE_Y, center_t)
        ox = pointer[0] * 0.009 * (1 - center_t)
        oy = pointer[1] * 0.006 * (1 - center_t)
        return scale, cx, cy, ox, oy

    def _face(self, t, gx, gy, pointer):
        pos_t = max(0.0, float(t))
        eye_x, eye_y = EYE_X, EYE_Y
        scale, cx, cy, ox, oy = self._face_camera(t, pointer)
        u = cx + (gx - 0.5 + ox) / scale
        v = cy + (gy - 0.5 + oy) / scale
        radius = np.sqrt((u - eye_x) ** 2 + ((v - eye_y) * EYE_ASPECT) ** 2)
        wave = TAU * float(t) / DURATION
        outer = smooth(.055, .14, radius)
        u_sample = u + outer * .0018 * np.sin(v * 14.0 + wave * 20.0)
        v_sample = v + outer * .0012 * np.cos(u * 11.0 - wave * 15.0)
        color = self._sample(self.portrait, u_sample, v_sample)

        upper = np.interp(u, [0.548, .568, .591, .617, .632, .638],
                          [.467, .437, .413, .405, .410, .437])
        lower = np.interp(u, [.548, .552, .571, .597, .622, .638],
                          [.467, .474, .480, .482, .468, .437])
        eye = (u > .548) & (u < .638) & (v >= upper) & (v <= lower)
        blink = math.sin(math.pi * (pos_t - 2.05) / .72) ** 0.8 if 2.05 < pos_t < 2.77 else 0.0
        if blink > 0:
            lid = upper + (lower - upper) * blink * .78
            bottom_lid = lower - (lower - upper) * blink * .22
            covered = eye & ((v < lid) | (v > bottom_lid))
            skin = np.zeros_like(color) + np.array([.545, .518, .478], dtype=np.float32)
            skin *= (1 - (v - upper)[..., None] * 1.8)
            color = np.where(covered[..., None], skin, color)
            line = eye & ((abs(v - lid) < .0016) | (abs(v - bottom_lid) < .0012))
            color = np.where(line[..., None], [.075, .063, .066], color)
        iris_mask = eye & (radius < .0337)
        if blink > 0:
            iris_mask &= ~covered
        emphasis = .08 * (1 - float(smooth(3.2, 4.3, pos_t))) * (1 - blink)
        enhanced = np.clip(color * (1 + emphasis), 0, 1)
        color = np.where(iris_mask[..., None], enhanced, color)
        ring = .5 + .5 * np.cos(radius * TAU / .0063)
        ring_line = smooth(.73, .96, ring)
        iris = np.empty_like(color)
        iris[:] = [.57, .50, .65]
        iris *= (1 - .71 * ring_line[..., None])
        fibers = np.sin(np.arctan2((v - eye_y) * EYE_ASPECT, u - eye_x) * 59 + radius * 2000 - wave * 26.0)
        iris += fibers[..., None] * .018
        pr = pupil_radius(pos_t)
        pupil = 1 - smooth(pr * .88, pr * 1.095, radius)
        iris *= (1 - pupil[..., None] * .98)
        blend = float(smooth(3.6, 6.3, pos_t)) * .93
        color = np.where(iris_mask[..., None], mix(color, iris, blend), color)

        return np.clip(color, 0, 1), radius

    @staticmethod
    def _face_scale(t):
        return face_scale(t)

    def _valley_camera(self, t, pointer):
        face_zoom, cx, cy, ox, oy = self._face_camera(t, pointer)
        screen_x = .5 + (EYE_X - cx) * face_zoom - ox
        screen_y = .5 + (EYE_Y - cy) * face_zoom - oy
        local = max(0., t - PORTAL_START)
        motion = float(smooth(PORTAL_START + 1.4, VALLEY_START, t))
        scale = valley_scale(t)
        panx = motion * (.012 * math.sin(local * .46) + pointer[0] * .014)
        pany = motion * (.007 * math.cos(local * .38) + pointer[1] * .009)
        cx, cy = .5 + panx, .5 + pany
        focus = float(smooth(VALLEY_EXIT - 1.0, VALLEY_EXIT + 2.5, t))
        cx, cy = mix(cx, ROCK_X, focus), mix(cy, ROCK_Y, focus)
        travel = max(0., t - VALLEY_EXIT)
        scale *= math.exp(.61 * (travel - .9 * (1 - math.exp(-travel / .9))))
        return scale, cx, cy, screen_x, screen_y

    def _valley_coordinates(self, t, gx, gy, pointer):
        scale, cx, cy, screen_x, screen_y = self._valley_camera(t, pointer)
        u = cx + (gx - screen_x) / scale
        v = cy + (gy - screen_y) / scale
        return u, v, screen_x, screen_y

    def _rock_portal(self, t, gx, gy, landscape, pointer):
        if t <= ROCK_REVEAL[0]:
            return landscape
        scale, cx, cy, sx, sy = self._valley_camera(t, pointer)
        sx += (ROCK_X - cx) * scale
        sy += (ROCK_Y - cy) * scale
        visibility = float(smooth(*ROCK_REVEAL, t))
        dilation = 1 + 1.65 * float(smooth(ROCK_REVEAL[0], ITACHI_START - .35, t))
        radius = ROCK_RADIUS * scale * dilation
        distance = np.sqrt((gx - sx) ** 2 + ((gy - sy) * EYE_ASPECT) ** 2)
        aperture = 1 - smooth(radius * .90, radius * 1.04, distance)
        if not np.any(aperture > 0):
            return landscape
        diameter = 2 * radius / EYE_ASPECT
        eye_scale = diameter / (1 + diameter ** 8) ** .125
        settle = float(smooth(ITACHI_START - 1.0, ITACHI_START - .08, t))
        eye_scale = mix(eye_scale, 1., settle)
        ex = .5 + (gx - sx) / eye_scale
        ey = .5 + (gy - sy) / eye_scale
        eye = self.itachi.color(t - ITACHI_START, ex, ey, pointer)
        return mix(landscape, eye, (aperture * visibility)[..., None])

    def _opening_scene(self, t, gx, gy, pointer):
        if t < PORTAL_START:
            return self._face(t, gx, gy, pointer)[0]
        u, v, sx, sy = self._valley_coordinates(t, gx, gy, pointer)
        landscape = self._landscape(t, u, v, pointer) * VALLEY_INK
        if t >= VALLEY_START:
            return self._rock_portal(t, gx, gy, landscape, pointer)
        color = self._face(t, gx, gy, pointer)[0]
        radius = np.sqrt((gx - sx) ** 2 + ((gy - sy) * EYE_ASPECT) ** 2)
        portal_r = portal_screen_radius(t)
        aperture = 1 - smooth(portal_r * .94, portal_r * 1.06, radius)
        visibility = float(smooth(PORTAL_START, PORTAL_START + 3.1, t)) ** 2
        return mix(color, landscape * visibility, aperture[..., None])

    def _landscape(self, t, u, v, pointer):
        u, v = u.copy(), v.copy()
        local = max(0., t - PORTAL_START)
        motion = float(smooth(PORTAL_START, PORTAL_START + 1.8, t))
        if motion == 0:
            return self._sample(self.valley, u, v)
        rock_distance = np.sqrt((u - ROCK_X) ** 2 + ((v - ROCK_Y) * EYE_ASPECT) ** 2)
        free_water = smooth(.020, .045, rock_distance)
        foreground = np.exp(-((u - .275) / .18) ** 4) + np.exp(-((u - .705) / .15) ** 4)
        foreground = np.clip(foreground, 0, 1) * smooth(.05, .40, v) * free_water
        orbit = motion * (math.sin(local * .48) * .0075 + pointer[0] * .009)
        u += foreground * orbit + (v - .5) * orbit * .30 * free_water
        v += motion * foreground * (math.cos(local * .41) * .0032 + pointer[1] * .004)
        sky = (1 - smooth(.17, .33, v)) * (1 - foreground)
        u += sky * .0045 * math.sin(local * .32)

        left = .437 - .021 * smooth(.46, 1.0, v)
        right = .573 + .012 * smooth(.46, 1.0, v)
        water = smooth(left, left + .012, u) * (1 - smooth(right - .01, right, u))
        water *= smooth(.449, .474, v) * free_water
        u_water = u + motion * water * (.0018 * np.sin(v * 49 - local * 4.8) + .0010 * np.sin(v * 113 - local * 6.5))
        v_water = v + motion * water * (.008 * np.sin(v * 36 - local * 5.4) + .0035 * np.sin(u * 140 + local * 2.4))
        color = self._sample(self.valley, u_water, v_water)
        streak = np.sin(u * 857 + np.sin(v * 10 - local * 2.2))
        fall = np.sin(v * 106 - local * 15.5 + u * 32)
        fine = np.sin(v * 241 - local * 28.0 + u * 173)
        flow = (streak * .038 + fall * .040 + fine * .016) * water * motion
        color += flow[..., None] * np.array([1.0, .89, .66], dtype=np.float32)
        spray = smooth(.65, 1., v) * water * (.5 + .5 * np.sin(u * 104 + local * 1.9))
        color = mix(color, np.ones_like(color) * [1.0, .79, .44], spray[..., None] * .13 * motion)
        for i in range(13):
            px = (i * .173 + .016 * math.sin(local * .7 + i)) % 1
            py = (i * .279 - local * (.010 + (i % 3) * .003)) % 1
            particle = np.exp(-((u - px) / .0027) ** 2 - ((v - py) / .004) ** 2) * free_water
            color += motion * particle[..., None] * np.array([.35, .15, .025])
        return np.clip(color, 0, 1)

    def _atlas(self, cw, ch):
        key = (cw, ch)
        if key not in self._atlas_cache:
            ss = 3
            font_size = (ch - 2) * ss
            font = ImageFont.truetype(self._font, font_size) if self._font else ImageFont.load_default(size=font_size)
            atlas = []
            for char in self.chars:
                measure = ImageDraw.Draw(Image.new("L", (1, 1)))
                box = measure.textbbox((0, 0), char, font=font)
                tw, th = box[2] - box[0], box[3] - box[1]
                glyph = Image.new("L", (max(1, tw), max(1, th)), 0)
                draw = ImageDraw.Draw(glyph)
                draw.text((-box[0], -box[1]), char, fill=255, font=font)
                fit = min(1.0, (cw - 1) * ss / max(1, tw), (ch - 2) * ss / max(1, th))
                if fit < 1:
                    glyph = glyph.resize((max(1, round(tw * fit)), max(1, round(th * fit))), Image.Resampling.LANCZOS)
                tile = Image.new("L", (cw * ss, ch * ss), 0)
                tile.paste(glyph, ((cw * ss - glyph.width) // 2, (ch * ss - glyph.height) // 2))
                tile = tile.resize((cw, ch), Image.Resampling.LANCZOS)
                atlas.append(np.asarray(tile))
            self._atlas_cache[key] = np.stack(atlas)
        return self._atlas_cache[key]

    def render(self, time, width, height, columns=160, pointer=(0., 0.)):
        width, height = max(160, int(width)), max(90, int(height))
        cw = max(8, math.ceil(width / max(20, int(columns))))
        cols = math.ceil(width / cw)
        ch = round(cw * 1.75)
        rows = max(2, math.ceil(height / ch))
        x, y = self._grid(rows, cols)
        x = .5 + (x - .5) * (cols * cw / width)
        y = .5 + (y - .5) * (rows * ch / height)
        aspect = width / height
        x = .5 + (x - .5) * min(1., aspect / (16 / 9))
        y = .5 + (y - .5) * min(1., (16 / 9) / aspect)
        t = float(time) % DURATION
        self._render_time = t
        if t < ITACHI_START:
            color = self._opening_scene(t, x, y, pointer)
        else:
            color = self.itachi.color(t - ITACHI_START, x, y, pointer)
        image = self._characters(np.clip(color, 0, 1), cw, ch)
        left = (image.width - width) // 2
        top = (image.height - height) // 2
        return image.crop((left, top, left + width, top + height))

    def _characters(self, color, cw, ch, intensity=1.0):

        rows, cols = color.shape[:2]
        if self._grid_key != (rows, cols):
            self._grid(rows, cols)
        t = getattr(self, "_render_time", 0.0) % DURATION
        u_t = float(np.clip((t - .001) / (DURATION - .002), 0.0, 1.0))
        angle_t = TAU * u_t
        wave = (
            .32 * np.sin(self.x * 10.0 + self.y * 6.0 - angle_t * 52.0)
            + .24 * np.cos(self.x * 7.0 - self.y * 12.0 + angle_t * 39.0)
        )
        phase = np.mod(self.hash + 104.0 * u_t + wave, 1.0)

        lum = color @ np.array([.2126, .7152, .0722], dtype=np.float32)
        gy, gx = np.gradient(lum)
        edges = np.sqrt(gx * gx + gy * gy)
        shimmer = .018 * wave * smooth(.01, .06, lum)
        bright = np.clip(np.power(lum, .66) * 1.13 + shimmer, 0, 1)
        band = np.clip((bright * (len(self.glyph_bands) - 1)).astype(np.int32), 0, len(self.glyph_bands) - 1)
        variant = np.minimum((phase * 4.0).astype(np.int32), 3)
        index = band * 4 + variant
        diagonal = np.where(gx * gy > 0, self.edge_offset, self.edge_offset + 1)
        line_index = np.where(abs(gx) > abs(gy) * 1.8, self.edge_offset + 2, diagonal)
        line_index = np.where(abs(gy) > abs(gx) * 1.8, self.edge_offset + 3, line_index)
        edge_limit = .13 + .014 * wave
        index = np.where(edges > edge_limit, line_index, index)
        ink = np.clip(np.power(color, .62) * 1.39, 0, 1)
        ink = (ink * (255 * intensity)).astype(np.uint8)
        masks = self._atlas(cw, ch)[index]
        mask = Image.fromarray(masks.transpose(0, 2, 1, 3).reshape(rows * ch, cols * cw))
        ink_image = Image.fromarray(ink).resize(mask.size, Image.Resampling.NEAREST)
        return Image.composite(ink_image, Image.new("RGB", mask.size), mask)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Exporta un fotograma ASCII de la animación.")
    parser.add_argument("--time", type=float, default=0)
    parser.add_argument("--output", type=Path, default=Path("fotograma.png"))
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--columns", type=int, default=160)
    args = parser.parse_args()
    renderer = AsciiEngine()
    renderer.render(args.time, args.width, round(args.width * 9 / 16), args.columns).save(args.output)
    print(args.output.resolve())
