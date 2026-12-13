"""Скрипт для сбора информации о дисках и процессах."""
import argparse
import json
import shutil
import subprocess
from datetime import datetime
from pathlib import Path


def get_disks():
    """Получает информацию о свободном месте на дисках."""
    result = []
    for letter in "CDEFGH":
        path = f"{letter}:\\"
        if Path(path).exists():
            total, _, free = shutil.disk_usage(path)
            result.append({
                "drive": path,
                "total_gb": round(total / (1024**3), 2),
                "free_gb": round(free / (1024**3), 2),
                "free_percent": round((free / total) * 100, 1),
            })
    return result


def get_top_processes(limit=5):
    """Получает топ процессов по потреблению памяти через PowerShell."""
    try:
        cmd = [
            "powershell", "-NoProfile", "-Command",
            (
                "Get-Process | Sort-Object WS -Descending | "
                f"Select-Object -First {limit} Name, Id, "
                "@{n='MemoryMB';e={[math]::Round($_.WS/1MB,1)}} | "
                "ConvertTo-Json -Compress"
            ),
        ]
        raw = subprocess.run(
            cmd, check=False, capture_output=True, text=True, timeout=30
        )
        if raw.returncode == 0 and raw.stdout.strip():
            data = json.loads(raw.stdout)
            return data if isinstance(data, list) else [data]
    except (subprocess.TimeoutExpired, json.JSONDecodeError) as e:
        print(f"Warning: processes skipped ({e})")
    return []


def get_hostname():
    """Возвращает имя компьютера."""
    return subprocess.run(
        ["hostname"], check=False, capture_output=True, text=True
    ).stdout.strip()


def build_report(top):
    """Собирает полный отчёт в словарь."""
    return {
        "timestamp": datetime.now().isoformat(),
        "host": get_hostname(),
        "disks": get_disks(),
        "top_processes": get_top_processes(top),
    }


def save_json(report, out_file):
    """Сохраняет отчёт в JSON."""
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)


def save_html(report, out_file):
    """Генерирует HTML-отчёт с таблицами."""
    css = (
        "body{font-family:Segoe UI,Arial,sans-serif;margin:24px;background:#f6f8fa;color:#24292f}"
        "h1{font-size:20px}h2{font-size:16px;margin-top:24px}"
        "table{border-collapse:collapse;width:100%;max-width:720px;background:#fff}"
        "th,td{border:1px solid #d0d7de;padding:8px 12px;text-align:left;font-size:14px}"
        "th{background:#24292f;color:#fff}"
        ".low{background:#ffebe9;color:#cf222e;font-weight:bold}"
        ".ok{color:#1a7f37}"
        ".meta{color:#57606a;font-size:13px}"
    )

    disk_rows = []
    for d in report["disks"]:
        cls = "low" if d["free_percent"] < 15 else "ok"
        flag = "⚠️ мало места" if d["free_percent"] < 15 else "норма"
        disk_rows.append(
            f"<tr><td>{d['drive']}</td><td>{d['total_gb']}</td>"
            f"<td>{d['free_gb']}</td><td class='{cls}'>{d['free_percent']}% — {flag}</td></tr>"
        )

    proc_rows = []
    for p in report["top_processes"]:
        proc_rows.append(
            f"<tr><td>{p.get('Name','?')}</td><td>{p.get('Id','?')}</td>"
            f"<td>{p.get('MemoryMB','?')}</td></tr>"
        )

    html = (
        "<!DOCTYPE html><html lang='ru'><head><meta charset='utf-8'>"
        f"<title>Отчёт {report['host']}</title><style>{css}</style></head><body>"
        f"<h1>❄️ Отчёт системы: {report['host']}</h1>"
        f"<p class='meta'>Сформирован: {report['timestamp']}</p>"
        "<h2>Диски</h2><table><tr><th>Диск</th><th>Всего ГБ</th>"
        "<th>Свободно ГБ</th><th>Статус</th></tr>"
        + "".join(disk_rows) + "</table>"
        "<h2>Топ процессов по памяти</h2><table><tr><th>Имя</th>"
        "<th>PID</th><th>Память, МБ</th></tr>"
        + "".join(proc_rows) + "</table>"
        "</body></html>"
    )

    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(html, encoding="utf-8")


def print_console(report):
    """Выводит краткую сводку в консоль."""
    print("Запускаю сбор данных...")
    for d in report["disks"]:
        status = "[LOW]" if d["free_percent"] < 15 else "[OK] "
        print(
            f"{status} Диск {d['drive']}: свободно {d['free_gb']} ГБ "
            f"({d['free_percent']}%)"
        )


def parse_args():
    """Разбирает аргументы командной строки."""
    parser = argparse.ArgumentParser(
        description="Сбор информации о дисках и процессах."
    )
    parser.add_argument(
        "--json", type=Path, default=None,
        help="Путь для JSON-отчёта (по умолчанию reports/report_<время>.json)",
    )
    parser.add_argument(
        "--html", type=Path, default=None,
        help="Путь для HTML-отчёта",
    )
    parser.add_argument(
        "--top", type=int, default=5,
        help="Сколько процессов показать (по умолчанию 5)",
    )
    parser.add_argument(
        "--quiet", action="store_true",
        help="Не печатать сводку в консоль",
    )
    return parser.parse_args()


def main():
    """Точка входа."""
    args = parse_args()
    report = build_report(args.top)

    json_path = args.json or Path(
        f"reports/report_{datetime.now():%Y%m%d_%H%M%S}.json"
    )
    save_json(report, json_path)
    if not args.quiet:
        print(f"[OK] JSON сохранён: {json_path}")

    if args.html:
        save_html(report, args.html)
        if not args.quiet:
            print(f"[OK] HTML сохранён: {args.html}")

    if not args.quiet:
        print_console(report)


if __name__ == "__main__":
    main()