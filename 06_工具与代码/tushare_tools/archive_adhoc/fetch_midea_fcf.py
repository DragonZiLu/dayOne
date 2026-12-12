#!/usr/bin/env python3
"""美的集团(000333.SZ) FCF 质量分析 - A股路径（AkShare数据源）
按 FCF 质量模板 V2.0+ 框架：EV双口径/全样本分位/多年均值/CAGR/四象限/畸变检测
"""
import sys, json, math, statistics as st
from pathlib import Path
import akshare as ak
import pandas as pd
sys.path.insert(0, str(Path("/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools")))
from tushare_helper import init_pro

pro = init_pro()
NAME = "美的集团"
TS_CODE = "000333.SZ"
TS = "000333"
CACHE = Path("/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools/cache")
CACHE.mkdir(exist_ok=True)

print("=" * 70)
print(f"美的集团 (000333.SZ) FCF 质量分析  ·  V2.0+ A股路径")
print("=" * 70)

# ---- 1. 基础信息 & 估值（Tushare）----
print("\n【1】基础信息 & 估值")
basic = pro.daily_basic(ts_code=TS_CODE, start_date='20260701', end_date='20260801',
                        fields='ts_code,trade_date,close,total_mv,pb,pe_ttm,dv_ttm,turnover_rate_f')
if basic is None or basic.empty:
    basic = pro.daily_basic(ts_code=TS_CODE, start_date='20260601', end_date='20260701',
                            fields='ts_code,trade_date,close,total_mv,pb,pe_ttm,dv_ttm,turnover_rate_f')
r = basic.sort_values('trade_date').iloc[-1]
close = float(r['close'])
mktcap_yi = float(r['total_mv']) / 10000   # 万元→亿元
pe = r['pe_ttm']
pb = r['pb']
dv = r['dv_ttm']
shares_yi = mktcap_yi / close
print(f"  日期:        {r['trade_date']}")
print(f"  收盘价:      {close:.2f} 元")
print(f"  总市值:      {mktcap_yi:.1f} 亿元")
print(f"  PE(TTM):     {pe}")
print(f"  PB:          {pb}")
print(f"  股息率:      {dv}%")
print(f"  总股本(反推): {shares_yi:.2f} 亿股")

# ---- 2. 财务摘要（多年核心指标）----
print("\n【2】财务摘要 2021-2025（AkShare 摘要接口）")
abstract = ak.stock_financial_abstract(symbol=TS)
# 列是日期，取年报
yrs = ['20251231','20241231','20231231','20221231','20211231']
def get_val(indicator, date_col):
    row = abstract[(abstract['指标']==indicator)]
    if row.empty: return None
    if date_col not in row.columns: return None
    v = row.iloc[0][date_col]
    return float(v) if pd.notna(v) else None

# 取关键字段
inc_map = {'归母净利润':'np','营业总收入':'rev','净利润_全部':'np_all','扣非净利润':'np_deduct',
           '经营现金流量净额':'ocf','股东权益合计(净资产)':'eq','净资产收益率(ROE)':'roe',
           '毛利率':'gpm','销售净利率':'npm','资产负债率':'debt_ratio'}
summary = {}
for yr in yrs:
    d = {}
    for ind, key in inc_map.items():
        v = get_val(ind, yr)
        d[key] = v
    summary[yr[:4]] = d

print(f"{'年份':<6}{'营收(亿)':>10}{'净利(亿)':>10}{'净利率%':>9}{'OCF(亿)':>10}{'ROE%':>8}{'权益(亿)':>10}")
for yr in sorted(summary.keys()):
    s = summary[yr]
    rev = s['rev']/1e8 if s['rev'] else None
    np_ = s['np']/1e8 if s['np'] else None
    npm = s['npm']
    ocf = s['ocf']/1e8 if s['ocf'] else None
    roe = s['roe']
    eq = s['eq']/1e8 if s['eq'] else None
    print(f"{yr:<6}{rev:>10.1f}{np_:>10.1f}{npm:>9.1f}{ocf:>10.1f}{roe:>8.1f}{eq:>10.1f}")

# ---- 3. 现金流量表（AkShare 新浪接口）----
print("\n【3】现金流量表明细 2021-2025")
cf = ak.stock_financial_report_sina(stock=TS, symbol='现金流量表')
cf = cf[cf['报告日'].astype(str).str.endswith('1231')].sort_values('报告日')
# 取近5年
cf5 = cf[cf['报告日'].astype(str) >= '20211231'].head(5)

cf_dict = {}
print(f"{'年份':<8}{'OCF(亿)':>10}{'CAPEX(亿)':>11}{'FCF(亿)':>10}")
for _, r in cf5.iterrows():
    yr = str(r['报告日'])[:4]
    ocf = float(r['经营活动产生的现金流量净额'])/1e8 if pd.notna(r['经营活动产生的现金流量净额']) else None
    capex = float(r['购建固定资产、无形资产和其他长期资产所支付的现金'])/1e8 if pd.notna(r['购建固定资产、无形资产和其他长期资产所支付的现金']) else None
    fcf = ocf - capex if ocf is not None and capex is not None else None
    cf_dict[yr] = {'ocf':ocf,'capex':capex,'fcf':fcf}
    print(f"{yr:<8}{ocf:>10.1f}{capex:>11.1f}{fcf:>10.1f}")

# ---- 4. 资产负债表 ----
print("\n【4】资产负债表关键项 2021-2025")
bs = ak.stock_financial_report_sina(stock=TS, symbol='资产负债表')
bs = bs[bs['报告日'].astype(str).str.endswith('1231')].sort_values('报告日')
bs5 = bs[bs['报告日'].astype(str) >= '20211231'].head(5)

bs_dict = {}
print(f"{'年份':<8}{'货币资金(亿)':>14}{'短贷(亿)':>10}{'长贷(亿)':>10}{'债(亿)':>8}{'租赁(亿)':>10}{'1年内到期(亿)':>14}{'少数股东(亿)':>14}{'归母权益(亿)':>14}")
for _, r in bs5.iterrows():
    yr = str(r['报告日'])[:4]
    cash = float(r['货币资金'])/1e8 if pd.notna(r['货币资金']) else 0
    # 交易性金融资产（短期理财）作为补充现金
    short_inv = float(r.get('交易性金融资产', 0) or 0)/1e8 if pd.notna(r.get('交易性金融资产', 0)) else 0
    short_loan = float(r['短期借款'])/1e8 if pd.notna(r['短期借款']) else 0
    long_loan = float(r['长期借款'])/1e8 if pd.notna(r['长期借款']) else 0
    bonds = float(r['应付债券'])/1e8 if pd.notna(r['应付债券']) else 0
    lease = float(r['租赁负债'])/1e8 if pd.notna(r['租赁负债']) else 0
    ncl_1y = float(r['一年内到期的非流动负债'])/1e8 if pd.notna(r['一年内到期的非流动负债']) else 0
    ib_debt = short_loan + long_loan + bonds + lease + ncl_1y
    mi = float(r['少数股东权益'])/1e8 if pd.notna(r['少数股东权益']) else 0
    eq = float(r['归属于母公司股东权益合计'])/1e8 if pd.notna(r['归属于母公司股东权益合计']) else 0
    bs_dict[yr] = {'cash':cash,'short_inv':short_inv,'ib_debt':ib_debt,'mi':mi,'eq':eq}
    print(f"{yr:<8}{cash:>14.1f}{short_loan:>10.1f}{long_loan:>10.1f}{bonds:>8.1f}{lease:>10.1f}{ncl_1y:>14.1f}{mi:>14.1f}{eq:>14.1f}")

# ---- 5. 2025 核心指标 ----
print("\n【5】FCF 质量核心指标（2025年报）")
last = '2025'
cf25 = cf_dict.get(last, {})
bs25 = bs_dict.get(last, {})
s25 = summary.get(last, {})

fcf = cf25.get('fcf')
ocf = cf25.get('ocf')
capex = cf25.get('capex')
np_ = s25.get('np')/1e8 if s25.get('np') else None
rev = s25.get('rev')/1e8 if s25.get('rev') else None
cash = bs25.get('cash', 0)
short_inv = bs25.get('short_inv', 0)
ib_debt = bs25.get('ib_debt', 0)
mi = bs25.get('mi', 0)
eq = bs25.get('eq', 0)

mktcap = mktcap_yi
# EV 主口径：市值 + 有息负债 + 少数股东 - 现金类
cash_class = cash + short_inv   # 现金 + 交易性金融资产（短投/理财）
ev_main = mktcap + ib_debt + mi - cash_class
net_cash = cash_class - ib_debt
fcf_yield_main = fcf/ev_main*100 if fcf and ev_main>0 else None
fcf_np = fcf/np_*100 if fcf and np_ and np_>0 else None
ocf_np = ocf/np_*100 if ocf and np_ and np_>0 else None
npm = s25.get('npm')
roe_end = s25.get('roe')
# 平均权益 ROE
eq_prev = bs_dict.get('2024',{}).get('eq',0)
roe_avg = np_/((eq+eq_prev)/2)*100 if np_ and (eq+eq_prev)>0 else None
net_cash_mcap = net_cash/mktcap*100 if mktcap>0 else None
op_ev = mktcap - net_cash if net_cash>0 else mktcap + ib_debt + mi - cash_class
op_fcf_yield = fcf/op_ev*100 if fcf and op_ev>0 else None
op_roe = np_/(eq - max(net_cash,0))*100 if np_ and (eq-net_cash)>0 else None

print(f"  营业收入:      {rev:>8.1f} 亿")
print(f"  归母净利润:    {np_:>8.1f} 亿")
print(f"  OCF:           {ocf:>8.1f} 亿")
print(f"  CAPEX:         {capex:>8.1f} 亿")
print(f"  FCF:           {fcf:>8.1f} 亿")
print(f"  货币资金:      {cash:>8.1f} 亿")
print(f"  交易性金融资产: {short_inv:>8.1f} 亿  (短投/理财)")
print(f"  有息负债:      {ib_debt:>8.1f} 亿")
print(f"  少数股东:      {mi:>8.1f} 亿")
print(f"  归母权益:      {eq:>8.1f} 亿")
print(f"  市值:          {mktcap:>8.1f} 亿")
print(f"  EV(主):        {ev_main:>8.1f} 亿   (市值+有息负债+少数股东-现金类)")
print(f"  净现金:        {net_cash:>8.1f} 亿   (净现金/市值 = {net_cash_mcap:.1f}%)")
print(f"  ---")
print(f"  FCF Yield(主): {fcf_yield_main:.2f}%" if fcf_yield_main else "  FCF Yield(主): N/A")
print(f"  FCF/净利:      {fcf_np:.1f}%" if fcf_np else "  FCF/净利: N/A")
print(f"  OCF/净利:      {ocf_np:.1f}%" if ocf_np else "  OCF/净利: N/A")
print(f"  净利率:        {npm:.1f}%")
print(f"  ROE(期末):     {roe_end:.1f}%")
print(f"  ROE(平均):     {roe_avg:.1f}%")
print(f"  经营性EV:      {op_ev:.1f} 亿")
print(f"  经营性FCF Yield: {op_fcf_yield:.1f}%" if op_fcf_yield else "  经营性FCF Yield: N/A")
print(f"  经营性ROE:     {op_roe:.1f}%" if op_roe else "  经营性ROE: N/A")

# ---- 6. 多年均值 & CAGR ----
print("\n【6】多年均值 & CAGR")
fcf_series = [cf_dict.get(str(y),{}).get('fcf') for y in range(2021,2026)]
fcf_valid = [x for x in fcf_series if x is not None]
fcf_3y_avg = st.mean(fcf_valid[-3:]) if len(fcf_valid)>=3 else None
fcf_5y_avg = st.mean(fcf_valid) if len(fcf_valid)>=5 else None
fcf_5y_min = min(fcf_valid) if len(fcf_valid)>=5 else None
print(f"  FCF 5年序列:    {fcf_valid}")
print(f"  FCF 3年均值:    {fcf_3y_avg:.1f} 亿" if fcf_3y_avg else "  FCF 3年均值: N/A")
print(f"  FCF 5年均值:    {fcf_5y_avg:.1f} 亿" if fcf_5y_avg else "  FCF 5年均值: N/A")
print(f"  FCF 5年最低:    {fcf_5y_min:.1f} 亿" if fcf_5y_min else "  FCF 5年最低: N/A")

# CAGR 3年（点对点）
if len(fcf_valid)>=4 and fcf_valid[-4]>0 and fcf_valid[-1]>0:
    cagr_3y = (fcf_valid[-1]/fcf_valid[-4])**(1/3)-1
    print(f"  FCF CAGR(3y, P2P): {cagr_3y*100:.1f}%")
else:
    cagr_3y = None
    print(f"  FCF CAGR(3y, P2P): N/A")

# 回归斜率（对数线性）
pts = [(i, math.log(v)) for i,v in enumerate(fcf_valid) if v>0]
if len(pts)>=4:
    n=len(pts); mx=sum(p[0] for p in pts)/n; my=sum(p[1] for p in pts)/n
    den=sum((p[0]-mx)**2 for p in pts)
    if den>0:
        b=sum((p[0]-mx)*(p[1]-my) for p in pts)/den
        cagr_ols = math.exp(b)-1
        print(f"  FCF CAGR(OLS):     {cagr_ols*100:.1f}%")

# YoY 波动
yoy = []
for a,b in zip(fcf_valid, fcf_valid[1:]):
    if a>0 and b>0: yoy.append(b/a-1)
if len(yoy)>=2:
    vol = st.stdev(yoy)
    print(f"  YoY 增速波动σ:    {vol*100:.1f}pp")
ups = sum(1 for a,b in zip(fcf_valid, fcf_valid[1:]) if b>a)
mono = ups/(len(fcf_valid)-1) if len(fcf_valid)>1 else 0
print(f"  单调性:           {mono*100:.0f}%")

# ---- 7. 连续 5 年 OCF >0 ----
ocf_series = [cf_dict.get(str(y),{}).get('ocf') for y in range(2021,2026)]
ocf_valid = [x for x in ocf_series if x is not None]
consec_ocf_pos = all(x>0 for x in ocf_valid) if len(ocf_valid)==5 else False
print(f"  连续5年OCF>0:    {'✅' if consec_ocf_pos else '❌'}")

# ---- 8. 股东回报 ----
print("\n【7】股东回报（2025）")
# 从现金流量表查"分配股利、利润或偿付利息支付的现金"
div_col = None
for c in cf5.columns:
    if '分配股利' in c or '偿付利息' in c:
        div_col = c; break
div_paid = None
if div_col:
    row2025 = cf5[cf5['报告日'].astype(str).str.startswith('2025')]
    if len(row2025):
        v = row2025.iloc[0][div_col]
        div_paid = float(v)/1e8 if pd.notna(v) else None
if div_paid:
    div_fcf = div_paid/fcf*100 if fcf else None
    print(f"  已付股息:      {div_paid:.1f} 亿")
    print(f"  分红/FCF:      {div_fcf:.1f}%" if div_fcf else "  分红/FCF: N/A")
    # 市场股息率
    print(f"  股息率(市值):  {div_paid/mktcap*100:.2f}%")
else:
    print(f"  已付股息:      N/A")

# ---- 9. 932368 对标 ----
print("\n【8】932368 全样本对标")
baskets_path = Path("/Users/luzilong/Work/weekly_harness/output/zz800_fcf_fixed_lenient/all_baskets_2015_2026.json")
if baskets_path.exists():
    b = json.load(open(baskets_path))
    # 选最新的非空篮子
    non_empty_keys = [k for k in sorted(b.keys()) if len(b[k]) > 0]
    latest_key = non_empty_keys[-1] if non_empty_keys else None
    if latest_key is None:
        print("  ⚠️ 无非空篮子可用")
    else:
        cur = b[latest_key]
    fcf_yields = sorted([x.get('fcf_yield',0) for x in cur])
    n = len(fcf_yields)
    median = st.median(fcf_yields)*100
    threshold = sorted([x.get('fcf_yield',0) for x in cur], reverse=True)[:50][-1]*100
    print(f"  最新篮子日期:   {latest_key}")
    print(f"  全样本股票数:    {n}")
    print(f"  全样本中位数:    {median:.2f}%")
    print(f"  入选阈值(top50最低): {threshold:.2f}%")
    if fcf_yield_main:
        rank = sum(1 for y in fcf_yields if y < fcf_yield_main/100)
        pct = rank/n*100
        diff = fcf_yield_main - threshold
        verdict = "✅可入选" if diff>0 else "❌未入选"
        print(f"  美的 FCF Yield: {fcf_yield_main:.2f}%")
        print(f"  分位:           P{pct:.0f}（{rank}/{n}）")
        print(f"  入选判定:       {verdict}（{('超' if diff>0 else '差')}{abs(diff):.2f}pp）")
    for it in cur:
        if '000333' in it.get('ts_code',''):
            print(f"  ✅ 美的已在932368篮子: FCF={it.get('fcf',0)/1e8:.1f}亿 weight={it.get('weight',0)*100:.2f}% fcf_yield={it.get('fcf_yield',0)*100:.2f}%")
            break

# ---- 10. 净现金畸变 ----
print("\n【9】净现金畸变检测")
if fcf_yield_main and net_cash_mcap:
    if fcf_yield_main >= 20 and net_cash_mcap >= 30:
        print(f"  ⚠️ 疑似净现金畸变（FCF Yield≥20% 且 净现金/市值≥30%）")
    else:
        print(f"  ✅ 无畸变（FCF Yield {fcf_yield_main:.1f}%，净现金/市值 {net_cash_mcap:.1f}%）")

# EV 负判断
if ev_main < 0:
    print(f"  ⚠️ EV 主口径为负：净现金 > 市值+有息负债+少数股东，FCF 框架失效")
# FCF/净利>120%
if fcf_np and fcf_np > 120:
    print(f"  ⚠️ FCF 远超净利（{fcf_np:.1f}%>120%）：需查净利基数/营运资本释放/折旧摊销")

# ---- 11. 四象限 ----
print("\n【10】四象限定位")
if fcf_yield_main and cagr_3y is not None:
    if fcf_yield_main>=8 and cagr_3y*100>=10:
        q="Ⅰ 复利机器"
    elif fcf_yield_main<8 and cagr_3y*100>=10:
        q="Ⅱ 成长溢价"
    elif fcf_yield_main>=8 and cagr_3y*100<10:
        q="Ⅲ 价值陷阱候选"
    else:
        q="Ⅳ 双低剔除"
    print(f"  象限: {q}（FCF Yield {fcf_yield_main:.1f}% × CAGR(3y) {cagr_3y*100:.1f}%）")

# ---- 12. 保存 JSON ----
out = {
    "name": NAME, "ts_code": f"{TS}.SZ", "report_date": last,
    "shares_yi": shares_yi, "price": close, "mktcap_yi": mktcap,
    "fcf_series_yi": {y: cf_dict.get(str(y),{}).get('fcf') for y in range(2021,2026)},
    "ocf_series_yi": {y: cf_dict.get(str(y),{}).get('ocf') for y in range(2021,2026)},
    "fcf_yi": fcf, "ocf_yi": ocf, "capex_yi": capex,
    "np_yi": np_, "rev_yi": rev,
    "cash_yi": cash, "short_inv_yi": short_inv, "ib_debt_yi": ib_debt,
    "minority_yi": mi, "equity_yi": eq,
    "ev_main_yi": ev_main, "net_cash_yi": net_cash, "net_cash_mcap_pct": net_cash_mcap,
    "fcf_yield_main_pct": fcf_yield_main,
    "fcf_to_netprofit_pct": fcf_np, "ocf_to_netprofit_pct": ocf_np,
    "npm_pct": npm, "roe_end_pct": roe_end, "roe_avg_pct": roe_avg,
    "op_ev_yi": op_ev, "op_fcf_yield_pct": op_fcf_yield, "op_roe_pct": op_roe,
    "fcf_3y_avg_yi": fcf_3y_avg, "fcf_5y_avg_yi": fcf_5y_avg, "fcf_5y_min_yi": fcf_5y_min,
    "fcf_cagr_3y_pct": cagr_3y*100 if cagr_3y else None,
    "consec_ocf_pos_5y": consec_ocf_pos,
    "div_paid_yi": div_paid,
}
json.dump(out, open(CACHE/f"fcf_quality_美的_000333.json", "w"), indent=2, ensure_ascii=False)
print(f"\n✅ JSON 已保存: {CACHE}/fcf_quality_美的_000333.json")
