from __future__ import annotations

import math

import numpy as np
from scene_data import load_scene
from timing import (BLOOD_ZOOM, BLOOD_MAX_ZOOM, BLOOD_REVEAL, SUSANOO_FULL,
                    ITACHI_START, DURATION)

FRAME_ASPECT = 16 / 9
ITACHI_DURATION = DURATION - ITACHI_START
EYE_REVEAL = (0., 2.70)
BLINK_CLOSE = (3.05, 3.35)
BLINK_OPEN = (3.48, 3.90)
SPIN_UP = (3.90, 5.80)
VIBRATE = (5.80, 6.50)
BLOOD_FORM = (6.80, 8.60)
BLOOD_FLOW = (6.80, 10.50)
SUSANOO_SETTLE = (SUSANOO_FULL - 1.8, SUSANOO_FULL + .4)
ITACHI_MILESTONES = ((0., "DESDE EL IRIS"), (2.7, "MANGEKYO SHARINGAN"),
                     (3.05, "PARPADEO"), (3.90, "ACTIVACION"),
                     (6.80, "DERRAME DE SANGRE"), (BLOOD_ZOOM[0], "DENTRO DE LA SANGRE"),
                     (SUSANOO_FULL, "OCTAVA PUERTA"))


def _smooth(a, b, value):
    p = np.clip((value - a) / (b - a), 0., 1.)
    return p * p * (3. - 2. * p)


def _mix(a, b, p):
    return a * (1. - p) + b * p


class ItachiSequence:


    phase_boundaries = tuple(sorted(set(
        (0., *EYE_REVEAL, *BLINK_CLOSE, *BLINK_OPEN, *SPIN_UP, *VIBRATE,
         *BLOOD_FORM, *BLOOD_FLOW, *BLOOD_ZOOM, *BLOOD_REVEAL, *SUSANOO_SETTLE,
         6.8, 7.8, 9.2, 10.4, 11.6, ITACHI_DURATION))))

    def __init__(self):
        self.images = {}
        for name in ("eye", "susanoo"):
            with load_scene(name) as image:
                self.images[name] = np.asarray(image.convert("RGB"), np.float32) / 255.
        self.eye_height, self.eye_width = self.images["eye"].shape[:2]
        self.eye_aspect = self.eye_width / self.eye_height
        self.base_zoom = FRAME_ASPECT / self.eye_aspect
        self.lid_skin = np.median(self.images["eye"][76:90, 180:220], axis=(0, 1))
        self.iris_pixels = (286., 195.)


        source = self.images["eye"]
        yy, xx = np.indices(source.shape[:2], dtype=np.float32)
        iris_radius = np.hypot(xx - self.iris_pixels[0], yy - self.iris_pixels[1])
        neutral = np.minimum(source[..., 1], source[..., 2]) / np.maximum(source[..., 0], .001)
        glint = (_smooth(.35, .75, neutral) * _smooth(.16, .35, source[..., 0])
                 * (1 - _smooth(87., 91., iris_radius)))
        red_glint = source[..., :1] * np.asarray((.62, .055, .08), dtype=np.float32)
        self.images["eye"] = _mix(source, red_glint, glint[..., None]).astype(np.float32)
        self.blood_origin = ((285. / self.eye_width - .5) * self.eye_aspect,
                             297. / self.eye_height - .5)

    @staticmethod
    def label(local_t):
        return next((label for when, label in reversed(ITACHI_MILESTONES)
                     if local_t >= when), ITACHI_MILESTONES[0][1])

    @staticmethod
    def _sample(image, u, v):
        h, w = image.shape[:2]
        px, py = np.clip(u, 0., 1.) * (w - 1), np.clip(v, 0., 1.) * (h - 1)
        x0, y0 = px.astype(np.int32), py.astype(np.int32)
        x1, y1 = np.minimum(x0 + 1, w - 1), np.minimum(y0 + 1, h - 1)
        fx, fy = (px - x0)[..., None], (py - y0)[..., None]
        return (image[y0, x0] * (1 - fx) * (1 - fy)
                + image[y0, x1] * fx * (1 - fy)
                + image[y1, x0] * (1 - fx) * fy
                + image[y1, x1] * fx * fy).astype(np.float32)

    @staticmethod
    def _blink(t):
        return float(_smooth(*BLINK_CLOSE, t) * (1 - _smooth(*BLINK_OPEN, t)))

    @staticmethod
    def _activation(t):
        return float(_smooth(VIBRATE[0], VIBRATE[0] + .15, t)
                     * (1 - _smooth(VIBRATE[1] - .20, VIBRATE[1], t)))

    @staticmethod
    def _angle(t):


        if t < 0.:
            return .65 * t
        q = min(t, .9)
        entry = .37 * (q - q ** 3 / .9 ** 2 + .5 * q ** 4 / .9 ** 3)
        steady = .28 * t
        turn = math.tau * 1.8 * float(_smooth(*SPIN_UP, t))
        tremor = .017 * math.sin(t * 42.) * ItachiSequence._activation(t)
        after_spin = .22 * max(0., t - VIBRATE[1]) * float(_smooth(VIBRATE[1], VIBRATE[1] + .8, t))
        return entry + steady + turn + tremor + after_spin

    def _blood_length(self, t):

        return .29 * float(_smooth(*BLOOD_FLOW, t))

    def _blood_state(self, t):

        growth = float(_smooth(*BLOOD_FORM, t))
        length = self._blood_length(t)
        along = .57 * length
        x = self.blood_origin[0] + .0035 * math.sin(along * 24.)
        y = self.blood_origin[1] + along
        return x, y, .021 * growth * float(_smooth(0., .09, length))

    def _blood_mask(self, t, wx, wy):
        growth = float(_smooth(*BLOOD_FORM, t))
        length = self._blood_length(t)
        if length < 1e-7 or growth < 1e-7:
            return np.zeros(np.broadcast(wx, wy).shape, dtype=np.float32)
        along = wy - self.blood_origin[1]
        z = along / length
        center = self.blood_origin[0] + .0035 * np.sin(along * 24.)
        expand = 1 + .45 * float(_smooth(BLOOD_ZOOM[0], SUSANOO_FULL, t))
        width = growth * (.007 + .022 * _smooth(0., .35, z)) * expand
        width *= 1 + .06 * np.sin(along * 135. - t * 2.4) + .035 * np.sin(along * 310. + t * 1.8)
        edge = abs(wx - center) - width
        mask = 1 - _smooth(-.0012, .0012, edge)

        side = (wx - center) / max(.029 * growth * expand, .0001)
        front = length * (.94 + .035 * np.sin(side * 4.8) + .025 * np.cos(side * 8.1))
        mask *= _smooth(-.008 * growth, .002 * growth, along)
        mask *= 1 - _smooth(front - .009 * growth, front + .003 * growth, along)
        mask *= float(_smooth(0., .07, growth))
        return mask.astype(np.float32)

    def _camera(self, t, pointer=(0., 0.)):
        reveal = float(_smooth(*EYE_REVEAL, t))
        iris_x = (self.iris_pixels[0] / self.eye_width - .5) * self.eye_aspect
        iris_y = self.iris_pixels[1] / self.eye_height - .5
        cx, cy = iris_x * (1 - reveal), iris_y * (1 - reveal)
        zoom = self.base_zoom * math.exp(math.log(3.2 / self.base_zoom) * (1 - reveal))

        alive = float(_smooth(.35, 1.8, t)) * (1 - float(_smooth(9.2, 11.6, t)))
        cx += alive * (.0045 * math.sin(t * 1.45) + float(pointer[0]) * .0035)
        cy += alive * (.0032 * math.cos(t * 1.15) + float(pointer[1]) * .0025)
        breath = float(_smooth(EYE_REVEAL[1], EYE_REVEAL[1] + .5, t)) * (1 - float(_smooth(6.4, 7.2, t)))
        zoom *= 1 + breath * .012 * math.sin((t - EYE_REVEAL[1]) * 1.9)
        bx, by, _ = self._blood_state(t)

        follow = float(_smooth(6.8, 9.2, t))
        center = float(_smooth(7.8, 10.4, t))
        cx = _mix(cx, bx, follow)
        cy = _mix(cy, by - .072 * (1 - center), follow)
        progress = float(_smooth(*BLOOD_ZOOM, t))
        zoom *= math.exp(math.log(BLOOD_MAX_ZOOM / self.base_zoom) * progress)
        return zoom, cx, cy

    def _eye(self, t, wx, wy):
        u, v = .5 + wx / self.eye_aspect, .5 + wy

        alive_eye = float(_smooth(.35, 1.6, t))
        px_base, py_base = u * self.eye_width, v * self.eye_height
        iris_dist = np.hypot(px_base - self.iris_pixels[0], py_base - self.iris_pixels[1])
        outer_face = _smooth(88., 135., iris_dist)
        u_face = u + alive_eye * outer_face * .0022 * np.sin(v * 9.0 + t * 2.2)
        v_face = v + alive_eye * outer_face * .0015 * np.cos(u * 7.0 - t * 1.8)

        source_v = np.minimum(v_face, .985)
        color = self._sample(self.images["eye"], u_face, source_v)
        extend = _smooth(.98, 1.35, v_face)
        cheek = np.empty_like(color)
        cheek[:] = (.69, .48, .39)
        color = _mix(color, cheek, extend[..., None])

        px, py = u * self.eye_width, v * self.eye_height
        upper = np.interp(px, [75, 110, 160, 215, 265, 315, 365, 415, 465, 500],
                          [139, 123, 109, 103, 107, 120, 141, 171, 217, 267])
        lower = np.interp(px, [75, 90, 110, 130, 160, 180, 215, 265, 315, 365, 415, 465, 500],
                          [145, 194, 243, 275, 293, 297, 300, 304, 305, 303, 297, 287, 274])
        aperture = ((px > 75) & (px < 500) & (py >= upper) & (py <= lower))

        activation = self._activation(t)
        blood_active = float(_smooth(BLOOD_FORM[0], BLOOD_FORM[0] + 1.2, t))
        ix = px - self.iris_pixels[0] - (activation * .60 + blood_active * .18) * math.sin(t * 43.)
        iy = py - self.iris_pixels[1] - (activation * .40 + blood_active * .14) * math.sin(t * 51.)
        radius = np.hypot(ix, iy)
        angle = self._angle(t)
        ca, sa = math.cos(angle), math.sin(angle)
        ru = (self.iris_pixels[0] + ix * ca + iy * sa) / self.eye_width
        rv = (self.iris_pixels[1] - ix * sa + iy * ca) / self.eye_height
        iris = self._sample(self.images["eye"], ru, rv)
        chakra_pulse = alive_eye * (.028 + .022 * math.sin(t * 3.6))
        iris[..., 0] = np.clip(
            iris[..., 0] * (1 + chakra_pulse + activation * (.035 + .012 * math.sin(t * 28.))),
            0., 1.,
        )
        rotating = (1 - _smooth(86., 90., radius)) * aperture
        color = _mix(color, iris, rotating[..., None])

        blink = self._blink(t)
        if blink > 0.:
            gap = lower - upper
            top = upper + gap * .82 * blink
            bottom = lower - gap * .18 * blink


            onset = float(_smooth(0., .12, blink))
            horizontal = _smooth(73., 81., px) * (1 - _smooth(496., 503., px))
            top_cover = (_smooth(upper - 16., upper - 10., py)
                         * (1 - _smooth(top - 1., top + 1., py)))
            bottom_cover = (_smooth(bottom - 1., bottom + 1., py)
                            * (1 - _smooth(lower + 8., lower + 13., py)))
            skin = np.broadcast_to(self.lid_skin, color.shape).copy()
            skin *= (1 - .08 * _smooth(.40, .83, u))[..., None]
            skin *= (1 - .045 * np.clip((py - upper) / np.maximum(gap, 1.), 0., 1.))[..., None]
            lid_alpha = np.maximum(top_cover, bottom_cover) * horizontal * onset
            color = _mix(color, skin, lid_alpha[..., None])
            line = np.maximum(1 - _smooth(1.7, 3.2, abs(py - top)),
                              1 - _smooth(1.0, 2.2, abs(py - bottom)))
            color = _mix(color, np.asarray((.038, .024, .025)),
                         (line * horizontal * onset)[..., None])

            sway_px = alive_eye * 1.4 * np.sin(v * 8.0 + t * 2.2)
            hair_left = np.interp(py, [100, 200, 300, 360], [378, 387, 401, 421]) + sway_px
            hair_right = np.interp(py, [100, 200, 300, 360], [407, 401, 413, 423]) + sway_px
            hair = (px > hair_left) & (px < hair_right)
            original = self._sample(self.images["eye"], u_face, source_v)
            color = np.where(hair[..., None], original, color)
        darkness = .35 * float(_smooth(9.2, 11.6, t))
        return color * (1 - darkness)

    def _susanoo(self, t, nx, ny, pointer):

        image = self.images["susanoo"]
        source_aspect = image.shape[1] / image.shape[0]
        active = float(_smooth(BLOOD_REVEAL[0], BLOOD_REVEAL[0] + 1.8, t))
        local = max(0., t - BLOOD_REVEAL[0])
        scale = 1.0 + .022 * active * math.sin(local * 1.15)
        drift_x = .008 * active * math.sin(local * .85) + float(pointer[0]) * .006 * active
        drift_y = .005 * active * math.cos(local * .65) + float(pointer[1]) * .004 * active
        u = .5 + (nx - .5) / scale + drift_x
        v = .485 + (ny - .5) * (source_aspect / FRAME_ASPECT) / scale + drift_y

        center_dist = np.hypot(u - .46, (v - .44) * 1.2)
        aura_zone = _smooth(.08, .26, center_dist)
        u_wave = u + active * aura_zone * (.0038 * np.sin(v * 26. - local * 5.8)
                                           + .0020 * np.cos(u * 19. + local * 3.4))
        v_wave = v + active * aura_zone * (.0048 * np.sin(u * 22. - local * 5.2)
                                           + .0022 * np.cos(v * 31. - local * 6.4))
        color = self._sample(image, u_wave, v_wave)

        crimson = np.clip((color[..., 0] - color[..., 1] * 1.15) * 2.2, 0., 1.)
        flame_wave = .5 + .5 * np.sin(v * 18. - local * 6.5 + np.sin(u * 14. + local * 2.5))
        pulse = active * (.045 * math.sin(local * 3.2) + .055 * flame_wave)
        color += crimson[..., None] * np.asarray((1.0, .28, .08), dtype=np.float32) * pulse[..., None]
        golden_eyes = (_smooth(.70, .92, color[..., 0])
                       * _smooth(.60, .85, color[..., 1])
                       * (1 - _smooth(.35, .60, color[..., 2])))
        eye_glow = active * (.08 + .07 * math.sin(local * 4.6))
        color += golden_eyes[..., None] * np.asarray((1.0, .92, .35), dtype=np.float32) * eye_glow
        return np.clip(color, 0., 1.)

    def _blood(self, t, color, wx, wy, zoom, pointer):
        bx, by, radius = self._blood_state(t)
        mask = self._blood_mask(t, wx, wy)
        if not np.any(mask > 0.):
            return color
        growth = float(_smooth(*BLOOD_FORM, t))
        along = wy - self.blood_origin[1]
        center = self.blood_origin[0] + .0035 * np.sin(along * 24.)
        expand = 1 + .45 * float(_smooth(BLOOD_ZOOM[0], SUSANOO_FULL, t))
        width = max(.029 * growth * expand, .0001)
        cross = (wx - center) / width
        core = np.clip(1 - cross * cross, 0., 1.)

        current = .5 + .5 * np.sin(along * 90. - (t - BLOOD_FORM[0]) * 3.4)
        red = np.empty_like(color)
        red[..., 0] = .30 + .26 * core + .030 * current * core
        red[..., 1] = .008 + .012 * core
        red[..., 2] = .010 + .014 * core

        if radius > 1e-7 and t > BLOOD_REVEAL[0]:


            grow = float(_smooth(BLOOD_ZOOM[0], SUSANOO_FULL, t))
            world_zoom = _mix(56.0, BLOOD_MAX_ZOOM, grow)
            sx = .5 + (wx - bx) * world_zoom / FRAME_ASPECT
            sy = .5 + (wy - by) * world_zoom
            scene = self._susanoo(t, sx, sy, pointer)
            settle_full = float(_smooth(SUSANOO_FULL - 1.2, SUSANOO_FULL, t))
            margin = _mix(.35, .52, settle_full)
            feather = _mix(.15, .001, settle_full)
            edge_x = np.maximum(0., abs(sx - .5) - margin)
            edge_y = np.maximum(0., abs(sy - .5) - margin)
            inside = (1 - _smooth(0., feather, edge_x)) * (1 - _smooth(0., feather, edge_y))
            visibility = float(_smooth(*BLOOD_REVEAL, t))
            red = _mix(red, scene, (inside * visibility)[..., None])
        return _mix(color, red, mask[..., None])

    def color(self, local_t, gx, gy, pointer=(0., 0.)):
        t = float(local_t)
        gx, gy = np.broadcast_arrays(np.asarray(gx, np.float32), np.asarray(gy, np.float32))
        zoom, cx, cy = self._camera(t, pointer)
        wx = (gx - .5) * FRAME_ASPECT / zoom + cx
        wy = (gy - .5) / zoom + cy
        color = self._eye(t, wx, wy)
        if t > BLOOD_FORM[0]:
            color = self._blood(t, color, wx, wy, zoom, pointer)
        return np.clip(color, 0., 1.).astype(np.float32)
