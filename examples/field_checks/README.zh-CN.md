# 独立实测水位与涵管水深核验

[English](README.md) · [实测覆盖范围](../../docs/FIELD_COVERAGE_CN.md)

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
