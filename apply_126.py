#!/usr/bin/env python3
"""Патч main.py для 1.2.6: Reload-синхронизация при старте.
Запуск из корня проекта: python3 apply_126.py
"""
import re
import sys

PATH = "hitepro-mqtt-bridge/app/main.py"

with open(PATH, encoding="utf-8") as f:
    src = f.read()

if "startup_sync" in src:
    sys.exit("startup_sync уже упоминается в main.py — патч повторно не применять")

# 1. Имя функции начальных состояний
m = re.search(r"def (publish_initial_states)\b", src)
if not m:
    m = re.search(r"def (\w*initial\w*)\b", src, re.IGNORECASE)
if not m:
    sys.exit("Не нашёл функцию начальных состояний. "
             "Пришлите вывод: grep -n 'initial' " + PATH)
cb = m.group(1)
print("Функция начальных состояний:", cb)

# 2. Стиль импортов (пакетный или плоский)
style_pkg = bool(re.search(r"^from app\.\w+ import", src, re.M))
import_line = ("from app.startup_sync import StartupSync\n" if style_pkg
               else "from startup_sync import StartupSync\n")

lines = src.splitlines(keepends=True)

# 3. Импорт после последнего import/from в шапке
last_imp = max(i for i, l in enumerate(lines) if re.match(r"(import |from )", l))
lines.insert(last_imp + 1, import_line)
print("Импорт вставлен после строки", last_imp + 1)

# 4. Глобальная переменная перед def on_connect
def_idx = next((i for i, l in enumerate(lines) if re.match(r"def on_connect\b", l)), None)
if def_idx is None:
    def_idx = next(i for i, l in enumerate(lines) if "def on_connect" in l)
lines[def_idx:def_idx] = ["startup_sync = None\n", "\n"]
def_idx += 2

# 5. Хук в начале on_connect
hook = [
    "    global startup_sync\n",
    "    if startup_sync is None:\n",
    f"        startup_sync = StartupSync({cb})\n",
    "    startup_sync.kick(client)\n",
]
lines[def_idx:def_idx] = hook

with open(PATH, "w", encoding="utf-8") as f:
    f.write("".join(lines))
print("main.py пропатчен")
