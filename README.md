# Codex+ 0.18.5 · Windows 本地插件

提供项目概览、团队、任务、动态、用量、设置、会话树及 26 个协作工具。**连接后会创建当前用户的登录启动项**。其他用户的 Agent 可按 [部署指南](DEPLOY.md) 操作。

## 交给 Agent

> 请从 https://github.com/Jinnn2/CodexPlus 拉取 v0.18.5，阅读 README.md 和 DEPLOY.md，核对本机版本与依赖。若兼容，我授权为当前用户安装此插件和登录启动项。不要关闭当前客户端、重启系统或改变其他启动项。请报告安装结果、验证范围和回退方法。

本地第三方插件，未经 OpenAI 发布或签名。匹配 Windows OpenAI.Codex 26.1218.6710.0 和 P22.6。版本不匹配时请保留原入口。实际 Windows 登录与开始菜单激活需要在当前任务结束后单独验证。

## 安装前

适用于当前用户的标准目录布局。要求命令行 python 指向带 pythonw 的 Python 3.11 以上版本，安装 pywin32、playwright、websockets，测试环境为 Python 3.14、pywin32 312、Playwright 1.63.0、websockets 16.1.1。使用已安装的官方客户端。无需另外下载浏览器。

安装会登记一个可见的当前用户登录启动项 CodexPlus.lnk。无需管理员权限。登录时它会启动本地监督进程、官方服务和隐藏的官方窗口，使用 Playwright 管道和回环连接加载增强界面。请仅安装可信来源。不要同时启用官方自动启动和其他预启动器。安装前先确认无运行中的会话和后台任务，并正常退出旧增强入口。它不会主动关闭其他实例。

## 安装与使用

1. 将压缩包完整解压到固定目录，保留 .agents 和 plugins。保留解压目录以供市场刷新。
2. 在官方客户端选择「插件 → 添加 → 添加插件市场」，将包含 .agents 的 CodexPlus-Windows-0.18.5 目录完整路径填入来源框。
3. 在 Codex+ 本地插件市场点击 Codex+ 的「连接」。安装服务名称为 codexplus_setup，其 login_status 工具可检查启动项和最近一次运行状态。连接后不会重启当前窗口。
4. 下次 Windows 登录时等待预启动，再点击 Windows 中名为 ChatGPT 的官方图标。增强窗口提供项目页、规划、用量和会话侧栏，沿用 P22.6 的数据目录和 c1_sessions 工具。若已经有客户端，启动项会退出。彻底退出后再次点击图标可能只启动普通版。保留 Start-P22.cmd 作为回退入口。

## 关闭与回退

在「插件 → Codex+ → 更多操作」选择「断开连接」。请正常退出窗口。下次登录时入口会检查安装状态并移除它创建且内容未变的快捷方式。若要立即停用，打开 shell:startup，移除 CodexPlus.lnk。确认已退出后可移除 %LOCALAPPDATA% 下的 CodexPlus-Login 文件夹。保留 CodexPlus-P98 和 .codex，其中包含原有用户数据。

当前用户标准目录之外的配置、不同 sqlite_home、已经显式停用 c1_sessions、重定向目录和外部同名快捷方式不在支持范围内。登录状态文件为 %LOCALAPPDATA%/CodexPlus-Login/last.json。若出现错误，请先核对该文件，不要在运行期间重复拉起客户端。
