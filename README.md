# TOY-DASHBOARD

Windows 局域网单屏看板。电脑后台读取播放器、系统音量和工作状态，手机、平板或笔记本用浏览器打开。相册、音乐与文字卡片同时显示，横屏左右排列，竖屏上下排列。

## 在 Windows 上启动

1. 下载并解压源码，或执行 `git clone https://github.com/GhibliField/TOY-DASHBOARD.git`。将项目放在当前用户可写的目录。
2. 在 Windows 10/11 x64 登录桌面，双击 `install.cmd`。推荐 CPython 3.12 x64。首次安装需要联网下载依赖，缺少 Python 时脚本会尝试通过 winget 安装。
3. 双击 `start.cmd` 并保持窗口运行。打开[本机看板](http://127.0.0.1:8765/)或[本机管理页](http://127.0.0.1:8766/)。端口可通过环境变量 `TOY_PORT` 和 `TOY_ADMIN_PORT` 调整。
4. 其他设备连接同一可信 Wi-Fi，扫描启动窗口中的二维码，或输入电脑显示的局域网地址。双击 `stop.cmd` 可正常停机。

**只在可信的私人局域网使用。** 看板免登录，同网访客能接管画面、查看展示内容和调节电脑音量。新设备主动打开看板会接管当前会话。后台仅允许服务电脑通过回环地址访问。请避免公网端口转发。

## 日常使用

- 在管理页维护原图和文字卡片，分别设置轮播间隔。首次启动会初始化随包内容。CSV 使用 UTF-8 编码，无表头，两列依次为分类和正文。整库替换前请先导出备份。
- 播放 Spotify 或网易云音乐后自动读取系统媒体会话。歌词优先匹配 `data/lyrics/` 下的本机 LRC，再使用缓存与在线匹配。暂停时歌词冻结，图文继续轮播。网易云音乐同步进度取决于客户端版本，仍待实机复验。
- 在本机管理页设置城市与坐标。天气由 Open-Meteo 提供，浏览器在照片上叠加本地光影、雨雪等动效。相册角落可关闭特效。轻触右上角扬声器可调节 Windows 默认输出音量。
- WorkBuddy 状态依赖可选的用户级 Hook。安装会影响该 Windows 用户的全部工作区，请先阅读配置、授权与卸载说明。[部署与使用说明](docs/部署与使用说明.md)

## 备份与迁移

停止服务后运行 `backup.cmd`。在新电脑安装程序，首次启动前将可信的备份 ZIP 拖到 `backup.cmd` 恢复。目标目录中应当没有已有的 `data/`。运行数据、个人图库、备份、虚拟环境与构建产物由本机保存。

## 开发与测试

项目采用 FastAPI、Uvicorn、WebSocket、SQLite、CSV 和原生网页。服务入口位于 `server/`，Windows 适配器位于 `native/`，内容与天气逻辑位于 `services/`。正式看板和管理页分别位于 `web/display/` 与 `web/admin/`。

在项目根目录安装依赖后，可用 PowerShell 运行以下命令。

```powershell
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m tools.check_layout
```

布局检查会启动独立的回环服务。使用浏览器访问[检查页](http://127.0.0.1:18765/check)，完成后按 Ctrl+C 停止。音量和播放输入使用替身。需要生成 Windows 源码包时，运行 `.venv\Scripts\python -m tools.package`，产物位于 `dist/`。

[开发进度](docs/开发进度.md) · [测试与验收记录](docs/测试与验收记录.md) · [已知问题](docs/已知问题.md) · [素材来源与许可](assets/来源.md)
