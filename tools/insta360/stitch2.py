"""Склейка с выравниванием шва оптическим потоком (как в Insta360 Studio)."""
import sys
import numpy as np, cv2
import stitch

def render_lens(path, out_w, rots, scales, level=np.eye(3)):
    lens = stitch.read_calib(path)
    for L, sc in zip(lens, scales): L['fx'] *= sc; L['fy'] *= sc
    img = cv2.imread(path, cv2.IMREAD_COLOR); H = img.shape[0]
    halves = [img[:, :H], img[:, H:2*H]]
    out_h = out_w // 2
    A = np.zeros((out_h, out_w, 3), np.uint8); B = np.zeros_like(A); TH = np.zeros((out_h, out_w), np.float32)
    lon = (np.arange(out_w) + .5) / out_w * 2*np.pi - np.pi
    for r0 in range(0, out_h, 256):
        lat = (np.arange(r0, min(r0+256, out_h)) + .5) / out_h * np.pi - np.pi/2
        LON, LAT = np.meshgrid(lon, lat)
        d = np.stack([np.cos(LAT)*np.sin(LON), np.sin(LAT), np.cos(LAT)*np.cos(LON)], -1) @ level.T
        TH[r0:r0+256] = np.degrees(np.arccos(np.clip(d[..., 2], -1, 1)))
        for i, (dd, dst) in enumerate(((d, A), (d*np.array([-1, 1, -1]), B))):
            u, v = stitch.project(dd, lens[i], i, H, rots[i])
            dst[r0:r0+256] = cv2.remap(halves[i], u, v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
    return A, B, TH

def stitch_flow(path, out_w=8192, p=(0, 0, 0, 1.0), blend_deg=10.0, level=np.eye(3)):
    rots = [stitch.rot(0, 0, 0), stitch.rot(*p[:3])]
    A, B, TH = render_lens(path, out_w, rots, (1.0, p[3]), level)
    h, w = TH.shape
    wA = np.clip((90 + blend_deg/2 - TH) / blend_deg, 0, 1)
    out = (A.astype(np.float32) * wA[..., None] + B.astype(np.float32) * (1 - wA[..., None]))
    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    half = int(w * (blend_deg/2 + 6) / 360)
    lat = (np.arange(h) + .5) / h * 180 - 90
    fade = np.clip((78 - np.abs(lat)) / 10, 0, 1)[:, None, None]   # у полюсов поток гасим
    for cx in (w // 4, 3 * w // 4):
        x0, x1 = cx - half, cx + half
        a, b = A[:, x0:x1], B[:, x0:x1]
        sc = 0.5
        ga = cv2.cvtColor(cv2.resize(a, None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
        gb = cv2.cvtColor(cv2.resize(b, None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
        f = dis.calc(ga, gb, None)                      # A(x) ≈ B(x + f)
        f = cv2.resize(f, (x1 - x0, h), interpolation=cv2.INTER_LINEAR) / sc
        f = cv2.GaussianBlur(f, (0, 0), 6) * fade
        t = (1 - wA[:, x0:x1])[..., None].astype(np.float32); f = f.astype(np.float32)
        gx, gy = np.meshgrid(np.arange(x1 - x0, dtype=np.float32), np.arange(h, dtype=np.float32))
        aw = cv2.remap(a, (gx - (t*f)[..., 0]).astype(np.float32), (gy - (t*f)[..., 1]).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        bw = cv2.remap(b, (gx + ((1-t)*f)[..., 0]).astype(np.float32), (gy + ((1-t)*f)[..., 1]).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        out[:, x0:x1] = aw.astype(np.float32) * (1 - t) + bw.astype(np.float32) * t
    return np.clip(out, 0, 255).astype(np.uint8)
