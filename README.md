# Codex+ 0.18.6 · Windows x64

用于 Windows 官方客户端的第三方本地插件。包含 P22.6 的项目页、会话树、角色、规划助手、用量统计、动态与协作工具。未获 OpenAI 签名或认证。

**[下载离线安装包](https://github.com/Jinnn2/CodexPlus/releases/download/v0.18.6/CodexPlus-Windows-x64-0.18.6-offline.zip)** · [SHA-256](https://github.com/Jinnn2/CodexPlus/releases/download/v0.18.6/CodexPlus-Windows-x64-0.18.6-offline.zip.sha256) · [Agent 部署指南](DEPLOY.md)

请下载名称带有 **offline.zip** 的附件。GitHub 自动生成的 Source code 和 git clone 只包含源码，没有内置 Python。若目标网络无法连接 GitHub，可在其他机器上下载离线包及校验文件，直接传给目标用户或 Agent。

## 兼容性

- 支持范围为 Windows x64 的 OpenAI.Codex **26.1218.*.* 系列**，每次登录启动重新检查。实测构建为 26.1218.6710.0 与 26.1218.14179.0。
- 同系列其他构建按能力检测放行。检查应用包身份、程序入口、侧栏及项目标记、单实例与服务连接标记、官方服务导出的 JSON Schema。通过时标记 capability-checked，不代表完成真实窗口验收。
- 跨系列或缺少关键接口时停止增强启动，保留官方入口。请勿降级、强行跳过检查或覆盖权限。若不兼容，请提供 Check.cmd 输出和客户端版本，不要发送账户凭据或聊天记录。
- 实测在私有 Windows 桌面进行，目标版本使用该构建的真实应用文件及合成会话。尚未验证所有用户的真实登录、无参数的开始菜单 AppX 激活、账号权限和外部 SSH 任务。

## 离线安装

1. 需要已经安装的 Windows 官方客户端。将 ZIP 完整解压到固定的本地短路径，保留 .agents、plugins 和 tools。尽量使用普通用户，不需要管理员权限。
2. 双击 **Check.cmd**。它在临时目录运行检测，不安装插件、不创建启动项。若提示 ChatGPT 自启动冲突，先核对 Windows 设置。不要在客户端升级、任务运行或会话繁忙时切换。
3. 阅读下方行为说明后，在官方「插件 → 添加 → 添加插件市场」填入解压后含 .agents 的根目录，点击「Codex+ → 连接」。也可双击 **Install.cmd** 使用本地 CLI 安装。两种方式选一种即可。
4. 无需安装 Python、Git、pip 或 Playwright 浏览器。已有 Python 3.9 可以保留。离线范围为插件安装和本地运行组件，不包括官方客户端下载、登录和远程模型服务。

## 日常使用与回退

安装服务 codexplus_setup 会为当前用户添加 CodexPlus.lnk 登录启动项，并把私有运行时放在 %LOCALAPPDATA%/CodexPlus-Login。安装不接管当前会话。下一次 Windows 登录时宿主会用 Playwright 的本地管道和回环服务预启动隐藏窗口，加载增强并注册 c1_sessions。原有项目数据保留在 CodexPlus-P98 和 .codex。不要同时使用多个启动器。

可调用 login_status 或查看 %LOCALAPPDATA%/CodexPlus-Login/last.json。ready 表示窗口已挂载。此时点击 ChatGPT 官方图标可尝试复用。若原生 ChatGPT 先启动，宿主会跳过本次启动。彻底退出后直接点击图标可能只启动原版。需要让增强优先时，请自行核对 Windows「设置 → 应用 → 启动」中的 ChatGPT 原生自启动。

升级旧版请先在客户端断开旧插件，移除旧的本地市场绑定，正常退出后再从新解压目录添加。安装器不会覆盖其他来源的同名市场。切换之前保留旧包便于回退。

卸载时选择「插件 → Codex+ → 更多操作 → 断开连接」。正常退出后，下次登录会清理自有且未经修改的快捷方式。也可以用 shell:startup 手动移除 CodexPlus.lnk。确认退出后可删除 CodexPlus-Login 和解压目录，保留 CodexPlus-P98 和 .codex。不要删除用户数据。

## 给 Agent 的请求

> 请按 Codex+ v0.18.6 离线包中的 DEPLOY.md 部署，先核对哈希和运行 Check.cmd。如果兼容，我授权为当前用户安装插件及登录启动项。不要改动其他启动项、权限或现有会话，不要注销、重启或强制关闭进程。请分别报告安装结果和仍待实际登录验证的项目。
