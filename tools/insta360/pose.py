import json, numpy as np, cv2, itertools
rng = np.random.default_rng(0)
man = json.load(open('tour/panoramas.json', encoding='utf-8'))
W = 4096; H = 2048
sift = cv2.SIFT_create(nfeatures=6000)
feats = []
for m in man:
    img = cv2.imread('tour/' + m['file'], cv2.IMREAD_GRAYSCALE)
    img = cv2.resize(img, (W, H), interpolation=cv2.INTER_AREA)
    mask = np.zeros_like(img); mask[int(H*0.15):int(H*0.85)] = 255   # без полюсов и плашки
    kp, des = sift.detectAndCompute(img, mask)
    pts = np.array([k.pt for k in kp])
    lon = pts[:, 0] / W * 2*np.pi - np.pi; lat = pts[:, 1] / H * np.pi - np.pi/2
    b = np.stack([np.cos(lat)*np.sin(lon), np.sin(lat), np.cos(lat)*np.cos(lon)], 1)
    feats.append((b, des))
    print(m['file'], len(kp), flush=True)
np.save('feats.npy', np.array([(f[0], f[1]) for f in feats], dtype=object), allow_pickle=True)
