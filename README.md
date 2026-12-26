<p align="center">
  <img src="media/preview.webp" alt="大肥鱼桌面宠物预览" width="200">
</p>

<h1 align="center">大肥鱼 <code>.codex-pet</code> 🐋</h1>

<p align="center">
  <strong>给 Orca 与 Codex 用的「大肥鱼」9 态响应式桌面宠物包</strong><br>
  <sub>A 9-state reactive DaFeiYu (大肥鱼) <code>.codex-pet</code> bundle for Orca &amp; Codex — unified baseline, cut-free 1.0× loops, smooth transitions, clean alpha.</sub>
</p>

<p align="center">
  <a href="https://github.com/Ethan-Wang-dev/deepseek-whale-codex-pet/releases/latest/download/dafeiyu.codex-pet.zip"><strong>⬇️ 下载大肥鱼宠物包 (.zip)</strong></a>
  &nbsp;·&nbsp;
  <a href="#安装使用"><strong>安装指南</strong></a>
  &nbsp;·&nbsp;
  <a href="#9-种状态动作"><strong>9 态动作预览</strong></a>
  &nbsp;·&nbsp;
  <a href="#自己定制--重新打包"><strong>自定义重打包</strong></a>
</p>

---

## 特点

- **随 Agent 状态自动切换 9 种动作**：空闲呼吸、写代码敲键盘、等待确认思考冒泡、完成光环庆祝、悬停爱心跃动、左右拖拽悬空扑腾、元气招手与报错委屈。
- **零跳剪 + 统一基线平滑过渡**：所有 9 态动作均采用统一舞台取景框与脚底基线对齐，状态切换时人物不忽大忽小、不上下瞬移；循环段严格避开原视频硬切点，并对往返转折帧做了缓动节奏微调。
- **原速 1.0× 轻量化图集**：单张 `6800×1800` RGBA WebP 精灵图（严格 ≤8192px GPU 纹理上限），去边缘杂边透明底，深色与浅色主题均干净贴合。
- **支持双格式一键构建**：[`scripts/build_bundle.py`](scripts/build_bundle.py) 默认生成高帧率 Orca 包，也可通过 `--format codex-v1` 一键导出标准 Codex V1（`1536×1872`）图集。
- **附带 3 个单动作独立动图**：[`standalone/`](standalone/) 目录提供 `idle.webp`（待机呼吸）、`coding.webp`（写代码）、`eat-token.webp`（吃 Token），支持直接上传单图。

---

## 安装使用

### 方式一：导入 9 态响应包（推荐）

适用：**[Orca](https://github.com/stablyai/orca)** 桌面端（已在 Orca `1.4.251+` / macOS 实测）以及支持 `.codex-pet` 格式的客户端。

1. **[下载最新版本 `dafeiyu.codex-pet.zip`](https://github.com/Ethan-Wang-dev/deepseek-whale-codex-pet/releases/latest/download/dafeiyu.codex-pet.zip)** 并解压出 `dafeiyu.codex-pet` 文件夹。
2. 在 Orca 中打开 **设置 → 实验性功能 → 开启「宠物 (Pet)」**。
3. 点击底部状态栏的宠物图标 → 选择 **「导入 .codex-pet 包… (Import .codex-pet bundle…)」** → 选中解压后的 `dafeiyu.codex-pet` 文件夹（或里面的 `pet.json`）。
4. 首次导入如果画面未刷新，完全退出并重启一次 Orca 即可；同一菜单可随时调整宠物尺寸。

> [!IMPORTANT]
> 导入 9 态包请选择 **「导入 .codex-pet 包…」**，不要选「上传您自己的图片」，否则会把整张精灵图当成一张静态大图显示。

> [!TIP]
> **从旧版升级时**：Orca 会在内部保存一份副本。先在宠物菜单中删除旧宠物，再重新导入新版文件夹。

### 方式二：直接上传单动作动图

如果只需要一个固定循环动作，在宠物菜单选 **「上传您自己的… (Upload your own…)」**，任选 [`standalone/`](standalone/) 下的单个 `.webp` 文件即可：
- [`standalone/idle.webp`](standalone/idle.webp) — 安静待机呼吸（48 帧 · 4 秒循环）
- [`standalone/coding.webp`](standalone/coding.webp) — 抱笔记本认真写代码
- [`standalone/eat-token.webp`](standalone/eat-token.webp) — 狂炫发光 Token 球

---

## 9 种状态动作

<p align="center">
  <img src="media/moods.png" alt="大肥鱼 9 种状态动作预览" width="640">
</p>

| 状态 Key | 触发时机 (Orca) | 动作表现 | 循环策略与节奏 |
| --- | --- | --- | --- |
| `idle` | 无 Agent 运行（空闲） | 温柔待机呼吸 + 轻眨眼 | 31 帧无缝循环 · 110ms/帧 |
| `running` | Agent 正在工作 | 抱着小笔记本认真敲代码 | 31 帧无缝循环 · 85ms/帧 |
| `waiting` | Agent 阻塞等待确认 | 歪头托下巴冒 `?` 与思考泡泡 | 34 帧缓动往返 · 95ms/帧 |
| `review` | Agent 完成任务待验收 | 头顶发光光环雀跃庆祝 | 22 帧缓动往返 · 86ms/帧 |
| `jumping` | 鼠标悬停到宠物身上 | 满屏红心开心跃动 | 26 帧缓动往返 · 82ms/帧 |
| `running-right` | 鼠标向右拖动 | 向右拎起悬空扑腾 | 24 帧缓动往返 · 82ms/帧 |
| `running-left` | 鼠标向左拖动 | 向左镜像拎起悬空扑腾 | 24 帧缓动往返 · 82ms/帧 |
| `waving` | 问候动作槽位 | 张开双手元气招手 | 24 帧无缝循环 · 85ms/帧 |
| `failed` | 报错 / 异常状态槽位 | 垂头叹气冒红 `✕` 与冷汗 | 30 帧缓动往返 · 95ms/帧 |

---

## 自己定制 / 重新打包

需要 Python 3.9+（`pillow`、`numpy`）以及带 `libvpx-vp9` 解码器的 `ffmpeg`：

```bash
pip install pillow numpy

# 1) 生成高帧率 Orca .codex-pet 包（默认）
python3 scripts/build_bundle.py --download-upstream --output-dir ./dafeiyu.codex-pet

# 2) 生成标准 Codex V1 (1536x1872) .codex-pet 包
python3 scripts/build_bundle.py --download-upstream --format codex-v1 --output-dir ./dafeiyu-v1.codex-pet
```

想替换其他动作（比如把空闲换成「吃白饭」「摸鱼睡觉」等），修改 [`scripts/build_bundle.py`](scripts/build_bundle.py) 中的 `UPSTREAM_CLIPS` 与 `ORCA_ROW_SPECS` 再重新运行即可。

---

## 致谢与协议

- **代码与打包脚本**：采用 **MIT License** 开源，详见 [`LICENSE`](LICENSE)。
- **角色形象与动画素材**：衍生改编自 **[PC2005-cloud/dsh-pet](https://github.com/PC2005-cloud/dsh-pet)**（项目代码 MIT），底层「大肥鱼」社区角色形象遵循 **[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/deed.zh-hans)**（署名—非商业性使用—相同方式共享，**禁止商用**），社区开源授权说明见 [B 站声明](https://www.bilibili.com/opus/1247156596114456581)。
- **创作者署名**：原型创作者 B 站 [@上善无形](https://space.bilibili.com/4456176)，形象设定创作者 B 站 [@ZipZipPipe](https://space.bilibili.com/4168597)，透明动画上游仓 [PC2005-cloud/dsh-pet](https://github.com/PC2005-cloud/dsh-pet)。完整版权与许可原文见 [`THIRD-PARTY-NOTICES.md`](THIRD-PARTY-NOTICES.md)。
- **非官方声明**：本项目为非官方社区衍生作品，与 DeepSeek、Stably / Orca 无隶属或背书关系，仅供个人桌面美化与非商业交流。
