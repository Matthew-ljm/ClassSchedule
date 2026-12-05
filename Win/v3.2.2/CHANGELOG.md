# 课程表进度条 更新日志

## v3.2.2 (2026-11-10)

### ✨ 新增

1. **🖱️ 鼠标悬停 / 单击隐藏独立开关**
   - 设置界面新增「启用鼠标悬停隐藏」「启用单击隐藏」两个复选框，对应 `settings.json` 的 `hover_hide_enabled`、`click_hide_enabled`（默认均开启）
   - 关闭悬停隐藏后，鼠标移上进度条不再触发渐隐；关闭单击隐藏后，单击进度条不再隐藏
   - 按住 `Ctrl` 时悬停与单击隐藏均不生效的逻辑保持不变，可与上述开关叠加使用
   - 适合需要在进度条区域操作、不希望被自动隐藏干扰的场景

### 🔧 优化

1. **悬停隐藏恢复逻辑重构**：光标离开进度条（或正在拖拽、鼠标按下）时立即恢复为完全不透明（1.0），不再残留渐变中间态，避免之前移出后窗口仍半透明的问题
2. **守护进程受保护进程管理重构**（`ClassSchedule.py`）：
   - 引入 `PROTECTED_PROCESSES` 字典统一管理需守护的进程及其锁文件路径，替代原先硬编码的列表
   - 座位表.exe 的锁文件路径从 `课程表进度条/process_lock.lock` 改为 `课程表进度条/Plugins/seat_table/process_lock.lock`，与座位表目录结构对齐
3. **守护进程单实例保护**：启动时检测 `ClassSchedule.exe` 进程数，若已存在运行实例则直接 `os._exit(0)` 退出，避免重复拉起
4. **安装程序启动方式优化**：安装完成后启动主程序由 `os.startfile` 改为 `subprocess.Popen`，并附加 `DETACHED_PROCESS`、`CREATE_NEW_PROCESS_GROUP`、`CREATE_BREAKAWAY_FROM_JOB` 标志，确保主程序完全独立于安装程序进程运行，安装程序退出后主程序不受影响
5. **座位表配置文件目录统一**：座位表的 `chart.json`、`settings.json` 统一安装到 `课程表进度条/Plugins/seat_table/` 目录下，不再散落在 `课程表进度条/` 根目录或旧的 `座位表/` 目录

### 📦 兼容性与升级提示

1. 兼容 v3.2.1 的 `settings.json`，`hover_hide_enabled`、`click_hide_enabled` 未配置时默认为开启
2. 座位表目录结构变更：旧版散落在 `课程表进度条/` 或 `座位表/` 下的 `chart.json` 请迁移到 `课程表进度条/Plugins/seat_table/`
3. 升级时建议在安装提示中选择「保留原有用户配置」，避免课表与设置丢失
4. 卸载程序需以管理员身份运行
