# FastCSV · 单线程 CSV 气温聚合（V0–V4）

每行读取一个站点的一次气温观测，按站点计算最小值、均值和最大值，附计数与十分之一度的总和。版本范围止于 V4，全程单线程。仅构建时并行编译各个程序。

**先看实测报告**　直接打开 `results/full/report.html`，无需服务器或网络。报告和 CSV 都可独立查看。建议先运行快速版，避免替换打包时的完整实验记录。

## 使用

环境为 macOS、支持 C++20 的 Clang 与标准库、Make、Python 3.9+。实测版本见 `results/full/environment.json`。Python 部分只用标准库。进入解压后的 FastCSV 目录执行以下命令。

```sh
./run_all.sh --quick
```

快速版每组 3 轮，规模为正式版的 1/10，结果写到 `results/quick/`。如果解压工具丢失执行权限，可用 `sh run_all.sh --quick`。完整重跑用以下命令，会重新生成 `results/full/` 下的同名文件，建议预留至少 500 MB 空间。

```sh
./run_all.sh
```

两个模式均强制重新编译，执行正确性测试，生成独立期望值，逐轮测量和校验，单独收集分段计时和峰值内存，再生成离线 HTML。编译或校验失败会中止。无需安装第三方包，复现不需要调用 AI 服务。

## 单独运行

```sh
make -j4
make test
./build/v4 data/hko2024.csv
python3 scripts/generate.py --rows 1000000 --stations 1000 --seed 42 --output data/measurements.csv
./build/v4 data/measurements.csv > build/result.csv
python3 scripts/reference.py data/measurements.csv build/reference.csv
cmp build/result.csv build/reference.csv
```

输入为无表头、无引号的双列 CSV，每行 `站名,气温`。站名按字节处理，可用 UTF-8，不能包含逗号、双引号、回车、换行、NUL，不能为空。温度格式为 `-?[0-9]{1,2}[.][0-9]`，范围 −99.9 至 99.9 ℃。支持 LF、CRLF 及末行无换行；最多十亿行。空文件输出表头。输入不符合格式时程序在标准错误报告行号并以非零状态退出。通用带引号 CSV 需要预处理。

示例输入

```csv
上海,21.2
北京,-0.1
北京,-0.2
```

按站名字节升序输出。均值保留一位小数，恰好半格时远离零舍入。最后一列为温度总和乘 10 的整数，便于比对。

```csv
station,min,mean,max,count,sum_tenths
上海,21.2,21.2,21.2,1,212
北京,-0.2,-0.2,-0.1,2,-3
```

## 代码与实验

所有版本在 `src/main.cpp` 中共用输入、排序、输出与校验逻辑。Makefile 通过编译期参数选择版本，省去运行时版本分支。

| 程序 | STAGE | 参数 | 主要差异 |
|---|---|---|---|
| build/v0 | 1 | -O0 | stringstream、stod、浮点补偿求和、标准哈希表 |
| build/v1 | 1 | -O3 | 与 V0 同源 |
| build/v2 | 2 | -O3 | string_view 引用行内字段，行尾 strtod |
| build/v3 | 3 | -O3 | 手写十分之一度定点解析，64 位整数累加 |
| build/v4 | 4 | -O3 | 开放寻址、线性探测、按负载扩容，槽位持有键 |
| build/o1、build/o2 | 1 | -O1、-O2 | 仅用于编译级别对照 |

- `tests/test.py` 对每个版本做 30 项测试，含全部 1,999 个一位小数取值、正负半值舍入、长键、重复键、多次扩容、无效格式等。
- `scripts/generate.py` 生成确定性观测数据。正式实验使用均匀合成输入，原始大文件由脚本重建，不打进轻量压缩包。输入保存在 `build/full/{small,base,large,few,many}.csv`，参数和 SHA-256 见 `results/full/manifest.csv`。要逐字节重建建议使用记录中的 Python 版本。
- `scripts/reference.py` 是合法输入的独立 Python 对照，采用 csv.reader 和 Decimal。生成器另从原始整数直接累加预期值，两者共享整数舍入输出逻辑。
- `scripts/bench.py` 对同组输入每版预热一次，再按固定种子随机排列测量。计时包含进程启动、文件读取、聚合、排序和落盘至系统缓冲区。输出哈希比较与数据生成在计时之外。主对比为 V4 对 V1，避免混入 -O0 的影响。分段插桩单独运行。
- `scripts/memory.py` 用 wait4 采集独立进程的峰值 RSS，每组 3 次，输出重定向至空设备。Linux 与 macOS 的 RSS 单位分别换算，实测环境为 macOS。
- `scripts/report.py` 从 CSV 重新计算中位数并校验结果，运行 `python3 scripts/report.py full` 可单独重建报告。

## 结果目录

| 文件 | 内容 |
|---|---|
| report.html | 研究问题、方法、图表、分析、限制与复现说明 |
| environment.json、tests.txt | 软件环境、编译命令、源码校验值与测试记录 |
| manifest.csv、*_expected.csv | 输入参数、原始输入哈希、期望输出及哈希 |
| raw.csv | 逐轮顺序、墙钟时间、用户态与内核态 CPU 时间、吞吐量、结果哈希 |
| summary.csv | 各组中位数、均值、样本标准差、吞吐量与加速比。few 和 many 以 V3 为基准，其余以 V1 为基准 |
| profile.csv、memory.csv | 插桩读行、字段解析、聚合更新耗时，以及独立内存和缺页测量 |

## 来源与说明

气象小样本 `data/hko2024.csv` 取自[香港天文台 2024 年气象观测摘要表 2a](https://www.hko.gov.hk/en/wxinfo/pastwx/2024/ywx2024.htm)，按 1 至 12 月取平均气温列，供真实数据正确性测试。对 12 个数按月等权，不能据此推导按日加权的年均值。大规模合成输入不代表该站的实测历史。

本项目借鉴课程 L8 第 48–49 页的测量、分析、优化和验证方法，使用 Codex 辅助代码、测试和报告整理。编译和基准运行均在本地执行。实验未使用运行时推理、形式化求解器或硬件计数器。
