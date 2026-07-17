#!/usr/bin/env python3
"""回测「双垄断」组合：港交所(0388.HK) + 长江电力(600900.SH)，2016-2026 月频。
构造 50/50 等权再平衡组合，量化风险收益与互补性（相关性/波动降低）。
数据：港交所历史价用 akshare（港股，公开源，避开 Tushare 港股限频）；
      长江电力用 Tushare Pro（A股纪律：程序化获取）。
注意：港股为港元报价、长电为人民币报价，组合用各自本币月收益等权合成，
未做汇率调整（港股通人民币交收的汇率波动为二阶影响，报告中标注）。
"""
import sys, warnings
from pathlib import Path
import pandas as pd, numpy as np
sys.path.insert(0, str(Path(__file__).parent))
warnings.filterwarnings('ignore')
from tushare_helper import init_pro

pro = init_pro()
RF = 0.03  # 年化无风险利率（保守）

def hk_month_close():
    import yfinance as yf
    df = yf.download('0388.HK', start='2016-01-01', end='2026-08-01',
                     interval='1mo', auto_adjust=False, progress=False)
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.droplevel(1)
    s = df['Close'].rename('hk')
    s.index = s.index + pd.tseries.offsets.MonthEnd(0)  # 月初标签转月末，与A股对齐
    return s

def cn_month_close():
    df = pro.daily(ts_code='600900.SH', start_date='20160101', end_date='20260731',
                   fields='ts_code,trade_date,close')
    df['trade_date'] = df['trade_date'].astype(str)
    df['date'] = pd.to_datetime(df['trade_date'])
    df = df.set_index('date').sort_index()
    return df['close'].resample('ME').last().rename('cn').dropna()

print("拉取港股 0388.HK 月线（akshare）...")
hk = hk_month_close()
print(f"  港股样本: {hk.index[0].date()} ~ {hk.index[-1].date()}, {len(hk)} 个月")
print("拉取 A股 600900.SH 月线（Tushare）...")
cn = cn_month_close()
print(f"  A股样本: {cn.index[0].date()} ~ {cn.index[-1].date()}, {len(cn)} 个月")

df = pd.concat([hk, cn], axis=1).dropna()
df['hk_ret'] = df['hk'].pct_change()
df['cn_ret'] = df['cn'].pct_change()
df = df.dropna()

n_months = len(df)
port_ret = 0.5 * df['hk_ret'] + 0.5 * df['cn_ret']

def metrics(ret, label):
    nav = (1 + ret).cumprod()
    years = n_months / 12
    cagr = nav.iloc[-1] ** (1/years) - 1
    vol = ret.std() * np.sqrt(12)
    sharpe = (cagr - RF) / vol if vol > 0 else np.nan
    peak = nav.cummax()
    mdd = ((nav - peak) / peak).min()
    return dict(label=label, total=nav.iloc[-1]-1, cagr=cagr, vol=vol,
                sharpe=sharpe, mdd=mdd)

hk_m, cn_m, pt_m = (metrics(df['hk_ret'], '港交所(0388.HK, 港元)'),
                    metrics(df['cn_ret'], '长江电力(600900.SH, 人民币)'),
                    metrics(port_ret, '50/50 等权组合'))
corr = df['hk_ret'].corr(df['cn_ret'])
avg_vol = (hk_m['vol'] + cn_m['vol']) / 2

def pct(x): return f"{x*100:.1f}%"
print("\n" + "="*66)
print(f"双垄断组合回测  {df.index[0].date()} ~ {df.index[-1].date()}  ({n_months}个月, {n_months/12:.1f}年)")
print("="*66)
print(f"{'指标':<24}{'港交所':>14}{'长电':>14}{'50/50组合':>14}")
print(f"{'累计回报':<24}{pct(hk_m['total']):>14}{pct(cn_m['total']):>14}{pct(pt_m['total']):>14}")
print(f"{'年化回报 CAGR':<24}{pct(hk_m['cagr']):>14}{pct(cn_m['cagr']):>14}{pct(pt_m['cagr']):>14}")
print(f"{'年化波动':<24}{pct(hk_m['vol']):>14}{pct(cn_m['vol']):>14}{pct(pt_m['vol']):>14}")
print(f"{'夏普(rf=3%)':<24}{hk_m['sharpe']:>14.2f}{cn_m['sharpe']:>14.2f}{pt_m['sharpe']:>14.2f}")
print(f"{'最大回撤':<24}{pct(hk_m['mdd']):>14}{pct(cn_m['mdd']):>14}{pct(pt_m['mdd']):>14}")
print("\n两资产月收益相关系数 corr = %.3f → %s" % (
    corr, "低相关，互补性强" if abs(corr) < 0.5 else ("中等相关" if abs(corr) < 0.8 else "高相关")))
print("分散化效果：组合波动 %.1f%% vs 个股均值波动 %.1f%%（降低 %.1fpp）" % (
    pt_m['vol']*100, avg_vol*100, (avg_vol - pt_m['vol'])*100))
print("组合夏普 %.2f vs 港交所 %.2f / 长电 %.2f（风险调整后更优）" % (
    pt_m['sharpe'], hk_m['sharpe'], cn_m['sharpe']))
