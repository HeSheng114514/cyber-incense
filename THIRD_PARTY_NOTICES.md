# 第三方组件与许可声明

赛博上香（Cyber Incense）本身以 **GNU General Public License v3.0（GPL-3.0）** 发布，完整条款见根目录 [`LICENSE`](LICENSE)。发布用 Windows 可执行文件内还包含下列第三方组件，它们各自保留自己的版权与许可。

## 1. PyQt5 5.15.13

- 用途：桌面悬浮窗的窗口、鼠标事件、图形绘制、托盘与菜单。
- 版权：Riverbank Computing Limited。
- 许可：**GPL-3.0-only**（见 PyQt5 的 wheel 元数据 `License-Expression: GPL-3.0-only`）。
- 项目主页：<https://www.riverbankcomputing.com/software/pyqt/>
- 程序中以动态链接方式使用 `PyQt5` 及其 Qt 绑定模块 `QtCore`、`QtGui`、`QtWidgets`、`QtSip`。由于整个程序按 GPL-3.0 开源，与本组件的许可兼容；再分发本程序或其二进制时须同时遵守 GPL-3.0。

## 2. Qt 5.15.2 运行时

- 用途：PyQt5 底层使用的 Qt 库（`Qt5Core.dll`、`Qt5Gui.dll`、`Qt5Widgets.dll` 等）。
- 版权：The Qt Company Ltd. 及 Qt 项目贡献者。
- 许可：Qt 5.15 开源版按 **LGPLv3 / GPLv3** 等条款提供；本项目整体以 GPL-3.0 发布，满足其条款。
- 项目主页：<https://www.qt.io/> ，许可说明：<https://doc.qt.io/qt-5/licensing.html>。
- 上述 Qt 动态库由 PyQt5-Qt5（5.15.2）二进制 wheel 提供并被 PyInstaller 原样随程序打包。

## 3. 界面字体（子集）

- `XuanjiSerif.ttf` 改自 **Noto Serif SC**（字重 600），`XuanjiSans.ttf` / `XuanjiSansMedium.ttf` 改自 **Noto Sans SC**（字重 400 / 500）。
- 版权：© 2017–2023 Adobe（Noto Serif SC）；© 2014–2021 Adobe（Noto Sans SC，保留字体名 “Source”）；Noto 是 Google Inc. 的商标。
- 许可：**SIL Open Font License 1.1**。为遵守保留字体名规则，打包的字体子集已更名为 “Xuanji Serif / Xuanji Sans”，版权与许可元数据保留。完整条款见 [`assets/fonts/OFL.txt`](assets/fonts/OFL.txt)。
- 这些字体是按程序实际用到的字符裁剪后的子集（仅包含界面文字、数字与错误提示所需的字形）。

## 4. Python 与 PyInstaller 引导程序

- 独立 EXE 由 PyInstaller 6.22.3 打包，内含 Python 3.12 运行时及其标准库 / 依赖的 C 运行库。Python 许可（PSF License）与各标准库组件许可适用于对应文件。
- PyInstaller 的引导程序（bootloader）以 **GPL-2.0-or-later（附引导程序例外）** 授权；其例外允许打包结果以任何许可分发，因此不与本项目的 GPL-3.0 冲突。项目主页：<https://pyinstaller.org/>。

## 5. 本项目原创部分

- `src/cyber_incense/` 下的全部绘制（古铜三足香炉、三炷香、烟雾、光晕、领奖式反馈、图标）、交互逻辑、状态存储与测试均为本项目原创代码。
- 界面字体以外的所有图像资源（`assets/app.ico`、`assets/app.png`、`docs/preview-*.png`）由本项目代码生成，随项目按 GPL-3.0 一并发布。

## 对应源码

本仓库即对应源码。每个 Release 标签（如 `v1.0.0`）的树与所上传的 Windows 构建一一对应；如需自行重建，请看 [`README.md`](README.md) 的“从源码运行 / 重新打包”章节。
