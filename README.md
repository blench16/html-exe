# HTML2EXE

将单页 HTML 或本地网页文件夹打包成 Windows 桌面程序。打包器内置 Python、PyInstaller 和 pywebview；生成后的应用把网页压入 EXE，并优先使用 Microsoft Edge WebView2 显示页面。

## 功能

- 选择 `.html` / `.htm` 文件，设置应用名、窗口尺寸和 EXE 保存位置。
- 可将 HTML 同目录的 CSS、JavaScript、图片等资源一起打包。
- 可把 HTML 引用的在线脚本和样式表下载到本地，方便离线打开。
- 输出文件采用原子写入；覆盖已有 EXE 前会询问。
- 运行时校验附加数据的 SHA-256，并在解压前检查 ZIP 路径、重名文件、符号链接和解压体积。
- 首选 Edge WebView2；启动失败时尝试 Edge 或 Chrome 的应用窗口。

## 使用

直接打开 `HTML2EXE.exe`，选择网页入口文件。若网页依赖旁边的资源文件，勾选“同时打包 HTML 所在文件夹”。确认软件名称、窗口尺寸和输出位置后开始打包。

如果页面需要网络访问，保留在线链接即可；勾选“把在线脚本和样式下载到本地”后，打包器会尝试把 HTML 中的远程 `<script src>` 和样式表保存到应用包中。失败的资源会保留原在线地址并写入日志。

生成的程序第一次启动时会把网页文件解压到 `%LOCALAPPDATA%\HTMLApps`。运行电脑需要 Microsoft Edge WebView2 Runtime；若不可用，程序会尝试启动 Edge 或 Chrome。页面自身如果依赖在线 API、登录服务或跨域能力，离线打包不会替代这些网站服务。

## 从源码构建

需要 Windows、Python 3 和可联网安装依赖。运行：

```bat
build_all.bat
```

构建产物位于 `dist\HTML2EXE.exe`。脚本将工作文件保存在 `build\`，不会清空整个 `build` 或 `dist` 目录。

## 格式限制

- 网页和打包文件夹总量上限为 300 MB；生成程序解压数据上限为 350 MB。
- 打包文件夹会跳过 `.git`、`node_modules`、缓存目录和隐藏目录。
- 不支持把 Node.js 服务端项目直接变为原生应用；请先构建成静态网页，再选择构建产物中的 HTML。
- 输出程序是 Windows 可执行文件，无法在 macOS 或 Linux 上运行。
