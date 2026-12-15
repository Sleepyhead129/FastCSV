"""Produce a self-contained HTML report from measured data, with no dependencies."""
import csv
from html import escape
import json
from pathlib import Path
from statistics import median
import sys

folder = Path(__file__).resolve().parents[1] / 'results' / sys.argv[1]


def read(name):
    with (folder / (name+'.csv')).open() as f:
        return list(csv.DictReader(f))


env = json.loads((folder/'environment.json').read_text())
summary = {(r['case'],r['version']): r for r in read('summary')}
manifest = {r['case']:r for r in read('manifest')}
raw, profiles, memory = map(read, ('raw','profile','memory'))
for key, record in summary.items():
    case, ver = key
    batch = [r for r in raw if (r['case'],r['version']) == key]
    if len(batch) != env['repeats'] or any(r['output_sha256'] != manifest[case]['expected_sha256'] for r in batch):
        raise RuntimeError(f'Incomplete or invalid data for {key}')
    if median(float(r['seconds']) for r in batch) != float(record['median_s']):
        raise RuntimeError(f'Bad median for {key}')


def metric(c,v,k='median_s'):
    return float(summary[c,v][k])


def mid(table,c,v,k):
    return median(float(r[k]) for r in table if r['case']==c and r['version']==v)


def rss(c,v):
    return mid(memory,c,v,'peak_MiB')


def rows(c):
    return f"{int(manifest[c]['rows']):,}"


def table(header,body):
    return ('<table><thead><tr>' + ''.join(f'<th>{x}</th>' for x in header.split('|')) +
            '</tr></thead><tbody>' + ''.join('<tr>'+''.join(f'<td>{x}</td>' for x in line) +
            '</tr>' for line in body) + '</tbody></table>')


def bar(label,value,maximum):
    return f'<div class="bar"><b>{label}</b><div><i style="width:{value/maximum*100:.3f}%"></i></div><strong>{value:,.1f}</strong></div>'


vs = ['v0','v1','v2','v3','v4']
labels = ['V0 · 朴素','V1 · 编译','V2 · 字段视图','V3 · 定点','V4 · 探测表']
times = [metric('large',v) for v in vs]
speeds = [metric('large',v,'MB_s') for v in vs]
chart = ''.join(bar(l,x,max(speeds)) for l,x in zip(labels,speeds))
results = table('版本|中位数 ms|标准差 ms|相对前版|相对 V1|百万行/s',
    [(v.upper(),f'{times[i]*1000:,.2f}',f"{metric('large',v,'stdev_s')*1000:.2f}",
      '—' if not i else f'{times[i-1]/times[i]:.2f}×',f'{times[1]/times[i]:.2f}×',
      f"{metric('large',v,'rows_s')/1e6:.2f}") for i,v in enumerate(vs)])
scale = table('行数|V0|V1|V2|V3|V4',[(rows(c),*[f'{metric(c,v)*1000:,.2f}' for v in vs])
                                  for c in ('small','base','large')])
comp = table('实现|中位数 ms|吞吐 MB/s',[(label,f"{metric('base',v)*1000:.2f}",
                 f"{metric('base',v,'MB_s'):.1f}") for v,label in
                 zip(['v0','o1','o2','v1','v4','python'],['-O0','-O1','-O2','-O3','V4 -O3','Python csv + Decimal'])])
fields = ['read_ns','parse_ns','update_ns']
def parts(v):
    return [mid(profiles,'base',v,f)/int(manifest['base']['rows']) for f in fields]
profile = table('版本|读取 ns/行|解析 ns/行|更新 ns/行',
    [(v.upper(),*[f'{n:.2f}' for n in parts(v)]) for v in vs[1:]])
cases = ['few','base','many']
keys = table('站点池|V3 ms|V4 ms|V3 / V4|V3 MiB|V4 MiB',
    [(f"{int(manifest[c]['station_pool']):,}", f"{metric(c,'v3')*1000:.2f}",
      f"{metric(c,'v4')*1000:.2f}", f"{metric(c,'v3')/metric(c,'v4'):.3f}×",
      f"{rss(c,'v3'):.2f}", f"{rss(c,'v4'):.2f}") for c in cases])
gain = max(range(2,5),key=lambda i:times[i-1]-times[i])
note = '快速验证版' if folder.name=='quick' else '完整实验'
tests = escape((folder/'tests.txt').read_text().strip())
style = """
*{box-sizing:border-box}body{margin:0;background:#eef3f5;color:#183146;font:16px/1.75 -apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif}
main{max-width:940px;margin:30px auto;background:white;padding:5% 6%;padding:min(6vw,60px);box-shadow:0 4px 24px #102b4010}
h1,h2,h3,b,strong{line-height:1.35}h1{font-size:clamp(25px,4vw,36px);margin:.45em 0}h2{margin-top:1.55em;border-top:1px solid #d5e0e3;padding-top:1em;font-size:22px}
small,a,h3{color:#00796e}small{font-weight:700;letter-spacing:1px}h3{font-size:17px}
.bar{display:grid;grid-template-columns:8em 1fr 4em;align-items:center;gap:.7em;margin:10px 0;font-size:.88em}
.bar div{background:#edf2f5}.bar i{background:#5a809a;height:18px;display:block}.bar:last-child i{background:#00796e}
.bar strong{text-align:right}aside{background:#eaf7f4;padding:16px 20px;border-left:4px solid #008873}
table{width:100%;font-variant-numeric:tabular-nums;border-collapse:collapse;font-size:.91em}
td,th{padding:7px 5px;text-align:right;border-bottom:1px solid #dfe8ea}th{background:#edf3f6}
td:first-child,th:first-child{text-align:left}p{margin:.85em 0}code{overflow-wrap:anywhere}li{margin:.5em 0}
@media(max-width:640px){body{font-size:14px}table{font-size:11px}td,th{padding:4px 2px}main{margin:0}}
@media print{body{font-size:10pt;background:white}main{box-shadow:none;margin:0;padding:0}h2,h3{break-after:avoid}table,figure,aside,li{break-inside:avoid}*{print-color-adjust:exact;-webkit-print-color-adjust:exact}}
"""
html = f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>单线程 CSV 气温聚合的性能优化</title><style>{style}</style><main>
<small>系统优化课程项目　 /　 FastCSV　 /　 {note}</small>
<h1>单线程 CSV 气温聚合的性能优化</h1>
<p>从逐行拆分到开放寻址哈希表 · C++20 · {escape(env['machine'])}</p>
<aside>在 {rows('large')} 行、1,000 个候选站点的输入上，V4 耗时 <b>{times[4]*1000:.2f} ms</b>，吞吐量 <b>{speeds[4]:.1f} MB/s</b>。
相对同样开启 -O3 的 V1 加速 <b>{times[1]/times[4]:.2f}×</b>，相对 -O0 的 V0 加速 {times[0]/times[4]:.2f}×。手写优化中，{labels[gain]} 这一步节省的时间最多。</aside>
<h2>01　任务与实验设计</h2>
<p>逐站汇总气温时，程序每行都要定位字段、解析数字、查找站点并更新统计值。研究目标是找出最值得优化的步骤，并测量数据结构改变带来的内存代价。输出按站名排序，包含最小值、均值、最大值、计数和十分之一度单位的总和。均值保留一位小数，正负半值均向远离零的方向舍入。</p>
<p>使用 Python 随机种子 {env['seed']}，等概率选择固定长度站名和 −50.0 至 50.0 ℃ 的一位小数温度。最大文件 {int(manifest['large']['bytes'])/1e6:.2f} MB。另取<a href="https://www.hko.gov.hk/en/wxinfo/pastwx/2024/ywx2024.htm">香港天文台 2024 年表 2a</a>的 12 个月平均气温做小样本校验，按月等权，其结果不用于推断真实性能。</p>
<p>{escape(env['system'])} {escape(env['release'])} · {escape(env['machine'])} · {env['logical_cpus']} 个逻辑 CPU · {escape(env['compiler'].splitlines()[0])} · Python {env['python'].split()[0]}。每个程序单线程运行，预热一次，之后每轮随机排列各版本，共 {env['repeats']} 轮。用单调时钟测量子进程启动至退出，含文件读取、排序与写出，不含生成和校验。没有清空系统文件缓存，也没有强制刷盘。</p>
<h2>02　每次修改解决什么问题</h2>
<ol><li><b>V0 与 V1</b>　两者都用 getline、stringstream、stod 和 unordered_map，采用补偿求和降低累积误差。编译参数从 -O0 改为 -O3，源码一致。</li>
<li><b>V2</b>　每行查找一次逗号，通过 string_view 引用字段，调用 strtod 读取行尾数字。只在遇到新站点时持久化键。读取行本身仍有缓冲区复制。</li>
<li><b>V3</b>　校验固定格式后，直接把数字字符组合成整数。64 位累加器在十亿行上界下最多累积 999 × 10⁹，足以精确表示。整数除法只在输出时执行。</li>
<li><b>V4</b>　沿用 V3 的哈希函数、解析和聚合逻辑，将标准表换为连续槽位。初始 64 槽，线性探测，哈希相等后仍比较键。预计占用超过 70% 时容量翻倍并重排。</li></ol>
<h2>03　端到端性能</h2>
<h3>图 1　{rows('large')} 行输入的吞吐量（MB/s，越高越好）</h3><section>{chart}</section>
<h3>表 1　同一输入的耗时与逐步加速比</h3>{results}
<p>编译优化带来 {times[0]/times[1]:.2f}× 加速。固定 -O3 后，V2 相比 V1 每次节省 {(times[1]-times[2])*1000:.2f} ms，V3 再节省 {(times[2]-times[3])*1000:.2f} ms。V4 与 V3 的耗时差为 {(times[3]-times[4])*1000:.2f} ms。表中标准差是样本标准差，加速比由中位数相除得到。</p>
<h3>表 2　站点池固定为 1,000 时的中位耗时（ms）</h3>{scale}
<p>小文件测量包含固定的进程启动和结果输出成本。大文件更能反映持续逐行处理的吞吐。</p>
<h2>04　瓶颈如何变化</h2>
<h3>表 3　{rows('base')} 行、1,000 个候选站点的分段计时</h3>{profile}
<p>以逐行插桩的 3 次中位数为准。V1 到 V2 的解析时间从 {parts('v1')[1]:.2f} 变为 {parts('v2')[1]:.2f} ns/行。V3 的解析时间为 {parts('v3')[1]:.2f} ns/行，此时读行和查表更新的开销值得关注。分段计时包含时钟调用开销，未计排序和输出，不能直接累加代替表 1 的耗时。</p>
<h3>表 4　固定 {rows('base')} 行，改变站点池大小</h3>{keys}
<p>10 万站点池下，V4 耗时为 V3 的 {metric('many','v4')/metric('many','v3'):.1%}，峰值常驻内存为 {rss('many','v4')/rss('many','v3'):.2f} 倍。开放寻址需要预留空槽，扩容时新旧数组短暂共存。内存受限时应同时比较 V3。RSS 由 wait4 独立采样 3 次取中位数。此处没有采集硬件缓存计数器，无法把耗时变化全部归因于缓存命中率。</p>
<h2>05　对照实现与验证</h2>
<h3>表 5　{rows('base')} 行的编译级别和 Python 对照</h3>{comp}
<p>前四行只改变编译优化级别。独立对照程序使用 Python 标准库 csv、Decimal 和字典，V4 的吞吐是它的 {metric('base','python')/metric('base','v4'):.2f} 倍。这一比较同时包含语言运行时、解析规则和进程启动的差异。实验只覆盖受限双列格式，无法推广到通用 CSV 引擎。</p>
<p>每组输入生成时直接从整数构造期望结果。全部 {len(raw)} 次正式运行均通过输出 SHA-256 校验。测试覆盖负数舍入、无尾换行、长站名、中文、扩容、错误输入和文件缺失。</p>
<aside><code>{tests}</code></aside>
<h2>06　复现与边界</h2>
<p>在项目根目录运行 <code>./run_all.sh{' --quick' if folder.name=='quick' else ''}</code>。同目录的 raw.csv、profile.csv、memory.csv、summary.csv、manifest.csv 和 environment.json 分别保存逐轮数据、分段耗时、峰值内存、汇总、输入校验值和环境。实验采用固定长度、均匀分布的合成站名；真实站名长度、热点分布和冷缓存会改变结果。</p>
<p>项目使用 Codex 辅助实现与实验整理。运行和验证无需模型服务，所有数值均由本地脚本从测量记录计算。</p>
</main></html>'''
(folder/'report.html').write_text(html,encoding='utf-8')
print(folder / 'report.html')
