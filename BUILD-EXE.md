# 灵犀 OCR 0.1.2：Windows EXE 构建与故障排查

本版本修复了 Inno Setup 安装包阶段的构建诊断与兼容性问题。产物为：

- `installer/LingxiOCR-Setup-Windows-x64.exe`：安装程序。
- `installer/LingxiOCR-Portable-Windows-x64.zip`：便携版程序目录。

## GitHub Actions 构建

1. 将本项目**全部文件**（包括 `.github` 隐藏目录）上传到仓库根目录。
2. 打开 GitHub 仓库的 **Actions** 页面。
3. 选择 **Build Lingxi OCR Windows Installer**，点击 **Run workflow**。
4. 成功时，在 Artifacts 下载 `LingxiOCR-Windows-x64`。
5. 如失败，打开 `LingxiOCR-build-diagnostics` 下载 `innosetup-compile.log`。日志现在会保留 Inno Setup 编译器输出，而不只是显示 PowerShell 的总括异常。

## 本机 Windows 构建

需要 Python 3.11 x64、网络连接和 Inno Setup 6/7。PowerShell 在项目根目录执行：

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\build_windows.ps1
```

输出路径：

```text
installer\LingxiOCR-Setup-Windows-x64.exe
installer\LingxiOCR-Portable-Windows-x64.zip
installer\innosetup-compile.log
```

## 本次修复

- 不再假定 ISCC 固定安装在 `C:\Program Files (x86)\Inno Setup 6`，改为自动搜索 Inno Setup 6/7 的常见安装位置和 PATH。
- 预先验证 `dist\LingxiOCR\LingxiOCR.exe` 与 `.iss` 文件存在，缺失时在执行 Inno Setup 前给出明确原因。
- 为中文安装向导准备官方 `ChineseSimplified.isl` 语言资源。若构建机未随 Inno Setup 安装该语言，脚本自动从 Inno Setup 官方源码仓库下载；网络不可用时自动回退到内置英文安装向导，避免因为语言文件缺失导致整个 EXE 打包失败。
- 先创建输出目录并删除旧的安装程序，避免构建失败后误把上一次的 EXE 当成本次结果。
- 自动发现 Inno Setup 6/7 的 `ISCC.exe`，不再依赖单一路径。
- 保留完整编译日志；失败时把最近 100 行直接打印到 GitHub Actions，并额外上传日志 Artifact。
- 把架构条件改为 `x64compatible`，允许 Windows 11 ARM 在 x64 仿真环境运行。
- 编译成功后检查最终安装程序存在且大小合理。

## 关于此前报错截图

截图中的 `throw 'Inno Setup compilation failed.'` 是 PowerShell 在 `ISCC.exe` 返回非零退出码后的二次异常，并不是 Inno Setup 的原始错误。仅凭截图最后几行无法断定原始错误类型。常见原因之一是中文语言资源文件不可用；另一个可能原因是 `dist\LingxiOCR\LingxiOCR.exe` 或 `.iss` 中引用的源文件不存在。0.1.2 已针对这些情况加入预检查、语言回退和完整编译日志。

如果新版本仍失败，请下载 `LingxiOCR-build-diagnostics` Artifact 中的 `innosetup-compile.log`，根据其中以 `Error` 开头的原始信息继续定位。
