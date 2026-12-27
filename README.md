<p align="center">
  <img src="media/preview.webp" alt="大肥鱼桌面宠物预览" width="180">
</p>

<h1 align="center">大肥鱼 <code>.codex-pet</code> 🐋</h1>

<p align="center">
  <strong>给 Orca 与 Codex 用的「大肥鱼」9 态多幕小剧场桌面宠物包</strong><br>
  <sub>A 9-state, 13-animation reactive DaFeiYu (大肥鱼) <code>.codex-pet</code> bundle for Orca &amp; Codex — 180×180 crisp integer scale, neutral-pose lead-ins, unified baseline, multi-act daily theater.</sub>
</p>

<p align="center">
  <a href="https://github.com/Ethan-Wang-dev/deepseek-whale-codex-pet/releases/latest/download/dafeiyu.codex-pet.zip"><strong>⬇️ 下载大肥鱼宠物包 (.zip)</strong></a>
  &nbsp;·&nbsp;
  <a href="#安装使用"><strong>安装指南</strong></a>
  &nbsp;·&nbsp;
  <a href="#9-种状态--13-段动作小剧场"><strong>动作预览</strong></a>
  &nbsp;·&nbsp;
  <a href="#自己定制--重新打包"><strong>自定义重打包</strong></a>
</p>

---

## 特点（v1.2.0）

- **9 个状态槽位装进 13 段可爱动作小剧场**：
  - 空闲不再单调：温柔呼吸眨眼间隙轮番上演 **鲸鱼吐泡泡 → 怀抱橘猫撸猫 → 超大伸懒腰**；
  - 工作更有代入感：认真敲笔记本写代码间隙顺手 **狂炫发光蓝光 Token 球**；
  - 完成任务双倍庆祝：**头顶发光光环** 接 **手持烟花棒绽放满屏烟花**；
  - 悬停更灵动：红心跃动后衔接 **害羞脸红** 彩蛋；报错槽位带 **红 `✕` 叹气 + 眩晕转金星**。
- **针对 Orca 原生状态切换专门优化**：
  - **中性起手渐入**：每个状态的第 0 帧均锚定到平静站姿再渐出特效，解决 Orca 切状态瞬间跳帧炸特效的问题；
  - **全 9 态齐平脚底基线**：拖拽切换为真侧身左右奔跑，脚底基线与站姿对齐（误差 ≤2px），彻底消除拎起/松手时的上下瞬移；
  - **`180×180` 整数倍抗锯齿**：精确对齐 Orca 默认 `180px`（2× Retina 为整 `2.0×`），绕开 Orca 内置 `imageRendering: pixelated` 带来的非整数倍丢行发毛；单张 `8100×1620`（约 `3.1 MB`，严格 ≤8192px GPU 上限）。
- **双格式一键构建**：[`scripts/build_bundle.py`](scripts/build_bundle.py) 默认生成 Orca 高帧率多幕版，也可 `--format codex-v1` 一键导出标准 Codex V1（`1536×1872`）图集。

---

## 安装使用

### 方式一：导入 9 态响应包（推荐）

适用：**[Orca](https://github.com/stablyai/orca)** 桌面端（已在 Orca `1.4.251+` / macOS 实测）以及支持 `.codex-pet` 格式的客户端。

1. **[下载最新版本 `dafeiyu.codex-pet.zip`](https://github.com/Ethan-Wang-dev/deepseek-whale-codex-pet/releases/latest/download/dafeiyu.codex-pet.zip)** 并解压出 `dafeiyu.codex-pet` 文件夹。
2. 在 Orca 中打开 **设置 → 实验性功能 → 开启「宠物 (Pet)」**。
3. 点击底部状态栏的宠物图标 → 选择 **「导入 .codex-pet 包… (Import .codex-pet bundle…)」** → 选中解压后的 `dafeiyu.codex-pet` 文件夹（或里面的 `pet.json`）。
4. 首次导入如果画面未刷新，完全退出并重启一次 Orca 即可；同一菜单可随时调整宠物尺寸（推荐默认 `180px` 获最锐利 1:1 观感）。

> [!IMPORTANT]
> 导入 9 态包请选择 **「导入 .codex-pet 包…」**，不要选「上传您自己的图片」，否则会把整张精灵图当成一张静态大图显示。

> [!TIP]
> **从旧版升级时**：Orca 会在内部保存一份副本。先在宠物菜单中删除旧宠物，再重新导入新版文件夹。

### 方式二：直接上传单动作动图

如果只需要一个固定循环动作，在宠物菜单选 **「上传您自己的… (Upload your own…)」**，任选 [`standalone/`](standalone/) 下的单个 `.webp` 文件即可：
- [`standalone/idle.webp`](standalone/idle.webp) — 日常小剧场（呼吸眨眼 + 吐泡泡 + 撸猫 + 伸懒腰）
- [`standalone/coding.webp`](standalone/coding.webp) — 抱笔记本认真写代码
- [`standalone/eat-token.webp`](standalone/eat-token.webp) — 狂炫发光 Token 球

---

## 9 种状态 · 13 段动作小剧场

<p align="center">
  <img src="media/moods.png" alt="大肥鱼 13 段状态动作小剧场预览" width="760">
</p>

| 状态 Key | 触发时机 (Orca) | 动作编排 | 时长与帧数 |
| --- | --- | --- | --- |
| `idle` | 无 Agent 运行（空闲） | 温柔呼吸眨眼 → 鲸鱼吐泡泡 → 怀抱橘猫撸猫 → 超大伸懒腰 | 45 帧 · 6.4s |
| `running` | Agent 正在工作 | 抱笔记本认真敲代码 → 顺手狂炫蓝光 Token 球充能 | 45 帧 · 4.4s |
| `waiting` | Agent 阻塞等待确认 | 平静起手歪头 → `?` 与彩色思考泡泡浮动 → 柔和收尾 | 38 帧 · 3.6s |
| `review` | Agent 完成任务待验收 | 发光光环雀跃庆祝 → 挥舞烟花棒绽放璀璨烟花 | 45 帧 · 4.3s |
| `jumping` | 鼠标悬停到宠物身上 | 平静起手渐入满屏红心跃动 → 害羞脸红彩蛋 | 38 帧 · 3.5s |
| `running-right` | 鼠标向右拖动 / 右跑 | 真侧身向右交替腿奔跑（脚底基线与站姿齐平） | 18 帧 · 1.5s |
| `running-left` | 鼠标向左拖动 / 左跑 | 真侧身向左交替腿奔跑（脚底基线与站姿齐平） | 18 帧 · 1.5s |
| `waving` | 问候动作槽位 (Codex) | 平静抬手起手 → 张开双手元气招手 | 28 帧 · 2.4s |
| `failed` | 报错 / 异常槽位 (Codex) | 红 `✕` 叹气冒冷汗 → 碰撞眩晕头顶转金星 | 36 帧 · 3.5s |

---

## 自己定制 / 重新打包

需要 Python 3.9+（`pillow`、`numpy`）以及带 `libvpx-vp9` 解码器的 `ffmpeg`：

```bash
pip install pillow numpy

# 1) 生成 Orca v1.2 多幕小剧场包（180x180，默认）
python3 scripts/build_bundle.py --download-upstream --output-dir ./dafeiyu.codex-pet

# 2) 生成标准 Codex V1 (1536x1872) .codex-pet 包
python3 scripts/build_bundle.py --download-upstream --format codex-v1 --output-dir ./dafeiyu-v1.codex-pet
```

想替换其他动作（比如把空闲换成「吃白饭」「荡秋千」「悠闲哼歌」等），修改 [`scripts/build_bundle.py`](scripts/build_bundle.py) 中的 `UPSTREAM_CLIPS` 与 `ORCA_V12_ROWS` 再重新运行即可。

---

## 致谢与协议

- **代码与打包脚本**：采用 **MIT License** 开源，详见 [`LICENSE`](LICENSE)。
- **角色形象与动画素材**：衍生改编自 **[PC2005-cloud/dsh-pet](https://github.com/PC2005-cloud/dsh-pet)**（项目代码 MIT），底层「大肥鱼」社区角色形象遵循 **[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/deed.zh-hans)**（署名—非商业性使用—相同方式共享，**禁止商用**），社区开源授权说明见 [B 站声明](https://www.bilibili.com/opus/1247156596114456581)。
- **创作者署名**：原型创作者 B 站 [@上善无形](https://space.bilibili.com/4456176)，形象设定创作者 B 站 [@ZipZipPipe](https://space.bilibili.com/4168597)，透明动画上游仓 [PC2005-cloud/dsh-pet](https://github.com/PC2005-cloud/dsh-pet)。完整版权与许可原文见 [`THIRD-PARTY-NOTICES.md`](THIRD-PARTY-NOTICES.md)。
- **非官方声明**：本项目为非官方社区衍生作品，与 DeepSeek、Stably / Orca 无隶属或背书关系，仅供个人桌面美化与非商业交流。
