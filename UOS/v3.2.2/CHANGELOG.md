# 课程表进度条 UOS 版 更新日志

## v3.2.2-UOS (2026-11-10)

### ★ 新增

1. **鼠标悬停 / 单击隐藏独立开关**
   - 设置界面新增「启用鼠标悬停隐藏」「启用单击隐藏」两个复选框，对应 `settings.json` 的 `hover_hide_enabled`、`click_hide_enabled`（默认均开启），解决部分统信机拖动时窗口意外消失的不兼容问题
   - 关闭悬停隐藏后，鼠标移上进度条不再触发渐隐；关闭单击隐藏后，单击进度条不再隐藏
   - 按住 `Ctrl` 时悬停与单击隐藏均不生效的逻辑保持不变，可与上述开关叠加使用

### ★ 优化

1. **悬停隐藏恢复逻辑重构**：光标离开进度条（或正在拖拽、鼠标按下）时立即恢复为完全不透明，不再残留渐变中间态，避免之前移出后窗口仍半透明的问题

### ★ 健壮性

1. 悬停隐藏逻辑受 `hover_hide_enabled` 开关控制，关闭后不再进入渐变分支，减少无效计算与状态残留

### ★ 升级 & 注意事项

1. 兼容 v3.2.1 的 `settings.json`，`hover_hide_enabled`、`click_hide_enabled` 未配置时默认为开启
2. 部署路径不变：主程序 `~/Documents/课程表进度条/`、守护 `~/Documents/ClassSchedule-UOS/`、下课组件 `~/Documents/class-over/`、更新组件 `~/Documents/ClassSchedule-updater/`
3. 彻底退出请用托盘菜单或 `Ctrl+Q`，直接关窗口会被守护进程重新拉起
