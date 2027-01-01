# Bed Mesh Studio

[![Platform](https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D6?style=flat-square&logo=windows)](#быстрый-старт)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white)](#запуск-из-исходников)
[![License](https://img.shields.io/badge/License-NC--BY%20(Non--Commercial)-10B981?style=flat-square)](LICENSE)
[![Release](https://img.shields.io/github/v/release/Nflesh/BedMeshStudio?style=flat-square&color=10B981)](https://github.com/Nflesh/BedMeshStudio/releases)

Автономное офлайн Windows-приложение для анализа, диагностики, сравнения и 3D/2D-визуализации карты стола 3D-принтеров (**Klipper**, **ZMod**, **FlashForge**, **Creality**, **Elegoo**, **Bambu Lab**, **Prusa / Marlin** и любых прямоугольных сеток N×M).

Укажите путь к `printer.cfg` или `printer.log` один раз — после каждой калибровки стола нажимайте **⟳** (`F5`) или включите режим **«Авто»**, и карта обновится мгновенно.

---

## Скриншоты

### 3D карта и аналитика стола
![3D карта стола](docs/screenshots/01_3d_view.png)

### 2D тепловая карта с интерполяцией
![2D тепловая карта](docs/screenshots/02_2d_heatmap.png)

### Сравнение «До / После» (Разница / Diff)
![Сравнение карт Diff](docs/screenshots/03_diff_view.png)

### Калькулятор выравнивания углов и винтов
![Выравнивание углов стола](docs/screenshots/04_leveling_guide.png)

---

## Возможности

- **Прямая работа с файлом и автообновление:**
  - Поле пути к `printer.cfg` / `printer.log` с историей последних 6 файлов и кнопкой **«Обзор»**.
  - Кнопка обновления **⟳** (`F5` / `Ctrl+R`) и режим **«Авто»** — отслеживание изменений файла на фоне каждые 1,5 секунды.
  - **Drag & Drop** — перетащите файл прямо в окно приложения.
  - Поддержка нескольких профилей `[bed_mesh ...]` в одном файле.
- **Инженерная аналитика (4 KPI-карточки):**
  - **Дельта (размах)** с автоматической оценкой состояния (`Отлично ≤ 0,15 мм`, `Хорошо 0,15–0,30 мм`, `Подстроить 0,30–0,50 мм`, `Перекос > 0,50 мм`) и всплывающей шкалой при наведении.
  - **Минимум / Максимум** с точными координатами `(X; Y)` ямы и пика.
  - **Ровность (RMS)** и **остаточная кривизна пластины** (RMS после удаления линейного наклона).
  - **Наклон стола (Tilt X / Y)** методом наименьших квадратов с подсказкой, какой край выше.
- **4 режима анализа:**
  - **3D карта** — интерактивная WebGL-поверхность (Apache ECharts-GL) с ползунком **Масштаб Z (`1×…8×`)**, переключателями **Сетка** и **Интерполяция** и 4 палитрами (`RdYlBu`, `Viridis`, `Turbo`, `Монохром`).
  - **2D карта** — контрастная тепловая карта с точными значениями в каждой ячейке и подписями сторон стола.
  - **Разница (Diff)** — сравнение «До / После» относительно предыдущей или вручную зафиксированной базы (**«Зафиксировать базу»**).
  - **Выравнивание** — калькулятор регулировки 4 углов стола в миллиметрах и оборотах винтов (`M3 0,5 мм`, `M4 0,7 мм`, `Только мм`) + автоматический диагноз (наклон vs. деформация пластины).
- **Удобные утилиты:**
  - Кнопка **«? Printer.cfg»** — пошаговые инструкции по получению карты стола для 7 экосистем (`Klipper`, `ZMod`, `FlashForge`, `Creality`, `Elegoo`, `Bambu Lab`, `Prusa / Marlin`).
  - Кнопка **«? Гайд»** — руководство по всем функциям и горячим клавишам приложения.
  - **Ручной ввод** (с поддержкой `BED_MESH_OUTPUT`, Marlin `M420 V` / `G29 T`, Prusa `G81` и встроенными примерами), копирование текстового **отчёта**, экспорт в **PNG**, тёмная и светлая темы.

---

## Быстрый старт

### Вариант 1: Готовый `.exe` (рекомендуется)
1. Скачайте `KlipperBedMesh.exe` на странице [**Releases**](https://github.com/Nflesh/BedMeshStudio/releases).
2. Запустите файл двойным кликом (Python не требуется, нужен только встроенный в Windows 10/11 Edge WebView2).
3. Укажите путь к вашему `printer.cfg` или перетащите файл в окно.

### Вариант 2: Запуск из исходников
```powershell
git clone https://github.com/Nflesh/BedMeshStudio.git
cd BedMeshStudio
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python app.py
```

### Сборка автономного `.exe`
```powershell
.\build_exe.bat
```
Скрипт автоматически скачает локальные версии `echarts.min.js` и `echarts-gl.min.js` в `ui/vendor/`, соберёт автономный `KlipperBedMesh.exe` через PyInstaller и очистит временные папки.

### Запуск автотестов
```powershell
.\.venv\Scripts\pytest test_parser.py -v
```

---

## Структура репозитория

```text
BedMeshStudio/
├── app.py                     # Десктопный бэкенд (pywebview + WebView2)
├── parser.py                  # Парсер (Klipper, ZMod, Marlin, Prusa) + аналитика и интерполяция
├── ui/index.html              # Весь интерфейс (HTML + CSS + JS в одном файле)
├── docs/screenshots/          # Скриншоты интерфейса для README
├── icon.ico                   # Иконка приложения
├── requirements.txt           # Зависимости Python
├── build_exe.bat              # Сборка автономного KlipperBedMesh.exe
├── sample_printer.cfg         # Тестовый конфиг для быстрой проверки
├── test_parser.py             # Юнит-тесты (pytest)
├── LICENSE                    # Лицензия проекта (NC-BY)
├── THIRD_PARTY_LICENSES.md    # Лицензии сторонних библиотек
├── README.md                  # Документация проекта
└── ReadmeProject.md           # Технический паспорт проекта
```

---

## Вдохновение и благодарность

Идея создания этого настольного приложения вдохновлена замечательным веб-инструментом [**Printer Hub — Карта стола Klipper онлайн**](https://printer-hub.ru/klipper-bed-mesh-online).

Если вам нужен быстрый онлайн-просмотрщик без установки программ на ПК — обязательно загляните на [printer-hub.ru/klipper-bed-mesh-online](https://printer-hub.ru/klipper-bed-mesh-online). **Bed Mesh Studio** создан с нуля как автономный офлайн-инструмент для Windows с расширенной локальной аналитикой, автоматическим отслеживанием `printer.cfg`, сравнением калибровок (Diff) и калькулятором выравнивания углов.

---

## Лицензия

Проект распространяется под лицензией **Non-Commercial Attribution Software License (NC-BY)** — подробности в файле [LICENSE](LICENSE):
- **Разрешено:** использовать, копировать, модифицировать и распространять ПО в некоммерческих целях.
- **Запрещено:** любое коммерческое использование исходного ПО и его модификаций без письменного разрешения автора.
- **Обязательно:** сохранение текста лицензии и указание автора — **Faso (@Nflesh)** со ссылкой на этот репозиторий.

Список лицензий сторонних open-source компонентов (Apache ECharts, ECharts-GL, pywebview, pythonnet и др.) приведён в [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).
