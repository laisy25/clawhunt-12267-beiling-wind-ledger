# 北岭风书 · 2026 年度运行解剖 —— Visual Coding 出题交付包

一道「**图表切换过渡** · Visual Coding SVG 与动画 · 困难」题：给一份 8 台虚构风机 × 12 个月（96 条「机位 × 月」）的运行数据，要求用**手写 SVG + 原生 JS** 做一个离线数据故事——同一批 **96 个标记**在**机位 / 风玫瑰 / 功率曲线 / 检修窗口 / 尾流热力**五种视图间**连续变形**（600ms，可打断、可播放、可导出），并让读者在同一页上对账：六项 KPI、本月读数、看点、机位档案、数据表、SVG/CSV 导出。

**难度来自真实复杂度**：同一标记跨视图的连续几何（径向叶 / 极坐标点 / 笛卡尔点 + 机位折线 / 甘特条 / 热力格）、打断后从当前帧重入、尾流填充色跨视图插值、竞争排名（并列跳号：5 月两台并列第 3、8 月三台并列第 4、11 月两台并列第 2）、整数十分位半入（46.25→46.3、99.96→100.0、7.25→7.3）、可利用率 100.0 的两种来源、检修窗口起点/条长/月末边界、600/420/260/280ms 动效与减少动态、深链、自包含 SVG 导出、390 手机布局与严格 CSP——不是堆页面。

> **交付仓库**：https://github.com/laisy25/clawhunt-12267-beiling-wind-ledger （public；题面、虚构数据、设计稿、参考成品、测试与文档为原创，授权见 `SOURCES.md` 与 `LICENSE`）。

## 一、题目四部分

| 部分 | 位置 | 内容 | 给谁 |
| --- | --- | --- | --- |
| 1 原始需求 | `brief.md` | 三轮演进：R1 五视图 + 口径 + 读数/数据表 → R2 连续变形/打断/播放/键盘/悬停选中/减少动态/URL → R3 复制链接/SVG+CSV 导出/手机/无障碍/工程质量；§4 验收契约（数据口径、派生公式、五视图几何、DOM 契约、动效、URL、导出、响应式、不做清单） | 做题者 |
| 2 输入素材 | `input/` | `data/`：`wind.csv`（96 行原始 9 列）、`turbines.json`、`meta.json`、数据字典与全部口径；`design/`：`tokens.json`、`design-notes.md`、1440×960 / 390×844 目标参考图、`make_design.py`；`generate.py` 确定性生成器 | 做题者 |
| 3 参考成品 | `reference/` | 离线可运行：`index.html` + `styles.css` + `data.js` + `engine.js`（纯函数口径与布局）+ `app.js`（过渡/交互/导出）；无构建、无外链、无第三方库、严格 CSP | 验收方 |
| 4 验收 rubric | `rubric.md` | 40 项「是 / 否」判定：视觉 V1–V8、功能 F1–F14、定量 Q1–Q11、来源 S1–S7；含反例、验收原文对照、需求→测试映射、P0 达标线、关键边界样例 | 验收方 |

支撑材料：`tests/test_story.py`（41 项：12 项题包/数据 + 29 项离线 Playwright）、`tests/oracle.py`（独立复算，含五视图几何）、`tests/conftest.py`（离线夹具 + 虚拟时钟）、`tests/capture_evidence.py`、`tests/manifest.py`、`tests/cross_check.py`、`identify.py`、`evidence/`、`SOURCES.md`、`LICENSE`。

## 二、启动参考成品

解压后直接用近期桌面版 Chromium 打开 `reference/index.html`，**零构建、零网络请求、无需安装依赖**。若浏览器对 `file://` 有额外限制，可在包根执行：

```sh
python -m http.server 8045 --bind 127.0.0.1
```

浏览器访问 `http://127.0.0.1:8045/reference/`；关闭服务按 Ctrl+C。

**最小启动验收（不需要 Python / Playwright，只用浏览器）**：

1. `git clone https://github.com/laisy25/clawhunt-12267-beiling-wind-ledger.git && cd clawhunt-12267-beiling-wind-ledger`，或解压交付包。
2. 用 Chromium 打开 `reference/index.html`（断网亦可）；地址栏应为 `file://.../reference/index.html`。
3. 首屏（1440×960）应显示：品牌「岚岭能源 · 北岭风电场 / 运行值班室」、大标题「北岭风书.」、六张 KPI——年发电量 **81,717.8** MWh（年等效小时 2,553.7 h）、加权容量系数 **29.2%**、加权可利用率 **99.5%**（非计划停机 326.4 h）、平均尾流损失率 **7.8%**（尾流损失 6,871.6 MWh）、年度冠军 **T05 云台**（13,327.4 MWh · 领先 1,028.0 MWh）、计划检修 **27 天**（17 个窗口 · 最长 3 天）；图表为「机位 · 1月」：暮色山脊上 8 座风车、每台 12 片叶（1 月叶加粗），T05 云台、T08 灯盏等 8 个机位标签；右侧「本期看点」（1 月场级发电 9,433.8 MWh、T05 云台 1,518.1 MWh 居首、T08 灯盏 858.4 MWh 垫底）、机位图例 8 枚（年发电量降序：T05、T04、T02、T07、T03、T06、T01、T08）、机位档案（年度冠军 T05 云台）。
4. 打开开发者工具 Network 面板刷新：应只有本地 5 个文件（index.html / styles.css / data.js / engine.js / app.js），无任何外部请求、无报错。
5. 可选交互（预期与 `rubric.md` 一致）：
   - 点「风玫瑰」→ 16 方位 + 4/6/8/10 m/s 同心环 + 96 点；点「功率曲线」→ 96 点 + 8 条机位实测折线 + 琥珀虚线理论曲线；点「检修窗口」→ 17 个窗口条 + 79 个小点（T08 全年 12 个小点）；点「尾流热力」→ 8×12 热力格 + 6 档图例（T05-M11 为 14.6% 最高档）；
   - 点「3月」→ 机位 3 月叶加粗、标题「机位 · 3月」、当月冠军 T05 云台 1,617.9 MWh；点「4月」→ 当月冠军变为 T04 风口 1,340.0 MWh；点「8月」→ 看点出现「T03 石门、T06 北坡、T07 望海 同以 410.0 MWh 并列第 4」；点「11月」→ 看点出现「T02 老松、T04 风口 同以 1,250.0 MWh 并列第 2」；
   - 点图例「T04 风口」→ 该机位 12 个标记描白边、满显，档案切到 T04（12,299.4 MWh、第 2 名、4 天 / 2 窗）；`Esc` 取消；悬停任意标记看 tooltip；
   - 点「导出当前视图 SVG」→ `beiling-wind-2026-<view>-m<month>.svg`（1200×840，可独立打开）；点「导出数据 CSV」→ 96 行 × 14 列；点「复制链接」→ 写入含 hash 的 URL；
   - 把窗口缩到 390 宽（或手机打开）→ 单栏、KPI 两列、图表紧凑（高 380）、月份 6×2、无整页横滚、数据表卡片内横滚。

## 三、参考成品怎么用

- **五视图**（`data-view`）：
  - `ridge` 机位：暮色山脊（远/近两层剪影 + 冷青描边）+ 8 座风车（塔 + 轮毂 + 机位标签）；每台 12 片径向叶：1 月正上、顺时针每 30°；叶长 `9 + 32×容量系数÷45`（紧凑 ×0.84）；当前月叶厚 6.8、满显；非当前月 5.2、0.42。
  - `rose` 风玫瑰：16 方位辐条 + 4/6/8/10 m/s 同心环 + 8 方位标签；角度 = 主导风向（0° 北、顺时针），半径 = 平均风速（4–10 m/s），点径 `2.4 + 4.4×sqrt(发电量÷1700)`；当前月 +1.4。
  - `curve` 功率曲线：x = 风速 4–10 m/s、y = 容量系数 5–56%；琥珀虚线 = 理论曲线（`0.53×clamp((v−2.5)÷7,0,1)^1.8×100`，29 点）；8 条机位实测曲线（12 点按风速升序、同风速按月升序）。
  - `maint` 检修窗口：8×12 甘特；有检修 → 条（起点 = 开始日、条长 `max(2.4, 天数×2.4×列宽÷当月天数)`、列内夹取、条高 12）；无检修 → 4.4px 小点；当前月色带覆盖该列。
  - `wake` 尾流热力：8×12 圆角格；格色 = 尾流损失率 6 档（`<4.0` `#24575C`、`4.0–5.9` `#2F7A77`、`6.0–7.9` `#55A08D`、`8.0–9.9` `#9FB26C`、`10.0–11.9` `#E6B052`、`≥12.0` `#D4553F`）；底部 6 档图例。
- **连续变形**：96 个标记是同一批 SVG `<path>`，切换视图时 `x/y/w/h/r/rot/opacity` 连续插值（600ms，easeOutCubic），填充色在机位色与尾流色阶间插值；机位曲线 `d` 每帧由当前标记中心重算；静态层、色带交叉淡入淡出；**打断时从当前插值帧继续**；收束后无残留 rAF。
- **月份与播放**：12 个月按钮（`←/→/Home/End` 回绕）；切月 420ms 焦点过渡；播放/暂停 + 0.5×/1×/2×（3200/1600/800ms 一月，12 月→1 月循环，手动改月重置计时）；减少动态时切换 0ms、播放 1200ms/月。
- **选中与提示**：悬停标记出 tooltip（机位/月份/发电量/容量系数/名次/风速/风向/可利用率/尾流/检修）；点击标记选中该机位并把月份定位到该标记所在月；再点同一标记取消机位（保留月份）；图例可选中/取消；选中机位五视图描白边（`#ffffff` 2.4px，紧凑 2.0px）、12 个标记满显、功率曲线选中线 2.8/1、其余 1.3/0.28；档案卡显示年发电量、名次、等效小时、平均容量系数/可利用率/尾流损失率、最高/最低月、计划检修。
- **键盘**：视图 tablist `←/→/Home/End`；月份 radiogroup `←/→/Home/End`；图表区可聚焦：`←/→` 切月、`1–5` 切视图、`Space`/`P` 播放暂停、`Esc` 取消；全局同口径（焦点不在交互控件时）；焦点可见（2px 琥珀描边）。
- **深链**：`#view=<ridge|rose|curve|maint|wake>&month=<1-12>[&unit=<T01..T08>]`；`replaceState` 不堆历史；`hashchange` 生效；非法值逐项回退（ridge/1/无机位）并写回规范 hash。
- **导出**：SVG 为 1200×840 自包含海报（标题区、当前视图/月份、静态层、当前月色带、机位曲线（仅功率曲线）、96 标记、8 项图例、来源行/虚构声明；无脚本/图片/外链/`foreignObject`）；CSV 为 96 行 × 14 列、UTF-8 BOM + CRLF + 全字段引号，与视图/月份/选中无关。
- **数据表**：默认折叠；展开后 14 列 × 96 行（月份→名次，并列按机位号）；卡片内局部横滚。
- **响应式**：图表容器 < 700 → 紧凑布局（宽=容器宽、高 380）；视口 ≤ 720 → 单栏 + KPI 两列 + tab 5 等分 + 月份 6×2；721–980 → 单栏 + 侧栏两列；≤ 1180 → KPI 3 列；尺寸变化瞬时重排、保持状态与 hash。

## 四、自动检查

网页本身不需要 Python。可选验收环境（版本固定，便于第三方复现）：**Python 3.14.0、pytest 9.2.0、Playwright 1.62.0（含 Chromium 151.0.7922.34）、Pillow 12.1.1**。首次安装需要联网或离线缓存；测试在 `offline=True` 的浏览器上下文中运行，不访问网络。以包根为工作目录：

```sh
python -m pip install pytest==9.2.0 playwright==1.62.0 pillow==12.1.1
python -m playwright install chromium
python -m pytest -q
```

`tests/test_story.py` 共 41 项：

- **题包与数据层（12 项，不启动浏览器）**：四部分齐全、`generate.py --check` 可复现且 `data.js` 只含原始字段、独立 oracle 的半入/并列/名次/检修边界、年度与 KPI、月度并列与冠军更替、60 条看点逐字、rubric 40 项是/否与用例映射、来源/授权/无外链/严格 CSP、设计稿与 token 一致、指纹与跨包去重、证据清单与 `MANIFEST --check`、README 验收与限制声明。
- **参考成品层（29 项，离线 Playwright）**：`file://` 零请求启动；默认态与 KPI；机位/风玫瑰/功率曲线/检修/尾流五视图几何逐项对 oracle；月份焦点与读数；60 组看点全量对账；图例选中与档案；点击标记定位月份；五视图选中高亮；tooltip；键盘（tablist/radiogroup/图表/全局）；播放/暂停/速度/循环/重置；600ms 过渡与中帧；打断与快速切换；20 组两两切换；减少动态；深链/非法回退/不堆历史；复制链接成功与失败降级；SVG 导出（五视图 + 选中 + 独立渲染）；CSV 逐字节与状态无关；数据表逐格；390×844 手机；1440×960 桌面；无障碍契约；尺寸变化重排。
- 参考输出见 `evidence/tests.txt`（`41 passed`）。

**41 项测试 ↔ 5 条验收对照（验收方速查）**：

| 验收原文 | 对应用例（`tests/test_story.py`） |
| --- | --- |
| 1 四部分齐全、一个目录/仓库 | `test_four_parts_present`、`test_data_reproducible_from_generator`、`test_readme_acceptance_and_commands`、`test_evidence_bundle`、`test_rubric_has_yes_no_items_in_three_families_and_test_mapping` |
| 2 干净环境可运行、逐条对应需求 | 29 项离线 Playwright 全部（启动/默认态/五视图几何/月份/选中/提示/键盘/播放/过渡与打断/减少动态/深链/复制/导出/数据表/看点/手机/桌面/无障碍/尺寸/两两切换）；代表：`test_offline_boot_no_network`、`test_default_state_and_kpis`、`test_transition_continuity_and_timing`、`test_transition_all_pairs`、`test_export_svg_all_views_and_render` |
| 3 rubric 视觉/功能/定量各有是/否条件 | `test_rubric_has_yes_no_items_in_three_families_and_test_mapping`、`test_oracle_boundaries_and_rounding`、`test_oracle_insights_all_views_and_months`、`test_export_csv_exact_and_state_independent` |
| 4 素材来源与授权（覆盖训练并允许改写） | `test_sources_license_and_compliance`、`test_design_assets_and_tokens`、`test_offline_boot_no_network` |
| 5 属指定场景与题型、不与其他单重复 | `test_identify_and_dedup`、`test_data_reproducible_from_generator` |

**需求 R1–R3 → 用例映射**：逐条需求（R1 五视图/口径/读数、R2 过渡/打断/播放/键盘/选中/深链/减少动态、R3 复制/导出/手机/无障碍/工程质量）→ 具体用例的完整对照表见 `rubric.md` §三「需求 → 测试映射」；验收原文 → 用例 → 断言 → 证据见 `rubric.md` §二。速查：

| 需求 | 交付物 | 代表用例 | 关键断言 |
| --- | --- | --- | --- |
| R1 五视图/口径/读数/数据表 | `reference/` 五视图 + `engine.js` + `oracle.py` | `test_ridge_geometry_and_highlights`、`test_rose_geometry_and_static`、`test_curve_geometry_theory_and_unit_lines`、`test_maint_geometry_bars_dots_and_band`、`test_wake_geometry_color_scale_and_legend`、`test_default_state_and_kpis`、`test_data_table_exact_and_toggle`、`test_oracle_annual_and_kpis`、`test_oracle_monthly_ties_and_champions` | 96 标记对 oracle（≤0.02px）；六 KPI/读数/60 看点逐字；14×96 表逐格；并列跳号与半入边界 |
| R2 过渡/打断/播放/键盘/选中/深链/减少动态 | `reference/app.js` rAF 过渡 + 交互 | `test_transition_continuity_and_timing`、`test_transition_interruption_and_rapid_switch`、`test_transition_all_pairs`、`test_play_pause_speed_and_loop`、`test_keyboard_tabs_and_months`、`test_keyboard_chart_and_global`、`test_legend_select_and_archive`、`test_mark_click_selects_unit_and_month`、`test_selection_highlight_all_views`、`test_hash_deeplink_fallback_and_history`、`test_reduced_motion_instant` | 600ms easeOutCubic 中帧；打断保持当前帧；20 组两两切换；1×/2×/0.5× 与循环；roving/回绕；白边 2.4；深链回退写回；减少动态 0ms |
| R3 复制/导出/手机/无障碍/工程质量 | `reference/` 导出与响应式 + `tests/` | `test_copy_link_success_and_fallback`、`test_export_svg_all_views_and_render`、`test_export_csv_exact_and_state_independent`、`test_mobile_layout_and_touch`、`test_desktop_viewport_layout`、`test_accessibility_contract`、`test_resize_relayout`、`test_offline_boot_no_network` | 剪贴板成功/失败降级；SVG 1200×840 自包含 + 独立渲染；CSV 逐字节；390/1440 无溢出；ARIA/焦点可见；resize 保持状态；5 文件零网络 |

**离线验收说明**：成品本身零依赖，只要 Chromium 即可打开；只有跑自动检查才需要 Python 包与 Chromium。首次安装需联网，或使用离线缓存：在有网机器 `python -m pip download pytest==9.2.0 playwright==1.62.0 pillow -d wheels/`，再在干净机器 `python -m pip install --no-index --find-links wheels pytest==9.2.0 playwright==1.62.0 pillow`；Chromium 可预先放在 `PLAYWRIGHT_BROWSERS_PATH` 指向的缓存目录（`python -m playwright install chromium` 也会写入该目录）。

**验证环境与「干净环境」定义**：Windows 11 x64（无容器）、Python 3.14.0、pytest 9.2.0、Playwright 1.62.0（自带 Chromium 151.0.7922.34，headless）、`offline=True` 断网上下文、全新 clone/解压目录、无额外环境变量与本地缓存。fresh clone 复核（`git clone --depth 1` 到新目录）：`manifest --check`、`generate.py --check`、`make_design.py --check` 与 `python -m pytest -q` 均通过（41 passed）；原文与顶层目录树见 `evidence/tests.txt` 末尾。Linux / macOS、Firefox / WebKit、真机未实跑（见 `SOURCES.md` §5）。

**一步判定（验收方，复制即用）**：

```sh
git clone https://github.com/laisy25/clawhunt-12267-beiling-wind-ledger.git && cd clawhunt-12267-beiling-wind-ledger
python -m pip install pytest==9.2.0 playwright==1.62.0 pillow
python -m playwright install chromium
python input/generate.py --check && python input/design/make_design.py --check && python -m pytest -q && python tests/manifest.py --check
# 预期末四行：
# OK: input/data/* 与 reference/data.js 均与生成器一致（4 个文件）
# [ok] 设计稿与参考成品默认视图逐字节一致（2 个文件）
# 41 passed in ...s
# [ok] MANIFEST.sha256 与磁盘一致（NN 个文件）
```

只做浏览器验收（不装 Python 包）：clone 后直接打开 `reference/index.html`，按 §二「最小启动验收」5 步核对读数与 Network；或运行 `python -m http.server 8045 --bind 127.0.0.1` 后访问 `http://127.0.0.1:8045/reference/`。

**跨环境说明（为什么未跑 Linux/macOS/Firefox/WebKit）**：本机为 Windows 11 + Chromium 151，无 Linux/macOS 与 Firefox/WebKit 运行环境；任务要求本机等价实跑、不要求 Docker/CI，因此如实声明未跑而不伪造记录。参考成品为纯静态 HTML/CSS/JS（无平台相关代码）；验收方在 Linux/macOS 复跑只需执行上方「一步判定」命令（Linux 需 `python3`/`pip` 对应解释器），预期同样 `41 passed`；Firefox/WebKit 未纳入自动断言（`tests/` 只驱动 Chromium），若需跨浏览器验收，请以 `reference/index.html` 手动核对 §二 最小验收步骤。

**验收环境限定**：本包的自动断言仅以 **Windows 11 x64 + Python 3.14.0 + pytest 9.2.0 + Playwright 1.62.0 + Chromium 151** 为已验证环境；Linux/macOS、Firefox/WebKit、真机、Docker/云 CI 不纳入已验证范围（已给复跑命令与最小浏览器验收步骤，不伪造运行记录）。若验收方要求其他环境，请在对应环境执行「一步判定」并以实际输出为准。

**交付与工期**：仓库已就绪，中标即可验收；正式交付后 24h 内配合验收，2 天内完成 1 轮修订。

## 五、独立复算与重建

```sh
python input/generate.py --check                    # 数据与生成器一致（不写盘）
python tests/dump_oracle.py                         # 重建 evidence/oracle.txt（rubric Q1–Q11 对照）
python input/design/make_design.py --check          # 设计稿与参考成品默认视图逐字节一致
python tests/capture_evidence.py                    # 重建截图、导出样例、渲染图、identify.txt（需 Playwright）
python tests/manifest.py                            # 重建 evidence/MANIFEST.sha256
```

- `input/generate.py` 用固定常量表生成 `input/data/*` 与 `reference/data.js`（无随机、无外部依赖）；`--check` 逐字节校验。
- `tests/oracle.py` 只读 `input/data/` 原始 9 列独立复算（含五视图目标几何；不引用 `reference/` 代码）；`tests/dump_oracle.py` 输出与 `rubric.md` Q1–Q11 逐项对应。
- `input/design/make_design.py` 从参考成品默认状态重建两张设计稿；`--check` 逐字节比对。
- `tests/capture_evidence.py` 在离线上下文中截取桌面五视图 + 选中态、手机两视图整页、五份 SVG 导出、CSV 样例与渲染海报，并写 `evidence/identify.txt`。

## 六、证据清单（`evidence/`）

| 文件 | 内容 |
| --- | --- |
| `tests.txt` | `python -m pytest -q` 原始输出（UTF-8 / LF；含 fresh clone 复核记录） |
| `oracle.txt` | 独立复算：总览、年度名次、月度、边界样例、KPI、60 条看点、CSV 抽查 |
| `desktop-ridge.png`、`desktop-rose.png`、`desktop-curve.png`、`desktop-maint.png`、`desktop-wake.png` | 1440×960 五视图截图（检修 9 月、尾流 11 月） |
| `desktop-ridge-m3-t04.png` | 1440×960 机位 · 3 月 · 选中 T04 风口 |
| `mobile-ridge-full.png`、`mobile-wake-full.png` | 390×844（DPR2）整页截图 |
| `export-ridge-m3.svg`、`export-rose-m1.svg`、`export-curve-m1.svg`、`export-maint-m9.svg`、`export-wake-m11.svg` | 五视图 1200×840 自包含 SVG 海报 |
| `export-ridge-render.png` | 导出的机位 SVG 在浏览器中独立渲染的 1200×840 截图 |
| `export-sample.csv` | 96 行 × 14 列 CSV 样例（BOM + CRLF + 全字段引号） |
| `identify.txt` | brief / data / key 三列 SHA-256 |
| `cross-check.txt` | 与同批题包逐文件 SHA-256 比对（当前 0 个相同文件） |
| `summary.md` | 交付摘要：环境、结果、关键读数、边界、限制 |
| `MANIFEST.sha256` | 包内文件逐项 SHA-256（`python tests/manifest.py --check` 校验） |

## 七、指纹与去重

```sh
python identify.py                              # brief / data / key 三列 SHA-256
python identify.py ../另一个同结构题包          # 若 brief / data / key 相同，打印「匹配」并退出 1
# 对 deliveries/ 下全部同批题包（不含本包）逐一比对；bash 用 ../clawhunt-* 通配，或显式列出目录：
python tests/cross_check.py --out evidence/cross-check.txt ../clawhunt-*
```

`identify.py` 针对本包结构（`brief.md` + `input/data/` 三文件）；跨结构用 `tests/cross_check.py` 做文件级 SHA-256。当前结果：与交付时本机可得的 **7 个**同批题包（`../clawhunt-12269`、`12271`、`12272`、`12274`、`12275`、`12277`、`12278`，不含本包）逐字节相同的文件为 **0**（见 `evidence/cross-check.txt`，含逐个题包的文件数与相同数）；题面、数据、参考成品、测试与文档均为独立内容。场景、数据、视图、交互机制与难度来源的差异见 `SOURCES.md` §3；文字改写、换行变化与语义近似需由验收方结合题面与机制人工判断，请只与有权查看的原件比较。

## 八、来源、授权与验证范围

- 见 `SOURCES.md` 与 `LICENSE`：全部电场、风机、机位、发电量、风速、风向、可用小时、尾流损失、检修安排、文案、设计稿、代码与测试为虚构/原创，AI 辅助制作；正式交付后以 MIT 授权，**明确覆盖 AI 模型训练、评测与改写加工**；预览与投标阶段不生效。
- 已验证：Windows 11 + Python 3.14.0 + pytest 9.2.0 + Playwright 1.62.0 + Chromium（离线上下文、1440×960 与 390×844、虚拟时钟动画断言、SVG/CSV 导出、键盘与无障碍），`41 passed`。
- 未验证（如实声明）：Linux / macOS 实跑、Firefox / WebKit、真机、Docker / 云端 CI；本机无容器环境，静态前端 + 跨平台 Python 测试脚本无平台相关代码，按 README 命令可在其他机器复跑。屏幕阅读器仅按 ARIA 规范与 DOM 断言验证，未做 NVDA/VoiceOver 实测。

## 九、已知限制

- 参考成品用系统字体栈（Noto Serif/Sans SC、宋体、微软雅黑、苹方等）；不同系统字体回退可能带来像素级差异，视觉判定以 `tokens.json`、`design-notes.md` 与结构断言为准。
- 导出 SVG 使用系统字体栈，跨系统打开时字形可能略有差异；布局、几何、数据与文案不变。
- 数据为虚构合成，仅用于出题与评测；不得当作真实电场运行数据引用。
- 题目范围为单页离线数据故事，不含后端、数据库、账号、真实采集、地图或第三方图表库（见 `brief.md` §4.13）。
