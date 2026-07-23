# 📌 DeskNotes

桌面端密码管理 + 待办事项 + 报表工具。

## 快速开始

```powershell
python main.py          # 开发环境运行
```

## 打包为 EXE

```powershell
pyinstaller build.spec
# 输出: dist/DeskNotes.exe
```

## 功能

- 🔑 **账号管理** — 增删改查，密码加密存储，一键复制
- ✅ **待办管理** — 优先级、截止日期、完成切换
- 📊 **报表** — 日报/周报/月报，统计卡片 + 柱状图 + 导出 Markdown
- 💾 **备份** — 导出加密备份（`.desk` 文件），支持导入恢复
- 📋 **日志** — 右侧状态栏点击 📋 可查看运行日志

## 技术栈

Python 3.8 + PyWebView + SQLite，零外部依赖。
