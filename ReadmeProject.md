# ReadmeProject — Bed Mesh Studio (v2.0)

## 1. Общие сведения
- **Назначение:** Автономное офлайн Windows-приложение для анализа, диагностики, сравнения и 3D/2D-визуализации карты стола 3D-принтеров (Klipper, ZMod, FlashForge, Creality, Elegoo, Bambu Lab, Prusa, Marlin).
- **Версия:** 2.0.0
- **Платформа:** Windows 10/11 (x64), Python 3.12 + Microsoft Edge WebView2 (`pywebview`), PyInstaller `--onefile --windowed`.
- **Расположение разработки:** `d:\Antigravity\Program\KlipperBedMesh`
- **Итоговый релиз:** `D:\Antigravity\Result Final\KlipperBedMesh`

## 2. Архитектура
- **`parser.py`**:
  - Парсинг `#*# [bed_mesh ...]`, `[bed_mesh ...]` (`printer.log`), `BED_MESH_OUTPUT` (`//`), Marlin `M420 V` / `G29 T` (индексированные таблицы и `Recv:`), Prusa `G81` и голых прямоугольных матриц.
  - Инженерная аналитика (`_fit_plane_and_metrics`): `min_z`, `max_z`, `delta`, `mean_z`, `rms`, координаты экстремумов (`min_pos`, `max_pos`), линейная аппроксимация плоскости МНК (`tilt_x`, `tilt_y`), остаточная кривизна (`plane_rms`), значения углов (`corners`) и оценка ровности (`rating`).
  - `compute_mesh_diff(current, baseline)` и бикубическая интерполяция Catmull-Rom (`interpolate_mesh`).
- **`app.py`**:
  - `BedMeshAPI` (JS-мост `window.pywebview.api`): `get_initial_state`, `save_preferences`, `browse_file`, `load_file`, `check_file_changed` (легковесный `stat` для Auto-Watch), `parse_raw_text`, `save_png`.
  - История до 6 недавних файлов (`recent_files`) и хранение настроек в `settings.json` рядом с `.exe`.
  - Поддержка PyInstaller frozen-режима (`UI_DIR` из `sys._MEIPASS/ui`).
- **`ui/index.html`** (единый файл: HTML + встроенные CSS и JS; `ui/vendor/echarts.min.js` и `echarts-gl.min.js` подгружаются локально в EXE или автоматически с CDN при запуске из исходников; `build_exe.bat` сам скачивает `ui/vendor/` при сборке):
  - Современный десктопный интерфейс (тёмная тема по умолчанию + светлая): единая верхняя командная панель, Empty State + глобальный Drag & Drop, 4 KPI-карточки, сегментированные вкладки (`3D карта`, `2D карта`, `Разница`, `Выравнивание`), выбор палитры/Z-масштаба/каркаса, фиксация базы (Baseline), копирование текстового отчёта, PNG-экспорт и выдвижные боковые панели («Ввод» и «Гайд» на 7 экосистем).

## 3. Проверка и пересборка
- Автотесты: `& "d:\Antigravity\Program\KlipperBedMesh\.venv\Scripts\pytest.exe" "d:\Antigravity\Program\KlipperBedMesh\test_parser.py" -v` (9 тестов).
- Пересборка EXE: `d:\Antigravity\Program\KlipperBedMesh\build_exe.bat`.
