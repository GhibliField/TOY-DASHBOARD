# TOY-DASHBOARD
先读 docs 下需求、开发计划、开发进度与已知问题。保留两份原始规划。
Windows 登录桌面单进程 Python 3.12，FastAPI 双入口，原生网页，WebSocket 独占会话。
server 负责路由与状态，native 对接 Windows，services 处理内容和外部 API，web 分 display/admin/shared，assets 存种子，data 存私有运行数据。
install.cmd 安装，start.cmd 启动，.venv\Scripts\python -m pytest 测试，.venv\Scripts\python -m native.probe 只读检查。
不得暴露凭据或任务内容。收费接口只用替身测试，实付须用户明确许可。单进程运行，迁移前停机。更新 docs 并区分模拟与实测。

## 维护入口
- server/__main__.py 启动两个 Uvicorn，core.py 管接管与来源检查，app.py 连接实际数据。禁止信任代理转发头，禁止将 data 挂为静态目录。
- native/media.py、audio.py、buddy.py 分别接媒体、音量和事件。services/music.py、library.py、weather.py 接歌词、内容、天气。web/display/weather.js 按有效天气在相片内本地绘制特效。保留 V1 jobs 历史表用于备份与核对，升级时禁止清理或重发。
- WebSocket /live 仅首次主动 claim，重连 resume。有效会话凭据存于标签页，媒体走 X-Session，管理写入检查 Origin 与 X-CSRF。
- stop.cmd 停机，backup.cmd 备份或拖入可信备份恢复。python -m tools.package 生成 dist/TOY-DASHBOARD-Windows.zip，只打包白名单。tools/seed.py 重建内容仅供维护，不要覆盖用户 data。
- 使用虚拟环境 Python。python -m tools.hooks 生成本机配置，python -m tools.check_online 会访问公开接口。tools.check_audio 会影响真实系统音量，禁止加入常规回归。
- 最新状态见 docs/开发进度.md、测试与验收记录.md、已知问题.md、部署与使用说明.md。前端检查执行 node --check web/display/app.js 和 node --check web/admin/admin.js。
- native/__init__.py 需在首次导入 comtypes 前选择 MTA。不要将封面读取放回采样循环。python -m tools.check_spotify 会接管看板、跳转进度、暂停、恢复并切歌，仅在明确进行实机验收时手动运行。
- WorkBuddy 用户级 Hook 仅经用户授权安装。tools.hooks 默认只生成，install / remove 变更前在用户配置目录备份，绝不收集或记录 stdin 原文。测试用 tests/test_buddy.py 的临时目录，不向在线服务注入模拟事件。


## V2 实施约定
当前以 docs/单屏版 下的需求与验收清单为依据，在原目录迭代。照片和卡片在 services/library.py 独立计时，暂停保留歌词。effects 是持久共享开关。旧版任务表只用于恢复完整性检查。正式入口 web/display，web/preview 仅为早期示意。隔离检查用 python -m tools.check_layout 和 python -m tools.check_stability。发布排除用户数据及私有备份。
