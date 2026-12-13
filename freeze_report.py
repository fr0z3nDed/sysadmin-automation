"""Скрипт для сбора информации о дисках и процессах."""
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
            total, _, free = shutil.disk_usage(path)  # _ вместо used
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


def main():
    print("Запускаю сбор данных...")
    
    report = {
        "timestamp": datetime.now().isoformat(),
        "host": subprocess.run(
            ["hostname"], check=False, capture_output=True, text=True
        ).stdout.strip(),
        "disks": get_disks(),
        "top_processes": get_top_processes()
    }

    out_dir = Path("reports")
    out_dir.mkdir(exist_ok=True)
    
    filename = f"report_{datetime.now():%Y%m%d_%H%M%S}.json"
    out_file = out_dir / filename
    
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
        
    print(f"[OK] Отчет сохранен: {out_file}")
    for d in report["disks"]:
        status = "[LOW]" if d["free_percent"] < 15 else "[OK] "
        print(f"{status} Диск {d['drive']}: свободно {d['free_gb']} ГБ ({d['free_percent']}%)")


if __name__ == "__main__":
    main()