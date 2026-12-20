# 开发者指南 · 构建与复验

[回到项目首页](../README.md) · [下载成品](https://github.com/yulia02221/BossInterview-Local/releases/latest)

只体验桌面功能时，下载发布页的 Windows 包即可。代码仓库包括本地适配层、桌面启动器、资料准备脚本和自动化检查。构建还依赖有权使用的 2.6.6 客户端资源和字节码。仓库未收录安装包、解包目录、运行时或个人配置。

## 1. 准备环境

在 Windows x64 的新工作目录打开 PowerShell。准备开发用 Python 3.11、Node.js 和 npm、.NET Framework 4.8 及 WebView2。命令从仓库根目录运行。源码和脚本需要 UTF-8，路径中可以包含中文。

| 输入 | SHA-256 |
| --- | --- |
| BossInterview 2.6.6 对应的 Windows 安装包 | `51302eb10555b62b4fff5b9267ce2c13c939183621a73cb415b995861d99a0eb` |
| [CPython 3.13.12 Windows embeddable x64](https://www.python.org/ftp/python/3.13.12/python-3.13.12-embed-amd64.zip) | `76f238f606250c87c6beac75dccd35ee99070a13490555936abb6cb64ecce3d0` |

## 2. 准备本地依赖

以下命令中的安装包路径请换为本机实际路径。`unpack.py` 在读取文件后先核对摘要，再逐项校验内容。`recover.py` 依赖 3.13 的字节码格式，需使用下方指定的嵌入版解释器。仅处理来源可信且有权使用的输入。

```powershell
$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
$installer = 'D:\inputs\BossInterview-Setup-latest.exe'
python tools/unpack.py $installer
if ($LASTEXITCODE) { throw 'Installer preparation failed' }

$pythonUrl = 'https://www.python.org/ftp/python/3.13.12/python-3.13.12-embed-amd64.zip'
Invoke-WebRequest -Uri $pythonUrl -OutFile tools/python.zip
if ((Get-FileHash tools/python.zip).Hash -ne '76F238F606250C87C6BEAC75DCCD35EE99070A13490555936ABB6CB64ECCE3D0') {
    throw 'Unexpected Python archive'
}
Expand-Archive -LiteralPath tools/python.zip -DestinationPath tools/python313
./tools/python313/python.exe -X utf8 tools/recover.py
if ($LASTEXITCODE) { throw 'Module preparation failed' }
python tools/prepare.py
if ($LASTEXITCODE) { throw 'Resource copy failed' }
```

## 3. 整理界面资源并编译

`Standalone/build.py` 使用特定版本的前端文件与行位置。下面用固定的 Prettier 版本生成 UTF-8 文件并核对摘要，以避免换行或格式差异导致错位。

```powershell
npm.cmd install --no-save --no-package-lock --ignore-scripts --prefix tools/rea prettier@3.10.3
if ($LASTEXITCODE) { throw 'Prettier installation failed' }
New-Item -ItemType Directory -Path report/frontend -Force | Out-Null
$js = 'index-BgWLpiqB.js'
Copy-Item -LiteralPath "client/_internal/bossinterview/web/frontend/dist/assets/$js" -Destination "report/frontend/$js"
node tools/rea/node_modules/prettier/bin/prettier.cjs --no-config --end-of-line lf --write "report/frontend/$js"
if ((Get-FileHash "report/frontend/$js").Hash -ne '5F3B8FE085860ED8724D484471549FCE5DAA05709FE646F3279A7197DF359182') {
    throw 'Unexpected frontend input'
}
python Standalone/build.py --refresh --pack
if ($LASTEXITCODE) { throw 'Build failed' }
Get-FileHash Standalone/BossInterview-Local.exe
```

产物在 `Standalone/BossInterview-Local.exe`。启动器由系统 Framework64 下的 C# 编译器生成。归档时间戳与编译元数据可能影响构建摘要。请用发布页的 SHA-256 核对下载件，独立构建后以功能复验为准。

## 4. 自动化复验

安装 Google Chrome。`check.py` 默认使用 `C:\Program Files\Google\Chrome\Application\chrome.exe`。只复验发布版时可将下载的 EXE 放入 `Standalone`，跳过上述构建流程并运行前两个检查。

```powershell
python -m pip install playwright python-docx
python Standalone/check_examples.py
python Standalone/check.py --verify --exe
./Standalone/runtime/python/python.exe -X utf8 Standalone/check_browser.py
```

| 脚本 | 测试方式与范围 |
| --- | --- |
| [check_examples.py](../Standalone/check_examples.py) | 在新工作区启动 EXE 的本机服务，用 Chrome 上传随附简历、导入 CSV 两次、保存手写草稿、检查两种下载文件和重启后的岗位数量。截图写入 `Standalone/checks` |
| [check.py](../Standalone/check.py) | 本机协议测试服务返回固定数据，核对请求、审批、存储、格式转换和配对权限。测试用字符串不具备外部服务权限。脚本不会随 EXE 打包 |
| [check_browser.py](../Standalone/check_browser.py) | 需要本地构建目录，使用独立浏览器目录和本地测试页验证浏览器集成，不访问实际招聘账号 |

## 5. 排查问题

- 首次启动看不到窗口时，检查 WebView2 和当前用户目录的写入权限。日志位于 `%LOCALAPPDATA%\JobDeskLocal` 下的 `desktop.log` 与 `runtime.log`。
- 开发时使用独立的 `BI_LOCAL_ROOT` 目录。不要将日志、密钥、浏览器目录或个人简历提交到 Git。
- 若安装包或前端摘要不同，先检查输入版本。构建脚本依赖该版本的接口与页面结构。
