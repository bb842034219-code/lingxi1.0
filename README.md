# 灵犀 OCR（Lingxi OCR）

一款面向 Windows 10 / Windows 11 的本地优先 OCR 桌面工具。当前构建配置：**0.1.2**（EXE 安装程序构建版）。

## 已实现功能

- Windows 全局快捷键 `Ctrl + Shift + A` 唤起屏幕区域截图（快捷键可在设置页修改）。
- 多显示器虚拟桌面截图、鼠标自由框选、Esc 取消；截图后自动启动离线识别。
- 打开 PNG / JPG / JPEG / BMP / WEBP / TIFF 图片；粘贴剪贴板图片。
- 图片预处理：灰度、黑白增强、降噪、锐化、对比度增强、旋转、自动倾斜校正。
- RapidOCR 3.10+ + ONNX Runtime 本地离线 OCR；识别结果可编辑、复制和导出 TXT。
- SQLite 本地历史记录，双击历史条目可恢复原图和识别文本。
- 表格提取基础版：利用 OCR 文本框的几何位置估算行列，可编辑并导出 CSV。
- 在线 OCR / 公式视觉识别：支持 OpenAI Chat Completions 兼容的视觉模型接口。
- 翻译：支持 LibreTranslate 兼容接口，可设置源语言、目标语言和 API Key。
- 搜索：将选中文字或全文交给默认浏览器搜索。
- Windows 打包脚本和 GitHub Actions Windows 构建工作流。

## 系统要求

- Windows 10 / Windows 11，64 位。
- 推荐 Python 3.11 x64（源码运行或本机打包时使用）。
- 第一次安装需要网络下载 Python 依赖；离线 OCR 模型由 RapidOCR 安装包内的小模型提供。安装完成后，本地 OCR 不需要联网。

## 快速运行（源码版）

1. 安装 Python 3.11 x64，安装时勾选 **Add Python to PATH**。
2. 双击 `install.bat`，等待依赖安装完成。
3. 安装脚本会执行 `rapidocr download_models` 下载离线模型，再执行 `rapidocr check` 验证；完成后双击 `启动灵犀OCR.bat`。
4. 默认热键 `Ctrl + Shift + A`。也可以在界面左下角“设置与在线服务”中调整。

也可以在终端手动运行：

```powershell
py -3.11 -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python app.py
```

## 生成 Windows EXE 安装程序

在 Windows 10/11 上安装 Inno Setup 6.5+ 或 Inno Setup 7，然后双击 `build_windows.ps1`，或在 PowerShell 执行：

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\build_windows.ps1
```

PyInstaller 首先生成 `dist\LingxiOCR\LingxiOCR.exe` 和完整运行目录，再由 Inno Setup 生成单文件安装程序 `installer\LingxiOCR-Setup-Windows-x64.exe`。安装程序会安装应用及其依赖，并创建开始菜单快捷方式；也可选择创建桌面快捷方式。

仓库包含 GitHub Actions 工作流：将项目推送到 GitHub 后，在仓库的 Actions 页面手动运行 `Build Lingxi OCR Windows Installer`，下载 EXE 安装程序构建产物。推送 `v*` 标签还会创建 Release 并附上安装程序。构建阶段会先下载 RapidOCR 离线模型，再将模型资源一起打包。

## 在线服务配置

打开“设置与在线服务”即可配置：

### 在线 OCR / 公式识别

- 接口地址示例：`https://api.openai.com/v1`
- 模型名称：填写你所使用、且支持图片输入的模型名称。
- API Key：填写服务商密钥。

程序会请求 `{接口地址}/chat/completions`，按 OpenAI Chat Completions 的 `image_url` 视觉输入格式发送图片。

### 翻译

填写你自建或信任的 LibreTranslate 兼容服务地址。默认不预填公共翻译服务器，避免在未配置的情况下把文本发送给第三方。

**隐私说明：** 离线 OCR 在本机执行。仅用户主动点击在线识别、在线公式识别或翻译时，相关图片/文本才会发送到设置中指定的服务。配置文件保存在 `%APPDATA%\LingxiOCR\config.json`，历史数据库和截图保存在 `%APPDATA%\LingxiOCR\`。

## 功能边界与准确性说明

- 离线文字识别面向常见中文、英文和印刷体内容；低清、艺术字、手写字、复杂公式仍可能识别不准。
- 表格提取为几何位置启发式算法，适合简单表格初步整理，不保证复杂合并单元格的结构完整。
- 真正的数学公式图像识别需要专用数学 OCR 模型或支持视觉输入的在线模型。本版本已提供在线视觉模型接口；“文本转 LaTeX（近似）”仅做常见数学符号映射，不会伪装成专业公式识别。
- 在线接口的兼容性由服务商实现决定；不同服务商可能对模型名、图片大小或请求格式有额外要求。
- 全局热键通过 Windows `RegisterHotKey` 实现；Linux/macOS 不作为本版本支持目标。

## 目录结构

```text
app.py                         程序入口
lingxi/
  capture.py                   多屏幕截图与框选蒙层
  config.py                    用户配置
  exporters.py                 TXT / CSV 导出
  hotkey.py                    Windows 全局热键
  main_window.py               PySide6 主界面
  ocr_engine.py                RapidOCR 3.10+ 封装、版面排序、表格估算
  preprocess.py                OpenCV/Pillow 图片预处理
  providers.py                 在线视觉 OCR / 翻译接口
  storage.py                   SQLite 历史记录
  workers.py                   后台任务线程
requirements.txt               运行依赖
requirements-build.txt         打包依赖
tests/test_core.py             核心逻辑测试
test.bat                        Windows 测试入口
install.bat                    Windows 环境安装
启动灵犀OCR.bat                 启动入口
build_windows.ps1              本机 Windows EXE 安装程序打包
build_installer.ps1            安装器构建、语言回退与编译日志
installer.iss                   Inno Setup 安装程序配置
.github/workflows/             GitHub Actions Windows 构建
```

## 开发约定

OCR 引擎、在线服务和存储层相互独立，后续可增加 PaddleOCR、Tesseract、百度/腾讯 OCR、专用表格模型、公式模型或自定义插件。请勿将 API Key 提交到公开仓库。
