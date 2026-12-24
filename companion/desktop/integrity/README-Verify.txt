Antigravity Lang | AXZEN (@happy-games) | Companion 0.2.7 + Windows 2.6.6

先确认校验工具本身可信
请从作者独立发布的可信渠道取得校验工具包的 SHA-256。不要只相信下载站同时附带的校验值。
在解压工具包前，在下载目录的终端执行对应命令，并逐字比较完整的 64 位十六进制值。
Windows PowerShell   Get-FileHash .\Antigravity-Lang-Verification-Kit-0.2.7.zip -Algorithm SHA256
macOS                shasum -a 256 Antigravity-Lang-Verification-Kit-0.2.7.zip
Linux                sha256sum Antigravity-Lang-Verification-Kit-0.2.7.zip
如不一致、无法核实来源或系统报毒，请停止操作。不要关闭系统安全保护。

1. 解压可信工具包，双击 Verify.html，用新版浏览器打开。无需安装、联网或上传。
2. 把原名的程序 ZIP、源码 ZIP 或 Windows 2.6.6 EXE 单独拖入。不要先运行程序。
3. 只有显示校验通过，才表示与本次签名清单一致。浏览器不支持本地 Web Crypto 时请使用下方命令行工具。
4. 把通过的 ZIP 解压到全新空目录，不要覆盖旧文件。有条件时再检查解压目录。
   需要 Node.js 18 或更高版本，建议使用仍在维护的 LTS。请保留工具包中的清单和签名。
   node Verify.cjs "程序包完整路径.zip" "解压目录"
   第二个参数可省略。目录应包含 Antigravity Lang 文件夹或 .app 和同级文件。
   多出的文件（包括 .DS_Store）、缺失文件、文件内容或符号链接目标变化均会报错。
   不检查空文件夹、权限、扩展属性和其他文件系统元数据。请勿在校验后混入其他文件。

项目签名公钥 SHA-256 (DER SPKI)
73180dfe12e5c624f8cc9baa94f643f92abf507c059e5d6d3eb4daa0d2d35e8e
Verify.html 内置签名清单。Verify.cjs 读取同目录的 release.json 和 release.json.sig。
.sha256 供快速核对，不可单独证明来源。签名只证明文件与该密钥确认的版本一致。
此签名不代替杀毒扫描、Windows 代码签名或 Apple 公证。系统拦截时不要绕过。

Before you open the kit, compare its SHA-256 with the author's value from an independent,
trusted channel using the command above for your OS. Never rely on an untrusted mirror.
Open the trusted Verify.html offline in a current browser. Drop one original, unrenamed ZIP
or EXE before opening it. Stop on failure. No upload. A match is not a malware scan or OS approval.
For a second check extract to a fresh empty folder. Use a supported Node.js LTS (18+):
node Verify.cjs "path/to/archive.zip" "path/to/extraction-root"
The optional extraction root contains the entire archive. Extra files, even .DS_Store, fail.
Checks file contents and symlink targets, not empty directories, permissions or extended attributes.
Keep system protections on. Only these listed releases are supported. No private key is included.

Maintainers: restore companion/desktop/integrity under the repo root. Use Python 3.11+.
Review trusted.txt against build records before release.py prepare. Review release.json.
Only the release owner runs key.ps1 -Manifest <release.json> on the original Windows profile.
Run release.py finish, then test.py. In an isolated native graphical test session run
native.py <directory containing Verify.cjs, the manifests and all platform ZIPs>.
It verifies the archive and extraction before attaching the test probe to a temporary copy.
Do not ship the instrumented copy. Native smoke testing does not certify OS code signing.
