# HTML2EXE

<img src="assets/html2exe.png" width="96" height="96" alt="HTML2EXE 图标">

将静态 HTML 网页打包为 Windows EXE。可设置应用名称、窗口尺寸、输出位置和 EXE 图标。

从 [最新发行版](https://github.com/blench16/html-exe/releases/latest) 下载 `HTML2EXE-Setup-v0.7.0.exe`。运行安装向导，选择安装位置和快捷方式选项。安装完成后可从所选位置启动。

## 本次更新

- 生成的 EXE 默认使用通用应用图标，与 HTML2EXE 工具图标区分。可选择 ICO 或 PNG 覆盖，也可恢复默认图标。
- 移除图标栏中的默认图标提示文字。桌面快捷方式使用生成 EXE 的图标。
- 默认收集 HTML、CSS 和 JavaScript 中可识别的本地资源。整个文件夹打包移至高级选项。
- 动态加载的文件可通过“补充资源”手动添加。超过 300 MB 时会提示当前文件。
- 界面仅保留“下载目录”作为生成 EXE 的保存位置。

- 新增 Windows 安装包。安装向导可选择安装目录，以及是否创建桌面或开始菜单快捷方式。
- 安装完成后不会自动启动 HTML2EXE。请从所选安装目录或快捷方式启动。

- 新增下载目录选择，默认使用 Windows 下载文件夹，打包完成后显示 EXE 的完整路径。
- 可勾选创建桌面快捷方式，默认开启。已有同名快捷方式时会使用新的名称。
- 打包完成后不自动打开 EXE。可点击“在文件夹中显示”查看文件。
- 添加 HTML2EXE 专属图标，应用于打包工具和默认启动器。用户仍可为输出 EXE 选择自己的图标。

- 支持选择 ICO 或 PNG 图标，并写入生成的 EXE。
- 软件名称会同步到默认 EXE 文件名。手动指定输出路径后保留该路径。
- 新增默认开启的轻量模式，使用系统 Edge 或 Chrome。关闭后可使用 WebView2 模式。
- 更新构建脚本，加入两种启动器和自动测试。

本机测试中，轻量启动器约 10.19 MiB，WebView 启动器约 14.71 MiB。实际生成文件还包含网页资源，大小会随内容变化。

## 使用

打开 `HTML2EXE.exe`，选择 HTML 文件，填写软件名称并按需选择图标和生成文件的保存目录。输出文件名会随软件名称更新。勾选“打包后创建桌面快捷方式”可为生成的 EXE 创建快捷方式。

- 图标支持 ICO 和 PNG。推荐使用包含多种尺寸的 ICO。PNG 须为不超过 256×256 的正方形、8 位 RGB 或 RGBA 图片。
- 轻量模式默认开启，使用电脑上已安装的 Edge 或 Chrome。生成文件较小，浏览器窗口图标可能由浏览器决定。
- 关闭轻量模式后，程序优先使用 WebView2 窗口，启动失败时尝试 Edge 或 Chrome。使用 WebView2 需要安装相应运行时。
- 默认自动收集网页引用的本地文件，包括常见的 HTML 属性、CSS `url()` / `@import` 和相对路径 JS 导入。动态生成的路径可能无法自动识别，可用“补充资源”选择文件。
- 需要所有文件时，可勾选“打包整个 HTML 文件夹（高级）”。该选项也会包含无关文件，可能超过 300 MB。建议把网页资源放在独立文件夹中。
- 本地资源需位于 HTML 所在文件夹或其子目录内。下载目录用于保存生成的 EXE。
- 在线脚本和样式可尝试下载到包内。下载失败会保留原链接。在线 API、登录服务等仍需要网络。

首次运行会将网页资源解压到 `%LOCALAPPDATA%\HTMLApps`。文件夹打包会跳过 `.git`、`node_modules`、缓存目录和隐藏路径。网页及资源总量上限为 300 MB。

## 从源码构建

在 Windows 上安装 Python 3，运行 `build_all.bat`。脚本在 `.venv_build` 内安装 PyInstaller 和 pywebview，构建两种启动器及图形打包器。产物位于 `dist`。

也可在已安装依赖的 Python 环境中依次运行以下命令。

```bat
python -m PyInstaller --noconfirm --workpath build\browser --distpath dist stub_browser.spec
python -m PyInstaller --noconfirm --workpath build\stub --distpath dist stub.spec
python -m PyInstaller --noconfirm --workpath build\builder --distpath dist HTML2EXE.spec
python -m unittest discover -s tests -v
```

制作安装包需要 Inno Setup 6.5 或更新版本。在构建好 `dist\HTML2EXE.exe` 后运行 `build_installer.bat`。安装包输出到 `dist\installer`。

`installer/ChineseSimplified.isl` 来自 [Inno Setup 官方语言文件](https://github.com/jrsoftware/issrc/blob/main/Files/Languages/ChineseSimplified.isl)，保留原作者署名。
相关许可声明保存在 `installer/INNO-LICENSE.txt`。

Windows 图标写入和 EXE 构建需在 Windows 上执行。输出仅适用于 Windows。项目面向静态网页，Node.js 服务端项目需先生成静态构建产物。

## 文件说明

- `builder.py` 提供图形界面、资源收集和打包流程。
- `exe_icon.py` 处理 ICO、PNG 和 Windows EXE 图标。
- `stub.py`、`stub_browser.py` 分别提供 WebView 和轻量启动入口。
- `payload.py` 负责写入和读取附加网页数据。
- `*.spec` 和 `build_all.bat` 用于构建，`tests` 包含自动测试。
- `assets` 保存图标 PNG、ICO 和可重新生成图标的 PowerShell 脚本。
- `windows_shell.py` 获取 Windows 下载与桌面目录，并创建快捷方式。
- `web_assets.py` 收集网页引用的本地资源。

网页内下载文件的保存位置由 WebView2 的保存对话框或系统浏览器管理。打包器中的下载目录用于保存生成的 EXE。
