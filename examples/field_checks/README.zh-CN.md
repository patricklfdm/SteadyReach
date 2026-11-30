# 独立实测水位与涵管水深核验

[English](README.md) · [实测覆盖范围](../../docs/FIELD_COVERAGE_CN.md)

## East Fork 同年河床与 Mercer Creek 原生涵前水位

按命令的次序准备三份 PDF。[East Fork 1980 年测量表](https://pubs.usgs.gov/of/1982/0360/report.pdf) 提供每米横距的实测河床。[同期水文表](https://pubs.usgs.gov/of/1982/0359/report.pdf) 提供流量与成对水尺读数。[Mercer Creek 涵洞算例](https://pubs.usgs.gov/wri/1998/4166/report.pdf) 提供 30 英寸圆管、两端涵底、流速仪实测流量和进出口洪痕。

在已配置 HEC-RAS 的隔离副本中运行以下命令，替换原件路径。每次冻结使用新目录。程序先核对原件指纹、封存输入和门槛，再生成五套原生结果，最后读取核验点。下表偏差为计算减实测，单位 ft。

```powershell
python examples/field_checks/event_replay.py freeze status/event_trial EastForkSurvey.pdf EastForkEvents.pdf Mercer.pdf
python examples/field_checks/event_replay.py predict status/event_trial
python examples/field_checks/event_replay.py score status/event_trial
```

| 事件 | 实测对比 | 待补资料与适用范围 |
| --- | --- | --- |
| East Fork，1980-06-12，30.6 m³/s | 采用当天实测河床，固定 n = 0.035。RS 301、421 偏差分别为 −0.010、+0.162。四条实测断面均有湿端。该事件曾用于早期诊断。 | 补测实际漫滩范围、综合垂直精度，核对流量与水位时刻。 |
| East Fork，1980-06-20 傍晚，24.5 m³/s | 同一河床与糙率预测预留的后续涨水。两内点偏差为 −0.048、−0.012。RS 301、421 仍有湿端。4 → 7 → 13 条断面的两级最大水位差为 0.0254、0.0049。 | 测点 0.30 ft 和数值 0.10 ft 均为诊断门槛。新增断面来自插值。Q100、其他事件及漫滩分流均须单独验证。 |
| Mercer Creek，21.5 cfs | 输入尾水 8.14 ft。两种斜切入口假设均得到涵前 8.723 ft，对照实测洪痕 8.65 ft，偏差 +0.073，小于 0.15 ft 诊断门槛。 | 进出流断面、路面及综合精度待核实。假设路面 12 ft、下游断面形状借自上游，仅供诊断。道路是否漫顶、道路流量与分流平衡均待验证。原文 8.68 ft 是另一个程序 CAP 的计算值。 |

在已具备四个端值试算的 Pagosa 修订版隔离副本上，运行 `python scripts/missing_boundary_handoff.py 项目ID status/single_boundary`。验收程序调整一个边界端值，核验三个沿用的原生结果，只补算缺项，验证双语诊断交接。工程采用建议仍为等待现场资料。

## 前期实测对比

两个历史场地各检验一个水力量。河段使用原生 HEC-RAS 水面线。圆涵用现场实测核对非满流管段水深，涵前水位和道路越流另行评价。

| 原件 | 预测输入 | 独立核验 |
| --- | --- | --- |
| 怀俄明州 East Fork River，1980 年 6 月 12 日 | 沿用 1979 年 5 月 21 日四条实测断面、1979 年率定的 n = 0.035、0000 站公布的同期流量 30.6 m³/s，RS 220 左右水尺平均值作为出口水位。 | 表 49、50。以 RS 301、421 两处内点水尺均值核验。RS 220 是边界，RS 516 单列为上游诊断。RS 保留原测量的米制里程标签，原生水位及偏差以英尺计，高程基准为 NGVD29。[事件原件](https://pubs.usgs.gov/of/1982/0359/report.pdf) · [几何原件](https://pubs.usgs.gov/of/1980/1190/report.pdf) |
| 加州 Morrison Gulch，South Quarry Road 的历史圆涵 | 单孔波纹钢圆管，直径 5 ft、长 50 ft、坡度 1%。取表 5-1 的 6.7 cfs 低流量行冻结 n = 0.028，对近似均匀的管段使用英制 Manning 非满流公式。 | 全部保留另外两次流量 11.9 和 17.3 cfs，以现场管内水深核验。两个工况各自的实测水深及反算糙率仅用于查阅核验。结构及测量见表 3-2、5-1。[原始研究](https://www.fs.usda.gov/biology/nsaec/fishxing/fplibrary/Lang_2004_Improving_stream_crossing_for_fish_passage_FINAL.pdf) |

### 在 Windows 重放

使用已配置 HEC-RAS 的工作目录，按表中链接下载三份原件并替换命令中的路径。每次独立预测均使用新的输出目录。第一步核对原件 SHA-256，冻结测点角色、转录、容许值和计算程序。第二步依据冻结的边界、断面、流量和糙率预测。第三步读取留出的观测，重新打开原生 HDF 核对结果。历史资料已经公开，这是一项算前登记的实测重放。

```powershell
.\.venv\Scripts\python.exe examples/field_checks/check.py freeze status/field_trial "C:\Survey\EastFork1980.pdf" "C:\Survey\EastForkGeometry1979.pdf" "C:\Survey\Lang2004.pdf"
.\.venv\Scripts\python.exe examples/field_checks/check.py predict status/field_trial
.\.venv\Scripts\python.exe examples/field_checks/check.py score status/field_trial
```

### 如何判断结果

打开 `score.json` 查看每个断面或流量的预测、实测、偏差（计算减实测）、门槛和状态。`model/Model.prj` 可打开河段计算。局部示意坐标仅用于按里程对照。冻结记录、预测、求解回执、原生模型和评分应成套保留。

* **河段。** RS 301、421 的偏差为 −0.022 和 +0.125 ft，均在预定 0.30 ft 数值门槛内。四条断面均有端点过水，高流量成果仅供诊断。事件表未给出两处水位的综合测量不确定度。同年测量报告给出水尺基准的概略精度 ±0.005 m，高水位读数分度可达 0.01 m，这两项描述不同的误差来源。修订时优先核查 RS 301 的次槽、1980 年实测断面及两岸覆盖范围。[同年测量方法](https://pubs.usgs.gov/of/1982/0360/report.pdf)
* **圆涵。** 两个较高流量的管内水深偏差为 −0.071 和 +0.078 ft，均在预定 0.15 ft 数值门槛内。水深测量综合精度待补。附录含上下游断面和水面剖面图；核验整处涵洞仍需将同期水位、进出流断面及路面控制线联测到一致基准。核验道路分流还需独立分股流量。该历史圆管已于 2001 年更换。[作者报告附录 A-22 至 A-25](https://h2odesigns.com/wp-content/uploads/2014/11/NMFS_Final_Report_and_Appendices2004.pdf)

两项数值门槛仅适用于这次历史重放。工程采用还须满足测量精度、地形覆盖和具体用途条件。

## 重放逐岸与涵洞分项核查

在已完成同年断面试算评分的副本中运行以下命令，路径替换为原始 PDF。程序核验冻结输入和原生结果，生成 16 行逐岸表和涵洞分项核查记录。保留原始评分和历史资料版本。详见[实测覆盖指南](../../docs/FIELD_COVERAGE_CN.md)。

```powershell
.\.venv\Scripts\python.exe examples/field_checks/coverage_replay.py status/events C:\Survey\EastForkBed1980.pdf C:\Survey\Mercer.pdf C:\Survey\Wisconsin.pdf status/field_coverage
```

### 有时段的实测复核

沿用上一节的封存事件目录和三份原始 PDF，把脚本改为 `examples/field_checks/bank_replay.py`，五个参数顺序相同。输出包含可导入结果页的逐岸原测线 CSV、外业任务 CSV 及对照原生端点的 JSON 记录。

同机发版核查还需 New Madrid 盲测回放清单和 Pagosa 四个边界试算的中断续跑回执。在隔离副本运行 `python scripts/check_timed_field_release.py --help` 查看参数。保留回执所指项目相对路径和原生文件。命令复核盲测水位，按需补算一个变更后的边界，核验其余缓存工况，再读回两个交付包和两种语言的报告。重试时沿用同一输出目录。[实测复核操作说明](../../docs/FIELD_COVERAGE_CN.md)

## 历史原件能核实到哪里

* **East Fork。** RS 0301 在 6 月 12 日 17:00 的主槽过水面积为 25.08 m²，含副槽为 31.52 m²；6 月 20 日 15:35 分别为 23.21 和 26.91 m²。表 13 排除了浅漫滩过流，两次面积差均能证明副槽有水。逐岸流量仍需测流。表 3 在 RS 0000 记载 6 月 12 日 16:25 直接测得总流量 33.22 m³/s，表 5 给出该处按水位流量关系换算的逐时流量。冻结工况用的是 12:30 的 30.6 m³/s。核验全宽还需外侧测线定位、两岸水边、测量精度及测次对应流量。[USGS 原表 3、5、13](https://pubs.usgs.gov/of/1982/0359/report.pdf)
* **Mercer Creek。** 历史测站表记载 North Branch Mercer Creek（Valley Creek）1951 年 2 月 2 日为 21.5 cfs。电子档同站同日为 22.0 cfs，仅列一项 “Imported Channel 1”。两份原件均保留，尚缺把测站和示例涵洞对应起来的定位依据。整处核验还需同一高程控制下的涵前及尾水记录、路脊剖面和同期路面独立测流。[测站原表第 121 页](https://pubs.usgs.gov/of/1989/0380/report.pdf) · [电子测流记录](https://api.waterdata.usgs.gov/ogcapi/v0/collections/field-measurements/items?monitoring_location_id=USGS-12119800&datetime=1951-02-01%2F1951-02-04&limit=10&f=json) · [分项记录](https://api.waterdata.usgs.gov/ogcapi/v0/collections/channel-measurements/items?monitoring_location_id=USGS-12119800&datetime=1951-02-01%2F1951-02-04&limit=10&f=json) · [涵洞原例](https://pubs.usgs.gov/of/1995/0137/report.pdf)
* **New Madrid。** 表 4 在上游决口有两次入流测量，分别为 352,000 和 382,000 cfs。h17 至 h21 区间仍缺独立分股流量，保留原盲测评分和暂停工程交付的判定。[USGS 原表 4](https://pubs.usgs.gov/pp/1798e/pdf/pp1798e.pdf)

**南达科他州 Elk Creek。** 2019 年 5 月 28 日第 238 号测次以涉水逐点测速实测路面流量 1.54 cfs。同次北、中、南三道涵洞分别记为 16.2、13.9 和 200 cfs。南涵测法标为“其他”，总流量 232 cfs 标为“混合”。整处模型验证仍需涵洞及路脊测量、统一高程控制、总流量独立依据和路面测流精度。另将以下两份原件保存为 `Elk_channel-measurements.json` 和 `Elk_field-measurements.json` 供回放。 [USGS 各分项原件](https://api.waterdata.usgs.gov/ogcapi/v0/collections/channel-measurements/items?monitoring_location_id=USGS-06424000&datetime=2019-05-28T00%3A00%3A00Z%2F2019-05-28T23%3A59%3A59Z&limit=100&f=json) · [总量及水尺原件](https://api.waterdata.usgs.gov/ogcapi/v0/collections/field-measurements/items?monitoring_location_id=USGS-06424000&datetime=2019-05-28T00%3A00%3A00Z%2F2019-05-28T23%3A59%3A59Z&limit=100&f=json)

离线复核时，将上述四份 PDF 按顺序保存为 `EastFork_82_359.pdf`、`WA_inventory_89_380.pdf`、`Mercer_OFR_95_137.pdf` 和 `NewMadrid_PP1798E.pdf`。两份电子测流 JSON 分别保存为 `Valley_1951.json` 和 `Valley_channel-measurements.json`。在原生覆盖回放后运行下列命令。程序核对 PDF 指纹与电子测次，并为 8 次调查列出相邻整点的参考流量。

```powershell
.\.venv\Scripts\python.exe examples/field_checks/originals_followup.py C:\Survey\originals status\field_coverage\originals.json
```
