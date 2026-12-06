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


def get_base_dir():
    if getattr(sys, 'frozen', False) or hasattr(sys, '_MEIPASS'):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))

base_dir = get_base_dir()
os.chdir(base_dir)

GUARD_EXE = os.path.join(base_dir, "ClassSchedule-UOS")
MAIN_EXE = os.path.join(base_dir, "课程表进度条")
SEAT_EXE = os.path.join(base_dir, "座位表")
SETTINGS_FILE = os.path.join(base_dir, "settings.json")

PROTECTED_PROCESSES = {
    MAIN_EXE: None,
    SEAT_EXE: os.path.join(base_dir, "Plugins", "seat_table", "process_lock.lock"),
}
need_protect = list(PROTECTED_PROCESSES.keys())
exist_protect = [exe for exe in need_protect if os.path.exists(exe)]
print(exist_protect)


def get_lock_file(exe_path):
    lock_path = PROTECTED_PROCESSES.get(exe_path)
    if lock_path is None:
        return os.path.join(os.path.dirname(exe_path), "process_lock.lock")
    return lock_path


kill_other_same_name("ClassSchedule-UOS")

for exe in exist_protect:
    lock_file = get_lock_file(exe)
    if os.path.exists(lock_file):
        try:
            os.remove(lock_file)
        except Exception:
            pass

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
    for exe in exist_protect:
        lock_file = get_lock_file(exe)
        if os.path.exists(lock_file):
            continue
        if get_proc_count(exe) == 0:
            try:
                subprocess.Popen(
                    [exe],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
                print(f"程序未运行，已启动：{os.path.basename(exe)}")
            except Exception as e:
                print(f"启动失败 {exe}：{e}")
    time.sleep(2)