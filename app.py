"""Desktop application backend for Bed Mesh Viewer (pywebview + WebView2)."""

from __future__ import annotations

import base64
import hashlib
import json
import sys
import webbrowser
from datetime import datetime
from pathlib import Path
from typing import Any

import webview

from parser import parse_bed_mesh_text


if getattr(sys, "frozen", False):
    BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    APP_DIR = Path(sys.executable).resolve().parent
else:
    BUNDLE_DIR = Path(__file__).resolve().parent
    APP_DIR = BUNDLE_DIR

UI_DIR = BUNDLE_DIR / "ui"
SETTINGS_FILE = APP_DIR / "settings.json"
MAX_RECENT_FILES = 6


def _load_settings() -> dict[str, Any]:
    if SETTINGS_FILE.exists():
        try:
            return json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _save_settings(data: dict[str, Any]) -> None:
    try:
        SETTINGS_FILE.write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except Exception:
        pass


class BedMeshAPI:
    """Bridge exposed to JavaScript as `window.pywebview.api`."""

    def __init__(self) -> None:
        self._window: webview.Window | None = None
        self._settings: dict[str, Any] = _load_settings()
        self._last_file_hash: str | None = None
        self._last_file_path: str | None = None
        self._last_stat_sig: tuple[int, int] | None = None

    def attach_window(self, window: webview.Window) -> None:
        self._window = window

    def _push_recent(self, file_path: str) -> list[str]:
        recent: list[str] = list(self._settings.get("recent_files", []))
        norm = file_path.strip()
        recent = [p for p in recent if p.lower() != norm.lower()]
        recent.insert(0, norm)
        recent = recent[:MAX_RECENT_FILES]
        self._settings["recent_files"] = recent
        return recent

    def get_initial_state(self) -> dict[str, Any]:
        return {
            "file_path": self._settings.get("file_path", ""),
            "recent_files": self._settings.get("recent_files", []),
            "theme": self._settings.get("theme", "dark"),
            "interpolation": self._settings.get("interpolation", True),
            "wireframe": self._settings.get("wireframe", True),
            "colormap": self._settings.get("colormap", "rdylbu"),
            "auto_watch": self._settings.get("auto_watch", False),
            "screw_pitch": self._settings.get("screw_pitch", 0.5),
        }

    def save_preferences(self, prefs: dict[str, Any]) -> dict[str, Any]:
        if isinstance(prefs, dict):
            self._settings.update(prefs)
            _save_settings(self._settings)
        return {"ok": True}

    def open_external_url(self, url: str) -> dict[str, Any]:
        if isinstance(url, str) and url.startswith(("https://", "http://")):
            webbrowser.open(url)
            return {"ok": True}
        return {"ok": False}

    def browse_file(self) -> dict[str, Any]:
        if self._window is None:
            return {"cancelled": True}

        initial_dir = ""
        saved_path = self._settings.get("file_path", "")
        if saved_path:
            parent = Path(saved_path).parent
            if parent.exists():
                initial_dir = str(parent)

        file_types = (
            "Конфиги и логи (*.cfg;*.log;*.txt)",
            "Все файлы (*.*)",
        )
        result = self._window.create_file_dialog(
            webview.FileDialog.OPEN,
            directory=initial_dir,
            allow_multiple=False,
            file_types=file_types,
        )
        if not result:
            return {"cancelled": True}

        selected = result[0] if isinstance(result, (list, tuple)) else str(result)
        return self.load_file(selected)

    def check_file_changed(self, file_path: str) -> dict[str, Any]:
        """Lightweight stat check for Auto-Watch polling."""
        cleaned = (file_path or "").strip().strip('"').strip("'")
        if not cleaned:
            return {"changed": False}
        path = Path(cleaned)
        if path.is_dir():
            path = path / "printer.cfg"
        if not path.exists():
            return {"changed": False, "missing": True}
        try:
            st = path.stat()
            sig = (st.st_mtime_ns, st.st_size)
        except OSError:
            return {"changed": False}

        if self._last_stat_sig is None or sig != self._last_stat_sig:
            return {"changed": True}
        return {"changed": False}

    def load_file(self, file_path: str) -> dict[str, Any]:
        cleaned_path = (file_path or "").strip().strip('"').strip("'")
        if not cleaned_path:
            return {
                "ok": False,
                "error": "Укажите путь к файлу printer.cfg или printer.log",
            }

        path = Path(cleaned_path)
        if not path.exists():
            return {
                "ok": False,
                "error": f"Файл не найден: {cleaned_path}",
                "file_path": cleaned_path,
            }
        if path.is_dir():
            candidate = path / "printer.cfg"
            if candidate.exists():
                path = candidate
                cleaned_path = str(candidate)
            else:
                return {
                    "ok": False,
                    "error": f"Указана папка, а не файл (printer.cfg внутри не найден): {cleaned_path}",
                    "file_path": cleaned_path,
                }

        try:
            raw_bytes = path.read_bytes()
            stat = path.stat()
        except Exception as exc:
            return {
                "ok": False,
                "error": f"Не удалось прочитать файл: {exc}",
                "file_path": cleaned_path,
            }

        try:
            text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            text = raw_bytes.decode("cp1251", errors="replace")

        file_hash = hashlib.sha256(raw_bytes).hexdigest()
        mtime_str = datetime.fromtimestamp(stat.st_mtime).strftime("%d.%m.%Y %H:%M:%S")
        checked_at = datetime.now().strftime("%H:%M:%S")

        resolved_str = str(path.resolve())
        same_file = self._last_file_path == resolved_str
        changed = (not same_file) or (self._last_file_hash != file_hash)

        self._last_file_path = resolved_str
        self._last_file_hash = file_hash
        self._last_stat_sig = (stat.st_mtime_ns, stat.st_size)

        self._settings["file_path"] = cleaned_path
        recent = self._push_recent(cleaned_path)
        _save_settings(self._settings)

        try:
            profiles = parse_bed_mesh_text(text)
        except ValueError as exc:
            return {
                "ok": False,
                "error": str(exc),
                "file_path": cleaned_path,
                "file_name": path.name,
                "recent_files": recent,
                "mtime": mtime_str,
                "checked_at": checked_at,
                "changed": changed,
                "size_bytes": stat.st_size,
            }

        return {
            "ok": True,
            "file_path": cleaned_path,
            "file_name": path.name,
            "recent_files": recent,
            "mtime": mtime_str,
            "checked_at": checked_at,
            "changed": changed,
            "size_bytes": stat.st_size,
            "profiles": [p.to_dict() for p in profiles],
            "default_index": len(profiles) - 1,
        }

    def parse_raw_text(self, text: str) -> dict[str, Any]:
        try:
            profiles = parse_bed_mesh_text(text)
        except ValueError:
            return {
                "ok": False,
                "error": "Неверный формат данных. Проверьте, что данные скопированы корректно",
            }
        return {
            "ok": True,
            "profiles": [p.to_dict() for p in profiles],
            "default_index": len(profiles) - 1,
        }

    def save_png(self, data_url: str, default_name: str = "bed_mesh.png") -> dict[str, Any]:
        if self._window is None:
            return {"ok": False, "error": "Окно недоступно"}

        if not data_url or "," not in data_url:
            return {"ok": False, "error": "Нет изображения для сохранения"}

        save_path = self._window.create_file_dialog(
            webview.FileDialog.SAVE,
            save_filename=default_name,
            file_types=("Изображение PNG (*.png)",),
        )
        if not save_path:
            return {"ok": False, "cancelled": True}

        target = save_path[0] if isinstance(save_path, (list, tuple)) else str(save_path)
        if not target.lower().endswith(".png"):
            target += ".png"

        try:
            _, b64 = data_url.split(",", 1)
            Path(target).write_bytes(base64.b64decode(b64))
            return {"ok": True, "path": target}
        except Exception as exc:
            return {"ok": False, "error": f"Ошибка сохранения: {exc}"}


def main() -> None:
    index_html = UI_DIR / "index.html"
    if not index_html.exists():
        print(f"UI not found: {index_html}", file=sys.stderr)
        sys.exit(1)

    api = BedMeshAPI()
    window = webview.create_window(
        title="Карта стола — Bed Mesh Studio",
        url=index_html.as_uri(),
        js_api=api,
        width=1260,
        height=880,
        min_size=(900, 640),
        background_color="#0B0D11",
    )
    api.attach_window(window)
    webview.start(gui="edgechromium", debug=False)


if __name__ == "__main__":
    main()
