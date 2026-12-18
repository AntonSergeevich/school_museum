"""Склейка .insp (Insta360 X4, две рыбьих линзы) в эквидистантную панораму 2:1
по заводской калибровке из хвоста файла (модель Mei: xi, f, c, k1..k3, p1, p2)."""
import re, struct, sys
import numpy as np, cv2
from PIL import Image

def read_calib(path):
    b = open(path, 'rb').read()
    tl = struct.unpack('<I', b[-40:-36])[0]; start = len(b) - tl; pos = len(b) - 72
    recs = {}
    while pos > start + 6:
        rid, size = struct.unpack('<HI', b[pos-6:pos])
        if size == 0 or size > tl: break
        recs[rid] = b[pos-6-size:pos-6]; pos -= 6 + size
    info = recs[0x101]
    for m in re.finditer(rb'2_[0-9_.\-]+', info):
        f = m.group().decode().split('_')[1:]
        if len(f) >= 38 and abs(float(f[0]) - 1.9) < 0.5 and float(f[1]) > 1000:
            lens = []
            for i in (0, 19):
                v = list(map(float, f[i:i+19]))
                lens.append(dict(xi=v[0], fx=v[1], fy=v[2], cx=v[3], cy=v[4], yaw=v[5], pitch=v[6], roll=v[7],
                                 k=(v[11], v[12], v[13]), p=(v[14], v[15]), W=v[16], H=v[17]))
            return lens
    raise ValueError('нет калибровки')

def rot(yaw, pitch, roll):
    a, b, c = np.radians([yaw, pitch, roll])
    Ry = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    Rx = np.array([[1, 0, 0], [0, np.cos(b), -np.sin(b)], [0, np.sin(b), np.cos(b)]])
    Rz = np.array([[np.cos(c), -np.sin(c), 0], [np.sin(c), np.cos(c), 0], [0, 0, 1]])
    return Rz @ Rx @ Ry

def project(d, L, half, img_h, R):
    """d: (...,3) единичные лучи в системе линзы -> пиксели снимка."""
    d = d @ R.T
    x, y, z = d[..., 0], d[..., 1], d[..., 2]
    den = z + L['xi']
    mx, my = x / den, y / den
    r2 = mx*mx + my*my
    k1, k2, k3 = L['k']; p1, p2 = L['p']
    rad = 1 + k1*r2 + k2*r2*r2 + k3*r2**3
    xd = mx*rad + 2*p1*mx*my + p2*(r2 + 2*mx*mx)
    yd = my*rad + p1*(r2 + 2*my*my) + 2*p2*mx*my
    s = img_h / L['H']
    off = (L['W']/2 - L['H']) / 2 + (L['W']/2 if half else 0)   # полукадр 8000 -> центральный квадрат 6000
    u = (L['fx']*xd + L['cx'] - off) * s
    v = (L['fy']*yd + L['cy']) * s
    return u.astype(np.float32), v.astype(np.float32)

def stitch(path, out_w=8192, rots=None, blend_deg=8.0, level=(0.0, 0.0), scales=(1.0, 1.0)):
    lens = read_calib(path)
    for L, sc in zip(lens, scales):
        L['fx'] *= sc; L['fy'] *= sc
    img = cv2.imread(path, cv2.IMREAD_COLOR)  # .insp — это JPEG
    H = img.shape[0]
    halves = [img[:, :H], img[:, H:2*H]]
    out_h = out_w // 2
    if rots is None:
        rots = [rot(L['yaw'], L['pitch'], L['roll'] - 90) for L in lens]
    Rlevel = rot(0, level[0], level[1])
    out = np.zeros((out_h, out_w, 3), np.float32)
    step = 256
    lon = (np.arange(out_w) + 0.5) / out_w * 2*np.pi - np.pi
    for r0 in range(0, out_h, step):
        lat = (np.arange(r0, min(r0+step, out_h)) + 0.5) / out_h * np.pi - np.pi/2
        LON, LAT = np.meshgrid(lon, lat)
        d = np.stack([np.cos(LAT)*np.sin(LON), np.sin(LAT), np.cos(LAT)*np.cos(LON)], -1) @ Rlevel.T
        # линза 0 смотрит вперёд (+z), линза 1 назад
        th = np.degrees(np.arccos(np.clip(d[..., 2], -1, 1)))
        w0 = np.clip((90 + blend_deg/2 - th) / blend_deg, 0, 1)[..., None]
        acc = 0
        for i, (dd, w) in enumerate(((d, w0), (d * np.array([-1, 1, -1]), 1 - w0))):
            u, v = project(dd, lens[i], i, H, rots[i])
            s = cv2.remap(halves[i], u, v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            acc = acc + s.astype(np.float32) * w
        out[r0:r0+step] = acc
    return np.clip(out, 0, 255).astype(np.uint8)

if __name__ == '__main__':
    src, dst = sys.argv[1], sys.argv[2]
    w = int(sys.argv[3]) if len(sys.argv) > 3 else 8192
    res = stitch(src, w)
    cv2.imwrite(dst, res, [cv2.IMWRITE_JPEG_QUALITY, 90])
