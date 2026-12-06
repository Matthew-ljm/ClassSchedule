# 课程表进度条 更新日志

## v3.2.3 (2026-12-01)

### ✨ 新增

1. **🌐 自动更新源可配置**
   - 设置界面新增「自动更新源」输入框，对应 `settings.json` 的 `update_api_url` 字段，留空时自动使用内置默认更新源
   - 更新器（`ClassScheduleUpdater.py`）每个检查周期重新读取程序目录下 `settings.json` 的该字段，无值或读取失败时回退默认源，修改后无需重启更新器立即生效

2. **🏫 学校 / 年级 / 班级三级联动下拉框**
   - 设置对话框的学校、年级、班级改为自定义 `LoadCombo` 下拉框（继承 `NoWheelComboBox`，弹出时发出 `popup_about_to_show` 信号并按最长项自适应列表宽高），打开窗口时不可编辑，各自以当前配置作为唯一项显示
   - 弹出任一下拉即异步请求 `api_url?action=get-class-list`（超时 8 秒、`verify` 失败降级 `verify=False`）加载班级列表，加载时在框底追加禁用项「加载中...」，成功后 `clear` 并按学校→年级→班级逐级去重过滤填充、回显当前配置，随后重新弹出当前下拉让 Qt 重算列表尺寸
   - 请求失败/超时时移除「加载中...」项并将三个框改为可编辑、保留当前配置供手动输入
   - 云端拉课表请求由原 `?class_num=` 改为携带 `school`/`grade`/`class` 三个参数（`school` 经 `urllib.parse.quote` 编码）

3. **✅ 触发器规则启用 / 禁用**
   - 每条规则新增 `enabled` 字段（默认 `true`，缺失视为启用），触发器编辑器（`TriggerRuleDialog`）规则列表启用项为绿色 `#2e7d32`、禁用项为灰色 `#9e9e9e`，右侧「规则状态」复选框切换并即时更新当前项颜色
   - 主程序 `_match_trigger_rule` 与 `class-over.py` 的 `load_flow`（先过滤 `enabled_rules` 再按规则名/首条匹配）均跳过 `enabled=false` 的规则

4. **📅 触发器规则「倒计时与课程表联动」**
   - 每条规则新增 `countdown_link_schedule` 布尔字段（默认 `false`，缺失视为 `false`），触发器编辑器新增「倒计时进行时叠加显示当天课程表」复选框及说明提示
   - 主程序匹配到规则时把该值写入 `self.countdown_link_schedule`，`paintEvent` 倒计时分支据此（且有 `schedule_data` 时）先绘制课程表，再用 `draw_countdown_overlay` 叠加半透明（alpha 170）倒计时条与居中剩余秒数，否则保持原纯倒计时条显示

5. **📂 本地课表文件浏览按钮**
   - 设置对话框「本地课表文件」输入框旁新增「浏览」按钮，点击弹出 `QFileDialog` 选择 `schedule.json`
   - 所选文件位于程序目录内自动存储为相对路径（`settings.json` 的 `absolute_path` 标记为 `false`），便于程序文件夹整体迁移；位于目录外或跨盘符则存储为绝对路径，跨盘符场景捕获 `os.path.relpath` 抛出的 `ValueError` 并兜底使用绝对路径

### 🔧 优化

1. **班级号上限取消**：设置对话框班级号 `SpinBox` 范围由 1-6 放宽至 1-9999，启动读取 `settings` 时的班级号校验从 `max(1, min(6, ...))` 改为仅保留 ≥1 的防御性校验（增加 `int()` 转换容错与异常回退默认值 4），云端请求参数自动使用新设置值
2. **数字输入框 / 下拉框滚轮误触修复**：新增 `NoWheelSpinBox`（`wheelEvent` 始终 `event.ignore()`）与 `NoWheelComboBox`（下拉收起时忽略滚轮事件、展开时仍允许滚轮滚动列表），设置界面与触发器编辑器的所有数字输入框、下拉框统一替换，防止误触改值
3. **下拉菜单 / 弹出层时隐时现修复**：GUI 线程新增 200ms 定时器轮询 `QApplication.activePopupWidget()`，当存在 `QComboBox` 下拉或 `QMenu` 弹出层打开时，`top_daemon` 跳过本次置顶周期，避免弹出层被主窗口盖住导致时隐时现
4. **混合文字渲染缓存**：新增 `render_mixed_cached`，将含 emoji 的混合文字渲染为 `QPixmap` 并按签名缓存，课程表时间、课程名、倒计时、简单模式等绘制统一走缓存，降低重复绘制开销，实测主程序运行闲时CPU从5%降至0.3%
5. **路径解析重构（守护 / 下课 / 更新器）**：`ClassSchedule.py`、`class-over.py`、`ClassScheduleUpdater.py` 统一弃用硬编码的 `~\AppData\Local\Programs\ClassSchedule` 路径，改为基于自身 exe/脚本所在目录的 `get_base_dir()` 解析并 `os.chdir` 到该目录，支持安装到任意位置运行
6. **守护进程提权与单实例保护**：`ClassSchedule.py` 启动时检测 `IsUserAnAdmin`，非管理员则通过 `ShellExecuteW("runas")` 提权重启；新增 `kill_other_same_name` 杀掉同名 `ClassSchedule.exe` 的其他实例，配合原有进程数检测保证单实例
7. **class-over.py 兼容与规则过滤**：`load_flow` 先过滤 `enabled_rules` 再按规则名/首条匹配；修复命名管道句柄调用（`win32file.WriteFile` / `CloseHandle` 传入 `handle.handle`），兼容新版 pywin32
8. **更新器引导脚本与安装脚本**：更新器引导脚本版本更新至 `bootstrapper-v3.2.3.py`；`installer` 目录新增 NSIS 安装脚本 `installer.nsi`（v3.2.2 仅有 Python 版 `installer.py`）

### 📦 兼容性与升级提示

1. 兼容 v3.2.2 的 `settings.json`：`update_api_url` 未配置时使用默认更新源，`absolute_path` 未配置时按相对路径解析；触发器规则的 `enabled` 缺失视为启用、`countdown_link_schedule` 缺失视为不联动
2. 学校/年级/班级配置（默认 `jyxx`/`9`/`4`）：首次打开设置界面时三个下拉框以当前配置作为唯一项显示，弹出下拉后自动从云端加载班级列表；若加载失败会自动切换为可编辑状态供手动输入，原配置不会丢失
3. 守护进程、下课组件、更新器不再依赖 `~\AppData\Local\Programs\ClassSchedule` 固定路径，安装目录可自由放置；升级后建议确认 `settings.json` 中本地课表路径类型（`absolute_path`）与实际路径是否匹配
4. 卸载程序需以管理员身份运行
