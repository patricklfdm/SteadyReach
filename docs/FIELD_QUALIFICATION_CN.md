# 核对观测与恒定流事件

[English](FIELD_QUALIFICATION_EN.md)

1. 运算前登记事件、工况、核验断面或涵洞位置、用途、含 UTC 时差的起止时刻，以及误差限值和依据。区分用于设置边界、用于率定和预留独立验证的观测。
2. 保存登记。在可行性面板展开流量过程记录，选择对应事件。上传一条完整的 USGS 已批准流量 GeoJSON，或现场原始 UTF-8 CSV。CSV 表头依次为 `station,time,discharge,unit`，使用同一测站、含 UTC 时差的时刻和 cfs 或 m3/s。
3. 填写测站到断面的带符号传递时差（沿下游传播为正）、河段传播时间、最大允许采样间隔、相对工况流量的允许偏差百分比，并说明测站代表性与传递依据。有显著支流汇入、引水或蓄滞时，单靠时间平移无法代表当地流量。
4. 程序将观测时段换算到测站时间，向前再覆盖一个河段传播时间，并检查两端包围样点。核对页面的测站、时段和流量范围。缺测或涨落幅度超出事前约定时，该项保持待验证。
5. 水位评分还需要内部断面、共同高程基准、观测不确定度和同期独立实测总流量。照片可佐证路面过水。定量核验越路流量还需路面分量的独立实测。封存的旧版本按原登记条件保留评分。

算前可行性页面按计划工况流量初筛。求解后，请在结果和报告中核对原生流量对应的断面。水位与漫滩分流使用登记断面，道路越流量与漫顶使用涵前断面总流量。若原生结果缺少该位置的流量，检查将保持待核，即使计划流量与测站相符。

## 同机软件发版

在干净隔离副本准备私有 JSON 清单。六个键为 `events`（East Fork 的 score.json）、`bed`（该河段的测量原件）、`mercer`、`wisconsin`（两处穿越原始报告）、`new_madrid`（冻结的原生结果与水位清单）及 `pagosa_resume`（真实中断续跑记录）。每项填写 `path` 和冻结原件的 `sha256`，路径可相对清单或使用绝对路径。项目及相关原生文件按登记的相对路径恢复。若新版引擎已变化，把当初计算用的对应代码原件保存在 East Fork 的 score.json 同目录下的 `registered_code/ras_workflow/`；回放校验原件指纹，仍用当前程序读取原生结果。

运行 `python scripts/release_check.py --midway-fixture PRIVATE.json --edition-fixtures EDITIONS.json --field-fixture FIELD.json`。标准发版检查两种交付包、原生结果、中英文报告和历史实测结论。单独检查实测链路可用 `--field-only --field-fixture FIELD.json`。签名发行时向 `software_release.py build --qualification` 提供完整发版的 release.json。接收方用 `verify --require-qualification` 核对。记录包含代码提交、工具版本和文件指纹。工程签审、真人及跨机器验收单独管理。

## 公开资料线索

科罗拉多河 1996 年控泄有水位、流量、示踪传播时间与河床测量。要核验漫滩覆盖，还需逐断面定位同期左右岸水边并核实精度。[USGS 原始报告](https://pubs.usgs.gov/of/1997/0224/report.pdf)

2021 年同河调查含 578 个全站仪水边位置，并给出测量精度。这些点对应 2021 年调查流量，应保留当次事件身份。[USGS 测量报告](https://pubs.usgs.gov/publication/sir20265010/full)

美国联邦公路管理局低水位穿越指南表 10 中的越路流量涉及水力推算。定量验证仍待同期实测路面流量、独立总流量及测量时刻。[交通研究报告](https://rosap.ntl.bts.gov/view/dot/74710/dot_74710_DS1.pdf)
