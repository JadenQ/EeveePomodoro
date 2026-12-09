# 伊布番茄钟 · Eevee Pomodoro

一个伊布主题的 Windows 桌面番茄钟：暖奶油配色、官方伊布立绘、摇尾巴/眨眼动画，计时结束时伊布会跳到桌面最前面提醒你休息。

![主界面](screenshots/main.png)
![桌宠提醒](screenshots/pet.png)

## 下载安装

从 [Releases](https://github.com/JadenQ/EeveePomodoro/releases) 下载 `EeveePomodoro-1.0.0-win64.zip`，解压后双击 `EeveePomodoro.exe` 即可运行，无需安装 Python。

系统要求：Windows 10/11，WebView2 Runtime（Windows 11 自带；Win10 如缺失请安装微软官方 WebView2 Runtime）。

程序未做代码签名，Windows SmartScreen 可能提示“未知发布者”，选择“更多信息 → 仍要运行”即可。

## 功能

- 专注 / 短休息 / 长休息，经典番茄工作法循环
- 开始、暂停、重置本轮、跳过阶段
- 自定义专注、短休、长休时长与长休间隔
- 自动开始休息 / 休息后自动专注
- 今日番茄数、专注分钟、当前轮次统计，本地持久化
- 跨天自动归零今日统计，轮次随完成情况正确恢复
- 单实例运行，重复打开会唤回已有窗口
- 完成提示音、窗口置顶、空格开始/暂停
- 计时结束伊布弹窗：真透明置顶窗口，可一键开始休息
- 伊布会眨眼、摇尾巴，休息时闭眼打盹，点击可互动
- 无边框圆角窗口，标题栏可拖动

## 截图

| 专注 | 短休息 |
| --- | --- |
| ![专注](screenshots/running.png) | ![休息](screenshots/break.png) |

| 设置 | 桌宠提醒 |
| --- | --- |
| ![设置](screenshots/settings.png) | ![提醒](screenshots/pet.png) |

## 开发

```powershell
pip install --user pywebview pyinstaller pillow
python app/main.py
```

打包：

```powershell
./build.ps1 -Version 1.0.0
```

产物：`dist/EeveePomodoro.exe` 与 `dist/EeveePomodoro-1.0.0-win64.zip`。

## 结构

```
app/
  main.py          pywebview 主程序与 Windows 集成
  pet_window.py    分层窗口桌宠（ctypes + PIL）
  assets/
    index.html     单文件界面
    eevee*.png     伊布帧（立绘由用户提供）
make_frames.py     生成闭眼帧
make_tail.py       生成摇尾巴帧
```

运行数据：`%LOCALAPPDATA%\EeveePomodoro\settings.json`，异常日志：`%LOCALAPPDATA%\EeveePomodoro\app.log`。

## 说明

本项目为个人学习与自用作品，伊布（Eevee）及相关形象版权归 Nintendo / Creatures / GAME FREAK 所有，与官方无关，请勿商用。代码以 MIT License 开源。
