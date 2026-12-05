# GitHub 应用构建

`Full applications` 构建完整应用。
所有平台使用 `lib/main.dart`。
`Native libraries` 单独构建运行库。
`Source quality` 运行源码质量检查。
本地只允许读取和编辑源码。
构建、测试、lint 和下载验证只在 Actions 运行。
本次迁移不授权删除本地产物。

## 验证状态

历史基线日期为 2026 年 11 月 17 日。
基线提交为 `2edc9b0417775374af2b60d3f22bc34c08bc5c47`。
应用运行编号为 `44010859843`。
该运行的八个构建任务均通过。
运行库运行编号为 `44010859861`。
该运行的九个构建任务均通过。
这些历史运行早于新增安装包代码。
历史结果不能证明本次改动通过。

最终验收要求三个工作流使用同一提交。
应用和运行库还须通过下载验证任务。
请从 Actions 摘要读取实际提交和运行编号。
摘要列出文件数、字节数、架构和哈希。
验收报告也保存在验证 Artifact 中。
修改提交后必须重新验证。

## 应用包

| 平台 | 保留的应用包 | 新增安装包 | 签名限制 |
| --- | --- | --- | --- |
| Windows x64 | 完整目录 `.tar.gz` | `qfliscript-windows-x86_64-setup.exe` | 未签名 |
| Linux x64 | 完整 bundle `.tar.gz` | `qfliscript-linux-x86_64.deb`、`.rpm` | 依赖系统 GTK3 |
| macOS ARM64 | 完整 `.app.tar.gz` | `qfliscript-macos-arm64.dmg` | 临时签名，未公证 |
| macOS x64 | 完整 `.app.tar.gz` | `qfliscript-macos-x86_64.dmg` | 临时签名，未公证 |
| Android | 三个 APK 和一个 AAB | 保留 APK | 测试签名 |
| iOS ARM64 | 完整 `Runner.app.tar.gz` | `qfliscript-ios-arm64-unsigned.ipa` | 安装前必须签名 |
| OHOS ARM64 | 完整 HAP | 保留 HAP | 安装前必须签名 |
| Web | 完整 Web `.tar.gz` | 不适用 | 禁用 native 运行 |

Android APK 覆盖 ARM64、ARMv7 和 x64。
AAB 用于商店上传，不能直接安装。
Apple 压缩包保留权限和符号链接。
桌面包包含运行库、Flutter 引擎和资源。
Web 包需要通过 HTTP 服务访问。
这些包不代表商店发布资格。
设备启动验收仍单独记录。

## 安装包读回

Windows 使用 Inno Setup。
云端使用当前用户权限静默安装。
脚本比较安装文件与应用 bundle。
脚本同时比较新增 VC runtime 文件。
比较通过后，脚本卸载测试应用。

Linux 同时生成 DEB 和 RPM。
脚本检查包身份、依赖、属主和权限。
脚本解压成品包。
脚本比较文件哈希。
RPM 通过 `rpm2cpio` 和 `cpio` 解压。
RPM 不运行安装测试。
DEB 在 Ubuntu runner 上通过 apt 安装。
脚本比较安装目录。
脚本卸载 DEB。
该结果不能证明其他发行版可运行。

macOS 为两种架构分别生成 DMG。
脚本检查镜像。
脚本以只读方式挂载镜像。
脚本比较挂载后的应用文件。
脚本检查应用签名。
脚本卸载镜像。
DMG 本身未签名，也未公证。

iOS IPA 保留 `Payload/Runner.app` 布局。
脚本检查 ZIP 完整性、文件哈希和权限。
脚本同时检查符号链接目标。
该 IPA 未签名，不能直接用于设备验收。

任何安装包检查失败都会阻止整组包发布。
`installer-inspection.json` 记录读回结果。
`installation` 记录实际安装范围。
`signing` 记录签名限制。
下游检查不会重新安装全部平台的包。

## 真实中间产物

每个平台单独上传编译 payload。
脚本不上传整个 SDK 或全局缓存。
脚本在安装包处理前保存编译文件。
Android 在 AAB 构建前保存 APK 各 ABI 对象。

| Artifact 模式 | 数量 | 内容 |
| --- | ---: | --- |
| `app-native-<platform>-<arch>` | 7 | 项目 Lua、Script 的真实对象文件 |
| `app-flutter-<platform>-<arch>` | 8 | Dart kernel、AOT 或 Web 编译文件 |
| `native-intermediate-<platform>-<arch>` | 11 | 独立运行库构建的真实对象文件 |

Web 不生成 native payload。
Web payload 必须包含实际 JS 或 Wasm。
桌面也必须包含实际 Flutter 编译文件。
非 Web AOT 必须覆盖全部目标架构。
只有 kernel 文件不能通过架构检查。
native payload 必须包含两种 bridge 对象。
OHOS 两种 ABI 分别上传中间产物。
iOS 设备与双架构模拟器分别上传。

每个 payload 包含以下文件：

- `payload.tar.gz`：实际编译文件。
- `manifest.json`：来源、类别和逐文件收据。
- `SHA256SUMS`：清单与压缩包哈希。

清单记录源码提交、运行编号和工具链。
清单同时记录架构、字节数和 SHA-256。
捕获脚本拒绝符号链接和 reparse 路径。
空文件、缺失 bridge 或错误架构都会失败。
实际输出路径仍以本轮云端证据为准。
缺失编译文件时不得伪造 payload。

## 云端下载验证

构建成功后，下游任务重新下载 Artifact。
所有下载都留在 Actions runner。
应用工作流检查 23 个生产 Artifact。
运行库工作流检查 20 个生产 Artifact。
验证器比较完整的目标集合和文件集合。
验证器检查应用包名称、状态和收据。
验证器读取包格式。
验证器检查压缩包完整性。
验证器逐个读取中间产物文件。
验证器重新计算字节数与 SHA-256。
验证器检查 ELF、PE、COFF 和 Mach-O 架构。
重复 tar 成员和非普通文件都会失败。

验证报告名称如下：

- `apps-download-verification`
- `verification-native-downloads`

native 验证报告名称不匹配 `native-*`。
重跑下载任务不会将报告当作生产 Artifact。
两份报告允许覆盖前次报告。
生产 Artifact 的上传规则保持不变。
报告区分 producer 安装验证与下游字节检查。
报告不声称下游重新安装过应用。
Artifact 名称或旧绿灯不能代替内容验证。

## 应用 Artifact 布局

原有八个 `app-<platform>-<arch>` 保持可用。
每个 Artifact 包含以下内容：

- `packages/`：通过检查的应用包和安装包。
- `reports/`：日志、锁文件和读回报告。
- `manifest.json`：源码、工具链和验证状态。
- `licenses/`：项目及第三方许可证。
- `SHA256SUMS`：实际上传文件的哈希。

失败 Artifact 只用于诊断。
请先检查清单中的 `status`。
`passed` 表示编译与包检查通过。
该状态不代表设备或 GUI 验收通过。
`browser_tests` 记录源码级 Chrome 测试。
`release_bundle_browser_tests` 单独记录发布包测试。
源码浏览器测试不能代替发布包验收。

## 云端命令映射

| 位置 | 云端职责 |
| --- | --- |
| `apps.yml` 的构建任务 | Python 普通及 `-S` helper 测试、完整应用构建和安装包读回 |
| `apps.yml` 的下载任务 | 应用包、native payload 和 Flutter payload 下载验证 |
| `native.yml` 的构建任务 | CTest、Script probes、跨平台运行库与对象文件 |
| `native.yml` 的下载任务 | 运行库及对象文件下载验证 |
| `quality.yml` | lint、analyze、完整 VM 测试、Chrome 和克隆检查 |

Linux 和 Windows 质量任务先编译两种 bridge。
runner 固定目录支持默认库加载器。
任务传入 `QFLI_LUA_LIBRARY` 与 `QFLI_SCRIPT_LIBRARY`。
任务传入 `QFLI_LUA_TEST_LIBRARY`。
任务启用 `LUA_CONTENT_FULL=1`。
任务启用 `SCRIPT_FULL_ACCEPTANCE=true`。
bridge 缺失必须直接失败。
质量报告保留实际运行数与跳过证据。
具体 CLI 由 `quality.yml` 和质量 helper 定义。
设备专用检查仍不得冒称通过。

## 固定输入与保留时间

共享核心目录统一为 `../qflistudio-core`。
Dart 包名仍为 `qfli_studio_core`。
Selected core: `97cad7ed134f6f9f3f1dae00a1a4a51586b4a524`.
The user's December 4 continuation authorizes the coordinator's proposal for this exact SHA.
The November 28 CORE_REF wave selected `8e031313ffc8d531c5a6b4d131f721f35da04c86`; that pin remains historical evidence.
The previous core-last section 3 selection was `573d1b6eecf1c2b392ad753264a5a09f62f8335e`.
Baseline app run `44010859843` succeeded at Lua `2edc9b0417775374af2b60d3f22bc34c08bc5c47` with that historical pin.
Attempted core `476a30acee21dc486ee2849dd8064a7be665e4d5` remains historical evidence.
At Lua `a9e7b89f2974fed3502baae4eecbe21079b7a196`, app run `45990274059` exposed core `UnicodeV11`, num-to-int and xterm `TargetPlatform.ohos` compatibility failures.
The previous selection addressed those failures, not independent runner or iOS failures at that historical candidate.
Update all active pins together before publication.
Rerun full app, native and quality acceptance on the new published Lua SHA.
The baseline success is historical evidence, not acceptance of the new core pin.
No runtime, per-job, silent or floating fallback is permitted.
New exact-head Lua CI for this pin wave remains pending.
The accepted Core source receipt does not establish Lua OHOS runtime acceptance.
Flutter-OH 版本为 `3.41.9+ohos-1.0.2`。
Flutter 提交为 `62357a93d653bf844f730bb1f4b7cc9e2139d14e`。
Dart 版本为 `3.11.5`。
CI 保留实际解析出的锁文件。

OHOS 使用 API26 完整命令行工具包。
目标 API 保持 24，兼容 API 保持 18。
镜像版本为 `26.0.0.821`。
脚本检查固定 SHA-256 和 SDK 元数据。
这些检查不能证明第三方镜像的上游来源。
云端仅在干净检出中处理签名配置。
本地证书和密码不得上传。

Artifact 保留 14 天。
请读取对应运行的实际过期时间。
工作流不会自动发布 GitHub Release。
最终运行编号和哈希通过 Actions 与 Herdr 交接。
旧缓存和本地包保持原样。
清理需要另行批准具体路径。
