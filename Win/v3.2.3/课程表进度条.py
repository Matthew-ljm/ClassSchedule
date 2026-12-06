import sys
import os
import re
import time
import copy
import math
import ctypes
import threading
import subprocess
from datetime import datetime
from ctypes import wintypes
import ntplib
import psutil
import requests
from pynput.mouse import Controller, Listener
from datetime import datetime, timedelta, timezone
import json
from urllib.parse import quote
import win32pipe
import win32file
import pywintypes
import win32security

from PyQt6.QtWidgets import (QApplication, QWidget, QDialog, QFormLayout,
                             QSpinBox, QLineEdit, QCheckBox, QDialogButtonBox, QFileDialog,
                             QPushButton, QMessageBox, QTabWidget, QTableWidget,
                             QTableWidgetItem, QVBoxLayout, QHBoxLayout, QLabel,
                             QHeaderView, QAbstractItemView, QComboBox,
                             QListWidget, QListWidgetItem, QMenu, QScrollArea,
                             QGroupBox, QColorDialog, QSystemTrayIcon)
from PyQt6.QtCore import Qt, QTimer, QRectF, QPoint, pyqtSignal
from PyQt6.QtGui import (QPainter, QColor, QFont, QFontMetrics, QPainterPath,
                         QPixmap, QFontDatabase, QCursor, QScreen, QIcon,
                         QAction, QPen, QStandardItemModel, QPalette)

VK_LBUTTON = 0x01  # 左键
VK_RBUTTON = 0x02  # 右键
VK_MBUTTON = 0x04  # 中键
VK_CONTROL = 0x11  # Ctrl
mouse_controller = Controller()
client = ntplib.NTPClient()
timestamp_now = time.time()
dt_now = datetime.now()
time_lock = threading.Lock()
# 已弃用：root_path = os.path.expanduser("~\\AppData\\Local\\Programs\\ClassSchedule")
FONT_CACHE = {}
EMOJI_FONT_CACHE = {}
_font_family_cn = None
_font_family_emj = None
base_dir = None
user32 = ctypes.WinDLL("user32")
user32.SetWindowPos.argtypes = [
    wintypes.HWND, wintypes.HWND,
    wintypes.INT, wintypes.INT,
    wintypes.INT, wintypes.INT,
    wintypes.UINT
]
user32.SetWindowPos.restype = wintypes.BOOL
WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
user32.EnumWindows.argtypes = [WNDENUMPROC, wintypes.LPARAM]
user32.EnumWindows.restype = wintypes.BOOL
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsWindowVisible.restype = wintypes.BOOL
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
kernel32 = ctypes.WinDLL("kernel32")
kernel32.GetCurrentProcessId.restype = wintypes.DWORD

def res_path(filename):
    global base_dir
    if getattr(sys, 'frozen', False) or hasattr(sys, '_MEIPASS'):
        exe_path = sys.executable
        base_dir = os.path.dirname(exe_path)
    else:
        base_dir = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_dir, filename)

font_path = res_path("NotoSansCJKsc-Black.otf")
emj_font_path = res_path("seguiemj-1.45-3d.ttf")
print(font_path)
print(emj_font_path)

assert base_dir is not None
os.chdir(base_dir)

# 启动时清除自身的 process_lock.lock（上次主动退出留下的锁）；
# base_dir 在此处才已确定，原代码在 base_dir=None 时执行清理属无效操作。
try:
    os.unlink(f"{base_dir}\\process_lock.lock")
except:
    pass

try:
    settings = json.load(open(f"{base_dir}/settings.json", "r", encoding="utf-8"))
except Exception as e:
    print(e)
    settings = {}

current_school = "jyxx"
try:
    current_school = settings["school"]
except Exception as e:
    print(e)
if not isinstance(current_school, str) or not current_school.strip():
    current_school = "jyxx"

current_grade = 9
try:
    current_grade = int(settings["grade"])
except Exception:
    current_grade = 9
current_grade = max(1, current_grade)

current_class = 4
try:
    current_class = settings["class"]
except Exception as e:
    print(e)
try:
    current_class = int(current_class)
except Exception:
    current_class = 4
current_class = max(1, current_class)

DEFAULT_COURSE_COLORS = {
    "语文": "#e74c3c", "数学": "#3498db", "英语": "#2ecc71",
    "物理": "#e67e22", "化学": "#9b59b6", "历史": "#c0392b",
    "地理": "#2980b9", "政治": "#8e44ad", "体育": "#f1c40f",
    "自习": "#95a5a6", "早读": "#f1948a", "生物": "#27ae60",
    "课间": "#fafac8", "课间操": "#1abc9c", "午休": "#7f8c8d",
    "休息日": "#2ecc71", "早餐": "#fab450", "晨检晨读": "#ffa078",
    "眼操": "#64c8c8", "班会": "#b464dc", "夕检": "#a0a0a0",
    "午餐自由活动": "#78d2a0", "选修": "#5aaae6", "信息技术": "#46bed2",
    "社团": "#dc82b4", "课后服务": "#82d2be", "道德与法治": "#8e44ad", "道法": "#8e44ad",
    "艺术课": "#ff8cbe", "年级统测": "#b4785a", "晚餐": "#ffb450", "晚自习": "#956ea6",
}
DEFAULT_COURSE_DEFAULT_COLOR = "#a29bfe"


def hex_to_rgb(hex_str):
    try:
        s = (hex_str or "").strip()
        if s.startswith("#"):
            s = s[1:]
        if len(s) == 3:
            s = "".join(c * 2 for c in s)
        if len(s) == 6:
            return (int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16))
    except Exception:
        pass
    return (162, 155, 254)


def rgb_to_hex(rgb):
    try:
        r, g, b = rgb
        return "#{:02x}{:02x}{:02x}".format(int(r) & 0xff, int(g) & 0xff, int(b) & 0xff)
    except Exception:
        return "#a29bfe"


def load_course_colors(data):
    colors = {}
    raw = data.get("course_colors") if isinstance(data, dict) else None
    if isinstance(raw, dict):
        for name, val in raw.items():
            if isinstance(name, str) and name:
                colors[name] = hex_to_rgb(val)
    if not colors:
        colors = {k: hex_to_rgb(v) for k, v in DEFAULT_COURSE_COLORS.items()}
    default_hex = data.get("course_default_color") if isinstance(data, dict) else None
    if not isinstance(default_hex, str) or not default_hex.strip():
        default_hex = DEFAULT_COURSE_DEFAULT_COLOR
    return colors, hex_to_rgb(default_hex)


def normalize_schedule(data):
    result = {}
    for day_idx in range(1, 8):
        key = f"day{day_idx}"
        day_val = data.get(key) if isinstance(data, dict) else None
        if isinstance(day_val, list):
            courses = day_val
        elif isinstance(day_val, dict):
            courses = day_val.get("courses")
            if not isinstance(courses, list):
                courses = []
        else:
            courses = []
        result[key] = [c for c in courses if isinstance(c, dict)]
    return result


DEFAULT_EMPTY_SCHEDULE = [{"name": "暂无课程", "start": "00:00", "end": "23:59"}]


def load_local_schedule_file(path):
    with open(path, "r", encoding="utf-8-sig") as f:
        return normalize_schedule(json.load(f))


DEFAULT_SETTINGS = {
    "school": "jyxx",
    "grade": 9,
    "class": 4,
    "class_over_wait_time": 30,
    "class_over_countdown": 10,
    "local_schedule_file": "schedule.json",
    "absolute_path": False,
    "api_url": "https://test.m-code.top/api/class-schedule/",
    "update_api_url": "https://test.m-code.top/api/class-schedule-update/",
    "protector_start_delay": 0,
    "class_over_status": True,
    "course_colors": DEFAULT_COURSE_COLORS,
    "course_default_color": DEFAULT_COURSE_DEFAULT_COLOR,
    "use_cloud_source": True,
    "hover_hide_enabled": True,
    "click_hide_enabled": True,
}

assert base_dir
CLASS_OVER_EXE = os.path.join(base_dir, "class-over.exe")
CLASS_OVER_LOCK = os.path.join(base_dir, "class-over.lock")
SETTINGS_FILE = f"{base_dir}/settings.json"

COUNTDOWN_PIPE_NAME = r"\\.\pipe\ClassScheduleCountdown"


def detect_class_over_state():
    exe_exists = os.path.exists(CLASS_OVER_EXE)
    lock_exists = os.path.exists(CLASS_OVER_LOCK)
    if exe_exists and not lock_exists:
        return True
    if lock_exists and not exe_exists:
        return False
    return None


def set_class_over_state(enabled):
    exe_exists = os.path.exists(CLASS_OVER_EXE)
    lock_exists = os.path.exists(CLASS_OVER_LOCK)
    if exe_exists == lock_exists:
        return False, "corrupted"
    try:
        if enabled:
            if exe_exists:
                return True, None
            os.rename(CLASS_OVER_LOCK, CLASS_OVER_EXE)
        else:
            if lock_exists:
                return True, None
            os.rename(CLASS_OVER_EXE, CLASS_OVER_LOCK)
    except OSError as e:
        return False, str(e)
    return True, None


def class_over_problem_message(reason, enabled):
    action = "启用" if enabled else "禁用"
    if reason == "corrupted":
        return (
            "自动下课组件状态异常！\n"
            f"目录：{base_dir}"
        )
    return (
        f"无法将自动下课组件置为{action}状态：\n{reason}\n"
        f"目录：{base_dir}"
    )


def write_settings_file(data):
    with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)


def sync_class_over_on_startup(parent=None):
    target = bool(settings.get("class_over_status", False))
    ok, reason = set_class_over_state(target)
    if ok:
        return
    QMessageBox.warning(parent, "自动下课组件", class_over_problem_message(reason, target))


def _ensure_font_families():
    global _font_family_cn, _font_family_emj
    if _font_family_cn is None:
        fid = QFontDatabase.addApplicationFont(font_path)
        _font_family_cn = QFontDatabase.applicationFontFamilies(fid)[0] if fid >= 0 else ""
    if _font_family_emj is None:
        fid = QFontDatabase.addApplicationFont(emj_font_path)
        _font_family_emj = QFontDatabase.applicationFontFamilies(fid)[0] if fid >= 0 else ""


def _get_font(size, emoji):
    _ensure_font_families()
    cache = EMOJI_FONT_CACHE if emoji else FONT_CACHE
    if size not in cache:
        f = QFont(_font_family_emj if emoji else _font_family_cn)
        f.setPixelSize(size)
        cache[size] = f
    return cache[size]


def render_mixed(text, size, color, max_width=None):
    if not text:
        return None
    MIN_FONT_SIZE = 10
    base_size = int(size)

    def is_emoji_char(ch):
        code = ord(ch)
        return (0x1F300 <= code <= 0x1F9FF) or (0x2600 <= code <= 0x27BF) or (0xFE00 <= code <= 0xFEFF) or code in [0x203C, 0x2049, 0x2122, 0x2139, 0x2194, 0x2195,0x2196, 0x2197, 0x2198, 0x2199, 0x21A9, 0x21AA,0x231A, 0x231B, 0x2328, 0x23CF, 0x23E9, 0x23EA,0x23EB, 0x23EC, 0x23ED, 0x23EE, 0x23EF, 0x23F0,0x23F1, 0x23F2, 0x23F3, 0x25AA, 0x25AB, 0x25B6,0x25C0, 0x25FB, 0x25FC, 0x25FD, 0x25FE, 0x2600,0x2601, 0x260E, 0x2611, 0x2614, 0x2615, 0x261D,0x263A, 0x2648, 0x2649, 0x264A, 0x264B, 0x264C,0x264D, 0x264E, 0x264F, 0x2650, 0x2651, 0x2652,0x2653, 0x2660, 0x2663, 0x2665, 0x2666, 0x2668,0x267B, 0x267F, 0x2693, 0x26A0, 0x26A1, 0x26AA,0x26AB, 0x26BD, 0x26BE, 0x26C4, 0x26C5, 0x26CE,0x26D4, 0x26EA, 0x26F2, 0x26F3, 0x26F5, 0x26FA,0x26FD, 0x2702, 0x2705, 0x2708, 0x2709, 0x270A,0x270B, 0x270C, 0x270D, 0x270F, 0x2712, 0x2714,0x2716, 0x271D, 0x2721, 0x2728, 0x2733, 0x2734,0x2744, 0x2747, 0x274C, 0x274E, 0x2753, 0x2754,0x2755, 0x2757, 0x2763, 0x2764, 0x2795, 0x2796,0x2797, 0x2934, 0x2935, 0x2B05, 0x2B06, 0x2B07,0x2B1B, 0x2B1C, 0x2B50, 0x2B55, 0x3030, 0x303D,0x3297, 0x3299]

    def measure_width(test_size):
        c_font = _get_font(test_size, False)
        e_font = _get_font(test_size, True)
        w = 0
        for ch in text:
            f = e_font if is_emoji_char(ch) else c_font
            w += QFontMetrics(f).horizontalAdvance(ch)
        return w

    use_size = base_size
    if max_width is not None:
        while measure_width(use_size) > max_width and use_size > MIN_FONT_SIZE:
            use_size -= 1

    cn_font = _get_font(use_size, False)
    emj_font = _get_font(use_size, True)

    total_w = 0
    max_h = 0
    for ch in text:
        f = emj_font if is_emoji_char(ch) else cn_font
        fm = QFontMetrics(f)
        total_w += fm.horizontalAdvance(ch)
        ch_h = fm.ascent() + fm.descent()
        if ch_h > max_h:
            max_h = ch_h

    if total_w <= 0 or max_h <= 0:
        return None

    result = QPixmap(total_w, max_h)
    result.fill(Qt.GlobalColor.transparent)
    p = QPainter(result)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    x = 0
    for ch in text:
        f = emj_font if is_emoji_char(ch) else cn_font
        fm = QFontMetrics(f)
        p.setFont(f)
        p.setPen(QColor(*color))
        y = (max_h - (fm.ascent() + fm.descent())) // 2
        p.drawText(x, y + fm.ascent(), ch)
        x += fm.horizontalAdvance(ch)
    p.end()
    return result


def get_proc_count(exe_path):
    num = 0
    for p in psutil.process_iter():
        try:
            if p.exe() == exe_path:
                num += 1
        except:
            continue
    return num


count = get_proc_count(f"{base_dir}\\课程表进度条.exe")
if count > 1:
    os._exit(0)
count2 = get_proc_count(f"{base_dir}\\ClassSchedule.exe")
if count2 == 0:
    try:
        os.startfile(f"{base_dir}\\ClassSchedule.exe")
    except Exception:
        pass

def kill_all_same_process(exe_path):
    for proc in psutil.process_iter(["pid", "exe"]):
        try:
            proc_exe = proc.info["exe"]
            if proc_exe == exe_path:
                proc.kill()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue


def is_mouse_down():
    # 检测左键/右键/中键任意一个按下
    left = user32.GetAsyncKeyState(VK_LBUTTON) & 0x8000
    right = user32.GetAsyncKeyState(VK_RBUTTON) & 0x8000
    mid = user32.GetAsyncKeyState(VK_MBUTTON) & 0x8000
    return bool(left or right or mid)


def is_ctrl_down():
    return bool(user32.GetAsyncKeyState(VK_CONTROL) & 0x8000)


def get_ntp_time():
    try:
        resp = client.request("ntp.aliyun.com", timeout=10)
        utc_stamp = resp.tx_time
        utc_now = datetime.fromtimestamp(utc_stamp, timezone.utc)
        bj_now = utc_now + timedelta(hours=8)
        return bj_now.replace(tzinfo=None)
    except Exception:
        return None


def get_network_time_background():
    global timestamp_now, dt_now
    fail_count = 0
    while True:
        try:
            bj_now = get_ntp_time()
            if bj_now is not None:
                fail_count = 0
                with time_lock:
                    timestamp_now = bj_now.timestamp()
                    dt_now = bj_now
            else:
                raise Exception("Failed to get NTP time")
        except Exception as e:
            fail_count += 1
            if fail_count > 5:
                with time_lock:
                    timestamp_now = time.time()
                    dt_now = datetime.now()
        time.sleep(60)


def auto_time_update():
    global timestamp_now, dt_now
    while True:
        with time_lock:
            timestamp_now += 1
            dt_now += timedelta(seconds=1)
        time.sleep(1)


def init_program():
    try:
        pass
    except Exception:
        pass
    try:
        p = psutil.Process(os.getpid())
    except Exception:
        pass


init_program()
os.environ["PYTHONIOENCODING"] = "utf-8"
MAIN_EXE_PATH = os.path.abspath(sys.executable)

try:
    work_dir = os.path.dirname(base_dir)
    exe_path = f"{work_dir}\\ClassScheduleUpdater.exe"
    creationflags = 0
    for flag in ("DETACHED_PROCESS", "CREATE_NEW_PROCESS_GROUP",
                    "CREATE_BREAKAWAY_FROM_JOB"):
        creationflags |= getattr(subprocess, flag, 0)
    subprocess.Popen(
        [exe_path, "--settings", SETTINGS_FILE],
        cwd=work_dir,
        close_fds=True,
        creationflags=creationflags)
except Exception:
    pass


class CourseColorDialog(QDialog):

    def __init__(self, colors, default_color, parent=None):
        super().__init__(parent)
        self.setWindowTitle("课程颜色设置")
        self.resize(520, 560)

        self._edits = []  # [(name_edit, color_edit, delete_btn)]

        outer = QVBoxLayout(self)

        top_bar = QHBoxLayout()
        self.add_btn = QPushButton("添加课程")
        self.add_btn.clicked.connect(self._add_row)
        self.reset_btn = QPushButton("恢复默认")
        self.reset_btn.clicked.connect(self._reset_default)
        top_bar.addWidget(self.add_btn)
        top_bar.addWidget(self.reset_btn)
        top_bar.addStretch()
        outer.addLayout(top_bar)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll_content = QWidget()
        self.form = QFormLayout(scroll_content)
        self.form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        scroll.setWidget(scroll_content)
        outer.addWidget(scroll, 1)

        default_row = QHBoxLayout()
        default_row.addWidget(QLabel("未匹配课程的默认颜色"))
        self.default_edit = ColorEdit(default_color or DEFAULT_COURSE_DEFAULT_COLOR)
        default_row.addWidget(self.default_edit)
        default_row.addStretch()
        outer.addLayout(default_row)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        save_btn = buttons.button(QDialogButtonBox.StandardButton.Save)
        cancel_btn = buttons.button(QDialogButtonBox.StandardButton.Cancel)
        assert save_btn is not None
        assert cancel_btn is not None
        save_btn.setText("确定")
        cancel_btn.setText("取消")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        outer.addWidget(buttons)

        if isinstance(colors, dict) and colors:
            for name, color in colors.items():
                self._add_row(str(name), str(color))
        else:
            for name, color in DEFAULT_COURSE_COLORS.items():
                self._add_row(name, color)

    def _add_row(self, name="", color="#a29bfe"):
        name_edit = QLineEdit(name)
        name_edit.setPlaceholderText("课程名称")
        color_edit = ColorEdit(color)
        del_btn = QPushButton("删除")
        del_btn.setFixedWidth(60)
        row = QHBoxLayout()
        row.addWidget(name_edit, 1)
        row.addWidget(color_edit)
        row.addWidget(del_btn)
        self._edits.append((name_edit, color_edit, del_btn))
        del_btn.clicked.connect(lambda: self._delete_row(name_edit))
        wrap = QWidget()
        wrap.setLayout(row)
        self.form.addRow(wrap)

    def _delete_row(self, name_edit):
        for i, (ne, ce, db) in enumerate(self._edits):
            if ne is name_edit:
                self._edits.pop(i)
                self.form.removeRow(i)
                break

    def _reset_default(self):
        reply = QMessageBox.warning(
            self, "恢复默认",
            "确定要恢复默认课程颜色吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        for ne, ce, db in self._edits:
            ne.setParent(None)
            ce.setParent(None)
            db.setParent(None)
        self._edits.clear()
        while self.form.rowCount() > 0:
            self.form.removeRow(0)
        for name, color in DEFAULT_COURSE_COLORS.items():
            self._add_row(name, color)
        self.default_edit.edit.setText(DEFAULT_COURSE_DEFAULT_COLOR)

    def get_values(self):
        colors = {}
        for name_edit, color_edit, _ in self._edits:
            name = name_edit.text().strip()
            color = color_edit.value()
            if name and TRIGGER_COLOR_RE.match(color or "") and QColor(color).isValid():
                colors[name] = color
        default = self.default_edit.value()
        if not TRIGGER_COLOR_RE.match(default or "") or not QColor(default).isValid():
            default = DEFAULT_COURSE_DEFAULT_COLOR
        return colors, default


WHITELIST_FILE_PATH = os.path.expanduser(os.path.join("~", "Documents", "sys_whitelist.txt"))


class WhitelistEditorDialog(QDialog):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("进程清理白名单")
        self.resize(360, 460)

        layout = QVBoxLayout(self)

        hint = QLabel("以下进程在课程结束清理时不会被关闭，每行一个进程名。")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #666666;")
        layout.addWidget(hint)

        path_label = QLabel(f"文件：{WHITELIST_FILE_PATH}")
        path_label.setWordWrap(True)
        path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        path_label.setStyleSheet("color: #999999;")
        layout.addWidget(path_label)

        search_row = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("搜索进程名，匹配即高亮")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.textChanged.connect(self._apply_search_highlight)
        search_row.addWidget(self.search_edit)
        layout.addLayout(search_row)

        self.list_widget = QListWidget()
        self.list_widget.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        layout.addWidget(self.list_widget, 1)

        add_row = QHBoxLayout()
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("输入进程名，如 notepad.exe")
        self.name_edit.returnPressed.connect(self.add_name)
        add_btn = QPushButton("添加")
        add_btn.clicked.connect(self.add_name)
        add_row.addWidget(self.name_edit, 1)
        add_row.addWidget(add_btn)
        layout.addLayout(add_row)

        btn_row = QHBoxLayout()
        del_btn = QPushButton("删除选中")
        del_btn.clicked.connect(self.delete_selected)
        dedup_btn = QPushButton("一键去重")
        dedup_btn.clicked.connect(self.deduplicate)
        sort_btn = QPushButton("排序")
        sort_btn.clicked.connect(self.sort_names)
        btn_row.addWidget(del_btn)
        btn_row.addWidget(dedup_btn)
        btn_row.addWidget(sort_btn)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        save_btn = buttons.button(QDialogButtonBox.StandardButton.Save)
        cancel_btn = buttons.button(QDialogButtonBox.StandardButton.Cancel)
        assert save_btn is not None
        assert cancel_btn is not None
        save_btn.setText("保存")
        cancel_btn.setText("取消")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self._load()

    def _load(self):
        names = []
        try:
            with open(WHITELIST_FILE_PATH, "r", encoding="utf-8") as f:
                for line in f:
                    n = line.strip()
                    if n:
                        names.append(n)
        except FileNotFoundError:
            pass
        except Exception as e:
            QMessageBox.warning(self, "进程清理白名单", f"读取白名单失败：\n{e}")
        names.sort(key=self._name_sort_key)
        self.list_widget.clear()
        self.list_widget.addItems(names)
        self._apply_search_highlight()

    def add_name(self):
        text = self.name_edit.text().strip()
        if not text:
            return
        self.list_widget.addItem(text)
        self.name_edit.clear()
        self.list_widget.setCurrentRow(self.list_widget.count() - 1)
        self._apply_search_highlight()

    def delete_selected(self):
        rows = sorted({idx.row() for idx in self.list_widget.selectedIndexes()}, reverse=True)
        for row in rows:
            self.list_widget.takeItem(row)

    def deduplicate(self):
        seen = set()
        keep = []
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            text = item.text().strip() if item else ""
            if text and text not in seen:
                seen.add(text)
                keep.append(text)
        removed = self.list_widget.count() - len(keep)
        self.list_widget.clear()
        self.list_widget.addItems(keep)
        self._apply_search_highlight()
        if removed > 0:
            QMessageBox.information(self, "一键去重", f"已去除 {removed} 个重复项。")
        else:
            QMessageBox.information(self, "一键去重", "没有重复项。")

    def sort_names(self):
        items = []
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            if item is not None:
                items.append(item.text())
        items.sort(key=self._name_sort_key)
        self.list_widget.clear()
        self.list_widget.addItems(items)
        self._apply_search_highlight()

    @staticmethod
    def _name_sort_key(name):
        n = name.lower() if isinstance(name, str) else ""
        first = n[0] if n else ""
        if first.isdigit():
            cat = 0
        elif first.isascii() and first.isalpha():
            cat = 1
        elif "\u4e00" <= first <= "\u9fff":
            cat = 2
        else:
            cat = 3
        return (cat, n)

    def _apply_search_highlight(self):
        keyword = self.search_edit.text().strip().lower() if hasattr(self, "search_edit") else ""
        default_bg = self.list_widget.palette().color(QPalette.ColorRole.Base)
        first_match = None
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            if item is None:
                continue
            if keyword and keyword in item.text().lower():
                item.setBackground(QColor("#fff59d"))
                if first_match is None:
                    first_match = item
            else:
                item.setBackground(default_bg)
        if first_match is not None:
            self.list_widget.scrollToItem(first_match)

    def accept(self):
        names = []
        for i in range(self.list_widget.count()):
            item = self.list_widget.item(i)
            text = item.text().strip() if item else ""
            if text:
                names.append(text)
        try:
            parent_dir = os.path.dirname(WHITELIST_FILE_PATH)
            if parent_dir:
                os.makedirs(parent_dir, exist_ok=True)
            with open(WHITELIST_FILE_PATH, "w", encoding="utf-8") as f:
                for n in names:
                    f.write(n + "\n")
        except Exception as e:
            QMessageBox.critical(self, "进程清理白名单", f"保存失败：\n{e}")
            return
        super().accept()


class SettingsDialog(QDialog):
    class_list_ready = pyqtSignal(list)
    _LOADING_ITEM = "加载中..."

    def __init__(self, data, parent=None):
        super().__init__(parent)
        self.setWindowTitle("设置")
        form = QFormLayout(self)
        self._init_school = str(data.get("school", "jyxx"))
        self._init_grade = str(data.get("grade", 9))
        self._init_class = str(data.get("class", 4))
        self.class_list = []
        self._rebuilding = False
        self._list_loaded = False
        self._loading = False
        self._load_failed = False

        self.school_combo = LoadCombo()
        self.grade_combo = LoadCombo()
        self.class_combo = LoadCombo()
        for combo, val in (
            (self.school_combo, self._init_school),
            (self.grade_combo, self._init_grade),
            (self.class_combo, self._init_class),
        ):
            combo.setEditable(False)
            combo.addItem(val)
            combo.setCurrentIndex(0)
            combo.popup_about_to_show.connect(self._on_popup_show)
        self.school_combo.currentTextChanged.connect(self._on_school_changed)
        self.grade_combo.currentTextChanged.connect(self._on_grade_changed)
        self.class_list_ready.connect(self._on_class_list_ready)
        self._class_over_wait_time = int(data.get("class_over_wait_time", 30))
        self._class_over_countdown = int(data.get("class_over_countdown", 10))
        self.file_edit = QLineEdit(str(data.get("local_schedule_file", "schedule.json")))
        self.class_over_status = QCheckBox("启用")
        actual_class_over_state = detect_class_over_state()
        if actual_class_over_state is None:
            QMessageBox.warning(
                self,
                "弹窗提醒组件",
                class_over_problem_message("corrupted", False)
                + "\n\n已将“弹窗提醒状态”设为关闭并尝试写入 settings.json。",
            )
            data["class_over_status"] = False
            try:
                write_settings_file(data)
            except Exception as e:
                QMessageBox.critical(
                    self, "弹窗提醒组件", f"settings.json 写入失败：\n{e}"
                )
            self.class_over_status.setChecked(False)
        else:
            self.class_over_status.setChecked(actual_class_over_state)
        self.api_edit = QLineEdit(str(data.get("api_url", "")))
        self.update_api_edit = QLineEdit(str(data.get("update_api_url", "")))
        self.update_api_edit.setPlaceholderText("留空使用默认更新源")
        self.protector_start_delay = NoWheelSpinBox()
        self.protector_start_delay.setRange(0, 10)
        self.protector_start_delay.setSuffix(" 秒")
        self.protector_start_delay.setValue(int(data.get("protector_start_delay", 0)))
        self.reset_btn = QPushButton("恢复默认")
        self.reset_btn.clicked.connect(self.reset_values)
        self.edit_schedule_btn = QPushButton("编辑本地课表")
        self.edit_schedule_btn.clicked.connect(self.edit_schedule)
        raw_rules = data.get("custom_class_over_rule", [])
        self.custom_rules = copy.deepcopy(raw_rules) if isinstance(raw_rules, list) else []
        self.edit_trigger_btn = QPushButton("编辑触发器规则")
        self.edit_trigger_btn.clicked.connect(self.edit_trigger_rules)
        self.edit_whitelist_btn = QPushButton("编辑进程清理白名单")
        self.edit_whitelist_btn.clicked.connect(self.edit_whitelist)
        raw_cc = data.get("course_colors")
        self.course_colors = copy.deepcopy(raw_cc) if isinstance(raw_cc, dict) else copy.deepcopy(DEFAULT_COURSE_COLORS)
        self.course_default_color = data.get("course_default_color", DEFAULT_COURSE_DEFAULT_COLOR)
        if not isinstance(self.course_default_color, str) or not self.course_default_color.strip():
            self.course_default_color = DEFAULT_COURSE_DEFAULT_COLOR
        self.edit_course_color_btn = QPushButton("课程颜色设置")
        self.edit_course_color_btn.clicked.connect(self.edit_course_colors)
        self.cloud_source_check = QCheckBox("启用云端数据源")
        self.cloud_source_check.setChecked(bool(data.get("use_cloud_source", True)))
        self.hover_hide_check = QCheckBox("启用鼠标悬停隐藏")
        self.hover_hide_check.setChecked(bool(data.get("hover_hide_enabled", True)))
        self.click_hide_check = QCheckBox("启用单击隐藏")
        self.click_hide_check.setChecked(bool(data.get("click_hide_enabled", True)))
        def _section(text):
            lbl = QLabel(text)
            lbl.setStyleSheet(
                "color: #9e9e9e; font-weight: bold; padding-top: 6px; padding-bottom: 1px;" # 设置灰色字体大小
            )
            return lbl

        form.setVerticalSpacing(6)

        form.addRow(_section("本地数据源"))
        file_row = QWidget()
        file_lay = QHBoxLayout(file_row)
        file_lay.setContentsMargins(0, 0, 0, 0)
        file_lay.addWidget(self.file_edit, 1)
        self.browse_btn = QPushButton("浏览")
        self.browse_btn.setToolTip("选择本地课表 JSON 文件位置")
        self.browse_btn.setFixedWidth(50)
        self.browse_btn.clicked.connect(self.browse_schedule_file)
        file_lay.addWidget(self.browse_btn)
        form.addRow("本地课表文件", file_row)
        form.addRow("本地课表", self.edit_schedule_btn)

        form.addRow(_section("云端数据源"))
        form.addRow("学校", self.school_combo)
        form.addRow("年级", self.grade_combo)
        form.addRow("班级", self.class_combo)
        form.addRow("云端数据源", self.cloud_source_check)
        form.addRow("课表数据地址", self.api_edit)
        form.addRow("自动更新源", self.update_api_edit)

        form.addRow(_section("弹窗设置"))
        form.addRow("弹窗提醒状态", self.class_over_status)
        form.addRow("弹窗提醒配置", self.edit_trigger_btn)
        form.addRow("进程清理白名单", self.edit_whitelist_btn)

        form.addRow(_section("功能设置"))
        form.addRow("课程颜色", self.edit_course_color_btn)
        form.addRow("鼠标悬停隐藏", self.hover_hide_check)
        form.addRow("单击隐藏", self.click_hide_check)
        form.addRow("保护器启动延迟", self.protector_start_delay)
        form.addRow(self.reset_btn)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        assert isinstance(buttons, QDialogButtonBox)

        save_btn = buttons.button(QDialogButtonBox.StandardButton.Save)
        cancel_btn = buttons.button(QDialogButtonBox.StandardButton.Cancel)
        assert save_btn is not None
        assert cancel_btn is not None
        save_btn.setText("保存")
        cancel_btn.setText("取消")

        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)
        self.setFixedWidth(260)

    def _on_popup_show(self):
        if self._list_loaded or self._loading:
            return
        self._begin_load()

    def _reshow_open_popups(self):
        for combo in (self.school_combo, self.grade_combo, self.class_combo):
            view = combo.view()
            if view is not None and view.isVisible():
                combo.hidePopup()
                QTimer.singleShot(0, combo.showPopup)

    def _begin_load(self):
        self._loading = True
        self._load_failed = False
        for combo in (self.school_combo, self.grade_combo, self.class_combo):
            combo.blockSignals(True)
            idx = combo.count()
            combo.addItem(self._LOADING_ITEM)
            model = combo.model()
            if isinstance(model, QStandardItemModel):
                item = model.item(idx)
                if item is not None:
                    item.setEnabled(False)
            combo.blockSignals(False)
        api_url = str(self.api_edit.text()).strip() or DEFAULT_SETTINGS["api_url"]
        sep = "&" if "?" in api_url else "?"
        url = api_url + sep + "action=get-class-list"
        threading.Thread(target=self._load_class_list_thread, args=(url,), daemon=True).start()

    def _load_class_list_thread(self, url):
        lst = []
        for verify in (True, False):
            try:
                res = requests.get(url, timeout=8, verify=verify)
                if res.status_code == 200:
                    d = res.json()
                    if d.get("status") == "success" and isinstance(d.get("data"), list):
                        lst = d["data"]
                        break
            except Exception:
                continue
        self.class_list_ready.emit(lst)

    def _on_class_list_ready(self, lst):
        self._loading = False
        items = lst if isinstance(lst, list) else []
        if items:
            self.class_list = items
            self._list_loaded = True
            self._load_failed = False
            self._rebuild_all_options()
            self._reshow_open_popups()
        else:
            self._load_failed = True
            for combo in (self.school_combo, self.grade_combo, self.class_combo):
                combo.blockSignals(True)
                li = combo.findText(self._LOADING_ITEM)
                if li >= 0:
                    combo.removeItem(li)
                combo.setEditable(True)
                combo.blockSignals(False)

    def _set_combo_value_or_first(self, combo, value):
        idx = combo.findText(str(value))
        if idx >= 0:
            combo.setCurrentIndex(idx)
        elif combo.count() > 0:
            combo.setCurrentIndex(0)

    def _rebuild_all_options(self):
        self._rebuilding = True
        try:
            schools = []
            seen = set()
            for item in self.class_list:
                if not isinstance(item, dict):
                    continue
                s = item.get("school")
                if s is None:
                    continue
                s = str(s)
                if s not in seen:
                    seen.add(s)
                    schools.append(s)
            self.school_combo.blockSignals(True)
            self.school_combo.setEditable(False)
            self.school_combo.clear()
            self.school_combo.addItems(schools)
            self.school_combo.blockSignals(False)
            self._set_combo_value_or_first(self.school_combo, self._init_school)
            self._refresh_grade_options(self._init_grade)
            self._refresh_class_options(self._init_class)
        finally:
            self._rebuilding = False

    def _refresh_grade_options(self, select_value=None):
        school = self.school_combo.currentText()
        grades = []
        seen = set()
        for item in self.class_list:
            if not isinstance(item, dict) or str(item.get("school", "")) != school:
                continue
            g = item.get("grade")
            if g is None:
                continue
            g = str(g)
            if g not in seen:
                seen.add(g)
                grades.append(g)
        if select_value is None:
            select_value = self.grade_combo.currentText()
        self.grade_combo.blockSignals(True)
        self.grade_combo.setEditable(False)
        self.grade_combo.clear()
        self.grade_combo.addItems(grades)
        self.grade_combo.blockSignals(False)
        self._set_combo_value_or_first(self.grade_combo, select_value)

    def _refresh_class_options(self, select_value=None):
        school = self.school_combo.currentText()
        grade = self.grade_combo.currentText()
        classes = []
        seen = set()
        for item in self.class_list:
            if not isinstance(item, dict):
                continue
            if str(item.get("school", "")) != school or str(item.get("grade", "")) != grade:
                continue
            c = item.get("class")
            if c is None:
                continue
            c = str(c)
            if c not in seen:
                seen.add(c)
                classes.append(c)
        if select_value is None:
            select_value = self.class_combo.currentText()
        self.class_combo.blockSignals(True)
        self.class_combo.setEditable(False)
        self.class_combo.clear()
        self.class_combo.addItems(classes)
        self.class_combo.blockSignals(False)
        self._set_combo_value_or_first(self.class_combo, select_value)

    def _on_school_changed(self, text):
        if self._rebuilding or not self._list_loaded:
            return
        self._refresh_grade_options()
        self._refresh_class_options()

    def _on_grade_changed(self, text):
        if self._rebuilding or not self._list_loaded:
            return
        self._refresh_class_options()

    def accept(self):
        enabled = self.class_over_status.isChecked()
        ok, reason = set_class_over_state(enabled)
        if not ok:
            if enabled:
                QMessageBox.warning(
                    self,
                    "自动下课组件",
                    class_over_problem_message(reason, enabled)
                    + "\n\n无法启用自动下课组件，本次设置不会保存，请修复后重试。",
                )
                return
            QMessageBox.warning(
                self,
                "自动下课组件",
                class_over_problem_message(reason, enabled)
                + "\n\n仍将保存设置（弹窗提醒状态：关闭）。",
            )
        super().accept()

    def browse_schedule_file(self):
        current = self.file_edit.text().strip()
        start_dir = base_dir
        if current:
            assert base_dir is not None
            candidate = current if os.path.isabs(current) else os.path.join(base_dir, current)
            if os.path.exists(candidate):
                start_dir = candidate
            elif os.path.isdir(os.path.dirname(candidate)):
                start_dir = os.path.dirname(candidate)
        path, _ = QFileDialog.getOpenFileName(
            self, "选择本地课表文件", start_dir,
            "JSON 文件 (*.json);;所有文件 (*.*)",
        )
        if not path:
            return
        try:
            rel = os.path.relpath(path, base_dir)
            if not rel.startswith(".."):
                path = rel
        except ValueError:
            pass
        self.file_edit.setText(path)

    def get_values(self):
        filename = self.file_edit.text().strip()
        school = self.school_combo.currentText().strip() or self._init_school
        grade_text = self.grade_combo.currentText()
        class_text = self.class_combo.currentText()
        try:
            grade = int(grade_text)
        except Exception:
            grade = int(DEFAULT_SETTINGS["grade"])
        grade = max(1, grade)
        try:
            klass = int(class_text)
        except Exception:
            klass = int(DEFAULT_SETTINGS["class"])
        klass = max(1, klass)
        return {
            "school": school,
            "grade": grade,
            "class": klass,
            "class_over_wait_time": self._class_over_wait_time,
            "class_over_countdown": self._class_over_countdown,
            "local_schedule_file": filename,
            "class_over_status": self.class_over_status.isChecked(),
            "api_url": self.api_edit.text().strip(),
            "update_api_url": self.update_api_edit.text().strip(),
            "protector_start_delay": self.protector_start_delay.value(),
            "absolute_path": os.path.isabs(filename),
            "custom_class_over_rule": self.custom_rules,
            "course_colors": self.course_colors,
            "course_default_color": self.course_default_color,
            "use_cloud_source": self.cloud_source_check.isChecked(),
            "hover_hide_enabled": self.hover_hide_check.isChecked(),
            "click_hide_enabled": self.click_hide_check.isChecked(),
        }

    def reset_values(self):
        reply = QMessageBox.warning(
            self,
            "恢复默认",
            "确定要恢复默认设置吗？\n\n当前所有设置将被默认内容覆盖，此操作无法撤销。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        self._init_school = str(DEFAULT_SETTINGS["school"])
        self._init_grade = str(DEFAULT_SETTINGS["grade"])
        self._init_class = str(DEFAULT_SETTINGS["class"])
        if self._list_loaded:
            self._rebuild_all_options()
        else:
            self._load_failed = False
            for combo, val in (
                (self.school_combo, self._init_school),
                (self.grade_combo, self._init_grade),
                (self.class_combo, self._init_class),
            ):
                combo.blockSignals(True)
                combo.setEditable(False)
                combo.clear()
                combo.addItem(val)
                combo.setCurrentIndex(0)
                combo.blockSignals(False)
        self._class_over_wait_time = int(DEFAULT_SETTINGS["class_over_wait_time"])
        self._class_over_countdown = int(DEFAULT_SETTINGS["class_over_countdown"])
        self.file_edit.setText(DEFAULT_SETTINGS["local_schedule_file"])
        self.class_over_status.setChecked(bool(DEFAULT_SETTINGS["class_over_status"]))
        self.api_edit.setText(DEFAULT_SETTINGS["api_url"])
        self.update_api_edit.setText(DEFAULT_SETTINGS["update_api_url"])
        self.protector_start_delay.setValue(int(DEFAULT_SETTINGS["protector_start_delay"]))
        self.course_colors = copy.deepcopy(DEFAULT_COURSE_COLORS)
        self.course_default_color = DEFAULT_COURSE_DEFAULT_COLOR
        self.cloud_source_check.setChecked(bool(DEFAULT_SETTINGS["use_cloud_source"]))
        self.hover_hide_check.setChecked(bool(DEFAULT_SETTINGS["hover_hide_enabled"]))
        self.click_hide_check.setChecked(bool(DEFAULT_SETTINGS["click_hide_enabled"]))
        self.accept()

    def edit_course_colors(self):
        dlg = CourseColorDialog(self.course_colors, self.course_default_color, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            colors, default = dlg.get_values()
            if colors:
                self.course_colors = colors
            self.course_default_color = default

    def edit_schedule(self):
        filename = self.file_edit.text().strip()
        if not filename:
            QMessageBox.warning(self, "编辑本地课表", "请先填写本地课表文件路径。")
            return
        if os.path.isabs(filename):
            schedule_path = filename
        else:
            schedule_path = f"{base_dir}/{filename}"
        schedule_path = os.path.abspath(schedule_path)

        schedule_data = None
        if os.path.exists(schedule_path):
            try:
                schedule_data = load_local_schedule_file(schedule_path)
            except Exception as e:
                QMessageBox.critical(self, "编辑本地课表", f"课表文件解析失败：\n{e}")
                return
        else:
            reply = QMessageBox.question(
                self,
                "编辑本地课表",
                f"课表文件不存在：\n{schedule_path}\n\n是否以空白课表新建？",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if reply != QMessageBox.StandardButton.Yes:
                return
            schedule_data = {}

        editor = ScheduleEditorDialog(schedule_path, schedule_data, self)
        if editor.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            new_data = editor.get_data()
        except ValueError as e:
            QMessageBox.critical(self, "编辑本地课表", str(e))
            return
        try:
            parent_dir = os.path.dirname(schedule_path)
            if parent_dir:
                os.makedirs(parent_dir, exist_ok=True)
            with open(schedule_path, "w", encoding="utf-8") as f:
                json.dump(new_data, f, ensure_ascii=False, indent=4)
        except Exception as e:
            QMessageBox.critical(self, "编辑本地课表", f"课表保存失败：\n{e}")
            return
        QMessageBox.information(
            self, "编辑本地课表", "课表已保存。\n点击设置窗口的“保存”后生效。"
        )

    def edit_trigger_rules(self):
        dlg = TriggerRuleDialog(self.custom_rules, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.custom_rules = dlg.get_rules()

    def edit_whitelist(self):
        dlg = WhitelistEditorDialog(self)
        dlg.exec()


WEEKDAY_NAMES = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
SCHEDULE_TIME_RE = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")


class ScheduleEditorDialog(QDialog):
    def __init__(self, file_path, data, parent=None):
        super().__init__(parent)
        self.setWindowTitle("编辑本地课表")
        self.resize(720, 580)
        self.file_path = file_path
        self.tables = {}

        layout = QVBoxLayout(self)
        path_label = QLabel(f"文件：{file_path}")
        path_label.setWordWrap(True)
        path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(path_label)

        self.tabs = QTabWidget()
        for day_idx in range(1, 8):
            table = QTableWidget(0, 3)
            table.setHorizontalHeaderLabels(["课程名称", "开始时间", "结束时间"])
            table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
            header = table.horizontalHeader()
            assert header is not None
            header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
            courses = []
            if isinstance(data, dict):
                courses = data.get(f"day{day_idx}", []) or []
            for course in courses:
                if not isinstance(course, dict):
                    continue
                self._add_row(
                    table,
                    str(course.get("name", "")),
                    str(course.get("start", "")),
                    str(course.get("end", "")),
                )
            tab_widget = QWidget()
            tab_layout = QVBoxLayout(tab_widget)
            tab_layout.addWidget(table)
            btn_row = QHBoxLayout()
            add_btn = QPushButton("添加课程")
            del_btn = QPushButton("删除选中课程")
            add_btn.clicked.connect(lambda _, t=table: self._add_row(t))
            del_btn.clicked.connect(lambda _, t=table: self._delete_rows(t))
            btn_row.addWidget(add_btn)
            btn_row.addWidget(del_btn)
            btn_row.addStretch()
            tab_layout.addLayout(btn_row)
            self.tabs.addTab(tab_widget, WEEKDAY_NAMES[day_idx - 1])
            self.tables[day_idx] = table
        layout.addWidget(self.tabs)

        bottom_row = QHBoxLayout()
        self.reveal_btn = QPushButton("在文件夹中显示")
        self.reveal_btn.clicked.connect(self.reveal_in_explorer)
        bottom_row.addWidget(self.reveal_btn)
        bottom_row.addStretch()
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        save_btn = buttons.button(QDialogButtonBox.StandardButton.Save)
        cancel_btn = buttons.button(QDialogButtonBox.StandardButton.Cancel)
        assert save_btn is not None
        assert cancel_btn is not None
        save_btn.setText("保存")
        cancel_btn.setText("取消")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        bottom_row.addWidget(buttons)
        layout.addLayout(bottom_row)

    @staticmethod
    def _add_row(table, name="", start="08:00", end="08:45"):
        row = table.rowCount()
        table.insertRow(row)
        table.setItem(row, 0, QTableWidgetItem(name))
        table.setItem(row, 1, QTableWidgetItem(start))
        table.setItem(row, 2, QTableWidgetItem(end))

    @staticmethod
    def _delete_rows(table):
        rows = sorted({idx.row() for idx in table.selectedIndexes()}, reverse=True)
        for row in rows:
            table.removeRow(row)

    def get_data(self):
        result = {}
        for day_idx in range(1, 8):
            table = self.tables[day_idx]
            weekday = WEEKDAY_NAMES[day_idx - 1]
            courses = []
            for row in range(table.rowCount()):
                name_item = table.item(row, 0)
                start_item = table.item(row, 1)
                end_item = table.item(row, 2)
                name = name_item.text().strip() if name_item else ""
                start = start_item.text().strip() if start_item else ""
                end = end_item.text().strip() if end_item else ""
                if not name and not start and not end:
                    continue
                if not name:
                    self.tabs.setCurrentIndex(day_idx - 1)
                    table.setCurrentCell(row, 0)
                    raise ValueError(f"{weekday} 第 {row + 1} 行课程名称为空。")
                try:
                    start_norm = self._normalize_time(start)
                    end_norm = self._normalize_time(end)
                except ValueError as e:
                    self.tabs.setCurrentIndex(day_idx - 1)
                    table.setCurrentCell(row, 1)
                    raise ValueError(
                        f"{weekday} 第 {row + 1} 行时间格式不正确：{e}\n应为 HH:MM（24 小时制）。"
                    )
                courses.append({"name": name, "start": start_norm, "end": end_norm})
            result[f"day{day_idx}"] = courses
        return result

    @staticmethod
    def _normalize_time(value):
        match = SCHEDULE_TIME_RE.match(value)
        if not match:
            raise ValueError(value)
        return f"{int(match.group(1)):02d}:{match.group(2)}"

    def accept(self):
        try:
            self.get_data()
        except ValueError as e:
            QMessageBox.critical(self, "编辑本地课表", str(e))
            return
        super().accept()

    def reveal_in_explorer(self):
        try:
            path = os.path.normpath(self.file_path)
            if os.path.exists(path):
                subprocess.Popen(f'explorer /select,"{path}"')
                return
            parent = os.path.dirname(path)
            if parent and os.path.isdir(parent):
                os.startfile(parent)
            else:
                QMessageBox.warning(
                    self, "在文件夹中显示", f"文件所在文件夹不存在：\n{parent}"
                )
        except Exception as e:
            QMessageBox.critical(self, "在文件夹中显示", f"无法打开文件资源管理器：\n{e}")

TRIGGER_JUMP_END = "end"
TRIGGER_CMD_PREFIX = "cmd:"

WINDOW_TYPES_IN_ORDER = ("two_button_tip", "kill_process", "single_tip")
WINDOW_TYPE_LABELS = {
    "two_button_tip": "两按钮选择窗",
    "kill_process": "进程清理窗",
    "single_tip": "单按钮提示窗",
}

TRIGGER_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")

DEFAULT_RULE_TEMPLATES = [
    {
        "name": "自动下课",
        "countdown_link_schedule": 1,
        "wait_time": 30,
        "trigger_now_course": ["语文","数学","英语","物理","地理","道德与法治","生物","化学","历史","政治","道法","语文晚补","数学晚补","英语晚补","物理晚补"],
        "trigger_next_course": ["课间", "休息", "课间操", "眼操", "午休", "夕检", "社团"],
        "main_window": [
            {
                "two_button_tip": [
                    {
                        "id": "1",
                        "title": [
                            {
                                "text": "$$秒后自动下课",
                                "countdown": 10,
                                "bc": "#ffffff",
                                "tc": "#e53935"
                            }
                        ],
                        "left": [
                            {
                                "text": "现在下课",
                                "bc": "#e53935",
                                "tc": "#ffffff",
                                "cmd": "destroy",
                                "jump_to": "2"
                            }
                        ],
                        "right": [
                            {
                                "text": "拖堂两分钟",
                                "bc": "#1976d2",
                                "tc": "#ffffff",
                                "cmd": "destroy && sleep 120",
                                "popup": True,
                                "popup_times": 3,
                                "jump_to": "2"
                            }
                        ],
                        "cmd": "destroy",
                        "jump_to": "2"
                    }
                ],
                "kill_process": [
                    {
                        "id": "2",
                        "title": [
                            {
                                "text": "正在清理进程",
                                "bc": "#ffffff",
                                "tc": "#222222"
                            }
                        ],
                        "cmd": "destroy",
                        "jump_to": "3"
                    }
                ],
                "single_tip": [
                    {
                        "id": "3",
                        "title": [
                            {
                                "text": "进程清理完毕",
                                "bc": "#ffffff",
                                "tc": "#2e7d32"
                            }
                        ],
                        "button": [
                            {
                                "text": "$$s后自动关闭",
                                "countdown": 3,
                                "bc": "#1976d2",
                                "tc": "#ffffff",
                                "cmd": "destroy",
                                "jump_to": "end"
                            }
                        ],
                        "cmd": "destroy",
                        "jump_to": "end"
                    }
                ]
            }
        ]
    },
    {
        "name": "抢饭提醒",
        "countdown_link_schedule": 1,
        "wait_time": 20,
        "trigger_now_course": ["语文","数学","英语","物理","地理","道德与法治","生物","化学","历史","政治","道法","语文晚补","数学晚补","英语晚补","物理晚补"],
        "trigger_next_course": ["午饭", "午餐", "午餐自由活动", "晚餐"],
        "main_window": [
            {
                "two_button_tip": [
                    {
                        "id": "1",
                        "title": [
                            {
                                "text": "抢饭时间到，请选择一项以避开高峰",
                                "bc": "#ffffff",
                                "tc": "#e53935"
                            }
                        ],
                        "left": [
                            {
                                "text": "现在下课",
                                "bc": "#e53935",
                                "tc": "#ffffff",
                                "cmd": "destroy",
                                "jump_to": "2"
                            }
                        ],
                        "right": [
                            {
                                "text": "拖堂十分钟",
                                "bc": "#2e7d32",
                                "tc": "#ffffff",
                                "cmd": "destroy && sleep 600",
                                "jump_to": "2"
                            }
                        ],
                        "cmd": "destroy",
                        "jump_to": "2"
                    }
                ],
                "kill_process": [
                    {
                        "id": "2",
                        "title": [
                            {
                                "text": "正在清理进程",
                                "bc": "#ffffff",
                                "tc": "#222222"
                            }
                        ],
                        "cmd": "destroy",
                        "jump_to": "3"
                    }
                ],
                "single_tip": [
                    {
                        "id": "3",
                        "title": [
                            {
                                "text": "进程清理完毕",
                                "bc": "#ffffff",
                                "tc": "#2e7d32"
                            }
                        ],
                        "button": [
                            {
                                "text": "$$s后自动关闭",
                                "countdown": 3,
                                "bc": "#1976d2",
                                "tc": "#ffffff",
                                "cmd": "destroy",
                                "jump_to": "end"
                            }
                        ],
                        "cmd": "destroy",
                        "jump_to": "end"
                    }
                ]
            }
        ]
    }
]

def _trigger_first_dict(container, key):
    if isinstance(container, dict):
        value = container.get(key)
        if isinstance(value, list) and value and isinstance(value[0], dict):
            return value[0]
    return {}


def _trigger_cmd_parts(cmd):
    return [p.strip() for p in str(cmd or "").split("&&") if p.strip()]


def _parse_trigger_action(node, default_jump=TRIGGER_JUMP_END):
    node = node if isinstance(node, dict) else {}
    parts = _trigger_cmd_parts(node.get("cmd", ""))
    kind = "none"
    seconds = 60
    command = ""
    system_part = next(
        (p for p in parts if p[: len(TRIGGER_CMD_PREFIX)].lower() == TRIGGER_CMD_PREFIX),
        None,
    )
    if system_part is not None:
        kind = "system"
        command = system_part[len(TRIGGER_CMD_PREFIX):].strip()
    else:
        match = re.search(r"sleep\s+(\d+)", " ".join(parts), re.IGNORECASE)
        if match:
            kind = "sleep"
            seconds = int(match.group(1))
        elif any(p.lower() == "destroy" for p in parts):
            kind = "destroy"
    return {
        "kind": kind,
        "seconds": seconds,
        "command": command,
        "jump_to": str(node.get("jump_to", default_jump) or default_jump),
    }


def _serialize_trigger_action(action):
    kind = action.get("kind", "none")
    if kind == "sleep":
        cmd = f"sleep {int(action.get('seconds', 0) or 0)}"
    elif kind == "system":
        cmd = TRIGGER_CMD_PREFIX + str(action.get("command", "")).strip()
    elif kind == "destroy":
        cmd = "destroy"
    else:
        cmd = ""
    return {
        "cmd": cmd,
        "jump_to": str(action.get("jump_to", TRIGGER_JUMP_END) or TRIGGER_JUMP_END),
    }


def _parse_trigger_button(node, default_jump):
    node = node if isinstance(node, dict) else {}
    raw_times = node.get("popup_times", 1)
    popup_times = int(raw_times) if isinstance(raw_times, (int, float)) else 1
    return {
        "text": str(node.get("text", "")),
        "bc": str(node.get("bc", "#1976d2")),
        "tc": str(node.get("tc", "#ffffff")),
        "popup": bool(node.get("popup", False)),
        "popup_times": max(0, popup_times),
        "action": _parse_trigger_action(node, default_jump),
    }


def _serialize_trigger_button(button):
    out = {
        "text": button.get("text", ""),
        "bc": button.get("bc", "#1976d2"),
        "tc": button.get("tc", "#ffffff"),
    }
    out.update(_serialize_trigger_action(button.get("action", {})))
    if button.get("popup"):
        out["popup"] = True
        out["popup_times"] = max(0, int(button.get("popup_times", 1) or 0))
    return out


# 倒计时与课程表联动模式：0=不联动，1=实色倒计时条，2=半透明倒计时条
COUNTDOWN_LINK_NONE = 0
COUNTDOWN_LINK_SOLID = 1
COUNTDOWN_LINK_OVERLAY = 2
COUNTDOWN_LINK_LABELS = ["不联动", "实色倒计时条", "半透明倒计时条"]


def _trigger_countdown_link_value(value):
    # 兼容旧版布尔值：False->不联动(0)，True->半透明(2)
    if isinstance(value, bool):
        return COUNTDOWN_LINK_OVERLAY if value else COUNTDOWN_LINK_NONE
    try:
        v = int(value)
    except (TypeError, ValueError):
        return COUNTDOWN_LINK_NONE
    if v in (COUNTDOWN_LINK_NONE, COUNTDOWN_LINK_SOLID, COUNTDOWN_LINK_OVERLAY):
        return v
    return COUNTDOWN_LINK_NONE


def _blank_trigger_node(ntype, node_id, jump_target):
    node = {
        "type": ntype,
        "id": str(node_id),
        "title_text": "",
        "title_bc": "#ffffff",
        "title_tc": "#222222",
        "countdown_link_schedule": COUNTDOWN_LINK_NONE,
        "action": {
            "kind": "destroy",
            "seconds": 0,
            "command": "",
            "jump_to": jump_target,
        },
    }
    if ntype == "two_button_tip":
        node["title_text"] = "$$秒后执行提醒"
        node["title_tc"] = "#e53935"
        node["countdown"] = 10
        node["countdown_link_schedule"] = COUNTDOWN_LINK_SOLID
        node["left"] = {
            "text": "立即执行",
            "bc": "#e53935",
            "tc": "#ffffff",
            "popup": False,
            "popup_times": 1,
            "action": {"kind": "destroy", "seconds": 0, "command": "", "jump_to": jump_target},
        }
        node["right"] = {
            "text": "稍后提醒",
            "bc": "#1976d2",
            "tc": "#ffffff",
            "popup": False,
            "popup_times": 3,
            "action": {"kind": "sleep", "seconds": 60, "command": "", "jump_to": jump_target},
        }
    elif ntype == "kill_process":
        node["title_text"] = "正在清理进程"
    else:
        node["title_text"] = "提醒结束"
        node["title_tc"] = "#2e7d32"
        node["countdown_link_schedule"] = COUNTDOWN_LINK_SOLID
        node["btn_countdown"] = 3
        node["button"] = {
            "text": "$$s后自动关闭",
            "bc": "#1976d2",
            "tc": "#ffffff",
            "popup": False,
            "popup_times": 1,
            "action": {"kind": "destroy", "seconds": 0, "command": "", "jump_to": TRIGGER_JUMP_END},
        }
    return node


def _parse_trigger_node(ntype, raw, default_link=COUNTDOWN_LINK_NONE):
    raw = raw if isinstance(raw, dict) else {}
    title = _trigger_first_dict(raw, "title")
    win_jump = str(raw.get("jump_to", TRIGGER_JUMP_END) or TRIGGER_JUMP_END)
    raw_link = raw.get("countdown_link_schedule", default_link)
    node = {
        "type": ntype,
        "id": str(raw.get("id", "")),
        "title_text": str(title.get("text", "")),
        "title_bc": str(title.get("bc", "#ffffff")),
        "title_tc": str(title.get("tc", "#222222")),
        "countdown_link_schedule": _trigger_countdown_link_value(raw_link),
        "action": _parse_trigger_action(raw, win_jump),
    }
    if ntype == "two_button_tip":
        countdown = title.get("countdown")
        node["countdown"] = int(countdown) if isinstance(countdown, (int, float)) else None
        node["left"] = _parse_trigger_button(_trigger_first_dict(raw, "left"), win_jump)
        node["right"] = _parse_trigger_button(_trigger_first_dict(raw, "right"), win_jump)
    elif ntype == "single_tip":
        raw_button = _trigger_first_dict(raw, "button")
        countdown = raw_button.get("countdown")
        node["btn_countdown"] = int(countdown) if isinstance(countdown, (int, float)) else 3
        node["button"] = _parse_trigger_button(raw_button, win_jump)
    return node


def _serialize_trigger_node(node):
    title = {
        "text": node.get("title_text", ""),
        "bc": node.get("title_bc", "#ffffff"),
        "tc": node.get("title_tc", "#222222"),
    }
    ntype = node.get("type")
    out = {
        "id": node.get("id", ""),
        "countdown_link_schedule": _trigger_countdown_link_value(
            node.get("countdown_link_schedule", COUNTDOWN_LINK_NONE)
        ),
    }
    if ntype == "two_button_tip":
        if node.get("countdown") is not None:
            title["countdown"] = int(node["countdown"])
        out["title"] = [title]
        out["left"] = [_serialize_trigger_button(node.get("left", {}))]
        out["right"] = [_serialize_trigger_button(node.get("right", {}))]
        out.update(_serialize_trigger_action(node.get("action", {})))
        return out
    if ntype == "kill_process":
        out["title"] = [title]
        out.update(_serialize_trigger_action(node.get("action", {})))
        return out
    button = _serialize_trigger_button(node.get("button", {}))
    ordered_button = {
        "text": button["text"],
        "countdown": max(1, int(node.get("btn_countdown", 3) or 3)),
        "bc": button["bc"],
        "tc": button["tc"],
        "cmd": button["cmd"],
        "jump_to": button["jump_to"],
    }
    if button.get("popup"):
        ordered_button["popup"] = True
        ordered_button["popup_times"] = button["popup_times"]
    out["title"] = [title]
    out["button"] = [ordered_button]
    out["cmd"] = button["cmd"]
    out["jump_to"] = button["jump_to"]
    return out


def _trigger_course_list(value):
    if not isinstance(value, list):
        return []
    return [str(x).strip() for x in value if str(x).strip()]


def _trigger_safe_wait_time(value):
    try:
        seconds = int(value)
        if seconds >= 0:
            return seconds
    except (TypeError, ValueError):
        pass
    return 30


def parse_trigger_rules(raw):
    rules = []
    if not isinstance(raw, list):
        return rules
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        page = _trigger_first_dict(entry, "main_window")
        rule_link = _trigger_countdown_link_value(entry.get("countdown_link_schedule", COUNTDOWN_LINK_NONE))
        nodes = []
        for ntype in WINDOW_TYPES_IN_ORDER:
            raw_node = _trigger_first_dict(page, ntype)
            if raw_node:
                nodes.append(_parse_trigger_node(ntype, raw_node, default_link=rule_link))
        rules.append({
            "name": str(entry.get("name", "新规则")),
            "enabled": entry.get("enabled", True) is not False,
            "wait_time": _trigger_safe_wait_time(entry.get("wait_time", 30)),
            "now_courses": _trigger_course_list(entry.get("trigger_now_course")),
            "next_courses": _trigger_course_list(entry.get("trigger_next_course")),
            "nodes": nodes,
        })
    return rules


def serialize_trigger_rules(rules):
    result = []
    for rule in rules:
        page = {}
        for node in rule.get("nodes", []):
            page[node["type"]] = [_serialize_trigger_node(node)]
        result.append({
            "name": rule.get("name", ""),
            "enabled": bool(rule.get("enabled", True)),
            "wait_time": _trigger_safe_wait_time(rule.get("wait_time", 30)),
            "trigger_now_course": _trigger_course_list(rule.get("now_courses")),
            "trigger_next_course": _trigger_course_list(rule.get("next_courses")),
            "main_window": [page],
        })
    return result


def _courses_to_text(courses):
    return ",".join(_trigger_course_list(courses))


def _parse_course_text(text):
    parts = re.split(r"[,，、;；\s]+", str(text or ""))
    return [p for p in (x.strip() for x in parts) if p]


def _blank_trigger_rule(name="新规则"):
    return {
        "name": name,
        "enabled": True,
        "wait_time": 30,
        "now_courses": [],
        "next_courses": [],
        "nodes": [_blank_trigger_node("two_button_tip", "1", TRIGGER_JUMP_END)],
    }


class ColorEdit(QWidget):

    def __init__(self, value="#ffffff", parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.edit = QLineEdit(value)
        self.edit.setMaxLength(7)
        self.pick_btn = QPushButton()
        self.pick_btn.setFixedWidth(34)
        self.pick_btn.clicked.connect(self._pick_color)
        self.edit.textChanged.connect(self._update_swatch)
        lay.addWidget(self.edit)
        lay.addWidget(self.pick_btn)
        self._update_swatch()

    def _pick_color(self):
        current = self.edit.text().strip()
        initial = QColor(current) if TRIGGER_COLOR_RE.match(current or "") else QColor("#ffffff")
        color = QColorDialog.getColor(initial, self, "选择颜色")
        if color.isValid():
            self.edit.setText(color.name())

    def _update_swatch(self):
        value = self.edit.text().strip()
        if TRIGGER_COLOR_RE.match(value or "") and QColor(value).isValid():
            bg = value
        else:
            bg = "#eeeeee"
        self.pick_btn.setStyleSheet(
            f"background:{bg};border:1px solid #999999;border-radius:4px;"
        )

    def value(self):
        return self.edit.text().strip()


ACTION_KINDS = (
    ("none", "无动作"),
    ("destroy", "内置：destroy（销毁窗口）"),
    ("sleep", "内置：sleep（等待 N 秒）"),
    ("system", "手写系统命令（保存为 cmd: 前缀）"),
)


class NoWheelSpinBox(QSpinBox):
    def wheelEvent(self, event):
        event.ignore()


class NoWheelComboBox(QComboBox):
    def wheelEvent(self, event):
        view = self.view()
        if view is not None and view.isVisible():
            super().wheelEvent(event)
        else:
            event.ignore()


class LoadCombo(NoWheelComboBox):
    popup_about_to_show = pyqtSignal()

    def showPopup(self):
        self.popup_about_to_show.emit()
        fm = self.fontMetrics()
        max_w = 0
        for i in range(self.count()):
            w = fm.horizontalAdvance(self.itemText(i))
            if w > max_w:
                max_w = w
        view = self.view()
        if view is not None and max_w > 0:
            view.setMinimumWidth(max_w + 28)
        super().showPopup()


class ActionEdit(QWidget):

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)

        self.kind = NoWheelComboBox()
        for kind, label in ACTION_KINDS:
            self.kind.addItem(label, kind)

        self.seconds = NoWheelSpinBox()
        self.seconds.setRange(1, 86400)
        self.seconds.setSuffix(" 秒")

        self.command = QLineEdit()
        self.command.setPlaceholderText("系统 cmd 命令，如 shutdown /s /t 60")

        self.jump = NoWheelComboBox()
        self.jump.setEditable(True)
        self.jump.setMinimumWidth(170)

        lay.addWidget(self.kind)
        lay.addWidget(self.seconds)
        lay.addWidget(self.command, 1)
        lay.addWidget(QLabel("jump_to"))
        lay.addWidget(self.jump)

        self.kind.currentIndexChanged.connect(self._update_visible)
        self._update_visible()

    def _update_visible(self):
        kind = self.kind.currentData()
        self.seconds.setVisible(kind == "sleep")
        self.command.setVisible(kind == "system")

    def set_action(self, action, jump_ids):
        action = action if isinstance(action, dict) else {}
        index = self.kind.findData(action.get("kind", "none"))
        self.kind.setCurrentIndex(max(0, index))
        seconds = int(action.get("seconds", 60) or 60)
        self.seconds.setValue(max(1, seconds))
        self.command.setText(str(action.get("command", "")))
        self.refresh_jumps(
            jump_ids, str(action.get("jump_to", TRIGGER_JUMP_END) or TRIGGER_JUMP_END)
        )
        self._update_visible()

    def refresh_jumps(self, jump_ids, current=None):
        if current is None:
            current = self._jump_value()
        self.jump.blockSignals(True)
        self.jump.clear()
        self.jump.addItem("结束（end）", TRIGGER_JUMP_END)
        for node_id, label in jump_ids:
            self.jump.addItem(f"{node_id} · {label}", node_id)
        index = self.jump.findData(current)
        if index >= 0:
            self.jump.setCurrentIndex(index)
        else:
            self.jump.setEditText(current)
        self.jump.blockSignals(False)

    def _jump_value(self):
        data = self.jump.currentData()
        if data is not None:
            return str(data)
        return self.jump.currentText().strip()

    def get_action(self):
        return {
            "kind": self.kind.currentData(),
            "seconds": self.seconds.value(),
            "command": self.command.text().strip(),
            "jump_to": self._jump_value() or TRIGGER_JUMP_END,
        }


class TriggerRuleDialog(QDialog):

    def __init__(self, raw_rules, parent=None):
        super().__init__(parent)
        self.setWindowTitle("编辑触发器规则")
        self.resize(980, 720)
        self.rules = parse_trigger_rules(raw_rules)
        self._result = None
        self.rule = None
        self.node = None
        self._loading = False
        self._refs = {}
        self._action_edits = []
        self.add_node_btns = {}

        self._build_ui()
        self._refresh_rule_list(0)

    def _build_ui(self):
        root = QVBoxLayout(self)

        hint = QLabel(
            "规则按列表顺序从上到下判断（即优先级，越靠前优先级越高），课程结束时第一条命中的规则弹出它自己的窗口，"
            "每条规则可单独设置触发延迟与触发课程（课程名单留空表示不限课程）。"
            "每个规则包含名称、窗口节点及节点间的跳转逻辑。当前支持三种窗口："
            "两按钮选择窗、进程清理窗、单按钮提示窗（每种每条规则最多一个）。"
            "按钮下的动作在点击按钮时执行；窗口自身的动作在倒计时走完、未操作时收尾执行。"
            "命令可选内置 destroy / sleep N，或手写系统命令（自动保存为 cmd: 前缀）；"
            "jump_to 为下一窗口的 id，选“结束（end）”结束整条流程。"
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color:#555555;")
        root.addWidget(hint)

        body = QHBoxLayout()

        left = QVBoxLayout()
        left.addWidget(QLabel("规则列表（上=优先级高）"))
        self.rule_list = QListWidget()
        self.rule_list.currentItemChanged.connect(self._on_rule_changed)
        left.addWidget(self.rule_list, 1)
        move_row = QHBoxLayout()
        self.move_up_btn = QPushButton("上移")
        self.move_up_btn.setToolTip("提高该规则的触发优先级（更靠前判断）")
        self.move_up_btn.clicked.connect(lambda: self._move_rule(-1))
        self.move_down_btn = QPushButton("下移")
        self.move_down_btn.setToolTip("降低该规则的触发优先级（更靠后判断）")
        self.move_down_btn.clicked.connect(lambda: self._move_rule(1))
        move_row.addWidget(self.move_up_btn)
        move_row.addWidget(self.move_down_btn)
        move_row_widget = QWidget()
        move_row_widget.setLayout(move_row)
        left.addWidget(move_row_widget)
        for text, slot in (
            ("自定义添加", self._add_custom_rule),
            ("加载默认模板", self._show_template_menu),
            ("复制规则", self._copy_rule),
            ("删除规则", self._delete_rule),
        ):
            btn = QPushButton(text)
            btn.clicked.connect(slot)
            left.addWidget(btn)
        left_widget = QWidget()
        left_widget.setLayout(left)
        left_widget.setFixedWidth(210)
        body.addWidget(left_widget)

        right = QVBoxLayout()
        head = QFormLayout()
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("给这条规则起个名字，如：自动下课")
        self.name_edit.textChanged.connect(self._on_name_changed)
        head.addRow("规则名称", self.name_edit)

        self.enabled_check = QCheckBox("启用本规则")
        self.enabled_check.toggled.connect(self._on_enabled_changed)
        head.addRow("规则状态", self.enabled_check)

        self.wait_time_spin = NoWheelSpinBox()
        self.wait_time_spin.setRange(0, 3600)
        self.wait_time_spin.setSuffix(" 秒")
        self.wait_time_spin.setToolTip("课程结束后等待多少秒再弹出本规则的窗口")
        self.wait_time_spin.valueChanged.connect(self._on_rule_fields_changed)
        head.addRow("触发延迟 wait_time", self.wait_time_spin)

        self.now_course_edit = QLineEdit()
        self.now_course_edit.setPlaceholderText("逗号分隔，如：语文,数学,英语；留空表示不限当前课程")
        self.now_course_edit.setToolTip("对应 trigger_now_course：当前节课程名称在此名单内才触发，留空表示任意课程")
        self.now_course_edit.textChanged.connect(self._on_rule_fields_changed)
        head.addRow("触发当前课程", self.now_course_edit)

        self.next_course_edit = QLineEdit()
        self.next_course_edit.setPlaceholderText("逗号分隔，如：课间,午休,午餐；留空表示不限下节课程")
        self.next_course_edit.setToolTip("对应 trigger_next_course：下一节课程名称在此名单内才触发，留空表示任意课程")
        self.next_course_edit.textChanged.connect(self._on_rule_fields_changed)
        head.addRow("触发下节课程", self.next_course_edit)
        right.addLayout(head)

        node_row = QHBoxLayout()
        node_row.addWidget(QLabel("窗口节点"))
        node_row.addStretch()
        for ntype in WINDOW_TYPES_IN_ORDER:
            btn = QPushButton(f"添加{WINDOW_TYPE_LABELS[ntype]}")
            btn.clicked.connect(lambda _, t=ntype: self._add_node(t))
            node_row.addWidget(btn)
            self.add_node_btns[ntype] = btn
        self.del_node_btn = QPushButton("删除选中节点")
        self.del_node_btn.clicked.connect(self._delete_node)
        node_row.addWidget(self.del_node_btn)
        right.addLayout(node_row)

        self.node_list = QListWidget()
        self.node_list.setMaximumHeight(110)
        self.node_list.currentItemChanged.connect(self._on_node_changed)
        right.addWidget(self.node_list)

        self.node_scroll = QScrollArea()
        self.node_scroll.setWidgetResizable(True)
        self.node_scroll.setFrameStyle(0)
        right.addWidget(self.node_scroll, 1)

        right_widget = QWidget()
        right_widget.setLayout(right)
        body.addWidget(right_widget, 1)
        root.addLayout(body, 1)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        save_btn = buttons.button(QDialogButtonBox.StandardButton.Save)
        cancel_btn = buttons.button(QDialogButtonBox.StandardButton.Cancel)
        assert save_btn is not None and cancel_btn is not None
        save_btn.setText("保存")
        cancel_btn.setText("取消")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _refresh_rule_list(self, select_row=0):
        self._loading = True
        self.rule_list.clear()
        for idx, rule in enumerate(self.rules):
            item = QListWidgetItem(self._rule_list_label(idx, rule))
            self._apply_rule_item_color(item, rule)
            self.rule_list.addItem(item)
        if 0 <= select_row < self.rule_list.count():
            self.rule_list.setCurrentRow(select_row)
        self._loading = False
        self._load_current_rule()

    @staticmethod
    def _rule_list_label(idx, rule):
        return f'{idx + 1}. {rule.get("name") or "（未命名规则）"}'

    @staticmethod
    def _apply_rule_item_color(item, rule):
        if rule.get("enabled", True):
            item.setForeground(QColor("#2e7d32"))
        else:
            item.setForeground(QColor("#9e9e9e"))

    def _on_rule_changed(self, current, previous):
        if self._loading:
            return
        self._load_current_rule()

    def _current_rule_index(self):
        row = self.rule_list.currentRow()
        return row if 0 <= row < len(self.rules) else -1

    def _load_current_rule(self):
        self._save_current_node()
        idx = self._current_rule_index()
        self.rule = self.rules[idx] if idx >= 0 else None
        self._loading = True
        self.name_edit.setText(self.rule["name"] if self.rule else "")
        self.enabled_check.blockSignals(True)
        self.enabled_check.setChecked(bool(self.rule.get("enabled", True)) if self.rule else False)
        self.enabled_check.setEnabled(self.rule is not None)
        self.enabled_check.blockSignals(False)
        self.wait_time_spin.setValue(
            int(self.rule.get("wait_time", 30) or 0) if self.rule else 30
        )
        self.now_course_edit.setText(
            _courses_to_text(self.rule.get("now_courses", [])) if self.rule else ""
        )
        self.next_course_edit.setText(
            _courses_to_text(self.rule.get("next_courses", [])) if self.rule else ""
        )
        for edit in (self.wait_time_spin, self.now_course_edit, self.next_course_edit):
            edit.setEnabled(self.rule is not None)
        self._rebuild_node_list(0)
        self._loading = False
        self._update_add_node_buttons()
        self._update_move_buttons()
        self._load_current_node()

    def _on_name_changed(self, text):
        if self._loading or self.rule is None:
            return
        self.rule["name"] = text
        item = self.rule_list.item(self.rule_list.currentRow())
        if item is not None:
            item.setText(self._rule_list_label(self.rule_list.currentRow(), self.rule))

    def _on_enabled_changed(self, checked):
        if self._loading or self.rule is None:
            return
        self.rule["enabled"] = bool(checked)
        item = self.rule_list.item(self.rule_list.currentRow())
        if item is not None:
            self._apply_rule_item_color(item, self.rule)

    def _on_rule_fields_changed(self, *args):
        if self._loading or self.rule is None:
            return
        self.rule["wait_time"] = int(self.wait_time_spin.value())
        self.rule["now_courses"] = _parse_course_text(self.now_course_edit.text())
        self.rule["next_courses"] = _parse_course_text(self.next_course_edit.text())

    def _move_rule(self, delta):
        idx = self._current_rule_index()
        target = idx + delta
        if idx < 0 or not (0 <= target < len(self.rules)):
            return
        self._save_current_node()
        self.rules[idx], self.rules[target] = self.rules[target], self.rules[idx]
        self._refresh_rule_list(target)

    def _update_move_buttons(self):
        idx = self._current_rule_index()
        count = len(self.rules)
        self.move_up_btn.setEnabled(idx > 0)
        self.move_down_btn.setEnabled(0 <= idx < count - 1)

    def _unique_rule_name(self, base):
        used = {r["name"] for r in self.rules}
        if base not in used:
            return base
        for i in range(2, 1000):
            candidate = f"{base} {i}"
            if candidate not in used:
                return candidate
        return base

    def _add_custom_rule(self):
        self._save_current_node()
        rule = _blank_trigger_rule(self._unique_rule_name("新规则"))
        self.rules.append(rule)
        self._refresh_rule_list(len(self.rules) - 1)

    def _show_template_menu(self):
        menu = QMenu(self)
        for template in DEFAULT_RULE_TEMPLATES:
            menu.addAction(template["name"], lambda e=template: self._load_template(e))
        btn = self.sender()
        if isinstance(btn, QPushButton):
            menu.exec(btn.mapToGlobal(btn.rect().bottomLeft()))
        else:
            menu.exec(self.mapToGlobal(self.rect().center()))

    def _load_template(self, template_entry):
        parsed = parse_trigger_rules([copy.deepcopy(template_entry)])
        if not parsed:
            return
        template_rule = parsed[0]
        idx = next(
            (i for i, r in enumerate(self.rules) if r["name"] == template_rule["name"]), -1
        )
        if idx >= 0:
            reply = QMessageBox.question(
                self,
                "加载默认模板",
                f"已存在同名规则“{template_rule['name']}”。\n\n"
                "“是”用模板替换现有规则，“否”另存为副本，“取消”不加载。",
                QMessageBox.StandardButton.Yes
                | QMessageBox.StandardButton.No
                | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel,
            )
            if reply == QMessageBox.StandardButton.Cancel:
                return
            if reply == QMessageBox.StandardButton.Yes:
                self._save_current_node()
                self.rules[idx] = template_rule
                self._refresh_rule_list(idx)
                return
            template_rule["name"] = self._unique_rule_name(template_rule["name"])
        self._save_current_node()
        self.rules.append(template_rule)
        self._refresh_rule_list(len(self.rules) - 1)

    def _copy_rule(self):
        idx = self._current_rule_index()
        if idx < 0:
            return
        self._save_current_node()
        new_rule = copy.deepcopy(self.rules[idx])
        new_rule["name"] = self._unique_rule_name(f'{new_rule["name"]} 副本')
        self.rules.append(new_rule)
        self._refresh_rule_list(len(self.rules) - 1)

    def _delete_rule(self):
        idx = self._current_rule_index()
        if idx < 0:
            return
        reply = QMessageBox.question(
            self,
            "删除规则",
            f"确定删除规则“{self.rules[idx]['name']}”吗？此操作无法撤销。",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        del self.rules[idx]
        self._refs = {}
        self.node = None
        self._refresh_rule_list(min(idx, len(self.rules) - 1))

    def _rebuild_node_list(self, select_row=0):
        self._loading = True
        self.node_list.clear()
        for node in (self.rule["nodes"] if self.rule else []):
            self.node_list.addItem(QListWidgetItem(self._node_label(node)))
        if 0 <= select_row < self.node_list.count():
            self.node_list.setCurrentRow(select_row)
        self._loading = False

    @staticmethod
    def _node_label(node):
        return f'{node.get("id") or "?"}  {WINDOW_TYPE_LABELS[node["type"]]}  {node.get("title_text", "")}'

    def _on_node_changed(self, current, previous):
        if self._loading:
            return
        self._load_current_node()

    def _current_node_index(self):
        row = self.node_list.currentRow()
        nodes = self.rule["nodes"] if self.rule else []
        return row if 0 <= row < len(nodes) else -1

    def _load_current_node(self):
        self._save_current_node()
        idx = self._current_node_index()
        self.node = self.rule["nodes"][idx] if (self.rule is not None and idx >= 0) else None
        self._build_node_form()
        self._update_add_node_buttons()

    def _jump_ids(self):
        result = []
        for node in (self.rule["nodes"] if self.rule else []):
            if self.node is not None and node is self.node and self._refs:
                node_id = self._refs["id"].text().strip()
                title = self._refs["title"].text()
            else:
                node_id = node.get("id", "")
                title = node.get("title_text", "")
            label = WINDOW_TYPE_LABELS[node["type"]]
            if title:
                label = f"{label} {title}"
            result.append((node_id or "?", label))
        return result

    def _add_node(self, ntype):
        if self.rule is None:
            return
        if any(n["type"] == ntype for n in self.rule["nodes"]):
            QMessageBox.information(
                self, "添加窗口", f"每条规则最多包含一个{WINDOW_TYPE_LABELS[ntype]}。"
            )
            return
        used_ids = {n["id"] for n in self.rule["nodes"]}
        node_id = next(str(i) for i in range(1, 1000) if str(i) not in used_ids)
        if ntype == "two_button_tip":
            following = next(
                (n["id"] for n in self.rule["nodes"]
                 if n["type"] in ("kill_process", "single_tip")),
                TRIGGER_JUMP_END,
            )
            jump_target = following
        elif ntype == "kill_process":
            jump_target = next(
                (n["id"] for n in self.rule["nodes"] if n["type"] == "single_tip"),
                TRIGGER_JUMP_END,
            )
        else:
            jump_target = TRIGGER_JUMP_END
        self._save_current_node()
        node = _blank_trigger_node(ntype, node_id, jump_target)
        self.rule["nodes"].append(node)
        self._rebuild_node_list(len(self.rule["nodes"]) - 1)
        self._load_current_node()

    def _delete_node(self):
        idx = self._current_node_index()
        if idx < 0 or self.rule is None:
            return
        reply = QMessageBox.question(
            self,
            "删除窗口节点",
            f"确定删除节点“{self._node_label(self.rule['nodes'][idx])}”吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
        self._refs = {}
        self.node = None
        del self.rule["nodes"][idx]
        self._rebuild_node_list(min(idx, len(self.rule["nodes"]) - 1))
        self._load_current_node()

    def _update_add_node_buttons(self):
        present = {n["type"] for n in self.rule["nodes"]} if self.rule else set()
        for ntype, btn in self.add_node_btns.items():
            btn.setEnabled(self.rule is not None and ntype not in present)
        self.del_node_btn.setEnabled(self.node is not None)

    def _sync_node_header(self, *args):
        if self.node is None or not self._refs:
            return
        item = self.node_list.item(self.node_list.currentRow())
        if item is not None:
            node_id = self._refs["id"].text().strip() or "?"
            item.setText(
                f'{node_id}  {WINDOW_TYPE_LABELS[self.node["type"]]}  {self._refs["title"].text()}'
            )
        jump_ids = self._jump_ids()
        for edit in self._action_edits:
            edit.refresh_jumps(jump_ids)

    def _set_scroll_widget(self, widget):
        old = self.node_scroll.takeWidget()
        if old is not None:
            old.deleteLater()
        self.node_scroll.setWidget(widget)

    def _build_button_group(self, title, button_model, jump_ids):
        group = QGroupBox(title)
        form = QFormLayout(group)
        text_edit = QLineEdit(button_model.get("text", ""))
        bc_edit = ColorEdit(button_model.get("bc", "#1976d2"))
        tc_edit = ColorEdit(button_model.get("tc", "#ffffff"))
        form.addRow("文字", text_edit)
        form.addRow("背景色", bc_edit)
        form.addRow("文字色", tc_edit)
        ref = {"text": text_edit, "bc": bc_edit, "tc": tc_edit}
        row = QHBoxLayout()
        popup_chk = QCheckBox("等待结束后重新弹出本窗口")
        popup_times = NoWheelSpinBox()
        popup_times.setRange(0, 99)
        popup_times.setSuffix(" 次")
        popup_times.setSpecialValueText("无限次")
        times_val = button_model.get("popup_times", 3)
        popup_times.setValue(int(times_val if times_val is not None else 3))
        popup_chk.setChecked(bool(button_model.get("popup", False)))
        popup_times.setEnabled(popup_chk.isChecked())
        popup_chk.toggled.connect(popup_times.setEnabled)
        row.addWidget(popup_chk)
        row.addWidget(popup_times)
        row.addWidget(QLabel("（0=无限重弹）"))
        row.addStretch()
        row_widget = QWidget()
        row_widget.setLayout(row)
        form.addRow("重弹设置", row_widget)
        ref["popup"] = popup_chk
        ref["popup_times"] = popup_times

        action_edit = ActionEdit()
        action_edit.set_action(button_model.get("action", {}), jump_ids)
        form.addRow("点击按钮执行", action_edit)
        self._action_edits.append(action_edit)
        ref["action"] = action_edit
        return group, ref

    def _build_window_action_group(self, title, node, jump_ids):
        group = QGroupBox(title)
        lay = QVBoxLayout(group)
        action_edit = ActionEdit()
        action_edit.set_action(node.get("action", {}), jump_ids)
        lay.addWidget(action_edit)
        self._action_edits.append(action_edit)
        return group, action_edit

    def _build_node_form(self):
        widget = QWidget()
        form = QFormLayout(widget)
        refs = {}
        self._action_edits = []
        node = self.node
        jump_ids = self._jump_ids()

        if node is None:
            form.addRow(
                QLabel("左侧选择一条规则，然后通过上方按钮添加窗口节点（三种窗口每种最多一个）。")
            )
            self._set_scroll_widget(widget)
            self._refs = refs
            return

        ntype = node["type"]

        id_edit = QLineEdit(node.get("id", ""))
        id_edit.setMaxLength(20)
        type_lab = QLabel(WINDOW_TYPE_LABELS[ntype])
        title_edit = QLineEdit(node.get("title_text", ""))
        title_edit.setToolTip("支持 $$ 占位符，显示时替换为倒计时秒数")
        bc_edit = ColorEdit(node.get("title_bc", "#ffffff"))
        tc_edit = ColorEdit(node.get("title_tc", "#222222"))
        form.addRow("节点 id", id_edit)
        form.addRow("窗口类型", type_lab)
        form.addRow("标题文字", title_edit)
        form.addRow("标题背景色", bc_edit)
        form.addRow("标题文字色", tc_edit)
        refs.update(id=id_edit, title=title_edit, bc=bc_edit, tc=tc_edit)

        link_combo = NoWheelComboBox()
        link_combo.addItems(COUNTDOWN_LINK_LABELS)
        link_combo.setToolTip(
            "本节点倒计时在主进度条上的显示方式：不联动=正常课程表不画条；"
            "实色倒计时条=只画倒计时条；半透明倒计时条=课程表上叠加半透明条。"
            "仅对带倒计时的窗口（双按钮/单按钮提示）生效。"
        )
        link_combo.blockSignals(True)
        link_combo.setCurrentIndex(
            _trigger_countdown_link_value(node.get("countdown_link_schedule", COUNTDOWN_LINK_NONE))
        )
        link_combo.blockSignals(False)
        link_combo.currentIndexChanged.connect(self._on_node_link_changed)
        form.addRow("倒计时显示方式", link_combo)
        refs["countdown_link"] = link_combo

        if ntype == "two_button_tip":
            cd_row = QHBoxLayout()
            countdown_chk = QCheckBox("启用倒计时")
            countdown_spin = NoWheelSpinBox()
            countdown_spin.setRange(1, 86400)
            countdown_spin.setSuffix(" 秒")
            has_countdown = node.get("countdown") is not None
            countdown_chk.setChecked(has_countdown)
            countdown_spin.setValue(int(node.get("countdown") or 10))
            countdown_spin.setEnabled(has_countdown)
            countdown_chk.toggled.connect(countdown_spin.setEnabled)
            cd_row.addWidget(countdown_chk)
            cd_row.addWidget(countdown_spin)
            cd_row.addStretch()
            cd_widget = QWidget()
            cd_widget.setLayout(cd_row)
            form.addRow("自动倒计时", cd_widget)
            refs["countdown_chk"] = countdown_chk
            refs["countdown_spin"] = countdown_spin

            left_group, left_ref = self._build_button_group(
                "左按钮", node.get("left", {}), jump_ids
            )
            right_group, right_ref = self._build_button_group(
                "右按钮", node.get("right", {}), jump_ids
            )
            form.addRow(left_group)
            form.addRow(right_group)
            refs["left"] = left_ref
            refs["right"] = right_ref

            window_group, window_action = self._build_window_action_group(
                "窗口收尾动作（倒计时归零、没有点击按钮时执行）", node, jump_ids
            )
            form.addRow(window_group)
            refs["window_action"] = window_action

        elif ntype == "kill_process":
            window_group, window_action = self._build_window_action_group(
                "窗口收尾动作（进程清理完成后执行）", node, jump_ids
            )
            form.addRow(window_group)
            refs["window_action"] = window_action

        else:  # single_tip
            btn_cd_row = QHBoxLayout()
            btn_cd_row.addWidget(QLabel("按钮倒计时"))
            btn_countdown = NoWheelSpinBox()
            btn_countdown.setRange(1, 86400)
            btn_countdown.setSuffix(" 秒")
            btn_countdown.setValue(int(node.get("btn_countdown", 3) or 3))
            btn_cd_row.addWidget(btn_countdown)
            btn_cd_row.addStretch()
            btn_cd_widget = QWidget()
            btn_cd_widget.setLayout(btn_cd_row)
            form.addRow(btn_cd_widget)
            refs["btn_countdown"] = btn_countdown

            button_group, button_ref = self._build_button_group(
                "唯一按钮（点击与倒计时归零执行同一动作）",
                node.get("button", {}), jump_ids,
            )
            form.addRow(button_group)
            refs["button"] = button_ref

        form.addRow(QLabel("提示：标题/按钮文字中的 $$ 会在显示时替换为剩余秒数。"))

        self._set_scroll_widget(widget)
        self._refs = refs
        id_edit.textChanged.connect(self._sync_node_header)
        title_edit.textChanged.connect(self._sync_node_header)

    def _on_node_link_changed(self, index):
        if self.node is None:
            return
        self.node["countdown_link_schedule"] = _trigger_countdown_link_value(index)

    def _save_current_node(self):
        if self.node is None or not self._refs:
            return
        refs = self._refs
        node = self.node
        node["id"] = refs["id"].text().strip()
        node["title_text"] = refs["title"].text()
        node["title_bc"] = refs["bc"].value()
        node["title_tc"] = refs["tc"].value()
        node["countdown_link_schedule"] = _trigger_countdown_link_value(
            refs["countdown_link"].currentIndex()
        )
        ntype = node["type"]
        if ntype == "two_button_tip":
            node["countdown"] = (
                refs["countdown_spin"].value()
                if refs["countdown_chk"].isChecked()
                else None
            )
            for key in ("left", "right"):
                r = refs[key]
                button = node[key]
                button["text"] = r["text"].text()
                button["bc"] = r["bc"].value()
                button["tc"] = r["tc"].value()
                button["popup"] = r["popup"].isChecked()
                button["popup_times"] = r["popup_times"].value()
                button["action"] = r["action"].get_action()
            node["action"] = refs["window_action"].get_action()
        elif ntype == "kill_process":
            node["action"] = refs["window_action"].get_action()
        else:  # single_tip
            node["btn_countdown"] = refs["btn_countdown"].value()
            r = refs["button"]
            button = node["button"]
            button["text"] = r["text"].text()
            button["bc"] = r["bc"].value()
            button["tc"] = r["tc"].value()
            button["popup"] = r["popup"].isChecked()
            button["popup_times"] = r["popup_times"].value()
            button["action"] = r["action"].get_action()

    def _select_rule_node(self, rule_idx, node_idx=None):
        self._refresh_rule_list(rule_idx)
        if node_idx is not None:
            self._loading = True
            self.node_list.setCurrentRow(node_idx)
            self._loading = False
            self._load_current_node()

    @staticmethod
    def _check_color(value, where):
        if not TRIGGER_COLOR_RE.match(value or "") or not QColor(value).isValid():
            raise ValueError(f"{where}的颜色值无效：{value}（应为 #rgb 或 #rrggbb）")

    def _iter_node_actions(self, node):
        yield "窗口收尾动作", node.get("action", {})
        if node["type"] == "two_button_tip":
            yield "左按钮", node["left"]["action"]
            yield "右按钮", node["right"]["action"]
        elif node["type"] == "single_tip":
            yield "按钮", node["button"]["action"]

    def _collect_rules(self):
        self._save_current_node()
        names_seen = set()
        for rule_idx, rule in enumerate(self.rules):
            name = rule.get("name", "").strip()
            rule_label = f"第 {rule_idx + 1} 条规则"
            if not name:
                self._select_rule_node(rule_idx)
                raise ValueError(f"{rule_label}的名称为空，请填写规则名称。")
            if name in names_seen:
                self._select_rule_node(rule_idx)
                raise ValueError(f"规则名称重复：{name}")
            names_seen.add(name)
            rule["name"] = name

            ids_seen = set()
            for node_idx, node in enumerate(rule.get("nodes", [])):
                node["id"] = node.get("id", "").strip()
                where = f"规则“{name}”的节点“{node['id'] or node_idx + 1}”"
                if not node["id"]:
                    self._select_rule_node(rule_idx, node_idx)
                    raise ValueError(f"规则“{name}”中存在没有 id 的窗口节点。")
                if node["id"] in ids_seen:
                    self._select_rule_node(rule_idx, node_idx)
                    raise ValueError(f"规则“{name}”中窗口 id 重复：{node['id']}")
                ids_seen.add(node["id"])

                self._check_color(node.get("title_bc", ""), f"{where}标题背景色")
                self._check_color(node.get("title_tc", ""), f"{where}标题文字色")

                if node["type"] == "two_button_tip":
                    for side, button in (("左按钮", node["left"]), ("右按钮", node["right"])):
                        if not button.get("text"):
                            self._select_rule_node(rule_idx, node_idx)
                            raise ValueError(f"{where}{side}文字不能为空。")
                        self._check_color(button.get("bc", ""), f"{where}{side}背景色")
                        self._check_color(button.get("tc", ""), f"{where}{side}文字色")
                elif node["type"] == "single_tip":
                    button = node["button"]
                    if not button.get("text"):
                        self._select_rule_node(rule_idx, node_idx)
                        raise ValueError(f"{where}按钮文字不能为空。")
                    self._check_color(button.get("bc", ""), f"{where}按钮背景色")
                    self._check_color(button.get("tc", ""), f"{where}按钮文字色")

            valid_jumps = ids_seen | {TRIGGER_JUMP_END}
            for node_idx, node in enumerate(rule.get("nodes", [])):
                for action_name, action in self._iter_node_actions(node):
                    kind = action.get("kind", "none")
                    if kind == "system" and not action.get("command"):
                        self._select_rule_node(rule_idx, node_idx)
                        raise ValueError(
                            f"规则“{name}”节点“{node['id']}”的{action_name}"
                            "选择了手写系统命令，但命令内容为空。"
                        )
                    jump_to = str(action.get("jump_to", TRIGGER_JUMP_END) or TRIGGER_JUMP_END)
                    if jump_to not in valid_jumps:
                        self._select_rule_node(rule_idx, node_idx)
                        raise ValueError(
                            f"规则“{name}”节点“{node['id']}”的{action_name}"
                            f"跳转目标不存在：{jump_to}（请选择已有节点 id 或 end）。"
                        )
        self._result = serialize_trigger_rules(self.rules)

    def accept(self):
        try:
            self._collect_rules()
        except ValueError as e:
            QMessageBox.critical(self, "编辑触发器规则", str(e))
            return
        super().accept()

    def get_rules(self):
        if self._result is None:
            return serialize_trigger_rules(self.rules)
        return self._result


class ScheduleDisplay(QWidget):
    def __init__(self):
        super().__init__()
        app = QApplication.instance()
        assert isinstance(app, QApplication)
        screen = app.primaryScreen()
        assert isinstance(screen, QScreen)
        geo = screen.geometry()
        self.screen_w = geo.width()
        self.screen_h = geo.height()
        self.win_w = int(self.screen_w * 0.9)
        self.win_h = 50
        self.corner_radius = 12
        print(f"Screen size: {self.screen_w}x{self.screen_h}, Window size: {self.win_w}x{self.win_h}")
        self.move_step = 6
        self.is_onclick_event_run = False
        self.mode = "normal"
        # self.key_delay = 0.01
        # self.last_key_time = 0
        self.window_x = (self.screen_w - self.win_w) // 2
        self.window_y = 0

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setGeometry(self.window_x, self.window_y, self.win_w, self.win_h)

        self.win_title = "课表进度条"
        self.setWindowTitle(self.win_title)

        self.win_id_dec = int(self.winId())
        self.win_id_hex = hex(self.win_id_dec)
        print(self.win_id_hex)
        self._setup_windows_layered()

        self._keys_pressed = set()
        self._need_refresh = False
        self._drag_mx = 0
        self._drag_my = 0

        threading.Thread(target=self.top_daemon, daemon=True).start()
        threading.Thread(target=self.minimize_restart_daemon, daemon=True).start()
        self.need_hide = False
        self.need_show = False
        self.need_change_opacity = False
        self.target_opacity = 1.0
        self.now_opacity = 1.0
        self.click_to_hide = False
        self.teaching = False
        self.gradient_count = 0
        self.gradient_hide_stuck = False
        self.after_second_click_running = False
        self.hiding = False
        self.fetching_schedule = False
        self._hover_hide_inside_since = None
        self._hover_hide_outside_since = None
        listener = Listener(on_click=self.on_click)
        listener.start()
        self.dragging = False
        self._drag_press_time = 0.0
        self._settings_open = False
        self._popup_open = False
        self._popup_timer = QTimer(self)
        self._popup_timer.timeout.connect(self._check_popup)
        self._popup_timer.start(200)
        self.countdown_lock = False
        self._last_anim_ts = time.monotonic()
        self._render_cache = {}
        self._last_render_sig = None
        self._opacity_from = None
        self._opacity_from_ts = 0.0
        self.countdown_total = 0
        self.countdown_start_ts = 0.0
        self.countdown_restore_pending = False
        # Ctrl 按住时：悬停不渐变隐藏、单击不隐藏（由 _tick 每帧刷新）
        self.ctrl_pressed = False

        try:
            self.api_url = settings["api_url"]
        except Exception as e:
            self.api_url = "https://test.m-code.top/api/class-schedule/"
        try:
            if settings["absolute_path"]:
                if os.path.exists(settings["local_schedule_file"]):
                    self.local_schedule = load_local_schedule_file(settings["local_schedule_file"])
                else:
                    self.local_schedule = {"day1": [{"name":"暂无课程","start":"00:00","end":"23:59"}], "day2": [{"name":"暂无课程","start":"00:00","end":"23:59"}], "day3": [{"name":"暂无课程","start":"00:00","end":"23:59"}], "day4": [{"name":"暂无课程","start":"00:00","end":"23:59"}], "day5": [{"name":"暂无课程","start":"00:00","end":"23:59"}], "day6": [{"name":"暂无课程","start":"00:00","end":"23:59"}], "day7": [{"name":"暂无课程","start":"00:00","end":"23:59"}]}
            else:
                if os.path.exists(f"{base_dir}/{settings['local_schedule_file']}"):
                    self.local_schedule = load_local_schedule_file(f"{base_dir}/{settings['local_schedule_file']}")
                else:
                    self.local_schedule = {"day1": [{"name":"暂无课程","start":"00:00","end":"23:59"}], "day2": [{"name":"暂无课程","start":"00:00","end":"23:59"}], "day3": [{"name":"暂无课程","start":"00:00","end":"23:59"}], "day4": [{"name":"暂无课程","start":"00:00","end":"23:59"}], "day5": [{"name":"暂无课程","start":"00:00","end":"23:59"}], "day6": [{"name":"暂无课程","start":"00:00","end":"23:59"}], "day7": [{"name":"暂无课程","start":"00:00","end":"23:59"}]}
        except Exception as e:
            print(e)
            self.local_schedule = {"day1": [{"name":"暂无课程","start":"00:00","end":"23:59"}], "day2": [{"name":"暂无课程","start":"00:00","end":"23:59"}], "day3": [{"name":"暂无课程","start":"00:00","end":"23:59"}], "day4": [{"name":"暂无课程","start":"00:00","end":"23:59"}], "day5": [{"name":"暂无课程","start":"00:00","end":"23:59"}], "day6": [{"name":"暂无课程","start":"00:00","end":"23:59"}], "day7": [{"name":"暂无课程","start":"00:00","end":"23:59"}]}
        self.course_colors, self.default_color = load_course_colors(settings)
        self.schedule_data = None
        self.data_source = "本地"
        self.is_single_week = False
        try:
            self.run_wait_time = settings["class_over_wait_time"]
        except Exception as e:
            self.run_wait_time = 30
        self.class_over_running = False
        self.cloud_enabled = bool(settings.get("use_cloud_source", True))
        self.hover_hide_enabled = bool(settings.get("hover_hide_enabled", True))
        self.click_hide_enabled = bool(settings.get("click_hide_enabled", True))
        self.countdown_link_schedule = COUNTDOWN_LINK_NONE
        self.use_local_schedule()
        self.running = True
        if self.cloud_enabled:
            threading.Thread(target=self.auto_fetch_schedule, daemon=True).start()
        threading.Thread(target=self.keep_protect_process, daemon=True).start()
        threading.Thread(target=self.background_listener, daemon=True).start()
        threading.Thread(target=self.countdown_pipe_server, daemon=True).start()
        self.update_thread = threading.Thread(target=self.update_loop, daemon=True)
        self.update_thread.start()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(200)

        self.tray_icon = None
        self.tray_menu = None
        self._init_tray_icon()

        self.update()

    def _setup_windows_layered(self):
        if sys.platform != "win32":
            return
        try:
            user32_l = ctypes.windll.user32
            GWL_EXSTYLE = -20
            WS_EX_TOOLWINDOW = 0x80
            WS_EX_APPWINDOW = 0x4000
            style = user32_l.GetWindowLongPtrW(self.win_id_dec, GWL_EXSTYLE)
            style |= WS_EX_TOOLWINDOW
            style &= ~WS_EX_APPWINDOW
            user32_l.SetWindowLongPtrW(self.win_id_dec, GWL_EXSTYLE, style)
        except Exception:
            pass

    def auto_fetch_schedule(self):
        self.fetching_schedule = True
        while self.running and self.cloud_enabled:
            retry_max = 3
            retry_count = 0
            success = False
            while retry_count < retry_max and not success and self.running and self.cloud_enabled:
                qs = f"school={quote(str(current_school))}&grade={current_grade}&class={current_class}"
                try:
                    res = requests.get(self.api_url + "?" + qs, timeout=10, verify=True)
                    if res.status_code == 200:
                        d = res.json()
                        if d.get("status") == "success":
                            self.is_single_week = d.get("is_single_week", False)
                            lst = []
                            for i in d["data"]["courses"]:
                                lst.append({"name": i["course_name"], "start": i["start_time"][:5], "end": i["end_time"][:5]})
                            self.schedule_data = lst
                            self.data_source = "网络"
                            success = True
                            break
                except:
                    try:
                        res = requests.get(self.api_url + "?" + qs, timeout=10, verify=False)
                        if res.status_code == 200:
                            d = res.json()
                            if d.get("status") == "success":
                                self.is_single_week = d.get("is_single_week", False)
                                lst = []
                                for i in d["data"]["courses"]:
                                    lst.append({"name": i["course_name"], "start": i["start_time"][:5], "end": i["end_time"][:5]})
                                self.schedule_data = lst
                                self.data_source = "网络"
                                success = True
                                break
                    except:
                        retry_count += 1
                time.sleep(1)
            if success:
                self.fetching_schedule = False
                break
            time.sleep(30)
        self.fetching_schedule = False

    def minimize_restart_daemon(self):
        while True:
            time.sleep(2)
            if self._settings_open:
                continue
            if self.is_window_minimized():
                try:
                    ctypes.windll.user32.ShowWindow(self.win_id_dec, 9)
                    ctypes.windll.user32.SetForegroundWindow(self.win_id_dec)
                except:
                    continue
            if not is_mouse_down() and not user32.GetForegroundWindow() == self.win_id_dec and not self._is_fading_or_hidden():
                ctypes.windll.user32.SetForegroundWindow(self.win_id_dec)

    def is_window_minimized(self):
        try:
            return ctypes.windll.user32.IsIconic(self.win_id_dec) != 0
        except:
            return False

    def _check_popup(self):
        app = QApplication.instance()
        if not isinstance(app, QApplication):
            self._popup_open = False
            return
        popup = app.activePopupWidget() is not None
        tooltip = False
        for w in app.topLevelWidgets():
            if w.isVisible() and w.windowType() == Qt.WindowType.ToolTip:
                tooltip = True
                break
        self._popup_open = popup or tooltip

    def _topmost_process_windows(self):
        pid = kernel32.GetCurrentProcessId()
        hwnds = []

        def _enum_cb(hwnd, lparam):
            try:
                wpid = wintypes.DWORD()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(wpid))
                if wpid.value == pid and user32.IsWindowVisible(hwnd):
                    hwnds.append(hwnd)
            except Exception:
                pass
            return True

        user32.EnumWindows(WNDENUMPROC(_enum_cb), 0)
        for hwnd in hwnds:
            try:
                user32.SetWindowPos(
                    hwnd,
                    -1,  # HWND_TOPMOST
                    0, 0, 0, 0,
                    0x0001 | 0x0002 | 0x0010  # SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE
                )
            except Exception:
                pass

    def top_daemon(self):
        time.sleep(1.5)
        while True:
            try:
                if self._popup_open or self._is_fading_or_hidden():
                    time.sleep(2)
                    continue
                if not self.dragging:
                    HWND_TOPMOST = -1
                    SWP_NOSIZE   = 0x0001
                    SWP_NOMOVE   = 0x0002
                    SWP_NOACTIVATE = 0x0010
                    if self._settings_open:
                        self._topmost_process_windows()
                    else:
                        user32.SetWindowPos(
                            self.win_id_dec,
                            HWND_TOPMOST,
                            0, 0, 0, 0,
                            SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE   # = 0x0013
                        )
            except Exception:
                pass
            time.sleep(2)

    def get_local_week_state(self):
        week_num = datetime.now().isocalendar()[1]
        return (week_num - 1) % 2 == 1

    def move_window(self, x, y, mx, my):
        target_x = x - mx
        target_y = y - my

        if target_x < 0:
            self.window_x = 0
        elif target_x > self.screen_w - self.win_w:
            self.window_x = self.screen_w - self.win_w
        else:
            self.window_x = target_x

        if target_y < 0:
            self.window_y = 0
        elif target_y > self.screen_h - self.win_h:
            self.window_y = self.screen_h - self.win_h
        else:
            self.window_y = target_y

        self.move(self.window_x, self.window_y)

    def use_local_schedule(self):
        wd = datetime.now().isoweekday()
        day_val = self.local_schedule.get(f"day{wd}")
        if not isinstance(day_val, list):
            day_val = self.local_schedule.get("day1", [])
        if isinstance(day_val, dict):
            day_val = day_val.get("courses", [])
        if not isinstance(day_val, list):
            day_val = []
        self.schedule_data = day_val
        self.data_source = "本地备用"
        self.is_single_week = self.get_local_week_state()

    @staticmethod
    def _is_valid_schedule(data):
        if not isinstance(data, list) or not data:
            return False
        for c in data:
            if not isinstance(c, dict):
                return False
            if "name" not in c or "start" not in c or "end" not in c:
                return False
        return True

    def _draw_schedule_data(self):
        if self._is_valid_schedule(self.schedule_data):
            return self.schedule_data
        return DEFAULT_EMPTY_SCHEDULE

    def _is_fading_or_hidden(self):
        return (
            self.hiding
            or self.need_hide
            or (self.target_opacity <= 0.01 and self.now_opacity > 0.01)
        )

    def time_to_minutes(self, s):
        try:
            h, m = map(int, s.split(":"))
            return h * 60 + m
        except:
            return 0

    def get_course_color(self, n):
        cl = n
        for p in ["第1节 ", "第2节 ", "第3节 ", "第4节 ", "第5节 ", "第6节 ", "第7节 ", "第8节 "]:
            cl = cl.replace(p, "")
        for k, v in self.course_colors.items():
            if k in cl or cl in k:
                return v
        return self.default_color

    def parse_course_name(self, n):
        if "/" not in n:
            return n
        m = re.match(r"^(.+?)\((单|双)\)/(.+?)\((单|双)\)$", n)
        if m:
            n1, t1, n2, t2 = m.groups()
            if self.is_single_week:
                return n1 if t1 == "单" else n2
            else:
                return n1 if t1 == "双" else n2
        return n

    def is_dark_color(self, c):
        r, g, b = c
        return (r * 299 + g * 587 + b * 114) / 1000 < 128

    def render_mixed_cached(self, text, size, color, max_width=None):
        if not text:
            return None
        key = (text, int(size), tuple(color), max_width)
        cache = self._render_cache
        if key in cache:
            return cache[key]
        result = render_mixed(text, size, color, max_width)
        if len(cache) >= 512:
            oldest = next(iter(cache))
            del cache[oldest]
        cache[key] = result
        return result

    def _current_course_name(self):
        if self.mode == "countdown":
            return ""
        if self.mode == "simple":
            cur = getattr(self, "simple_course", None)
            if cur is None:
                return "暂无课程"
            return self.parse_course_name(cur["name"])
        data = self.schedule_data
        if not data:
            return ""
        now = dt_now
        cur_min = now.hour * 60 + now.minute
        for c in data:
            s = self.time_to_minutes(c["start"])
            e = self.time_to_minutes(c["end"])
            if s <= cur_min < e:
                return self.parse_course_name(c["name"])
        return ""

    def _current_progress(self):
        if self.mode == "simple":
            data = self.schedule_data
            if not data:
                return 0.0
            now = dt_now
            now_seconds = now.hour * 3600 + now.minute * 60 + now.second
            for course in data:
                start = self.time_to_minutes(course["start"]) * 60
                end = self.time_to_minutes(course["end"]) * 60
                if start <= now_seconds < end:
                    dur = max(1, end - start)
                    return max(0.0, min(1.0, (now_seconds - start) / dur))
            return 0.0
        if self.countdown_lock or self.mode == "countdown":
            total = max(1, int(self.countdown_total or 0))
            remaining = max(0.0, total - (time.monotonic() - self.countdown_start_ts))
            return remaining / total
        data = self.schedule_data
        if not data:
            return 0.0
        st = [self.time_to_minutes(c["start"]) for c in data]
        ed = [self.time_to_minutes(c["end"]) for c in data]
        mn_s = min(st)
        mx_e = max(ed)
        total = max(1, mx_e - mn_s)
        now = dt_now
        cur = now.hour * 60 + now.minute
        if cur < mn_s:
            return 0.0
        if cur > mx_e:
            return 1.0
        return (cur - mn_s) / total

    def _render_signature(self):
        prog = self._current_progress()
        if self.mode == "simple":
            return (
                self.mode,
                self._current_course_name(),
                round(prog, 4),
                int(dt_now.timestamp()),
                round(self.now_opacity, 2),
                self.hiding,
                self.click_to_hide,
                self.window_x,
                self.window_y,
            )
        return (
            self.mode,
            self._current_course_name(),
            round(prog, 3),
            dt_now.strftime("%H:%M"),
            round(self.now_opacity, 2),
            self.hiding,
            self.click_to_hide,
            self.window_x,
            self.window_y,
        )

    def draw_schedule(self, painter):
        painter.fillRect(0, 0, self.win_w, self.win_h, QColor(236, 240, 241, 255))
        data = self._draw_schedule_data()
        assert data is not None
        info_w = 150
        ax = info_w + 5
        aw = self.win_w - ax - 5
        ah = self.win_h - 10
        ay = 5
        now = datetime.now()
        dt = now.strftime("%m/%d")
        wk = ["", "周一", "周二", "周三", "周四", "周五", "周六", "周日"][now.isoweekday()]
        tm = dt_now.strftime("%H:%M")
        txt = f"{dt} {wk} {tm}"
        ts = self.render_mixed_cached(txt, 18, (44, 62, 80))
        if ts is None:
            ts = None
        if ts is not None:
            painter.drawPixmap(7, (self.win_h - ts.height()) // 2, ts)
        st = [self.time_to_minutes(c["start"]) for c in data]
        ed = [self.time_to_minutes(c["end"]) for c in data]
        mn_s = min(st)
        mx_e = max(ed)
        total = mx_e - mn_s
        if total <= 0:
            total = 1
        drawn_items = []
        for cur in data:
            s = self.time_to_minutes(cur["start"])
            e = self.time_to_minutes(cur["end"])
            x1 = ax + (s - mn_s) / total * aw
            x2 = ax + (e - mn_s) / total * aw
            if x2 - x1 < 2:
                x2 = x1 + 2
            name = self.parse_course_name(cur["name"])
            col = self.get_course_color(name)
            painter.fillRect(int(x1), int(ay), int(x2 - x1), int(ah), QColor(col[0], col[1], col[2]))
            tc = (255,255,255) if self.is_dark_color(col) else (44,62,80)
            item_texts = []
            if x2 - x1 > 30 and name != "晨检晨读":
                max_w = int(x2 - x1 - 4)
                t = self.render_mixed_cached(name, 18, tc, max_w)
                if t is None:
                    t = self.render_mixed_cached(name, 18, tc)
                if t is not None:
                    tx = int((x1 + x2) // 2 - t.width() // 2)
                    ty = int(ay + ah // 2 - t.height() // 2)
                    painter.drawPixmap(tx, ty, t)
                    item_texts.append({"text": name, "size": 18, "max_w": max_w, "x": tx, "y": ty})
            else:
                half = (len(name) + 1) // 2
                lines = [name[:half], name[half:]]
                line_pixmaps = []
                line_texts = [ln for ln in lines if ln]
                for line in line_texts:
                    ls = self.render_mixed_cached(line, 14, tc)
                    if ls is None:
                        ls = self.render_mixed_cached(line, 14, tc)
                    if ls is not None:
                        line_pixmaps.append(ls)
                if line_pixmaps:
                    total_h = sum(p.height() for p in line_pixmaps)
                    max_w = max(p.width() for p in line_pixmaps)
                    y_off = 0
                    cx_center = (x1 + x2) // 2
                    cy_center = ay + ah // 2
                    for ln, sf in zip(line_texts, line_pixmaps):
                        sx = int(cx_center - max_w // 2 + (max_w - sf.width()) // 2)
                        sy = int(cy_center - total_h // 2 + y_off)
                        painter.drawPixmap(sx, sy, sf)
                        item_texts.append({"text": ln, "size": 14, "max_w": None, "x": sx, "y": sy})
                        y_off += sf.height()
            drawn_items.append({"start": s, "end": e, "color": col, "texts": item_texts})
        self._drawn_items = drawn_items
        return (ax, ay, aw, ah)

    def draw_progress(self, painter, para):
        if not para or not self.schedule_data:
            return
        ax, ay, aw, ah = para
        st = [self.time_to_minutes(c["start"]) for c in self.schedule_data]
        ed = [self.time_to_minutes(c["end"]) for c in self.schedule_data]
        mn_s = min(st)
        mx_e = max(ed)
        total = mx_e - mn_s
        if total <= 0:
            return
        now = dt_now
        cur = now.hour * 60 + now.minute
        if cur < mn_s:
            px = ax
        elif cur > mx_e:
            px = ax + aw
        else:
            px = ax + (cur - mn_s) / total * aw
        w = max(0, px - ax)
        if w > 0:
            painter.fillRect(int(ax), int(ay), int(w), int(ah), QColor(200, 200, 200, 200))
            cur_item = None
            for it in getattr(self, "_drawn_items", []):
                if it["start"] <= cur < it["end"]:
                    cur_item = it
                    break
            if cur_item is not None and cur_item["texts"]:
                tc = (255, 255, 255) if self.is_dark_color(cur_item["color"]) else (44, 62, 80)
                for d in cur_item["texts"]:
                    if d["max_w"] is not None:
                        t = self.render_mixed_cached(d["text"], d["size"], tc, d["max_w"])
                        if t is None:
                            t = self.render_mixed_cached(d["text"], d["size"], tc)
                    else:
                        t = self.render_mixed_cached(d["text"], d["size"], tc)
                    if t is not None:
                        painter.drawPixmap(d["x"], d["y"], t)

    def draw_schedule_simple(self, painter):
        painter.fillRect(0, 0, self.win_w, self.win_h, QColor(236, 240, 241, 255))
        data = self._draw_schedule_data()
        assert data is not None
        info_w = 150
        ax = info_w + 5
        ay = 5
        aw = self.win_w - ax - 5
        ah = self.win_h - 10
        now = dt_now
        now_seconds = now.hour * 3600 + now.minute * 60 + now.second
        tick = int(now.timestamp()) // 5
        if getattr(self, "simple_tick", None) != tick:
            current = None
            for course in data:
                start = self.time_to_minutes(course["start"]) * 60
                end = self.time_to_minutes(course["end"]) * 60
                if start <= now_seconds < end:
                    current = course
                    break
            self.simple_tick = tick
            self.simple_course = current
            if current is None:
                self.simple_progress = 0
            else:
                start = self.time_to_minutes(current["start"]) * 60
                end = self.time_to_minutes(current["end"]) * 60
                duration = max(1, end - start)
                self.simple_progress = max(0, min(1, (now_seconds - start) / duration))
        current = getattr(self, "simple_course", None)
        if current is None:
            name = "暂无课程"
            color = (189, 195, 199)
            self.simple_progress = 0
            self._simple_elapsed = 0
            self._simple_remaining = 0
        else:
            name = self.parse_course_name(current["name"])
            color = self.get_course_color(name)
            cs = self.time_to_minutes(current["start"]) * 60
            ce = self.time_to_minutes(current["end"]) * 60
            dur = max(1, ce - cs)
            self.simple_progress = max(0, min(1, (now_seconds - cs) / dur))
            self._simple_elapsed = max(0, now_seconds - cs)
            self._simple_remaining = max(0, ce - now_seconds)
        self._simple_color = color
        painter.fillRect(int(ax), int(ay), int(aw), int(ah), QColor(color[0], color[1], color[2]))
        text_color = (255, 255, 255) if self.is_dark_color(color) else (44, 62, 80)
        dt_str = now.strftime("%m/%d")
        wk = ["", "周一", "周二", "周三", "周四", "周五", "周六", "周日"][now.isoweekday()]
        tm_str = now.strftime("%H:%M")
        time_txt = f"{dt_str} {wk} {tm_str}"
        time_surf = self.render_mixed_cached(time_txt, 18, (44, 62, 80))
        if time_surf is None:
            time_surf = self.render_mixed_cached(time_txt, 18, (44, 62, 80))
        if time_surf is not None:
            painter.drawPixmap(7, (self.win_h - time_surf.height()) // 2, time_surf)
        text = self.render_mixed_cached(name, 24, text_color, int(aw - 8))
        self._simple_name_pixmap = None
        if text is not None:
            tx = int(ax + aw // 2 - text.width() // 2)
            ty = int(ay + ah // 2 - text.height() // 2)
            painter.drawPixmap(tx, ty, text)
            self._simple_name_pixmap = (text, tx, ty, name, int(aw - 8))
        return (ax, ay, aw, ah)

    def draw_progress_simple(self, painter, para):
        if not para or not self.schedule_data:
            return
        ax, ay, aw, ah = para
        progress = getattr(self, "simple_progress", 0)
        width = int(aw * progress)
        if width > 0:
            painter.fillRect(int(ax), int(ay), int(width), int(ah), QColor(200, 200, 200, 250))

    def draw_simple_name_on_top(self, painter, para):
        name_pixmap = getattr(self, "_simple_name_pixmap", None)
        if name_pixmap is None:
            return
        pixmap, tx, ty, name, max_w = name_pixmap
        if para:
            ax, ay, aw, ah = para
            progress = getattr(self, "simple_progress", 0)
            head_x = ax + aw * progress
            if head_x >= tx:
                t = self.render_mixed_cached(name, 24, (0,0,0), max_w)
                if t is not None:
                    painter.drawPixmap(tx, ty, t)
                    return
        painter.drawPixmap(tx, ty, pixmap)

    def format_simple_time(self, sec):
        sec = int(max(0, sec))
        m, s = divmod(sec, 60)
        if m > 0:
            return f"{m}m{s:02d}s"
        return f"{s:02d}s"

    def draw_simple_time(self, painter, para):
        if not para or getattr(self, "simple_course", None) is None:
            return
        ax, ay, aw, ah = para
        progress = getattr(self, "simple_progress", 0)
        head_x = ax + aw * progress
        if head_x <= ax:
            return
        name_info = getattr(self, "_simple_name_pixmap", None)
        name_left = name_info[1] if name_info is not None else ax + aw
        size = 16
        pad = 4
        dark = (44, 62, 80)
        color = getattr(self, "_simple_color", (128, 128, 128))

        def put(pix, x):
            y = int(ay + (ah - pix.height()) / 2)
            painter.drawPixmap(int(x), y, pix)

        if head_x < name_left - 2:
            pix = render_mixed(self.format_simple_time(self._simple_elapsed), size, dark)
            if pix is None:
                return
            x = head_x - pix.width() - pad
            if x < ax + pad:
                x = ax + pad
            put(pix, x)
        else:
            txt = self.format_simple_time(self._simple_remaining)
            probe = render_mixed(txt, size, dark)
            if probe is None:
                return
            x = ax + aw - probe.width() - pad
            if head_x >= x:
                pix = probe
            else:
                tc = (255, 255, 255) if self.is_dark_color(color) else dark
                pix = render_mixed(txt, size, tc)
                if pix is None:
                    pix = probe
            put(pix, x)

    def draw_countdown_mode(self, painter):
        painter.fillRect(0, 0, self.win_w, self.win_h, QColor(236, 240, 241, 255))
        info_w = 150
        ax = info_w + 5
        ay = 5
        aw = self.win_w - ax - 5
        ah = self.win_h - 10
        total = max(1, int(self.countdown_total or 0))
        remaining = max(
            0.0, total - (time.monotonic() - self.countdown_start_ts)
        )
        frac = max(0.0, min(1.0, remaining / total))
        if remaining > 6:
            bar_color = (46, 204, 113)    # 绿
        elif remaining > 3:
            bar_color = (241, 196, 15)    # 黄
        else:
            bar_color = (231, 76, 60)     # 红
        painter.fillRect(int(ax), int(ay), int(aw), int(ah), QColor(176, 176, 176))
        fill_w = int(round(aw * frac))
        if fill_w > 0:
            painter.fillRect(int(ax), int(ay), fill_w, int(ah), QColor(*bar_color))
        now = dt_now
        dt_str = now.strftime("%m/%d")
        wk = ["", "周一", "周二", "周三", "周四", "周五", "周六", "周日"][now.isoweekday()]
        time_txt = f"{dt_str} {wk} {now.strftime('%H:%M')}"
        time_surf = render_mixed(time_txt, 18, (44, 62, 80))
        if time_surf is not None:
            painter.drawPixmap(7, (self.win_h - time_surf.height()) // 2, time_surf)
        sec_show = max(0, math.ceil(remaining - 1e-6))
        remain_txt = self.format_simple_time(sec_show)
        pix = render_mixed(remain_txt, 26, (255, 255, 255))
        if pix is not None:
            cx = int(ax + aw // 2 - pix.width() // 2)
            cy = int(ay + ah // 2 - pix.height() // 2)
            shadow = render_mixed(remain_txt, 26, (44, 62, 80))
            if shadow is not None:
                painter.drawPixmap(cx + 1, cy + 1, shadow)
            painter.drawPixmap(cx, cy, pix)

    def draw_countdown_overlay(self, painter, para, link=COUNTDOWN_LINK_OVERLAY):
        if not para:
            self.draw_countdown_mode(painter)
            return
        ax, ay, aw, ah = para
        total = max(1, int(self.countdown_total or 0))
        remaining = max(0.0, total - (time.monotonic() - self.countdown_start_ts))
        frac = max(0.0, min(1.0, remaining / total))
        if remaining > 6:
            bar_color = (46, 204, 113)    # 绿
        elif remaining > 3:
            bar_color = (241, 196, 15)    # 黄
        else:
            bar_color = (231, 76, 60)     # 红
        fill_w = int(round(aw * frac))
        if fill_w > 0:
            alpha = 170
            painter.fillRect(int(ax), int(ay), fill_w, int(ah), QColor(*bar_color, alpha))
        sec_show = max(0, math.ceil(remaining - 1e-6))
        remain_txt = self.format_simple_time(sec_show)
        pix = render_mixed(remain_txt, 26, (255, 255, 255))
        if pix is not None:
            cx = int(ax + aw // 2 - pix.width() // 2)
            cy = int(ay + ah // 2 - pix.height() // 2)
            shadow = render_mixed(remain_txt, 26, (44, 62, 80))
            if shadow is not None:
                painter.drawPixmap(cx + 1, cy + 1, shadow)
            painter.drawPixmap(cx, cy, pix)

    @staticmethod
    def _rule_course_list(rule, key):
        value = rule.get(key) if isinstance(rule, dict) else None
        if not isinstance(value, list):
            return []
        return [str(x).strip() for x in value if str(x).strip()]

    def _rule_wait_seconds(self, rule):
        try:
            value = rule.get("wait_time")
            if value is not None and int(value) >= 0:
                return int(value)
        except (TypeError, ValueError):
            pass
        return int(getattr(self, "run_wait_time", 30) or 30)

    def _match_trigger_rule(self, curr_name, next_name):
        rules = settings.get("custom_class_over_rule")
        if not isinstance(rules, list):
            return None
        for rule in rules:
            if not isinstance(rule, dict):
                continue
            if rule.get("enabled", True) is False:
                continue
            now_list = self._rule_course_list(rule, "trigger_now_course")
            next_list = self._rule_course_list(rule, "trigger_next_course")
            if now_list and curr_name not in now_list:
                continue
            if next_list and next_name not in next_list:
                continue
            return rule
        return None

    def check_course_trigger(self):
        try:
            if self.class_over_running or not self.schedule_data:
                return
            now = dt_now
            now_time_min = now.hour * 60 + now.minute
            now_sec = now.second
            data = self.schedule_data
            for idx in range(len(data)):
                end_min = self.time_to_minutes(data[idx]["end"])
                if now_time_min == end_min and 0 <= now_sec <= 10:
                    curr_name = self.parse_course_name(data[idx]["name"])
                    next_name = ""
                    if idx + 1 < len(data):
                        next_name = self.parse_course_name(data[idx+1]["name"])
                    rule = self._match_trigger_rule(curr_name, next_name)
                    if rule is not None:
                        self.class_over_running = True
                        rule_name = str(rule.get("name", ""))
                        wait_time = self._rule_wait_seconds(rule)

                        def delay_start():
                            try:
                                time.sleep(wait_time)
                                assert base_dir
                                exe_path = os.path.join(base_dir, "class-over.exe")
                                subprocess.Popen([exe_path, rule_name], close_fds=True)
                                time.sleep(max(0, min(70, 70 - wait_time)))
                            except Exception:
                                pass
                            self.class_over_running = False
                        threading.Thread(target=delay_start, daemon=True).start()
                    break
        except Exception:
            pass

    def after_second_click(self):
        time.sleep(2)
        try:
            self.need_show = True
        except Exception:
            pass
        self.click_to_hide = False
        self.after_second_click_running = False

    def on_click(self, x, y, button, pressed):
        if pressed and not self.after_second_click_running and self.hiding:
            self.after_second_click_running = True
            threading.Thread(target=self.after_second_click,daemon=True).start()

    def keep_protect_process(self):
        while self.running:
            count = get_proc_count(f"{base_dir}\\ClassSchedule.exe")
            if count == 0:
                try:
                    os.startfile(f"{base_dir}\\ClassSchedule.exe")
                except Exception:
                    pass
            time.sleep(2)

    def is_wps_presenting(self) -> bool:
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

        EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        user32.EnumWindows.argtypes = [EnumWindowsProc, wintypes.LPARAM]
        user32.EnumWindows.restype = wintypes.BOOL
        user32.IsWindow.argtypes = [wintypes.HWND]
        user32.IsWindow.restype = wintypes.BOOL
        user32.IsWindowVisible.argtypes = [wintypes.HWND]
        user32.IsWindowVisible.restype = wintypes.BOOL
        user32.IsIconic.argtypes = [wintypes.HWND]
        user32.IsIconic.restype = wintypes.BOOL
        user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
        user32.GetWindowTextLengthW.restype = ctypes.c_int
        user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        user32.GetWindowTextW.restype = ctypes.c_int
        user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        user32.GetClassNameW.restype = ctypes.c_int
        user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        user32.GetWindowThreadProcessId.restype = wintypes.DWORD
        user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
        user32.GetWindowRect.restype = wintypes.BOOL
        user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
        user32.MonitorFromWindow.restype = wintypes.HANDLE
        user32.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
        user32.GetMonitorInfoW.restype = wintypes.BOOL

        kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.QueryFullProcessImageNameW.argtypes = [
            wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)
        ]
        kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL

        class MONITORINFO(ctypes.Structure):
            _fields_ = [
                ("cbSize", wintypes.DWORD),
                ("rcMonitor", wintypes.RECT),
                ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD),
            ]

        EXCLUDE_CLASSES = {
            "IME", "MSCTFIME UI", "CiceroUIWndFrame",
            "Chrome_SystemMessageWindow", "Chrome_WidgetWin_0",
        }

        TITLE_KEYWORDS = ("WPS Presentation Slide Show", "幻灯片放映")

        _pname_cache = {}

        def _get_text(hwnd):
            n = user32.GetWindowTextLengthW(hwnd)
            buf = ctypes.create_unicode_buffer(n + 1)
            user32.GetWindowTextW(hwnd, buf, n + 1)
            return buf.value

        def _get_class(hwnd):
            buf = ctypes.create_unicode_buffer(256)
            user32.GetClassNameW(hwnd, buf, 256)
            return buf.value

        def _get_pname(hwnd):
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            pid = pid.value
            if pid in _pname_cache:
                return _pname_cache[pid]

            h = kernel32.OpenProcess(0x1000, False, pid)
            name = ""
            if h:
                try:
                    size = wintypes.DWORD(1024)
                    buf = ctypes.create_unicode_buffer(size.value)
                    if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                        name = buf.value.rsplit("\\", 1)[-1]
                finally:
                    kernel32.CloseHandle(h)

            _pname_cache[pid] = name
            return name

        def _is_fullscreen_on_its_monitor(hwnd):
            rect = wintypes.RECT()
            if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                return False

            hmon = user32.MonitorFromWindow(hwnd, 2)
            if not hmon:
                return False

            mi = MONITORINFO()
            mi.cbSize = ctypes.sizeof(MONITORINFO)
            if not user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
                return False

            mon = mi.rcMonitor
            return (
                abs(rect.left - mon.left) <= 2 and
                abs(rect.top - mon.top) <= 2 and
                abs(rect.right - mon.right) <= 2 and
                abs(rect.bottom - mon.bottom) <= 2
            )

        found = [False]

        @EnumWindowsProc
        def enum_proc(hwnd, lparam):
            if _get_pname(hwnd).lower() != "wpp.exe":
                return True
            if _get_class(hwnd) in EXCLUDE_CLASSES:
                return True
            if not user32.IsWindowVisible(hwnd):
                return True
            if user32.IsIconic(hwnd):
                return True
            if not _is_fullscreen_on_its_monitor(hwnd):
                return True
            title = _get_text(hwnd)
            if not any(k in title for k in TITLE_KEYWORDS):
                return True

            found[0] = True
            return False

        user32.EnumWindows(enum_proc, 0)
        return found[0]

    def is_seewo_visible(self) -> bool:
        user32_l = ctypes.WinDLL("user32", use_last_error=True)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        user32_l.EnumWindows.argtypes = [EnumWindowsProc, wintypes.LPARAM]
        user32_l.EnumWindows.restype = wintypes.BOOL
        user32_l.IsWindow.argtypes = [wintypes.HWND]
        user32_l.IsWindow.restype = wintypes.BOOL
        user32_l.IsWindowVisible.argtypes = [wintypes.HWND]
        user32_l.IsWindowVisible.restype = wintypes.BOOL
        user32_l.IsIconic.argtypes = [wintypes.HWND]
        user32_l.IsIconic.restype = wintypes.BOOL
        user32_l.GetWindowTextLengthW.argtypes = [wintypes.HWND]
        user32_l.GetWindowTextLengthW.restype = ctypes.c_int
        user32_l.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        user32_l.GetWindowTextW.restype = ctypes.c_int
        user32_l.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
        user32_l.GetClassNameW.restype = ctypes.c_int
        user32_l.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        user32_l.GetWindowThreadProcessId.restype = wintypes.DWORD
        kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.QueryFullProcessImageNameW.argtypes = [
            wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)
        ]
        kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL
        EXCLUDE_CLASSES = {
            "IME", "MSCTFIME UI", "CiceroUIWndFrame", "GDI+ Hook Window Class",
            "SEEWO_TOUCH_WIN_CLASS", "Chrome_SystemMessageWindow", "Chrome_WidgetWin_0",
            "Base_PowerMessageWindow", "ExtendedResizeNativeWindow",
            ".NET-BroadcastEventWindow.37a9c05.0",
        }
        EXCLUDE_TITLES = {
            "Hidden Window", "MediaContextNotificationWindow", "SystemResourceNotifyWindow",
            "seewo_usbkey_message", "Default IME", "MSCTFIME UI",
        }
        _pname_cache = {}
        def _get_text(hwnd):
            n = user32_l.GetWindowTextLengthW(hwnd)
            buf = ctypes.create_unicode_buffer(n + 1)
            user32_l.GetWindowTextW(hwnd, buf, n + 1)
            return buf.value
        def _get_class(hwnd):
            buf = ctypes.create_unicode_buffer(256)
            user32_l.GetClassNameW(hwnd, buf, 256)
            return buf.value
        def _get_pname(hwnd):
            pid = wintypes.DWORD()
            user32_l.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            pid = pid.value
            if pid in _pname_cache:
                return _pname_cache[pid]
            h = kernel32.OpenProcess(0x1000, False, pid)
            name = ""
            if h:
                try:
                    size = wintypes.DWORD(1024)
                    buf = ctypes.create_unicode_buffer(size.value)
                    if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                        name = buf.value.rsplit("\\", 1)[-1]
                finally:
                    kernel32.CloseHandle(h)
            _pname_cache[pid] = name
            return name
        def _is_main_window(hwnd):
            if not user32_l.IsWindow(hwnd):
                return False
            pname = _get_pname(hwnd).lower()
            if pname != "easinote.exe" and "easinote" not in pname and "seewo" not in pname:
                return False
            cls = _get_class(hwnd)
            title = _get_text(hwnd)
            if cls in EXCLUDE_CLASSES or title in EXCLUDE_TITLES:
                return False
            if cls.startswith("HwndWrapper[EasiNote;;"):
                return True
            return bool(title)
        found = [False]
        @EnumWindowsProc
        def enum_proc(hwnd, lparam):
            if _is_main_window(hwnd):
                if user32_l.IsWindowVisible(hwnd) and not user32_l.IsIconic(hwnd):
                    found[0] = True
                    return False
            return True
        user32_l.EnumWindows(enum_proc, 0)
        return found[0]

    def is_teaching(self):
        if self.is_wps_presenting() or self.is_seewo_visible():
            return True
        return False

    def background_listener(self):
        while self.running:
            if not self._hover_hide_inside_since:
                self.teaching = self.is_teaching()
                if not self.countdown_lock:
                    if self.teaching:
                        self.target_opacity = 0.3
                        self.now_opacity = 0.3
                        self.need_change_opacity = True
                        self.mode = "simple"
                    elif self.mode == "simple":
                        self.target_opacity = 1.0
                        self.now_opacity = 1.0
                        self.need_change_opacity = True
                        self.mode = "normal"
            time.sleep(3)

    def countdown_pipe_server(self):
        while self.running:
            handle = None
            try:
                sa = win32security.SECURITY_ATTRIBUTES()
                sa.bInheritHandle = 0
                handle = win32pipe.CreateNamedPipe(
                    COUNTDOWN_PIPE_NAME,
                    win32pipe.PIPE_ACCESS_DUPLEX,
                    win32pipe.PIPE_TYPE_MESSAGE
                    | win32pipe.PIPE_READMODE_MESSAGE
                    | win32pipe.PIPE_WAIT,
                    1, 8192, 8192, 0, sa)
            except Exception:
                time.sleep(1)
                continue
            try:
                win32pipe.ConnectNamedPipe(handle, None)
                data = b""
                try:
                    while True:
                        _, chunk = win32file.ReadFile(handle, 4096)
                        if not chunk:
                            break
                        assert isinstance(chunk, bytes)
                        data += chunk
                except pywintypes.error:
                    pass
                self._handle_countdown_message(
                    data.decode("utf-8", errors="ignore").strip()
                )
            except Exception:
                pass
            finally:
                if handle is not None:
                    try:
                        win32file.CloseHandle(handle)
                    except Exception:
                        pass

    def _handle_countdown_message(self, message):
        text = str(message or "").strip()
        if not text:
            return
        parts = [p.strip() for p in text.split(",") if p.strip() != ""]
        try:
            seconds = int(float(parts[0]))
        except (TypeError, ValueError, IndexError):
            return
        if len(parts) >= 2:
            try:
                mode = _trigger_countdown_link_value(int(float(parts[1])))
            except (TypeError, ValueError):
                mode = COUNTDOWN_LINK_NONE
        else:
            mode = COUNTDOWN_LINK_NONE
        if seconds > 0:
            self.countdown_total = seconds
            self.countdown_start_ts = time.monotonic()
            self.countdown_link_schedule = mode
            self.countdown_restore_pending = False
            self.gradient_count = 0
            self.target_opacity = 1.0
            self.now_opacity = 1.0
            self.need_change_opacity = True
            if self.hiding:
                self.need_show = True
            self.mode = "countdown"
            self.countdown_lock = True
        elif self.countdown_lock:
            self.countdown_lock = False
            self.countdown_restore_pending = True

    def _restore_after_countdown(self):
        if self.teaching:
            self.mode = "simple"
            self.target_opacity = 0.3
            self.now_opacity = 0.3
        else:
            self.mode = "normal"
            self.target_opacity = 1.0
            self.now_opacity = 1.0
        self.need_change_opacity = True
        self.update()

    def click_event(self):
        time.sleep(0.3)
        if self.dragging:
            while self.dragging:
                if not self.dragging:
                    break
                time.sleep(1)
        elif not self.ctrl_pressed and self.click_hide_enabled:
            # Ctrl 按住时单击不隐藏
            self.need_hide = True
            self.click_to_hide = True
        self.is_onclick_event_run = False

    def update_loop(self):
        while self.running:
            time.sleep(1)
            self._need_refresh = True

    def _make_tray_icon(self):
        ico_path = res_path("icon.ico")
        try:
            if os.path.exists(ico_path):
                file_icon = QIcon(ico_path)
                if not file_icon.isNull():
                    return file_icon
        except Exception as e:
            print(e)
        pixmap = QPixmap(64, 64)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        bg = QPainterPath()
        bg.addRoundedRect(QRectF(2, 2, 60, 60), 14, 14)
        painter.fillPath(bg, QColor("#1976d2"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#ffffff"))
        painter.drawEllipse(QPoint(32, 32), 20, 20)
        pen = QPen(QColor("#1976d2"))
        pen.setWidth(4)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.drawLine(QPoint(32, 32), QPoint(32, 20))
        painter.drawLine(QPoint(32, 32), QPoint(42, 36))
        painter.end()
        return QIcon(pixmap)

    def _init_tray_icon(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        self.tray_menu = QMenu()
        settings_action = QAction("设置", self)
        settings_action.triggered.connect(self.open_settings_dialog)
        quit_action = QAction("退出", self)
        quit_action.triggered.connect(self.quit_app)
        self.tray_menu.addAction(settings_action)
        self.tray_menu.addAction(quit_action)

        self.tray_icon = QSystemTrayIcon(self._make_tray_icon(), self)
        self.tray_icon.setToolTip(self.win_title)
        self.tray_icon.setContextMenu(self.tray_menu)
        self.tray_icon.activated.connect(self._on_tray_activated)
        self.tray_icon.show()

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger and self.tray_menu is not None:
            self.tray_menu.exec(QCursor.pos())

    def quit_app(self):
        self.running = False
        try:
            with open(f"{base_dir}\\process_lock.lock", "w") as f:
                f.write("1")
        except Exception:
            pass
        self.timer.stop()
        if self.tray_icon is not None:
            self.tray_icon.hide()
        app = QApplication.instance()
        if app is not None:
            app.quit()

    def open_settings_dialog(self):
        global current_class, current_school, current_grade
        if self._settings_open:
            return
        self._settings_open = True
        self.need_hide = False
        self.click_to_hide = False
        self.gradient_count = 0
        dlg = SettingsDialog(settings, self)
        app = QApplication.instance()
        assert isinstance(app, QApplication)
        screen = app.primaryScreen()
        assert screen is not None
        geo = screen.availableGeometry()
        hint = dlg.sizeHint()
        dlg.move(
            max(geo.left(), geo.center().x() - hint.width() // 2),
            max(geo.top(), geo.center().y() - hint.height() // 2),
        )
        try:
            if dlg.exec() == QDialog.DialogCode.Accepted:
                data = dlg.get_values()
                with open(f"{base_dir}/settings.json", "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=4)
                settings.clear()
                settings.update(data)
                current_class = data["class"] # 旧版：current_class = max(1, min(6, data["class"]))
                current_school = data.get("school", "jyxx")
                current_grade = int(data.get("grade", 9))
                self.api_url = data["api_url"]
                self.run_wait_time = data["class_over_wait_time"]
                self.course_colors, self.default_color = load_course_colors(settings)
                try:
                    if settings["absolute_path"]:
                        self.local_schedule = load_local_schedule_file(settings["local_schedule_file"])
                    else:
                        self.local_schedule = load_local_schedule_file(f"{base_dir}/{settings['local_schedule_file']}")
                except Exception as e:
                    print(e)
                    self.local_schedule = {"day1": [{"name":"暂无课程","start":"00:00","end":"23:59"}], "day2": [{"name":"暂无课程","start":"00:00","end":"23:59"}], "day3": [{"name":"暂无课程","start":"00:00","end":"23:59"}], "day4": [{"name":"暂无课程","start":"00:00","end":"23:59"}], "day5": [{"name":"暂无课程","start":"00:00","end":"23:59"}], "day6": [{"name":"暂无课程","start":"00:00","end":"23:59"}], "day7": [{"name":"暂无课程","start":"00:00","end":"23:59"}]}
                self.cloud_enabled = bool(data.get("use_cloud_source", True))
                self.hover_hide_enabled = bool(data.get("hover_hide_enabled", True))
                self.click_hide_enabled = bool(data.get("click_hide_enabled", True))
                if self.cloud_enabled:
                    if not self.fetching_schedule:
                        threading.Thread(target=self.auto_fetch_schedule, daemon=True).start()
                else:
                    self.use_local_schedule()
                self.update()
        finally:
            self._settings_open = False
            self.need_hide = False
            self.need_show = False

    def keyPressEvent(self, event):
        key = event.key()
        if key == Qt.Key.Key_Comma and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.open_settings_dialog()
            return
        if key == Qt.Key.Key_Q and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.quit_app()
            return
        self._keys_pressed.add(key)
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event):
        self._keys_pressed.discard(event.key())
        super().keyReleaseEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.dragging = True
            self._drag_press_time = time.time()
            if not self.is_onclick_event_run:
                threading.Thread(target=self.click_event, daemon=True).start()
            self.is_onclick_event_run = True
            pos = event.position().toPoint()
            mx = pos.x()
            my = pos.y()
            if mx < 0:
                mx = 0
            elif mx > self.win_w:
                mx = self.win_w
            if my < 0:
                my = 0
            elif my > self.win_h:
                my = self.win_h
            self._drag_mx = mx
            self._drag_my = my
            time.sleep(0.1)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.dragging = False

    def mouseMoveEvent(self, event):
        if self.dragging:
            gp = event.globalPosition().toPoint()
            self.move_window(gp.x(), gp.y(), self._drag_mx, self._drag_my)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        radius = max(0, min(self.corner_radius, min(self.win_w, self.win_h) // 2))
        path = QPainterPath()
        path.addRoundedRect(QRectF(0, 0, self.win_w, self.win_h), radius, radius)
        painter.setClipPath(path)
        if self.countdown_lock or self.mode == "countdown":
            link = getattr(self, "countdown_link_schedule", COUNTDOWN_LINK_NONE)
            if link == COUNTDOWN_LINK_OVERLAY and self.schedule_data:
                axis = self.draw_schedule(painter)
                self.draw_countdown_overlay(painter, axis, link)
            elif link == COUNTDOWN_LINK_SOLID:
                self.draw_countdown_mode(painter)
            else:
                axis = self.draw_schedule(painter)
                self.draw_progress(painter, axis)
        elif self.mode == "normal":
            axis = self.draw_schedule(painter)
            self.draw_progress(painter, axis)
        else:
            axis = self.draw_schedule_simple(painter)
            self.draw_progress_simple(painter, axis)
            self.draw_simple_name_on_top(painter, axis)
            self.draw_simple_time(painter, axis)
        painter.end()

    def _tick(self):
        now_mono = time.monotonic()
        dt = now_mono - self._last_anim_ts
        self._last_anim_ts = now_mono
        self.ctrl_pressed = is_ctrl_down()
        if self._settings_open:
            self.timer.setInterval(200)
            return
        if self.countdown_restore_pending:
            self.countdown_restore_pending = False
            self._restore_after_countdown()
        if self.countdown_lock:
            remaining = self.countdown_total - (
                time.monotonic() - self.countdown_start_ts
            )
            if remaining <= 0:
                self.countdown_lock = False
                self._restore_after_countdown()
            else:
                self.target_opacity = 1.0
                self.now_opacity = 1.0
                if self.hiding:
                    self.need_show = True
        flag = False
        nx = self.window_x
        ny = self.window_y
        keys = self._keys_pressed
        kstep = self.move_step * dt / 0.05
        if Qt.Key.Key_Left in keys:
            nx -= kstep
            flag = True
        if Qt.Key.Key_Right in keys:
            nx += kstep
            flag = True
        if Qt.Key.Key_Up in keys:
            ny -= kstep
            flag = True
        if Qt.Key.Key_Down in keys:
            ny += kstep
            flag = True
        if flag:
            self.move_window(int(round(nx)), int(round(ny)), 0, 0)
        if self._need_refresh:
            self._need_refresh = False
            self.check_course_trigger()
        if self.dragging and not is_mouse_down() and time.time() - self._drag_press_time > 0.2:
            self.dragging = False
        cursor_pos = QCursor.pos()
        cursor_in_rect = (
            self.window_x <= cursor_pos.x() <= self.window_x + self.win_w
            and self.window_y <= cursor_pos.y() <= self.window_y + self.win_h
        )
        if not self.countdown_lock and not self.hiding and not self.need_hide:
            if self.hover_hide_enabled:
                if cursor_in_rect and not self.dragging and not is_mouse_down() and not self.gradient_hide_stuck and not self.ctrl_pressed:
                    self.target_opacity = 0.0
                else:
                    # 光标离开 / 正在拖拽 / 鼠标按下
                    self._hover_hide_inside_since = None
                    self.gradient_count = 0
                    if not self.teaching:
                        self.target_opacity = 1.0
                        self.now_opacity = self.target_opacity
                        self.need_change_opacity = True
                        if self.mode == "simple":
                            self.mode = "normal"
                    else:
                        self.target_opacity = 0.3
                        self.now_opacity = self.target_opacity
                        self.need_change_opacity = True
                    if self.dragging:
                        self.gradient_hide_stuck = True
                    if not cursor_in_rect and not self.dragging:
                        self.gradient_hide_stuck = False
            else:
                self._hover_hide_inside_since = None
                self.gradient_count = 0
                if not self.teaching:
                    self.target_opacity = 1.0
                    self.now_opacity = 1.0
                    self.need_change_opacity = True
                    if self.mode == "simple":
                        self.mode = "normal"
                else:
                    self.target_opacity = 0.3
                    self.now_opacity = 0.3
                    self.need_change_opacity = True
        if abs(self.now_opacity - self.target_opacity) > 1e-6:
            if self._opacity_from is None:
                self._opacity_from = self.now_opacity
                self._opacity_from_ts = now_mono
            elapsed = now_mono - self._opacity_from_ts
            frac = min(1.0, elapsed / 0.2)
            self.now_opacity = self._opacity_from + (self.target_opacity - self._opacity_from) * frac
            if frac >= 1.0:
                self.now_opacity = self.target_opacity
                self._opacity_from = None
            self.setWindowOpacity(self.now_opacity)
            if self.target_opacity <= 0.0 and self.now_opacity <= 0.0:
                if not self.countdown_lock and not self.hiding:
                    self.need_hide = True
        else:
            self._opacity_from = None
        if self.hiding and not self.click_to_hide:
            if not cursor_in_rect:
                now_ts = time.time()
                if self._hover_hide_outside_since is None:
                    self._hover_hide_outside_since = now_ts
                elif now_ts - self._hover_hide_outside_since >= 0.3:
                    self.need_show = True
                    self._hover_hide_outside_since = None
            else:
                self._hover_hide_outside_since = None
        if self.need_hide:
            if self.countdown_lock:
                self.need_hide = False
                self.click_to_hide = False
            else:
                self.hide()
                self.need_hide = False
                self.hiding = True
                self._hover_hide_inside_since = None
                self._hover_hide_outside_since = None
        if self.need_show:
            self.show()
            self.need_show = False
            self.hiding = False
            self._hover_hide_inside_since = None
            self._hover_hide_outside_since = None
        if self.need_change_opacity:
            self.need_change_opacity = False
            self.setWindowOpacity(self.target_opacity)
        # 动态帧率：动画活跃时 16ms，静息时 200ms
        move_keys = {Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Up, Qt.Key.Key_Down}
        active = (
            self.need_hide or self.need_show or self.need_change_opacity
            or self.hiding or self.click_to_hide or self.gradient_hide_stuck
            or self.after_second_click_running or self.dragging
            or self.countdown_lock
            or bool(self._keys_pressed & move_keys)
            or abs(self.now_opacity - self.target_opacity) > 1e-6
        )
        self.timer.setInterval(16 if active else 200)
        # 脏渲染：活跃时强制重绘，否则仅在状态签名变化时重绘
        if active:
            self.update()
        else:
            sig = self._render_signature()
            if sig != self._last_render_sig:
                self._last_render_sig = sig
                self.update()


if __name__ == "__main__":
    settings_only = "--settings" in sys.argv[1:]
    qapp = QApplication(sys.argv)
    try:
        app_ico_path = res_path("icon.ico")
        if os.path.exists(app_ico_path):
            app_icon = QIcon(app_ico_path)
            if not app_icon.isNull():
                qapp.setWindowIcon(app_icon)
    except Exception as e:
        print(e)
    if settings_only:
        dlg = SettingsDialog(settings)
        screen = qapp.primaryScreen()
        assert screen is not None
        geo = screen.availableGeometry()
        hint = dlg.sizeHint()
        dlg.move(
            max(geo.left(), geo.center().x() - hint.width() // 2),
            max(geo.top(), geo.center().y() - hint.height() // 2),
        )
        if dlg.exec() == QDialog.DialogCode.Accepted:
            data = dlg.get_values()
            with open(f"{base_dir}/settings.json", "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=4)
            settings.clear()
            settings.update(data)
        sys.exit(0)
    qapp.setQuitOnLastWindowClosed(False)
    sync_class_over_on_startup()
    threading.Thread(target=get_network_time_background,daemon=True).start()
    threading.Thread(target=auto_time_update,daemon=True).start()
    app = ScheduleDisplay()
    app.show()
    sys.exit(qapp.exec())