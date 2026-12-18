import json, numpy as np, cv2, itertools
rng = np.random.default_rng(1)
F = np.load('feats.npy', allow_pickle=True)
man = json.load(open('tour/panoramas.json', encoding='utf-8'))
bf = cv2.BFMatcher(cv2.NORM_L2)
def skew(t): return np.array([[0,-t[2],t[1]],[t[2],0,-t[0]],[-t[1],t[0],0]])
def eight(b1, b2):
    A = np.einsum('ni,nj->nij', b2, b1).reshape(len(b1), 9)
    E = np.linalg.svd(A)[2][-1].reshape(3, 3)
    U, S, Vt = np.linalg.svd(E); return U @ np.diag([1, 1, 0]) @ Vt
def resid(E, b1, b2):
    Eb1 = b1 @ E.T; Etb2 = b2 @ E
    num = np.abs(np.sum(b2 * Eb1, 1))
    return num / np.sqrt(np.sum(Eb1**2, 1) + np.sum(Etb2**2, 1) + 1e-12)
def decompose(E, b1, b2):
    U, _, Vt = np.linalg.svd(E)
    if np.linalg.det(U) < 0: U = -U
    if np.linalg.det(Vt) < 0: Vt = -Vt
    Wm = np.array([[0,-1,0],[1,0,0],[0,0,1]])
    best = None
    for R in (U @ Wm @ Vt, U @ Wm.T @ Vt):
        for t in (U[:, 2], -U[:, 2]):
            # λ2 b2 = λ1 R b1 + t
            Rb1 = b1 @ R.T
            A = np.stack([Rb1, -b2], 2)            # n x 3 x 2
            lam = np.array([np.linalg.lstsq(A[i], -t, rcond=None)[0] for i in range(len(b1))])
            ok = np.sum((lam[:, 0] > 0) & (lam[:, 1] > 0))
            if best is None or ok > best[0]: best = (ok, R, t)
    return best
res = {}
for i, j in itertools.combinations(range(len(F)), 2):
    (b1, d1), (b2, d2) = F[i], F[j]
    mm = bf.knnMatch(d1, d2, k=2)
    good = [m for m, n in mm if m.distance < 0.75 * n.distance]
    if len(good) < 20: res[(i, j)] = None; continue
    p1 = b1[[m.queryIdx for m in good]]; p2 = b2[[m.trainIdx for m in good]]
    bestE, bestin = None, None
    for _ in range(1500):
        s = rng.choice(len(good), 8, replace=False)
        E = eight(p1[s], p2[s]); inl = resid(E, p1, p2) < 0.004
        if bestin is None or inl.sum() > bestin.sum(): bestE, bestin = E, inl
    E = eight(p1[bestin], p2[bestin]); inl = resid(E, p1, p2) < 0.004
    if inl.sum() < 8: res[(i, j)] = None; continue
    ok, R, t = decompose(E, p1[inl], p2[inl])
    yawR = np.degrees(np.arctan2(R[0, 2], R[0, 0]))
    tiltR = np.degrees(np.arccos(np.clip(R[1, 1], -1, 1)))
    c2 = -R.T @ t   # центр 2 в координатах 1
    res[(i, j)] = dict(n=int(inl.sum()), m=len(good), front=int(ok), R=R.tolist(), t=t.tolist(), c2=c2.tolist())
    y12 = np.degrees(np.arctan2(c2[0], c2[2])); p12 = np.degrees(np.arcsin(-c2[1]))
    y21 = np.degrees(np.arctan2(t[0], t[2])); p21 = np.degrees(np.arcsin(-t[1]))
    print(f'{i+1:2}-{j+1:2} in={inl.sum():4}/{len(good):4} front={ok:4} tiltR={tiltR:4.1f} yaw12={y12:7.1f} p={p12:5.1f}  yaw21={y21:7.1f} p={p21:5.1f}', flush=True)
json.dump({f'{i}-{j}': v for (i, j), v in res.items()}, open('pairs.json', 'w'))
