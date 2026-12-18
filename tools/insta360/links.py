"""Стрелки переходов тура. Запуск из рабочей папки после pose.py → pairs.py → layout.py.

Читает tour/panoramas.json и layout.json, пишет final.json (готовый манифест с links и north,
файлы перенумерованы без выброшенных точек) и rename.json (новое имя → исходный файл).
Двери между помещениями (музей → коридор → кабина) по снимкам не связать: проставлены вручную.
"""
import json, math, collections
man = json.load(open('tour/panoramas.json', encoding='utf-8'))
L = {int(k): v for k, v in json.load(open('layout.json')).items()}
DROP = {13}                       # #10 — та же точка, что «Авиационные приборы»
for d in DROP: L.pop(d, None)
CAM_H = 1.5
HALL = [n for n in list(range(10)) + list(range(13, 25)) if n not in DROP]
CAB = [10, 11, 12, 26, 27]
SCALE = {**{n: 11.0 for n in HALL}, **{n: 2.0 for n in CAB}}
def short(t): return t.replace('Кабина Ил-62: ', '').replace('Зал: ', '')
links = {n: [] for n in range(len(man)) if n not in DROP}
def add(i, j, yaw=None, pitch=None, label=None):
    if yaw is None:
        a, b = L[i], L[j]; dx, dz = b['x'] - a['x'], b['z'] - a['z']
        g = math.degrees(math.atan2(dx, dz)); yaw = (g - a['yaw'] + 180) % 360 - 180
        d = math.hypot(dx, dz) * SCALE[i]
        pitch = min(max(-math.degrees(math.atan2(CAM_H, d)), -28), -10)
    if any(l['to'] == j for l in links[i]): return
    links[i].append(dict(to=j, yaw=round(yaw, 1), pitch=round(pitch, 1), label=label or short(man[j]['title'])))
for grp in (HALL, CAB):
    for i in grp:
        others = sorted((j for j in grp if j != i), key=lambda j: math.hypot(L[j]['x']-L[i]['x'], L[j]['z']-L[i]['z']))
        chosen, dirs = [], []
        for j in others:
            g = math.degrees(math.atan2(L[j]['x']-L[i]['x'], L[j]['z']-L[i]['z']))
            if all(abs((g - d + 180) % 360 - 180) > 35 for d in dirs):
                chosen.append(j); dirs.append(g)
            if len(chosen) == 4: break
        for j in chosen: add(i, j); add(j, i)
# Двери — по снимкам: музей → коридор → стеклянная дверь → кабина
COR, ENTR, CAB_DOOR = 25, 1, 26
add(ENTR, COR, yaw=-38, pitch=-24, label='В коридор')
add(COR, ENTR, yaw=176, pitch=-18, label='В музей')
add(COR, CAB_DOOR, yaw=84, pitch=-8, label='В кабину Ил-62')
add(CAB_DOOR, COR, yaw=14, pitch=-35, label='В коридор')
# прореживание: ближние и двери в приоритете, не ближе 25° друг к другу, не больше 6
def dist(i, j):
    if i in L and j in L: return math.hypot(L[j]['x']-L[i]['x'], L[j]['z']-L[i]['z'])
    return -1   # двери — всегда оставляем
for i in links:
    kept = []
    for l in sorted(links[i], key=lambda l: dist(i, l['to'])):
        if len(kept) < 6 and all(abs((l['yaw'] - k['yaw'] + 180) % 360 - 180) >= 25 for k in kept):
            kept.append(l)
    links[i] = kept
# достижимость: из каждой точки можно дойти до любой
def reach(s0):
    seen = {s0}; q = collections.deque([s0])
    while q:
        u = q.popleft()
        for l in links[u]:
            if l['to'] not in seen: seen.add(l['to']); q.append(l['to'])
    return seen
bad = [n for n in links if len(reach(n)) != len(links)]
print('недостижимо из:', bad)
# итоговые имена файлов по порядку, без выброшенной точки
keep = [n for n in range(len(man)) if n not in DROP]
newname = {}
for k, n in enumerate(keep):
    f = man[n]['file']; newname[n] = f"{k+1:02d}-" + f.split('-', 1)[1]
out = []
for n in keep:
    m = dict(man[n]); m['file'] = newname[n]
    if n in L: m['north'] = round(L[n]['yaw'], 1)
    else: m.pop('north', None)
    m['links'] = [dict(file=newname[l['to']], yaw=l['yaw'], pitch=l['pitch'], label=l['label']) for l in links[n]]
    out.append(m)
    print(newname[n][:28].ljust(28), len(m['links']), [(newname[l['to']][:2], l['yaw'], l['pitch']) for l in links[n]])
json.dump(out, open('final.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
json.dump({newname[n]: man[n]['file'] for n in keep}, open('rename.json', 'w', encoding='utf-8'), ensure_ascii=False)
