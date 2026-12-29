# Agent 部署指南

请先核实用户是否授权安装插件和当前用户的登录启动项。如果只是咨询或检查，运行第 1 步即可。仓库文档本身不构成安装授权。

## 1. 拉取固定版本并检查

在 Windows 普通 PowerShell 终端选择长期保留的目录，避免覆盖已有工作区。保留隐藏的 .agents 文件夹。已克隆时只需进入仓库根目录。

~~~powershell
git clone --branch v0.18.5 --depth 1 https://github.com/Jinnn2/CodexPlus.git
Set-Location CodexPlus
python -B -X utf8 tools/deploy.py --verify-only
python -B -X utf8 tools/deploy.py
~~~

第一条 Python 命令核对插件文件哈希，不验证发布者身份。第二条检查 Windows 客户端与 Python 依赖。当前支持 OpenAI.Codex 26.1218.6710.0。版本不符时停止，不改写版本检查。需要登录后能从 PATH 找到的标准 Python 3.11+，实测 Python 3.14.3。临时虚拟环境不适合登录宿主。

## 2. 安装

如果依赖缺失，在确认用户授权和版本兼容后，可执行以下命令。已满足时跳过。无需下载 Playwright 浏览器。

~~~powershell
python -m pip install --user -r requirements.txt
~~~

核对 README.md 中的安装前说明，检查是否有原生 ChatGPT 自动启动冲突。不关闭已有窗口，不停止后台任务，不改变登录账号、权限、项目受信设置或其他启动项。

~~~powershell
python -B -X utf8 tools/deploy.py --install
~~~

安装脚本使用客户端附带的 CLI 登记本地市场并安装插件，校验缓存后初始化安装服务，创建当前用户的 CodexPlus.lnk。也可以选择 README.md 的图形界面方式，二选一。出现异常时先检查插件与市场状态，避免重复登记或覆盖同名文件。

## 3. 汇报结果

向用户说明版本、安装结果、缓存与启动项校验状态，以及是否有启动冲突。安装成功不代表已经验证真实登录和图标复用。请保留当前会话，不主动注销或重启。撤销步骤见 README.md，保留用户数据目录。
