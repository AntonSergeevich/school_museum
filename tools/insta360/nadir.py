"""Круглая плашка на месте штатива (надир) в эквидистантной панораме."""
import math, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'

def make_disc(size=1600):
    im = Image.new('RGBA', (size, size), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    c = size / 2
    d.ellipse([0, 0, size-1, size-1], fill=(15, 27, 61, 255))
    d.ellipse([size*.06, size*.06, size*.94, size*.94], outline=(255, 176, 0, 255), width=int(size*.008))
    # текст по кругу
    text = 'МУЗЕЙ «АВИАЦИЯ КРАСНОЯРСКОГО КРАЯ» ИМ. А. М. МАРКИРЬЕВА  ★  '
    font = ImageFont.truetype(FONT, int(size*.045)); r = size*.40
    n = len(text)
    for i, ch in enumerate(text):
        a = 2*math.pi*i/n - math.pi/2
        g = Image.new('RGBA', (int(size*.08), int(size*.08)), (0, 0, 0, 0))
        ImageDraw.Draw(g).text((g.width/2, g.height/2), ch, font=font, fill=(233, 238, 252, 255), anchor='mm')
        g = g.rotate(-math.degrees(a) - 90, resample=Image.BICUBIC)
        im.alpha_composite(g, (int(c + r*math.cos(a) - g.width/2), int(c + r*math.sin(a) - g.height/2)))
    f2 = ImageFont.truetype(FONT, int(size*.13))
    d.text((c, c - size*.04), '№ 149', font=f2, fill=(255, 176, 0, 255), anchor='mm')
    f3 = ImageFont.truetype(FONT, int(size*.045))
    d.text((c, c + size*.09), 'ШКОЛЬНЫЙ МУЗЕЙ', font=f3, fill=(159, 176, 214, 255), anchor='mm')
    return np.asarray(im)

def apply(pano, radius_deg=13.0, disc=None, rotate_deg=0.0):
    h, w = pano.shape[:2]
    disc = make_disc() if disc is None else disc
    S = disc.shape[0]
    y0 = int(h * (180 - radius_deg - 1) / 180)
    rows = np.arange(y0, h); lat = (rows + .5) / h * 180 - 90
    lon = (np.arange(w) + .5) / w * 2*np.pi - np.pi + math.radians(rotate_deg)
    LON, LAT = np.meshgrid(lon, lat)
    rr = (90 - LAT) / radius_deg          # 0 в центре, 1 на краю
    # «снизу вверх»: вперёд (lon=0) — верх плашки, чтобы надпись читалась при взгляде вниз
    x = (S/2 + rr*np.sin(LON)*S/2).astype(np.float32)
    y = (S/2 - rr*np.cos(LON)*S/2).astype(np.float32)
    samp = cv2.remap(disc, x, y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    a = samp[..., 3:4].astype(np.float32) / 255
    rgb = samp[..., :3][..., ::-1].astype(np.float32)   # RGBA -> BGR
    reg = pano[y0:].astype(np.float32)
    pano[y0:] = (reg*(1-a) + rgb*a).astype(np.uint8)
    return pano
