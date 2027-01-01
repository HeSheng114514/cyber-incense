# 赛博上香 · Cyber Incense

> 给电脑的赛博上香悬浮窗。打开就有一尊鎏金古铜香炉浮在桌面右上角；点一下，给电脑赛博上香一次。愿机魂安，永不蓝屏，永不卡顿。

<p align="center">
  <img src="docs/preview-offer.png" alt="上香后的赛博上香悬浮窗" width="340">
</p>

<p align="center">
  <a href="../../releases/latest"><img alt="Download for Windows x64" src="https://img.shields.io/badge/Download-Windows%20x64-A8342C?style=for-the-badge&logo=windows"></a>
  &nbsp;
  <img alt="License GPL-3.0" src="https://img.shields.io/badge/License-GPL--3.0-DFBA7B?style=for-the-badge">
  &nbsp;
  <img alt="No network required" src="https://img.shields.io/badge/Network-Offline%20Only-2E4756?style=for-the-badge">
</p>

## 下载

到 **[Releases](../../releases/latest)** 下载 `CyberIncense-v1.0.0-Windows-x64.exe`（Windows 10 / 11 x64，约 36.8 MB，单文件、免安装、无需 Python）。双击即可运行，不会请求管理员权限，也不联网。

> 喜欢的话点个 Star，或者给电脑上三炷香。🙏

## 它是什么

一个可以「给电脑赛博上香」的原生桌面悬浮窗——没有网页壳、没有 Electron，用 PyQt5 的 `QPainter` 手绘而成：

- **一尊玄夜鎏金的三足古铜香炉**：青铜渐层、回纹刻带、双耳、鼓腹、三足、炉沿「香」字徽章，全部是矢量绘制。
- **三炷香**：未点燃时是米白原色；第一次点击后三炷香依次点燃（相隔约 0.1 秒），由米白染成朱红，香头亮起余烬与暖色光晕。
- **会呼吸的烟**：点燃后每炷香升起十余缕错落、卷曲的烟带，持续随风摆动、慢慢消散。
- **每次上香都有回应**：炉口冒出光点、扩散金色光圈、飘出 `+1`，下方鎏金数字带一点弹跳，按钮从「点上香」变成「再上香」。
- **古韵与赛博同在**：香炉背后是一圈缓慢转动的电子刻度光环、青色细线与金色边框；克制，不刺眼。
- **对电脑温柔**：静置不耗电；点火与庆祝动效约 60 fps，稳定燃烧后柔和地降到 20 fps，并只重绘余烬与烟雾。

<p align="center">
  <img src="docs/preview-idle.png" alt="未上香的初始状态" width="260">
  <img src="docs/preview-settled.png" alt="点燃后持续燃烧" width="260">
  <img src="docs/preview-offer.png" alt="点击上香时的回馈特效" width="260">
</p>
<p align="center"><sub>静置「0 次」 · 已点燃 · 点击上香瞬间</sub></p>

## 交互方式

| 操作 | 效果 |
| --- | --- |
| 左键点「点上香 / 再上香」 | 上香一次，计数 +1（按住后滑出按钮再松手会取消） |
| 左键点香炉或三炷香 | 上香一次，计数 +1 |
| 按住卡片空白处拖动 | 移动悬浮窗，不误计次数，松手后记住新位置 |
| 左键单击通知区域的香炉图标 | 上香一次 |
| 右键悬浮窗 / 右键托盘图标 | 菜单：上香一次、窗口置顶（可取消勾选）、回到默认位置、退出上香 |
| 再次双击程序 | 不新开窗口，把已运行的悬浮窗唤到最前 |

- **始终置顶、无边框、背景透明**；`Alt+Tab` 与任务栏不显示，只在通知区域留一个香炉托盘图标。
- **次数不丢**：每上香一次立即写入本地账本，关闭再开，香继续燃着，次数原样恢复。
- **小屏友好**：高分辨率、150% 等系统缩放正常；屏幕较小时按比例缩小（最小 55%），窗口始终限制在工作区内。
- **容错**：账本损坏时保留原文件为备份再从 0 开始；磁盘写不进时本次会话次数仍然有效，并在窗口顶部提示。

## 数据与隐私

- **完全离线**。不联网、不上传、不统计、不包含遥测或广告；唯一落盘的数据是下面这个本地 JSON。
- 账本位置：`%APPDATA%\CyberIncense\state.json`（Windows）。它是普通文本，可直接查看、备份或删除：

```json
{
  "version": 1,
  "count": 19,
  "position": [1512, 273],
  "pinned": true
}
```

- 便携模式：启动前设置环境变量 `CYBER_INCENSE_DATA_DIR` 可把账本放到任意目录。
- 首次真实启动时显示 `0 次`、三炷香未点燃。

## 系统要求

| 项目 | 要求 |
| --- | --- |
| 系统 | Windows 10 / 11 x64 |
| 运行环境 | 无（Release 的 EXE 内置 Python 3.12 与 PyQt5/Qt 5.15.2 运行时） |
| 磁盘 / 内存 | 单个 EXE 约 36.8 MB；常驻内存约 60–80 MB |
| 权限 | 普通用户即可，无需管理员 |
| 管理员权限 / 网络 | 不请求、不访问 |

实测环境：Windows 11、1920×1080。已用真实桌面鼠标验收连续点击、拖动保存、右键退出、重启恢复与单实例唤醒；自动化测试 54 项通过（含 150% 缩放下的画布尺寸校验）。

## 从源码运行

```powershell
git clone https://github.com/HeSheng114514/cyber-incense.git
cd cyber-incense
python -m pip install PyQt5==5.15.13
python main.py
```

需要 Python 3.10+（开发环境 3.12）。

### 运行测试

```powershell
python -X utf8 -m unittest discover -s tests -v
```

测试只依赖标准库 + PyQt5（字体覆盖测试另需 `fonttools`）。覆盖范围：

- `tests/test_state.py` — 计数、位置、置顶状态的存取；原子写入；损坏账本备份与恢复；恶意/异常字段拒绝。
- `tests/test_artwork.py` — 几何边界、内嵌字体覆盖所有界面与提示字形、烟雾带随时间运动、图标与光晕精灵。
- `tests/test_widget.py` — 真正驱动 Qt 控件：点按钮/香炉/空白、双击、按住滑出取消、右键不计数、拖动不算上香、重启后保持点燃、置顶状态切换、托盘菜单持久化、无 `QPainter` 警告、多缩放比例渲染。

### 重新打包

```powershell
python -X utf8 -m PyInstaller --noconfirm --clean "赛博上香.spec"
```

产物位于 `dist/赛博上香.exe`（发布到 GitHub Release 时使用 ASCII 文件名 `CyberIncense-v1.0.0-Windows-x64.exe`，文件内容相同）。打包脚本在 `赛博上香.spec`，图标由 `python tools/make_icon.py` 生成。

## 项目结构

```
赛博上香/
├─ main.py                 启动入口：单实例互斥、唤醒已有窗口、托盘
├─ src/cyber_incense/
│  ├─ artwork.py           矢量绘制：香炉、三炷香、余烬、烟雾、计数器、图标
│  ├─ widget.py            悬浮窗：鼠标交互、动画时钟、渲染缓存、托盘与右键菜单
│  ├─ state.py             账本校验、原子写入与损坏恢复
│  └─ theme.py             配色与内嵌字体加载
├─ assets/
│  ├─ app.ico / app.png    应用图标
│  ├─ version_info.txt     EXE 版本信息
│  └─ fonts/               子集化字体（SIL OFL 1.1）及许可
├─ tools/                  字体子集、图标生成、预览渲染等开发脚本
├─ tests/                  自动化测试
├─ docs/                   界面预览图
├─ 使用说明.md             中文使用与发布参考
├─ 赛博上香.spec           PyInstaller 打包配置
├─ LICENSE                 GPL-3.0 全文
└─ THIRD_PARTY_NOTICES.md  第三方组件与许可
```

## 致谢

- 字体：Noto Serif SC / Noto Sans SC（Adobe / Google，SIL OFL 1.1）。
- 绑定：PyQt5（Riverbank Computing）；Qt（The Qt Company）；打包：PyInstaller。

## 许可

本项目以 **GNU General Public License v3.0** 发布，详见 [`LICENSE`](LICENSE)。第三方组件（PyQt5、Qt、字体等）的许可见 [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)。再分发本程序或其修改版时，请遵守 GPL-3.0 并保留相关版权与许可声明。

---

愿你的电脑：**永不蓝屏，永不卡顿，风扇安静，编译一次过。** 🪔
