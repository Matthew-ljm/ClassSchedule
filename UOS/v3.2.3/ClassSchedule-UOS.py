import psutil
import subprocess
import time
import os
import json
import sys


def get_proc_count(exe_path):
    num = 0
    for p in psutil.process_iter():
        try:
            if p.exe() == exe_path:
                num += 1
        except:
            continue
    return num


def kill_other_same_name(proc_name: str):
    self_pid = os.getpid()
    for p in psutil.process_iter(["pid", "name"]):
        try:
            if p.info["name"] == proc_name and p.info["pid"] != self_pid:
                p.kill()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass


doc_path = os.path.expanduser("~/Documents")
GUARD_EXE = f"{doc_path}/ClassSchedule-UOS/ClassSchedule-UOS"
MAIN_EXE = f"{doc_path}/课程表进度条/课程表进度条"
SETTINGS_FILE = f"{doc_path}/课程表进度条/settings.json"

kill_other_same_name("ClassSchedule-UOS")
if get_proc_count(GUARD_EXE) > 1:
    os._exit(0)

try:
    with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
        json_data = json.load(f)
    sleep_time = min(max(json_data.get("protector_start_delay", 0), 0), 10)
except Exception:
    sleep_time = 5

time.sleep(sleep_time)

while True:
    if get_proc_count(MAIN_EXE) == 0:
        try:
            subprocess.Popen(
                MAIN_EXE,
                shell=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                preexec_fn=os.setsid,
            )
        except Exception as e:
            print(f"Error occurred while trying to open the application: {e}")
    time.sleep(2)
