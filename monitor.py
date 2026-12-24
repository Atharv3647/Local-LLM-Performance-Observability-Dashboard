import asyncio
from datetime import datetime
import psutil
import db

try:
    import pynvml
    pynvml.nvmlInit()
    GPU = pynvml.nvmlDeviceGetHandleByIndex(0)  # first NVIDIA GPU
except Exception:
    GPU = None  # no NVIDIA GPU: GPU columns stay empty

GB = 1024 ** 3

def sample():
    ram = psutil.virtual_memory()
    gpu = used = total = None
    if GPU:
        try:
            gpu = pynvml.nvmlDeviceGetUtilizationRates(GPU).gpu
            mem = pynvml.nvmlDeviceGetMemoryInfo(GPU)
            used, total = mem.used / GB, mem.total / GB
        except Exception:
            pass
    db.run("INSERT INTO system VALUES(?,?,?,?,?,?,?)",
           (datetime.now().isoformat(), psutil.cpu_percent(),
            (ram.total - ram.available) / GB, ram.total / GB, gpu, used, total))

async def monitor():
    while True:
        try:
            sample()
        except Exception as e:
            print("Monitor error:", e)
        await asyncio.sleep(2)
