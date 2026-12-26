<p align="center">
  <img src="media/preview.webp" alt="DeepSeek Whale Girl desktop pet preview" width="200">
</p>

<h1 align="center">DeepSeek Whale Girl · 大肥鱼娘 <code>.codex-pet</code> 🐋</h1>

<p align="center">
  <strong>给 Orca 与 Codex 用的「蓝色大肥鱼娘」9 态响应式桌面宠物包</strong><br>
  <sub>A 9-state reactive DeepSeek Whale Girl (大肥鱼娘) <code>.codex-pet</code> bundle for Orca &amp; Codex — 1.0× real-time pacing, seamless loops, zero halo alpha.</sub>
</p>

<p align="center">
  <a href="https://github.com/Ethan-Wang-dev/deepseek-whale-codex-pet/releases/latest/download/deepseek-whale-girl.codex-pet.zip"><strong>⬇️ 下载宠物包 (.zip)</strong></a>
  &nbsp;·&nbsp;
  <a href="#安装使用-install"><strong>安装指南</strong></a>
  &nbsp;·&nbsp;
  <a href="#9-种状态动作-moods"><strong>9 态动作预览</strong></a>
  &nbsp;·&nbsp;
  <a href="#自己定制--重新打包"><strong>自定义重打包</strong></a>
</p>

---

## 特点 Highlights

- **随 Agent 状态自动切换 9 种动作**：空闲呼吸、写代码敲键盘、等待确认思考冒泡、完成庆祝、悬停爱心跃动、左右拖拽悬空扑腾、打招呼与报错委屈。
- **原速 1.0× 丝滑无缝循环**：从高清透明 VP9 源动画按 12fps 连续帧切片，算法自动挑选首尾误差最小的循环窗口，无快进抽搐和生硬跳帧。
- **轻量化 GPU 友好**：单张 `7200×1800` RGBA WebP 精灵图（约 3.9 MB，严格 ≤8192px 纹理上限），Intel / Apple Silicon Mac 与 Windows 流畅运行。
- **附带 3 个单动作独立动图**：[`standalone/`](standalone/) 目录提供 `idle.webp`（待机呼吸）、`coding.webp`（写代码）、`eat-token.webp`（干饭吃 Token），支持直接一键上传单图。
- **全流程开源可复现**：附带 [`scripts/build_bundle.py`](scripts/build_bundle.py)，可基于上游 115 个开源动作自由替换任意状态并自动校验打包。

---

## 安装使用 Install

### 方式一：导入 9 态响应包（推荐）

适用：**[Orca](https://github.com/stablyai/orca)** 桌面端（已在 Orca `1.4.251+` / macOS 实测）以及支持 `.codex-pet` 格式的客户端。

1. **[下载最新版本 `deepseek-whale-girl.codex-pet.zip`](https://github.com/Ethan-Wang-dev/deepseek-whale-codex-pet/releases/latest/download/deepseek-whale-girl.codex-pet.zip)** 并解压出 `deepseek-whale-girl.codex-pet` 文件夹。
2. 在 Orca 中打开 **设置 → 实验性功能 → 开启「宠物 (Pet)」**。
3. 点击底部状态栏的宠物图标 → 选择 **「导入 .codex-pet 包… (Import .codex-pet bundle…)」** → 选中解压后的 `deepseek-whale-girl.codex-pet` 文件夹（或里面的 `pet.json`）。
4. 首次导入如果画面未刷新，完全退出并重启一次 Orca 即可；同一菜单可随时调整宠物尺寸。

> [!IMPORTANT]
> 导入 9 态包请选择 **「导入 .codex-pet 包…」**，不要选「上传您自己的图片」，否则会把整张精灵图当成一张静态大图显示。

> [!TIP]
> **更新宠物包时**：Orca 会在内部保存一份副本。先在宠物菜单中删除旧宠物，再重新导入新版文件夹。

### 方式二：直接上传单动作动图

如果只需要一个固定循环动作，在宠物菜单选 **「上传您自己的… (Upload your own…)」**，任选 [`standalone/`](standalone/) 下的单个 `.webp` 文件即可：
- [`standalone/idle.webp`](standalone/idle.webp) — 安静待机呼吸（48 帧 · 4 秒循环）
- [`standalone/coding.webp`](standalone/coding.webp) — 抱笔记本认真写代码
- [`standalone/eat-token.webp`](standalone/eat-token.webp) — 狂炫发光 Token 球

---

## 9 种状态动作 Moods

<p align="center">
  <img src="media/moods.png" alt="Nine reactive moods of DeepSeek Whale Girl" width="640">
</p>

| 状态 Key | 触发时机 (Orca) | 动作表现 | 节奏 |
| --- | --- | --- | --- |
| `idle` | 无 Agent 运行（空闲） | 温柔待机呼吸眨眼 | 36 帧 · 110ms/帧（舒缓 0.75×） |
| `running` | Agent 正在工作 | 抱着小笔记本认真敲代码 | 36 帧 · 85ms/帧 |
| `waiting` | Agent 阻塞等待确认 | 歪头托下巴冒 `?` 思考冒泡 | 36 帧 · 95ms/帧 |
| `review` | Agent 完成任务待验收 | 头顶光环双手合十雀跃庆祝 | 36 帧 · 85ms/帧 |
| `jumping` | 鼠标悬停到宠物身上 | 满屏爱心开心跃动 | 30 帧 · 83ms/帧 |
| `running-right` | 鼠标向右拖动 | 向右拎起悬空扑腾 | 30 帧 · 83ms/帧 |
| `running-left` | 鼠标向左拖动 | 向左镜像拎起悬空扑腾 | 30 帧 · 83ms/帧 |
| `waving` | 问候动作槽位 | 张开双手元气招手 | 32 帧 · 85ms/帧 |
| `failed` | 报错 / 异常状态槽位 | 垂头叹气滴冷汗 | 36 帧 · 95ms/帧 |

---

## 自己定制 / 重新打包

需要 Python 3.9+（`pillow`、`numpy`）以及带 `libvpx-vp9` 解码器的 `ffmpeg`：

```bash
pip install pillow numpy

# 从上游 MIT 仓库自动拉取透明源视频并重新生成、校验 .codex-pet 包
python3 scripts/build_bundle.py --download-upstream --output-dir ./deepseek-whale-girl.codex-pet
```

想换其他动作（比如把空闲换成「吃白饭」「摸鱼睡觉」「撸猫」等），直接修改 [`scripts/build_bundle.py`](scripts/build_bundle.py) 中的 `UPSTREAM_CLIPS` 映射表再重新运行即可。

---

## 致谢与协议 Credits & License

- 本项目打包脚本与工程文件以 **MIT License** 开源，详见 [`LICENSE`](LICENSE)。
- 透明底源动画素材改编自 **[PC2005-cloud/dsh-pet](https://github.com/PC2005-cloud/dsh-pet)**（MIT License），完整上游版权声明见 [`THIRD-PARTY-NOTICES.md`](THIRD-PARTY-NOTICES.md)。
- 「DeepSeek 蓝色大肥鱼娘 / 鲸鱼娘」为开源及二次元社区共创同人形象（源起 B 站 UP 主「上善无形」「ZipZipPipe」及 DSH 社区共创），本项目为**非官方二创衍生**，与 DeepSeek、Stably / Orca 无官方隶属关系，仅供个人桌面美化与非商业交流。
