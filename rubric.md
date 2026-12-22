# 北岭风书 · 验收 rubric（视觉 / 功能 / 定量 / 来源）

> 对象：`reference/` 参考成品与整个题包。判定方式：每条均为**是 / 否**可判定条件（「是」= 达标；「否」= 不达标），由自动测试或人工按反例/边界复核。
> 自动用例位于 `tests/test_story.py`（41 项）；独立复算见 `tests/oracle.py` 与 `evidence/oracle.txt`；实跑输出见 `evidence/tests.txt`。
> **P0 达标线**：全部 V / F / Q / S 项中，P0 项（下表「P0」列标 ●）必须全部为「是」；非 P0 项允许至多 2 项为「否」，且不得集中在同一视图或同一验收条款。

## 一、判定项

### 视觉（V1–V8）

| 编号 | 判定条件（是 / 否） | 判定 | 用例 | 反例 / 边界 | P0 |
| --- | --- | --- | --- | --- | --- |
| V1 | 页面为暮色山脊视觉：深青底（`#0a2427`）+ 风白字（`#f4efe2`）+ 琥珀强调（`#f2a65a`），不是浅色/影院黑金/纸本风格 | 是 / 否 | `test_design_assets_and_tokens`、`test_default_state_and_kpis` | 反例：把底色改成 `#ffffff` 或沿用他题主题；边界：尾流高损失用砖红 `#d4553f` 属强调色，不算违规 | ● |
| V2 | 8 台机位固定 8 色且全页一致（图例、标记、曲线、档案、表格色块、导出 SVG） | 是 / 否 | `test_design_assets_and_tokens`、`test_legend_select_and_archive`、`test_export_svg_all_views_and_render` | 反例：T05 在机位视图用天青、在尾流视图仍用天青（尾流视图应换色阶）；边界：尾流视图填充 = 色阶色，图例色块仍为机位色 | ● |
| V3 | 机位视图：暮色山脊（远/近两层剪影 + 冷青描边）、8 座风车、每台 12 片径向叶（1 月正上、顺时针 30° 步进）、叶长 ∝ 容量系数、当前月叶加粗 | 是 / 否 | `test_ridge_geometry_and_highlights` | 反例：12 片叶等长或月份顺序逆时针；边界：T05-M3（54.4%）应最长、T08-M7（7.1%）应最短 | ● |
| V4 | 风玫瑰：16 方位辐条 + 4/6/8/10 m/s 同心环 + 8 个方位标签；点按（主导风向, 平均风速）定位、点径 ∝ 月发电量 | 是 / 否 | `test_rose_geometry_and_static` | 反例：角度按月份而非风向；边界：NW 点必须在左上象限，10 m/s 环标签与 SE 方位标签不重叠 | ● |
| V5 | 功率曲线：x = 风速、y = 容量系数；琥珀虚线理论曲线（29 点）+ 8 条机位实测曲线（12 点按风速升序）+ 轴标题/刻度 | 是 / 否 | `test_curve_geometry_theory_and_unit_lines` | 反例：理论曲线画成实线或按机位拆成 8 条；边界：T05-M3 在右上、T08-M7 在左下 | ● |
| V6 | 检修窗口：8×12 甘特；有检修为条（起点 = 开始日、条长 = 天数 ×2.4 放大、条高 12），无检修为 4.4px 小点；T08 全年 12 个小点；当前月列色带 | 是 / 否 | `test_maint_geometry_bars_dots_and_band` | 反例：把 0 天画成 0 宽条导致不可见；边界：T03-M12（24 日起 3 天）条止于 12 月列内，T06-M9 条宽 = 3×2.4×列宽÷30 | ● |
| V7 | 尾流热力：8×12 圆角格 + 6 档色阶（低青高红）+ 底部 6 档图例（含 `≥12.0`）；T05-M11 落最高档、T01-M3 落最低档 | 是 / 否 | `test_wake_geometry_color_scale_and_legend` | 反例：按机位色上色（失去热力语义）；边界：11.1% 属 `10.0–11.9` 档而非 `≥12.0` 档 | ● |
| V8 | 排版与响应式：桌面双栏、六 KPI 一行、首屏含完整图表与看点；手机单栏、KPI 两列、月份 6×2；无整页横滚、无文字截断 | 是 / 否 | `test_desktop_viewport_layout`、`test_mobile_layout_and_touch`、`test_accessibility_contract` | 反例：1440 首屏图表被裁到 960 以下；边界：KPI 数字 `scrollWidth ≤ clientWidth+1`；刻度字号 ≥ 9.5px | ● |

### 功能（F1–F13）

| 编号 | 判定条件（是 / 否） | 判定 | 用例 | 反例 / 边界 | P0 |
| --- | --- | --- | --- | --- | --- |
| F1 | 五视图切换：同一批 96 个 `<path>` 不重建 DOM；切换只改几何/填充/透明度；收束后与目标布局一致 | 是 / 否 | `test_transition_all_pairs`、`test_offline_boot_no_network` | 反例：切视图时重建标记导致 DOM 数变化或闪烁；边界：20 组两两切换全部对 oracle | ● |
| F2 | 视图切换 600ms、easeOutCubic；150ms 进度 ≈ 0.578、450ms ≈ 0.984；520ms 仍在动、620ms 收束 | 是 / 否 | `test_transition_continuity_and_timing` | 反例：线性或 300ms 硬切；边界：`body[data-animating]` 在过渡中为 true、收束为 false | ● |
| F3 | 可打断：过渡中再次切换从当前插值帧继续（不跳回起点）；快速连点只保留最后目标；收束后无残留 rAF | 是 / 否 | `test_transition_interruption_and_rapid_switch` | 反例：打断后回到起点重播；边界：打断瞬间几何与当前帧误差 ≤ 0.06px；收束后再等 1s 几何不变 | ● |
| F4 | 月份切换 420ms：当前月满显、非当前月按视图淡显；机位当前月叶厚 6.8；风玫瑰/功率曲线当前月点径 +1.4；检修/尾流色带移到当前月列 | 是 / 否 | `test_month_switch_focus_readouts_and_insight`、`test_insights_all_views_all_months` | 反例：切月后只改标题不改焦点；边界：11 月色带 x = 绘图左 + 10×列宽 | ● |
| F5 | 播放：1×/2×/0.5× = 1600/800/3200ms 一月；12→1 循环；暂停停止；手动改月重置计时；按钮 `▶ 播放`/`⏸ 暂停` 与 `aria-pressed` 同步 | 是 / 否 | `test_play_pause_speed_and_loop` | 反例：2× 仍按 1600ms 推进；边界：手动改月后 0.9s 内不被旧计时推进 | ● |
| F6 | 键盘：视图 tablist（←→/Home/End、回绕、roving）、月份 radiogroup（←→/Home/End、回绕、roving）、图表区（1–5、←→、Space/P、Esc）、全局同口径 | 是 / 否 | `test_keyboard_tabs_and_months`、`test_keyboard_chart_and_global` | 反例：焦点在按钮上时全局方向键抢事件；边界：12 月右移回 1 月、1 月左移回 12 月 | ● |
| F7 | 悬停 tooltip：含机位/月份/发电量/容量系数/名次/风速/风向/可利用率/尾流/检修；移出隐藏；有检修时带「（N 日起）」 | 是 / 否 | `test_tooltip_content_and_hide` | 反例：tooltip 不随标记更新；边界：T05-M11 必须显示 14.6% 与「检修 1 天（6 日起）」 | ● |
| F8 | 点击标记：选中机位 + 月份定位到该标记月；再点同一标记取消机位但保留月份；图例可选中/取消；Esc 取消 | 是 / 否 | `test_mark_click_selects_unit_and_month`、`test_legend_select_and_archive` | 反例：点击只改月份不选机位；边界：点 T04-M4 后 hash = `#view=ridge&month=4&unit=T04`，再点后为 `#view=ridge&month=4` | ● |
| F9 | 选中机位在五视图一致：12 个标记白边 2.4（紧凑 2.0）且满显；功率曲线选中线 2.8/1、其余 1.3/0.28；其余视图线 opacity 0 | 是 / 否 | `test_selection_highlight_all_views` | 反例：只给当前月标记描边；边界：非当前月的选中机位标记也须满显（opacity 1） | ● |
| F10 | 深链：`#view=&month=[&unit=]` 加载恢复；`replaceState` 不堆历史；`hashchange` 生效；非法值逐项回退并写回规范 hash | 是 / 否 | `test_hash_deeplink_fallback_and_history` | 反例：非法 month 回退到 12 或保留 99；边界：`#view=nope&month=99&unit=T99` → `#view=ridge&month=1`，历史长度不变 | ● |
| F11 | 复制链接：写入完整 URL（含 hash）并提示「链接已复制」；剪贴板不可用时降级并提示「复制失败，请手动复制地址栏链接」 | 是 / 否 | `test_copy_link_success_and_fallback` | 反例：只复制 origin 不带 hash；边界：clipboard 拒绝 + `execCommand` 返回 false 的失败路径 | ○ |
| F12 | 导出 SVG：1200×840 自包含海报；96 标记几何对 oracle；选中白边、尾流色阶、检修/尾流色带、功率曲线机位线、8 项图例、来源与虚构声明；可独立打开渲染 | 是 / 否 | `test_export_svg_all_views_and_render` | 反例：导出漏掉选中白边或尾流色阶；边界：文件名 `beiling-wind-2026-<view>-m<month>.svg`；无 script/image/foreignObject/外链 | ● |
| F13 | 导出 CSV 与数据表：96 行 × 14 列、BOM + CRLF + 全字段引号；行序 = 月份→名次（并列按机位号）；与视图/月份/选中无关；表格可折叠 | 是 / 否 | `test_export_csv_exact_and_state_independent`、`test_data_table_exact_and_toggle` | 反例：CSV 随视图变化或漏掉 BOM/CRLF；边界：8 月三台并列第 4 后下一名第 7；T08 检修天数 `0` | ● |
| F14 | 减少动态：`prefers-reduced-motion` 下切换 0ms 无过渡；播放每 1200ms 推进且 `animating` 恒 false | 是 / 否 | `test_reduced_motion_instant` | 反例：减少动态下仍跑 600ms 补间；边界：播放 2 次 1200ms 后月份 +2 | ○ |

### 定量（Q1–Q11）

| 编号 | 判定条件（是 / 否） | 判定 | 用例 | 反例 / 边界 | P0 |
| --- | --- | --- | --- | --- | --- |
| Q1 | 场级 KPI 六项与 oracle 逐字一致：81,717.8 / 29.2% / 99.5% / 7.8% / T05 云台 / 27 天 | 是 / 否 | `test_oracle_annual_and_kpis`、`test_default_state_and_kpis` | 反例：把 29.15% 写成 29.1%；边界：非计划停机 326.4 h、尾流损失 6,871.6 MWh、领先 1,028.0 MWh | ● |
| Q2 | 年度名次与合计：T05>T04>T02>T07>T03>T06>T01>T08；各机位年发电量 13,327.4 / 12,299.4 / 10,965.7 / 10,491.4 / 9,582.0 / 9,237.8 / 8,573.0 / 7,241.1 | 是 / 否 | `test_oracle_annual_and_kpis` | 反例：按机位号排序当名次；边界：T05 年等效 3,331.9 h、平均尾流 12.2% | ● |
| Q3 | 容量系数半入：46.25→46.3、36.25→36.3、33.25→33.3、33.21875→33.2、16.25→16.3 全部正确 | 是 / 否 | `test_oracle_boundaries_and_rounding`、`test_maint_geometry_bars_dots_and_band` | 反例：用银行家舍入把 33.25 写成 33.2；边界：T03-M4（33.2）与 T06-M4（33.3）仅差 0.9 MWh 分列 6/5 名 | ● |
| Q4 | 可利用率半入：99.946→99.9、99.960→100.0、99.955→100.0、99.933→99.9、99.417→99.4、T08 年度 99.952→100.0 | 是 / 否 | `test_oracle_boundaries_and_rounding` | 反例：把 99.96% 截断成 99.9%；边界：T08-M9 为 99.4 但年度为 100.0 | ● |
| Q5 | 尾流损失率半入：7.25→7.3、14.617→14.6；范围 3.3–14.6；T05 全年最高、T01 全年最低 | 是 / 否 | `test_oracle_boundaries_and_rounding`、`test_wake_geometry_color_scale_and_legend` | 反例：把 14.6 写成 14.7 或 7.25 写成 7.2；边界：T03-M1 分母为 1,200.0（理论发电量） | ● |
| Q6 | 月度并列与跳号：5 月 T02/T07 并列第 3（下一名第 5）；8 月 T03/T06/T07 并列第 4（下一名第 7）；11 月 T02/T04 并列第 2（下一名第 4） | 是 / 否 | `test_oracle_monthly_ties_and_champions`、`test_data_table_exact_and_toggle` | 反例：并列后连续编号（3,4,5）；边界：T03-M4（956.7）与 T06-M4（957.6）不并列 | ● |
| Q7 | 月度冠军分布：T05 10 个月居首；T04 4 月（1,340.0，领先 15.9）与 10 月（1,050.0，领先 13.3）登顶；7 月 T06 反超 T03、9 月 T07 反超 T02、10 月 T01 反超 T06 | 是 / 否 | `test_oracle_monthly_ties_and_champions`、`test_month_switch_focus_readouts_and_insight` | 反例：认为 T05 12 个月全冠；边界：4 月/10 月冠军与亚军差仅 15.9 / 13.3 MWh | ● |
| Q8 | 月度聚合：3 月最高 10,208.0（CF 42.9%、均风 8.8、主导 NNW×3）、7 月最低 2,768.7；11 月尾流最高 9.2%（907.7 MWh）、3 月最低 7.0%；9 月可利用率最低 98.6%；1 月 100.0% | 是 / 否 | `test_oracle_monthly_ties_and_champions` | 反例：主导风向按台数最多但并列时乱取；边界：月均风速 8.8 由 8 台平均半入 | ● |
| Q9 | 检修定量：27 天 / 17 窗；T08 0 天；T06-M9 与 T03-M12 各 3 天并列最长；9 月与 10 月各 6 天最集中；6 月 5 天（T01 2、T03 1、T06 2）；T03-M12 起点 24 日 | 是 / 否 | `test_oracle_boundaries_and_rounding`、`test_maint_geometry_bars_dots_and_band` | 反例：把 T03-M12 算成 12 月 25 日起或越出 12 月列；边界：T01 4 窗、T06 3 窗 | ● |
| Q10 | 60 条看点（5 视图 × 12 月）与 oracle 逐字一致；并列说明只出现在 5/8/11 月机位看点；检修月/无检修月措辞正确 | 是 / 否 | `test_oracle_insights_all_views_and_months`、`test_insights_all_views_all_months` | 反例：8 月机位看点漏写三台并列；边界：M1 检修「无计划检修」、M6「计划检修 5 天（T01 鹰嘴 2 天、T03 石门 1 天、T06 北坡 2 天）」 | ● |
| Q11 | 五视图标记几何、色带、机位曲线与 oracle 误差 ≤ 0.02px（旋转 ≤ 0.05°、透明度 ≤ 0.011、颜色逐字节一致）；96 标记无重复 key | 是 / 否 | `test_ridge_geometry_and_highlights`、`test_rose_geometry_and_static`、`test_curve_geometry_theory_and_unit_lines`、`test_transition_all_pairs` | 反例：叶长未按容量系数、点径未按 sqrt(发电量/1700)；边界：`data-cx/cy = x+w/2, y+h/2`、路径包围盒中心 = 标记中心 | ● |

### 来源与合规（S1–S7）

| 编号 | 判定条件（是 / 否） | 判定 | 用例 | 反例 / 边界 | P0 |
| --- | --- | --- | --- | --- | --- |
| S1 | 四部分齐全（brief / input / reference / rubric）并在一个仓库；README 含启动、最小验收、复跑、限制声明 | 是 / 否 | `test_four_parts_present`、`test_readme_acceptance_and_commands` | 反例：参考成品与题面分处两个仓库；边界：`input/design/` 参考图与 token 齐全 | ● |
| S2 | 数据可复现：`generate.py --check` 4 个文件逐字节一致；`data.js` 只含原始字段（无派生字段预存） | 是 / 否 | `test_data_reproducible_from_generator` | 反例：`data.js` 里出现 `capacity_factor`/`rank`；边界：`wind.csv` 96 行 × 9 列，`turbines.json` 8 条，月份小时合计 8,760 | ● |
| S3 | 全原创虚构：8 台虚构风机、虚构场名；无真实电场/生产/财务/个人信息；原始数据不含敏感字段 | 是 / 否 | `test_sources_license_and_compliance` | 反例：把真实风电场名或真实发电数据写进 `wind.csv`；边界：`meta.note` 明示虚构与「不含任何真实」 | ● |
| S4 | 授权覆盖训练/评测/改写：`LICENSE` 为 MIT；`SOURCES.md` 明确「训练、评测与改写加工」并附来源说明 | 是 / 否 | `test_sources_license_and_compliance` | 反例：只写「仅限学习使用」或未覆盖改写；边界：预览/投标阶段不生效的声明 | ● |
| S5 | 参考成品无外链/第三方库/动态加载：仅 5 个本地文件；无 `fetch`/`XHR`/`eval`/动态 import；严格 CSP；无内联脚本/样式 | 是 / 否 | `test_offline_boot_no_network`、`test_sources_license_and_compliance` | 反例：引入 CDN 图表库或内联 `<script>`；边界：SVG 命名空间 `http://www.w3.org/2000/svg` 不算外链 | ● |
| S6 | 去重：与同批题包逐字节相同文件为 0；`identify.py` 三列指纹可复算；`SOURCES.md` 有五维差异表（主题/数据/视图/交互/交付物） | 是 / 否 | `test_identify_and_dedup` | 反例：照搬他题 `brief.md` 或通用脚手架；边界：与 `../clawhunt-12269/12271/12272/12274/12275/12277/12278` 逐一比对 0 相同 | ● |
| S7 | 证据链完整：`evidence/tests.txt` 含实跑 passed；截图/导出/oracle/指纹/清单/MANIFEST 可校验；未验证范围如实声明 | 是 / 否 | `test_evidence_bundle`、`test_readme_acceptance_and_commands` | 反例：只写「已测试」无输出；边界：Windows 11 + Chromium 151 实跑 41 passed；Linux/macOS/Firefox/WebKit/真机未跑并如实声明 | ● |

## 二、验收原文对照

| 验收原文 | 交付物 / 证据 | 用例名 | 断言 |
| --- | --- | --- | --- |
| 1 四部分齐全，放一个目录/仓库 | `brief.md`、`input/`、`reference/`、`rubric.md`；README；`MANIFEST` | `test_four_parts_present`、`test_readme_acceptance_and_commands`、`test_evidence_bundle` | 四部分与支撑齐全；README 含启动/复跑/限制；41 passed、清单一致 |
| 2 参考成品在干净环境可启动运行、与原始需求逐条对应、达可交付水准 | 离线成品 + 五视图/选中/手机截图 + 导出样例 + oracle | `test_offline_boot_no_network`、`test_default_state_and_kpis`、五视图几何用例、`test_transition_all_pairs`、`test_export_svg_all_views_and_render` | `file://` 零请求零报错；六 KPI；96 标记误差 ≤0.02px；20 组切换；导出逐项对 oracle |
| 3 rubric 对视觉、功能、定量结果各有可判定（是/否）达标条件 | `rubric.md` 40 项 + 反例 + 边界 + 验收原文对照 + P0 | `test_rubric_has_yes_no_items_in_three_families_and_test_mapping`、`test_oracle_boundaries_and_rounding`、`test_oracle_insights_all_views_and_months` | V8/F14/Q11/S7；引用用例全部存在；并列/半入/检修/极值有反例与边界 |
| 4 附素材来源与授权说明（覆盖训练并允许改写） | `SOURCES.md`、`LICENSE`（MIT）；全原创虚构 | `test_sources_license_and_compliance`、`test_design_assets_and_tokens` | 无真实数据/外链/第三方库；严格 CSP；MIT 覆盖训练/评测/改写；token 一致 |
| 5 属指定场景与题型，不与其他单重复 | 北岭风电场 + 五视图切换过渡；`cross-check.txt` 0 相同；差异表 | `test_identify_and_dedup`、`test_data_reproducible_from_generator` | 三列指纹；7 个同批题包逐文件 0 相同；五维差异表 |

## 三、需求 → 测试映射

| 需求 | 对应测试 |
| --- | --- |
| R1 五视图 + 口径 + 读数/数据表 | `test_ridge_geometry_and_highlights`、`test_rose_geometry_and_static`、`test_curve_geometry_theory_and_unit_lines`、`test_maint_geometry_bars_dots_and_band`、`test_wake_geometry_color_scale_and_legend`、`test_default_state_and_kpis`、`test_data_table_exact_and_toggle`、`test_oracle_annual_and_kpis`、`test_oracle_monthly_ties_and_champions` |
| R2 连续变形 / 打断 / 播放 / 键盘 / 提示 / 选中 / 减少动态 / URL | `test_transition_continuity_and_timing`、`test_transition_interruption_and_rapid_switch`、`test_transition_all_pairs`、`test_month_switch_focus_readouts_and_insight`、`test_play_pause_speed_and_loop`、`test_keyboard_tabs_and_months`、`test_keyboard_chart_and_global`、`test_tooltip_content_and_hide`、`test_legend_select_and_archive`、`test_mark_click_selects_unit_and_month`、`test_selection_highlight_all_views`、`test_reduced_motion_instant`、`test_hash_deeplink_fallback_and_history` |
| R3 复制 / SVG+CSV 导出 / 手机 / 无障碍 / 工程质量 | `test_copy_link_success_and_fallback`、`test_export_svg_all_views_and_render`、`test_export_csv_exact_and_state_independent`、`test_mobile_layout_and_touch`、`test_accessibility_contract`、`test_resize_relayout`、`test_sources_license_and_compliance`、`test_offline_boot_no_network` |
| 出题包四部分 / 来源 / 去重 / 证据 | `test_four_parts_present`、`test_data_reproducible_from_generator`、`test_rubric_has_yes_no_items_in_three_families_and_test_mapping`、`test_sources_license_and_compliance`、`test_design_assets_and_tokens`、`test_identify_and_dedup`、`test_evidence_bundle`、`test_readme_acceptance_and_commands` |

## 四、关键边界样例（验收必查）

| 类别 | 样例 | 期望 |
| --- | --- | --- |
| 容量系数半入 | T04-M1 1,376.4 / 2,976；T06-M1 1,078.8 / 2,976；T03-M2 974.4 / 2,688；T06-M4 957.6 / 2,880；T05-M7 483.6 / 2,976 | 46.3 / 36.3 / 36.3 / 33.3 / 16.3 |
| 半入下侧 | T03-M4 956.7 / 2,880 = 33.21875% | 33.2（与 T06-M4 差 0.9 MWh，分列 6/5 名） |
| 可利用率 | T03-M1 743.6/744；T05-M3 743.7/744；T02-M2 671.7/672；T08-M9 715.8/720；T08 年度 8,755.8/8,760 | 99.9 / 100.0 / 100.0 / 99.4 / 100.0 |
| 尾流半入 | T03-M1 87.0 / 1,200.0；T05-M11 244.7 / 1,674.0 | 7.3 / 14.6（全年最高） |
| 并列 | 5 月 T02/T07 700.0；8 月 T03/T06/T07 410.0；11 月 T02/T04 1,250.0 | 并列第 3 / 4 / 2，后续跳号到 5 / 7 / 4 |
| 冠军更替 | T04-M4 1,340.0 vs T05-M4 1,324.1；T04-M10 1,050.0 vs T05-M10 1,036.7 | T04 登顶；差 15.9 / 13.3 MWh |
| 检修 | T08 全年 0 天；T06-M9 8 日起 3 天；T03-M12 24 日起 3 天 | 12 小点 / 3 天 / 3 天且止于 12 月列内 |
| 极值 | 容量系数 7.1%（T08-M7）–54.4%（T05-M3）；尾流 3.3%–14.6%；月发电 2,768.7–10,208.0 | 见 Q5/Q8/Q11 |
| 语义 | 11 月 14.6% 属 `≥12.0` 档；11.1% 属 `10.0–11.9` 档；T08-M9 99.4% 但年度 100.0% | 不得四舍五入错档/错值 |

## 五、P0 与人工复核

- **P0 项**（V1–V8、F1–F10、F12–F13、Q1–Q11、S1–S7）：必须全部为「是」。任一 P0 为「否」即判不达标。
- **非 P0 项**：F11（复制降级）、F14（减少动态）允许至多 1 项为「否」，但须在交付说明中注明原因与替代验证。
- **人工复核建议**：视觉质感（山脊剪影、叶片/点/格的比例与留白、手机整页节奏）以 `evidence/desktop-*.png`、`evidence/mobile-*-full.png` 与 `input/design/design-*.png` 对照；动效观感以 600ms/420ms 实机切换为准；自动断言覆盖几何、口径、交互与导出。
- **复核命令**：`python -m pytest -q`（41 passed）、`python input/generate.py --check`、`python input/design/make_design.py --check`、`python tests/manifest.py --check`。
