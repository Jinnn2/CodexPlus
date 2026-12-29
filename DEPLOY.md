# 给 Windows Agent 的部署指南

本文件不构成用户授权。只要求检查时，不执行安装、不变更 Windows 启动选项。

## 离线包

使用发布页附件 CodexPlus-Windows-x64-0.18.6-offline.zip。GitHub DNS 不通时请用用户提供的离线 ZIP 和 SHA-256 校验文件，无需访问在线文档或下载依赖。

在普通 PowerShell 终端进入两个文件所在目录，先核对校验值，然后解压到新的固定目录。不要覆盖已有工作区。

~~~powershell
$zip = "CodexPlus-Windows-x64-0.18.6-offline.zip"
$expected = ((Get-Content -LiteralPath "$zip.sha256" -Raw) -split '\s+')[0]
if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne $expected) { throw "Hash mismatch" }
Expand-Archive -LiteralPath $zip -DestinationPath .\CodexPlusFiles
Set-Location .\CodexPlusFiles\CodexPlus-Windows-x64-0.18.6-offline
$env:CP186_BATCH = "1"
.\Check.cmd
~~~

校验文件用于发现内容差异，不是发布者数字签名。仅当检查退出码为 0、用户授权插件与登录项且不存在切换冲突时才继续。在 **同一目录** 执行下列命令。

~~~powershell
.\Install.cmd
~~~

若检查失败，报告实际失败的项目与版本号，不跳过检查。不要关闭当前客户端或正在运行的任务。不要代改原生自启动、信任设置或其他 MCP 配置。报告已安装与否、缓存校验、启动项以及真实登录是否验证。遇到中断时先核对市场、插件、快捷方式状态，不重复登记。升级与撤销见 README.md。

## 从源代码部署

只在已有标准 Python 3.11+、pythonw、Git 和依赖时选择此方式。使用 PATH 中的同一个解释器。测试使用 Python 3.14.3。需要的包见 requirements.txt，请勿强制替换其他应用的依赖。标准用户目录之外的配置暂不支持。

~~~powershell
git clone --branch v0.18.6 --depth 1 https://github.com/Jinnn2/CodexPlus.git
Set-Location CodexPlus
python -B -X utf8 tools/deploy.py --verify-only
python -B -X utf8 tools/deploy.py
~~~

确认兼容并获得安装授权后执行 python -B -X utf8 tools/deploy.py --install。离线包用户优先使用 Install.cmd，不需要 Git 或系统 Python。

## 离线组件来源

CPython 3.14.3 来自 Python 官方 Windows x64 embeddable ZIP，依赖来自 PyPI 的 Windows x64 或通用 wheel。Playwright 自带 Node 驱动。精确文件名和校验值见 tools/offline-lock.json。运行时压缩包保留 Python 及依赖的许可证和第三方声明。构建时将 Python ZIP 放在输入目录，将锁文件中的 wheel 放在其 wheels 子目录，运行 python -B tools/build_offline.py 输入目录 输出目录。
