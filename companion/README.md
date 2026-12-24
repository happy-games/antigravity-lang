# Antigravity Lang Companion · 0.1.0 预览

这是独立的界面词典，适用于 macOS、Linux、Windows。它不修改 Antigravity，不安装补丁，也不能把客户端所有页面直接替换成中文。使用前请从 [Google 官方下载页](https://antigravity.google/download/)获取最新客户端并遵守[服务条款](https://antigravity.google/terms/)。

## 直接查词

双击 `Antigravity-Lang-Offline.html`，用现代浏览器打开即可。第一次打开时按浏览器首选语言推荐，星号标记推荐项。下拉菜单可以切换 20 种语言。在搜索框输入 Settings 或 设置，即可对照英文和当前语言。只在浏览器允许时本地保存语言代码。词条覆盖率只计算已收录的固定文案。译文可能有误，重要操作请核对原文。

网页不联网、不要求授权、不读取屏幕、聊天、剪贴板或文件。网页内的搜索只筛选内置词典，不提供任意文本翻译。删除 HTML 即可移除网页文件。

## macOS 原生预览（待实机验证）

目标为 macOS 13 及以上，兼顾 Apple 芯片和 Intel。解压源码包后，在装有 Xcode 命令行工具和 Python 3.10+ 的 Mac 上，进入源码根目录并运行：

```sh
bash companion/build-mac.sh
```

生成 `dist/Antigravity Lang.app` 和 `dist/Antigravity-Lang-macOS-Preview.zip`。构建脚本使用本机临时签名，未做 Developer ID 签名和公证。不要关闭 Gatekeeper。若系统拦截应用，请用离线网页。正式分发前需完成签名、公证和真机验收。

源码包包含可手动运行的 GitHub Actions 工作流。上传源码时请包括隐藏目录 `.github`，在默认分支的 Actions 中运行 Build macOS preview，完成后下载 macOS-preview 构件。它不会创建 Release。

1. 打开助手即可查词。只有 Mac 原生版提供“悬停翻译”，默认关闭。
2. 需要此功能时打开开关。macOS 辅助功能是广泛的系统权限，只应授予你信任的构建。如不愿授权，保持关闭，普通查词仍可使用。
3. 将原名为 Antigravity.app 的桌面客户端切至前台，把指针移到按钮或菜单，匹配的词条会出现在助手浮窗。仅按前台进程、应用文件名、可执行文件名和资源路径筛选，不验证厂商签名。若窗口一直提示未检测到，请检查是否打开了另一个版本或其他应用。
4. 打开开关后每 0.45 秒查询指针下控件的辅助功能角色，仅读取指定类型控件的标题、说明或帮助文本，用完整词条匹配。不会读取输入框值或截图。控件名称可能含动态内容，未命中不会展示。应用没有暴露辅助功能标签时请手动查词。
5. 关闭开关或退出助手即停止查询。关闭开关不撤销已授予的系统权限，如需撤销请到“系统设置 → 隐私与安全性 → 辅助功能”手动关闭。此工具不安装后台服务。

### 发布前验收

- 在 Apple 芯片和 Intel 设备上分别验证启动、缩放、输入法、语言记忆与退出。
- 检查未授权、拒绝授权、允许后、撤销后四种情况，确认普通查词均可用。
- 在真实客户端测试菜单和按钮匹配、切换应用、最小化、退出及重新启动。
- 验证对话、代码编辑器、终端和密码框不会触发翻译。检查关闭开关后浮窗恢复普通层级。

## 维护与测试

执行 `python3 companion/build.py` 生成离线 HTML 和源码包。执行 `python3 companion/test_offline.py` 测试词典与包结构。设置环境变量 ANTIGRAVITY_TEST_BROWSER 为本机 Chrome 可执行文件的完整路径后还会运行离线界面测试。该测试不能验证 macOS 的辅助功能和签名。

原作者 AXZEN（@happy-games） · https://github.com/happy-games/antigravity-lang

非官方，未获 Google 背书。仅限非商业使用。请保留作者、原项目链接及随附 LICENSE。请自行评估翻译、权限和软件兼容性风险，在法律允许范围内自行承担使用后果。依法不得排除的责任与用户权利不受影响。
