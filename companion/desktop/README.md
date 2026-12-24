# Antigravity Lang Companion 0.2.7 · Desktop preview

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/I4B52D1290)

© 2026 AXZEN (@happy-games)  
https://github.com/happy-games/antigravity-lang

## 第一次使用

1. 按设备系统和处理器选择一个 ZIP，解压整个文件夹。Windows 运行 Antigravity Lang.exe，macOS 打开 Antigravity Lang.app，Linux 运行 antigravity-lang。不要只复制 EXE。Mac 需 macOS 13 或更高版本。预览包没有开发者签名和公证。若系统拦截，请保留系统安全设置，改用离线网页。Linux 需要图形桌面和可用的 Chromium 沙箱，不要使用管理员身份启动。
2. 选择带 ★ 的系统推荐语言，或点击语言按钮，在卡片中选择其他语言。在搜索框里输入 Settings、设置或任一固定界面词条。左侧为英文，另一侧为所选译文。阿拉伯语界面自动镜像。缺少译文时保留英文。
3. 点 ☆ 收藏常用词条，点 ★ 取消收藏。点击上方“收藏”筛选。点“窗口置顶”让词典停在客户端旁边，再点一次取消。部分 Linux 窗口管理器可能忽略置顶请求。
4. 在助手窗口按 Ctrl+K 聚焦搜索，Ctrl+L 打开语言选择。Mac 用 Command 代替 Ctrl。快捷键只在助手窗口内有效。
5. “关于”里显示在常见安装位置找到的客户端，可以刷新或手动核对。Windows 和 Linux 选择包含可执行文件和 resources 的安装目录，Mac 选择 Antigravity.app。仅检查文件布局和应用清单，不能证明数字签名或最新版本。AppImage、沙箱和自定义安装可能无法识别，不影响词典使用。
6. 退出后删除解压的助手即可，无需还原客户端。语言和收藏在本机助手的应用数据目录中保存。搜索框不会主动读取剪贴板，程序不保存搜索内容。 

## Scope and safety

Extract the complete archive. Launch the EXE, APP or Linux executable. Use the language picker, search by English or translated UI text, and save frequent entries with ☆. The desktop app uses its own offline dictionary. It does not translate free-form content, replace the official interface, scan the screen, use accessibility permissions or interact with Google credentials. No patching, hotkeys outside the helper, automated translation of conversations or client changes. The separate Swift research preview is not included.

本版本是独立对照词典。927 条是已收录的固定界面词条数量，不代表覆盖客户端全部界面。部分翻译来自机器翻译，请核对权限、费用、删除操作等重要提示。程序不会自动读取对话、代码、命令、文件正文或密钥，也不要求登录。不要把敏感内容粘贴到搜索框。

请使用 Google 官方最新版，遵守适用条款。本项目未获 Google 背书，不附带 Google 客户端。使用者自行承担法律允许范围内的使用风险，法定不可排除的责任与权利不受影响。仅限非商业使用，分发须保留原作者、原项目网址、版权和许可全文，修改版须标注修改者、日期与改动。详见 LICENSE。Electron 和 Chromium 及其依赖适用各自许可，见 LICENSE.electron.txt 和 LICENSES.chromium.html。

- https://antigravity.google/download/
- https://antigravity.google/terms/
- https://github.com/electron/electron/releases/tag/v45.8.2

## Build from source

Python 3.11+. Build Windows executables on Windows to embed the application icon. Run from the extracted source root. The builder downloads the official Electron archives into build/ and checks the SHA-256 manifest before packaging. The default builds all six ZIP files. To build a single architecture, add --target win32-x64, win32-arm64, linux-x64, linux-arm64, darwin-x64 or darwin-arm64.

    python companion/desktop/package.py --download

Set ANTIGRAVITY_TEST_BROWSER to a local Chrome executable and install Node.js to run the isolated browser and fixture tests.

    python companion/desktop/test_release.py

Before public distribution, test on all six target devices. Verify startup, language preferences, offline search, Arabic layout, pinning, favorites, app detection and quit. Sign with your own verified developer identities and notarize the macOS apps before public distribution. Do not disable platform security mechanisms.
