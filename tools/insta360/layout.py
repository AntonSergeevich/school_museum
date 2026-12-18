import json, numpy as np
P = json.load(open('pairs.json'))
def comp(nodes):
    E = []
    for k, v in P.items():
        i, j = map(int, k.split('-'))
        if not v or i not in nodes or j not in nodes: continue
        R = np.array(v['R']); tilt = np.degrees(np.arccos(np.clip(R[1, 1], -1, 1)))
        if v['n'] < 50 or tilt > 8: continue
        c2 = np.array(v['c2'])
        E.append((i, j, np.degrees(np.arctan2(R[0, 2], R[0, 0])), np.arctan2(c2[0], c2[2]), v['n']))
    # глобальные повороты: x_j = R x_i  => yaw_j = yaw_i - yawR (проверим знак по невязке)
    # Знак поворота по одним поворотам не определить: при yaw → −yaw невязка та же.
    # Решаем схему для обоих знаков и берём тот, где направления между точками сходятся.
    best = None
    for sgn in (1, -1):
        yaw = {nodes[0]: 0.0}
        for _ in range(20):
            for i, j, yr, _, _ in E:
                if i in yaw and j not in yaw: yaw[j] = yaw[i] + sgn * yr
                if j in yaw and i not in yaw: yaw[i] = yaw[j] - sgn * yr
        for it in range(200):   # сглаживание по всем рёбрам
            for n in nodes[1:]:
                vals = []
                for i, j, yr, _, w in E:
                    if j == n: vals.append((yaw[i] + sgn*yr, w))
                    if i == n: vals.append((yaw[j] - sgn*yr, w))
                ang = np.radians([a for a, _ in vals]); ws = np.array([w for _, w in vals])
                yaw[n] = np.degrees(np.arctan2((ws*np.sin(ang)).sum(), (ws*np.cos(ang)).sum()))
        r = np.mean([abs((yaw[i] + sgn*yr - yaw[j] + 180) % 360 - 180) for i, j, yr, _, _ in E])
        pos, errs = positions(nodes, E, yaw)
        print('знак', sgn, 'невязка поворотов, °:', round(r, 2),
              'направлений (медиана/макс):', round(float(np.median(errs)), 2), round(float(max(errs)), 2))
        if best is None or np.median(errs) < best[0]: best = (np.median(errs), sgn, dict(yaw), pos)
    _, sgn, yaw, pos = best
    print('выбран знак', sgn)
    return yaw, pos


def positions(nodes, E, yaw):
    # позиции: направление i->j в глобальной системе
    idx = {n: k for k, n in enumerate(nodes)}; N = len(nodes)
    rows, rhs = [], []
    for i, j, _, d, w in E:
        g = d + np.radians(yaw[i])  # направление в глобальной системе (x=sin, z=cos)
        dx, dz = np.sin(g), np.cos(g)
        row = np.zeros(2*N)  # (pj - pi) x dir = 0
        row[2*idx[j]] = dz; row[2*idx[j]+1] = -dx; row[2*idx[i]] = -dz; row[2*idx[i]+1] = dx
        rows.append(row * np.sqrt(w)); rhs.append(0)
    # закрепить p0 = 0 и масштаб: проекция p1 на направление 0->1 = 1
    for c in (0, 1): r0 = np.zeros(2*N); r0[c] = 1e3; rows.append(r0); rhs.append(0)
    i, j, _, d, _ = [e for e in E if e[0] == nodes[0]][0]
    g = d + np.radians(yaw[i]); r0 = np.zeros(2*N); r0[2*idx[j]] = np.sin(g)*1e3; r0[2*idx[j]+1] = np.cos(g)*1e3
    rows.append(r0); rhs.append(1e3)
    p = np.linalg.lstsq(np.array(rows), np.array(rhs), rcond=None)[0].reshape(N, 2)
    pos = {n: p[idx[n]] for n in nodes}
    errs = []
    for i, j, _, d, _ in E:
        v = pos[j] - pos[i]; g = np.degrees(np.arctan2(v[0], v[1])) - yaw[i]
        errs.append(abs((g - np.degrees(d) + 180) % 360 - 180))
    return pos, errs
if __name__ == '__main__':
    man = json.load(open('tour/panoramas.json', encoding='utf-8'))
    out = {}
    # группы точек, снятых в одном помещении (номера — по порядку в panoramas.json, с нуля):
    # зал музея и кабина Ил-62. Коридор между ними — отдельная точка, двери ставятся в links.py.
    HALL = list(range(0, 10)) + list(range(13, 25))
    CAB = [10, 11, 12, 26, 27]
    for nodes in (HALL, CAB):
        yaw, pos = comp(nodes)
        for n in nodes:
            out[n] = dict(yaw=float(yaw[n]), x=float(pos[n][0]), z=float(pos[n][1]))
            print(n, man[n]['title'][:30].ljust(30), 'yaw %7.1f  x %6.2f z %6.2f' % (yaw[n], pos[n][0], pos[n][1]))
    json.dump(out, open('layout.json', 'w'))
