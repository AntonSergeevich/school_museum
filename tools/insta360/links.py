import json, math, numpy as np
man = json.load(open('tour/panoramas.json', encoding='utf-8'))
L = {int(k): v for k, v in json.load(open('layout.json')).items()}
CAM_H = 1.5
SCALE = {0: 11.0, 10: 2.5}   # метров в единице схемы: зал ~9×6 м, кабина ~2,5 м
def group(n): return 0 if n < 10 else 10
def short(t): return t.replace('Кабина Ил-62: ', '').replace('Зал: ', '')
links = {n: [] for n in L}
def add(i, j, yaw=None, pitch=None, label=None):
    a, b = L[i], L[j]
    dx, dz = b['x'] - a['x'], b['z'] - a['z']
    if yaw is None:
        g = math.degrees(math.atan2(dx, dz))
        yaw = (g - a['yaw'] + 180) % 360 - 180
        d = math.hypot(dx, dz) * SCALE[group(i)]
        pitch = min(max(-math.degrees(math.atan2(CAM_H, d)), -28), -10)
    if 'links' in man[0] and False: pass
    if any(l['to'] == j for l in links[i]): return
    links[i].append(dict(to=j, yaw=round(yaw, 1), pitch=round(pitch, 1), label=label or short(man[j]['title'])))
for grp in (range(10), range(10, 13)):
    grp = list(grp)
    for i in grp:
        others = sorted((j for j in grp if j != i),
                        key=lambda j: math.hypot(L[j]['x']-L[i]['x'], L[j]['z']-L[i]['z']))
        chosen, dirs = [], []
        for j in others:
            g = math.degrees(math.atan2(L[j]['x']-L[i]['x'], L[j]['z']-L[i]['z']))
            if all(abs((g - d + 180) % 360 - 180) > 30 for d in dirs):
                chosen.append(j); dirs.append(g)
            if len(chosen) == 4: break
        for j in chosen: add(i, j); add(j, i)
# дверь между залом и кабиной (по снимкам)
add(1, 10, yaw=-20, pitch=-8, label='В кабину Ил-62')
add(10, 1, yaw=2, pitch=0, label='В основной зал музея')
for i in sorted(links):
    print(man[i]['title'][:28].ljust(28), [(man[l['to']]['file'][:2], l['yaw'], l['pitch']) for l in links[i]])
for i, m in enumerate(man):
    m['links'] = [dict(file=man[l['to']]['file'], yaw=l['yaw'], pitch=l['pitch'], label=l['label']) for l in links[i]]
json.dump(man, open('tour/panoramas.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
