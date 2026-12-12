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
        path = "{}:\\".format(letter)
        if Path(path).exists():
            total, used, free = shutil.disk_usage(path)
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
            "Get-Process | Sort-Object WS -Descending | "
            "Select-Object -First {} Name, Id, "
            "@{{n='MemoryMB';e={{[math]::Round($_.WS/1MB,1)}}}} | "
            "ConvertTo-Json -Compress".format(limit)
        ]
        raw = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if raw.returncode == 0 and raw.stdout.strip():
            data = json.loads(raw.stdout)
            return data if isinstance(data, list) else [data]
    except Exception as e:
        print("Ошибка при получении процессов: {}".format(e))
    return []


def main():
    print("Запускаю сбор данных...")
    
    report = {
        "timestamp": datetime.now().isoformat(),
        "host": subprocess.run(["hostname"], capture_output=True, text=True).stdout.strip(),
        "disks": get_disks(),
        "top_processes": get_top_processes()
    }

    out_dir = Path("reports")
    out_dir.mkdir(exist_ok=True)
    
    filename = "report_{}.json".format(datetime.now().strftime("%Y%m%d_%H%M%S"))
    out_file = out_dir / filename
    
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
        
    print("[OK] Отчет сохранен: {}".format(out_file))
    for d in report["disks"]:
        status = "[LOW]" if d["free_percent"] < 15 else "[OK] "
        print("{} Диск {}: свободно {} ГБ ({}%)".format(
            status, d["drive"], d["free_gb"], d["free_percent"]))


if __name__ == "__main__":
    main()