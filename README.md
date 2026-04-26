# (RU) Bed Plane Calibrator — умное выравнивание стола методом наименьших квадратов

Точный модуль для выравнивания печатной платформы по 3+ винтам. В отличие от стандартных подходов, которые берут один винт за «опорный» и тянут к нему все остальные, этот модуль строит **математически идеальную плоскость по методу наименьших квадратов (МНК)** и считает обороты так, чтобы суммарная работа была минимальной, а стол оставался по центру своего диапазона.

> **Реальный результат на Creality K2 Pro:** сведение перекоса с **0.2460 мм до 0.2290 мм** за один прогон с пошаговым следованием инструкциям макроса.

---

## 🌟 Ключевые особенности

* **Математическая точность** — МНК-плоскость через формулу Крамера 3×3 (без зависимостей от numpy).
* **Минимум кручения** — алгоритм ищет такую плоскость, чтобы суммарное смещение всех винтов было наименьшим.
* **TOP / BOTTOM ракурс** — корректные `CW` / `CCW` направления как для подкрута сверху (классика), так и снизу (K2 Pro и подобные).
* **Автодетект probe** — пробует `prtouch_v3`, `prtouch_v2`, `prtouch`, `probe`, `bltouch`, `smart_effector`. Можно явно указать через `probe_name:`.
* **Отложенный bind probe** — через `klippy:connect`, не зависит от порядка инклюдов в `printer.cfg`.
* **Безопасный Z-lift** — голова всегда поднимается на `horizontal_move_z` перед XY-перемещением между винтами.
* **Пошаговый workflow** — `BED_LEVEL_NEXT` показывает по одному винту за раз, удобно при ручной калибровке.
* **Термокомпенсация** — автоматический прогрев стола до 60°C и сопла до 150°C перед замерами.
* **Re-measure без re-home** — повторная проверка без потери времени на парковку XY.

---

## 📂 1. Подготовка файлов

| Файл | Куда | Что делает |
| :--- | :--- | :--- |
| `bed_plane_calibrator.py` | `/usr/share/klipper/klippy/extras/` | Python-модуль (вся математика и probe loop) |
| `bed_plane_calibrator.cfg` | папка с конфигами принтера | Секция `[bed_plane_calibrator]` + три макроса |

> [!IMPORTANT]
> В `printer.cfg` добавьте строку:
> `[include bed_plane_calibrator.cfg]`

---

## 🚀 2. Установка

### Способ А: автоустановка одной командой (CrealityOS K2 Pro)

```bash
cd /usr/share/klipper/klippy/extras && rm -f bed_plane_calibrator.py bed_plane_calibrator.pyc && rm -rf __pycache__ && python3 -c "import urllib.request; urllib.request.urlretrieve('https://raw.githubusercontent.com/DashRulez/bed_plane_calibrator/main/bed_plane_calibrator.py', 'bed_plane_calibrator.py')"
```


### Способ Б: ручная установка через SCP / WinSCP

1. Скачайте `bed_plane_calibrator.py` и `bed_plane_calibrator.cfg` из этого репозитория.
2. Через WinSCP / SFTP залейте `bed_plane_calibrator.py` в `/usr/share/klipper/klippy/extras/`.
3. Через файловый менеджер Fluidd / Mainsail залейте `bed_plane_calibrator.cfg` в папку с конфигами (`/mnt/UDISK/printer_data/config/` на CrealityOS).

### Способ В: ручное создание через VI (если WinSCP недоступен)

1. `cd /usr/share/klipper/klippy/extras`
2. `vi bed_plane_calibrator.py`
3. `i` (insert mode) → правая кнопка мыши (paste) → `Esc` → `:wq` → `Enter`

### Этап завершения

1. Откройте `bed_plane_calibrator.cfg` в Fluidd, проверьте координаты `screw1...4` — сопло должно стоять строго над центрами барашков.
2. В `printer.cfg` добавьте `[include bed_plane_calibrator.cfg]`.
3. Выполните **`FIRMWARE_RESTART`** (важно — именно firmware, не просто restart).

> [!WARNING]
> **CrealityOS использует OverlayFS.** Если перезаливаете файл повторно — обязательно зачистите старый байткод:
> ```bash
> rm -f /usr/share/klipper/klippy/extras/bed_plane_calibrator.pyc
> rm -f /overlay/upper/usr/share/klipper/klippy/extras/bed_plane_calibrator.pyc
> rm -rf /usr/share/klipper/klippy/extras/__pycache__
> sync
> ```

---

## ⚙️ 3. Конфигурация

```cfg
[bed_plane_calibrator]
# Тип резьбы винтов (CW = правая, CCW = левая)
screw_thread: CW-M4

# Откуда смотрите на барашки:
#   TOP    — сверху (классика)
#   BOTTOM — снизу (K2 Pro и подобные)
screw_view: BOTTOM

# Безопасные параметры движения
horizontal_move_z: 15        # мм, безопасная Z для travel-перемещений
travel_speed: 150            # мм/с, скорость travel между винтами
tolerance: 0.05              # мм, винты в пределах этого допуска считаются OK

# Опционально: явно указать probe-объект (если автодетект промахнулся)
# probe_name: prtouch_v3

# Координаты винтов (XY-позиция сопла над центром каждого барашка)
screw1: 35, 35
screw1_name: Front-Left
screw2: 275, 35
screw2_name: Front-Right
screw3: 275, 275
screw3_name: Back-Right
screw4: 35, 275
screw4_name: Back-Left
```

---

## 🎮 4. Процесс калибровки (Workflow)

| Шаг | Команда | Действие |
| :--- | :--- | :--- |
| **1** | `BED_LEVEL_START` | Прогрев → home → объезд всех винтов с probe → расчёт плоскости |
| **2** | `BED_LEVEL_NEXT` | Следующий винт с инструкцией: «Front-Left: turn CCW by 00:15 (error 0.123 mm)» — нажимать столько раз, сколько винтов |
| **3** | `BED_LEVEL_REMEASURE` | Повторная проверка без re-home XY (стол всё ещё горячий) |

Пример вывода `BED_LEVEL_START`:
```
=== BED PLANE CALIBRATION START ===
   1/4  Front-Left      X=  35.0  Y=  35.0  Z=+0.0234
   2/4  Front-Right     X= 275.0  Y=  35.0  Z=-0.1856
   3/4  Back-Right      X= 275.0  Y= 275.0  Z=-0.1031
   4/4  Back-Left       X=  35.0  Y= 275.0  Z=-0.1499
3 adjustment(s) ready. Max deviation: 0.092 mm. Run BED_LEVEL_NEXT to walk through them.
```

---

## 💡 5. Важные примечания

### Шум probe
**Не пытайтесь добиться `00:00` на каждом винте.** Любой probe (включая prtouch) имеет шум измерения порядка ±15–20 мкм. Если `BED_LEVEL_REMEASURE` показывает разброс ±0.02 мм между прогонами без правки винтов — это нормально, вы упёрлись в физический шум сенсора.

Рекомендуемый `tolerance`:
* **`0.05`** — практичный default, отсекает шум, оставляет реальные перекосы.
* **`0.03`** — для перфекционистов, готовых крутить лишний раз.
* **`0.01`** — академический режим, будет ругаться на каждый микрон.

### Чистота сопла
Перед `BED_LEVEL_START` убедитесь, что на кончике сопла нет капель пластика — иначе все Z-замеры будут смещены, и калибровка будет неточной.

### Порядок инклюдов в `printer.cfg`
**Не имеет значения.** Probe binding отложенный — модуль сам найдёт `prtouch_v3` после полной загрузки конфига. Можно безопасно ставить `[include bed_plane_calibrator.cfg]` в любое место.

### Если ошибка `Section 'bed_plane_calibrator' is not a valid config section`
1. Проверьте, что `.py` лежит в `/usr/share/klipper/klippy/extras/` (на CrealityOS — там).
2. Сделайте `FIRMWARE_RESTART`, не `RESTART`.
3. Если упорно ругается — зачистите байткод (см. ⚠️ выше про OverlayFS) и повторите.
4. Проверьте лог: `tail -50 /mnt/UDISK/printer_data/logs/klippy.log` — там будет реальный traceback.

---

## 🆚 Чем отличается от стокового `screws_tilt_adjust`

| Аспект | Стоковый `screws_tilt_adjust` | Этот `bed_plane_calibrator` |
| :--- | :--- | :--- |
| **Алгоритм** | Один винт — «база», остальные тянутся к нему | **Подгонка плоскости МНК** — оптимально по всем винтам сразу |
| **Суммарная работа** | Зависит от того, какой винт оказался «базой»; может быть много кручения | **Математически минимум** по определению МНК |
| **Центрирование стола** | Может упереть стол в один край | Распределяет правки симметрично |
| **TOP / BOTTOM view** | Только TOP (хардкод) | Опция `screw_view` |
| **Probe** | Требует стандартный `[probe]` через ProbePointsHelper | Прямой `run_probe()` + автодетект (работает с `prtouch_v3` и др.) |
| **Workflow** | Один блок-дамп, читай и крути всё сразу | Пошаговый макрос, винт за винтом |
| **Прогрев / home** | Ручной | Встроено в `BED_LEVEL_START` |
| **Re-measure** | Нет | `BED_LEVEL_REMEASURE` без re-home |
| **G-code команда** | `SCREWS_TILT_CALCULATE` | `BED_LEVEL_RUN` (+ макросы-обёртки) |

---

*Developed by DashRulez with love for the Creality Community. Happy Printing!*

---
---

# (EN) Bed Plane Calibrator — Smart Bed Leveling via Least-Squares Plane Fit

A precision bed-leveling helper for 3+ adjustment screws. Unlike classic approaches that pick one screw as a reference and pull the others to match, this module fits a **mathematically optimal least-squares plane (LSM)** and computes screw turns so that the total adjustment work is minimised and the bed stays centred in its travel range.

> **Real-world result on Creality K2 Pro:** max bed deviation reduced from **0.2460 mm to 0.2290 mm** in a single pass through the macro walkthrough.

---

## 🌟 Key Features

* **Mathematical precision** — LSM plane fit via 3×3 Cramer's rule (no numpy dependency).
* **Minimum cranking** — solves for the plane that yields the smallest total screw displacement.
* **TOP / BOTTOM viewing angle** — correct `CW` / `CCW` instructions whether you adjust knobs from above (classic) or below (K2 Pro and similar).
* **Probe autodetect** — tries `prtouch_v3`, `prtouch_v2`, `prtouch`, `probe`, `bltouch`, `smart_effector`. Can be forced via `probe_name:`.
* **Deferred probe binding** — via `klippy:connect`, independent of include order in `printer.cfg`.
* **Safe Z-lift** — head always rises to `horizontal_move_z` before any XY traversal.
* **Step-by-step workflow** — `BED_LEVEL_NEXT` reveals one screw at a time, ideal for guided calibration.
* **Thermal compensation** — automatically heats bed to 60 °C and nozzle to 150 °C before probing.
* **Re-measure without re-home** — quick verification pass with no XY parking.

---

## 📂 1. File Preparation

| File | Destination | Purpose |
| :--- | :--- | :--- |
| `bed_plane_calibrator.py` | `/usr/share/klipper/klippy/extras/` | Python module (math + probe loop) |
| `bed_plane_calibrator.cfg` | your printer config folder | `[bed_plane_calibrator]` section + three workflow macros |

> [!IMPORTANT]
> Add this line to your `printer.cfg`:
> `[include bed_plane_calibrator.cfg]`

---

## 🚀 2. Installation

### Method A: One-line auto-install (CrealityOS K2 Pro)

```bash
cd /usr/share/klipper/klippy/extras && rm -f bed_plane_calibrator.py bed_plane_calibrator.pyc && rm -rf __pycache__ && python3 -c "import urllib.request; urllib.request.urlretrieve('https://raw.githubusercontent.com/DashRulez/bed_plane_calibrator/main/bed_plane_calibrator.py', 'bed_plane_calibrator.py')"
```


### Method B: Manual install via SCP / WinSCP

1. Download `bed_plane_calibrator.py` and `bed_plane_calibrator.cfg` from this repo.
2. Upload `bed_plane_calibrator.py` to `/usr/share/klipper/klippy/extras/` via WinSCP / SFTP.
3. Upload `bed_plane_calibrator.cfg` to your config folder (`/mnt/UDISK/printer_data/config/` on CrealityOS) via Fluidd / Mainsail file manager.

### Method C: Manual creation via VI (no WinSCP available)

1. `cd /usr/share/klipper/klippy/extras`
2. `vi bed_plane_calibrator.py`
3. `i` (insert mode) → right-click to paste → `Esc` → `:wq` → `Enter`

### Final steps

1. Open `bed_plane_calibrator.cfg` in Fluidd and verify `screw1...4` coordinates — the nozzle must be exactly above each screw's centre.
2. Add `[include bed_plane_calibrator.cfg]` to `printer.cfg`.
3. Run **`FIRMWARE_RESTART`** (important — firmware restart, not plain restart).

> [!WARNING]
> **CrealityOS uses OverlayFS.** If you re-upload the file later, also clean stale bytecode:
> ```bash
> rm -f /usr/share/klipper/klippy/extras/bed_plane_calibrator.pyc
> rm -f /overlay/upper/usr/share/klipper/klippy/extras/bed_plane_calibrator.pyc
> rm -rf /usr/share/klipper/klippy/extras/__pycache__
> sync
> ```

---

## ⚙️ 3. Configuration

```cfg
[bed_plane_calibrator]
# Screw thread (CW = right-hand, CCW = left-hand)
screw_thread: CW-M4

# Where you stand when turning the knobs:
#   TOP    -- looking down at the bed (classic top-loaders)
#   BOTTOM -- looking up from below (K2 Pro and similar)
screw_view: BOTTOM

# Travel safety
horizontal_move_z: 15        # mm, safe travel Z above bed
travel_speed: 150            # mm/s, XY travel speed between screws
tolerance: 0.05              # mm, screws within this band are reported as OK

# Optional: force a specific probe section (skip autodetect)
# probe_name: prtouch_v3

# Screw XY centres (nozzle position above each knob's centre)
screw1: 35, 35
screw1_name: Front-Left
screw2: 275, 35
screw2_name: Front-Right
screw3: 275, 275
screw3_name: Back-Right
screw4: 35, 275
screw4_name: Back-Left
```

---

## 🎮 4. Calibration Workflow

| Step | Command | Action |
| :--- | :--- | :--- |
| **1** | `BED_LEVEL_START` | Heat → home → probe every screw → fit plane → produce step list |
| **2** | `BED_LEVEL_NEXT` | Show the next screw with instruction: `Front-Left: turn CCW by 00:15 (error 0.123 mm)` — call once per screw |
| **3** | `BED_LEVEL_REMEASURE` | Re-check without re-homing X/Y (bed still hot) |

Sample `BED_LEVEL_START` output:
```
=== BED PLANE CALIBRATION START ===
   1/4  Front-Left      X=  35.0  Y=  35.0  Z=+0.0234
   2/4  Front-Right     X= 275.0  Y=  35.0  Z=-0.1856
   3/4  Back-Right      X= 275.0  Y= 275.0  Z=-0.1031
   4/4  Back-Left       X=  35.0  Y= 275.0  Z=-0.1499
3 adjustment(s) ready. Max deviation: 0.092 mm. Run BED_LEVEL_NEXT to walk through them.
```

---

## 💡 5. Important Notes

### Probe noise
**Do not chase `00:00` on every screw.** All probes (prtouch included) have measurement noise of roughly ±15–20 µm. If `BED_LEVEL_REMEASURE` shows ±0.02 mm scatter between runs without touching screws — that's normal, you've hit the sensor's noise floor.

Recommended `tolerance`:
* **`0.05`** — practical default, filters out noise, keeps real tilt visible.
* **`0.03`** — for perfectionists willing to do an extra pass.
* **`0.01`** — academic mode, will complain about every micron.

### Clean nozzle
Before `BED_LEVEL_START`, make sure no plastic blobs are on the nozzle tip — otherwise every Z reading is offset and the calibration is meaningless.

### Include order in `printer.cfg`
**Doesn't matter.** Probe binding is deferred — the module finds `prtouch_v3` after the full config is loaded. Place `[include bed_plane_calibrator.cfg]` wherever you like.

### If you see `Section 'bed_plane_calibrator' is not a valid config section`
1. Confirm `.py` is in `/usr/share/klipper/klippy/extras/` (on CrealityOS — that's the path).
2. Run `FIRMWARE_RESTART`, not `RESTART`.
3. If it persists — purge bytecode (see ⚠️ above re: OverlayFS) and retry.
4. Check the log: `tail -50 /mnt/UDISK/printer_data/logs/klippy.log` — the real traceback will be there.

---

## 🆚 How this differs from stock `screws_tilt_adjust`

| Aspect | Stock `screws_tilt_adjust` | This `bed_plane_calibrator` |
| :--- | :--- | :--- |
| **Algorithm** | First/extremum screw is the reference; others pulled to match | **Least-squares plane fit** — optimal plane for all screws |
| **Total work** | Depends on which screw is "base"; can require many turns | **Mathematically minimum** by LSM definition |
| **Bed centring** | Can push bed to one extreme | Distributes adjustments symmetrically |
| **TOP / BOTTOM view** | Hardcoded TOP only | Explicit `screw_view` option |
| **Probe interface** | Requires standard `[probe]` via ProbePointsHelper | Direct `run_probe()` + autodetect (works with `prtouch_v3`, etc.) |
| **Workflow** | Single block dump, read-and-adjust everything at once | Step-by-step macro for guided calibration |
| **Heat / home** | Manual | Built into `BED_LEVEL_START` |
| **Re-measure** | None | `BED_LEVEL_REMEASURE` without re-home |
| **G-code command** | `SCREWS_TILT_CALCULATE` | `BED_LEVEL_RUN` (+ wrapper macros) |

---

*Developed by DashRulez with love for the Creality Community. Happy Printing!*
