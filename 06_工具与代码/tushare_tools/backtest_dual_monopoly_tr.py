"""双垄断组合：含股息再投资总回报 + 不同权重有效前沿
港交所(0388.HK) 用 yfinance 复权(总回报)；长电(600900.SH) 用 Tushare 后复权(hfq, 总回报)。
"""
import sys, warnings, time
from pathlib import Path
import pandas as pd, numpy as np

warnings.filterwarnings('ignore')
sys.path.insert(0, str(Path(__file__).parent))
from tushare_helper import init_pro

START, END = '20160101', '20260731'
RF = 0.03  # 年化无风险利率


def hk_tr_close():
    """港交所总回报（复权=股息再投资），yfinance auto_adjust=True。"""
    import yfinance as yf
    df = yf.download('0388.HK', start='2016-01-01', end='2026-08-01',
                     interval='1mo', auto_adjust=True, progress=False)
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.droplevel(1)
    s = df['Close'].rename('hk')
    s.index = s.index + pd.tseries.offsets.MonthEnd(0)
    return s


def cn_tr_close():
    """长电总回报（后复权 hfq = 含股息再投资）。
    注意：pro.daily(adj='hfq') 在本环境被静默忽略，必须用 adj_factor 手动复权。
    hfq_close = raw_close * adj_factor（Tushare 权威总回报口径）。"""
    pro = init_pro()
    raw = pro.daily(ts_code='600900.SH', start_date=START, end_date=END,
                    fields='ts_code,trade_date,close')
    af = pro.adj_factor(ts_code='600900.SH', start_date=START, end_date=END,
                        fields='ts_code,trade_date,adj_factor')
    m = raw.merge(af, on='trade_date')
    m['hfq'] = m['close'].astype(float) * m['adj_factor'].astype(float)
    m['date'] = pd.to_datetime(m['trade_date'])
    m = m.sort_values('date').set_index('date')
    s = m['hfq'].rename('cn')
    return s.resample('ME').last().dropna()


def metrics(series_ret, label):
    """由月度收益序列算指标。series_ret 为简单月收益。"""
    n = len(series_ret)
    cum = (1 + series_ret).prod()
    cagr = cum ** (12 / n) - 1
    vol = series_ret.std(ddof=1) * np.sqrt(12)
    sharpe = (cagr - RF) / vol if vol > 0 else np.nan
    # 最大回撤
    wealth = (1 + series_ret).cumprod()
    dd = wealth / wealth.cummax() - 1
    mdd = dd.min()
    return dict(资产=label, 月数=n, 累计回报=f"{cum-1:+.1%}",
                年化CAGR=f"{cagr:+.1%}", 年化波动=f"{vol:.1%}",
                夏普=f"{sharpe:.2f}", 最大回撤=f"{mdd:.1%}")


def main():
    print("拉取港交所总回报(复权)...")
    hk = hk_tr_close()
    print(f"  港交所: {hk.index[0].date()} ~ {hk.index[-1].date()}, {len(hk)} 点")
    print("拉取长电总回报(后复权 hfq)...")
    cn = cn_tr_close()
    print(f"  长电:   {cn.index[0].date()} ~ {cn.index[-1].date()}, {len(cn)} 点")

    df = pd.concat([hk, cn], axis=1).dropna()
    df.columns = ['港交所', '长电']
    print(f"\n合并后共同月末: {df.index[0].date()} ~ {df.index[-1].date()}, {len(df)} 月")

    # 月度简单收益
    ret = df.pct_change().dropna()
    corr = ret['港交所'].corr(ret['长电'])

    # 单体指标（总回报）
    rows = [metrics(ret['港交所'], '港交所(总回报)'),
            metrics(ret['长电'], '长电(总回报)')]

    # 不同权重扫描（长多/港少 → 港多/长少）
    weights = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
    combos = {}
    print("\n权重扫描（港交所权重 w / 长电 1-w）：")
    print(f"{'w_HK':>6} {'w_CN':>6} {'CAGR':>8} {'波动':>8} {'夏普':>6} {'最大回撤':>9}")
    best_sharpe, best_vol = None, None
    for w in weights:
        wc = 1 - w
        pre = w * ret['港交所'] + wc * ret['长电']
        m = metrics(pre, f'{int(w*100)}/{int(wc*100)}')
        combos[(w, wc)] = m
        print(f"{int(w*100):>5}% {int(wc*100):>5}% {m['年化CAGR']:>8} {m['年化波动']:>8} "
              f"{m['夏普']:>6} {m['最大回撤']:>9}")
        s = float(m['夏普']); v = float(m['年化波动'].rstrip('%'))
        if best_sharpe is None or s > best_sharpe[0]:
            best_sharpe = (s, w, wc)
        if best_vol is None or v < best_vol[0]:
            best_vol = (v, w, wc)

    print(f"\n两资产月收益相关系数 corr = {corr:.3f}")
    print(f"最高夏普组合: 港交所{best_sharpe[1]*100:.0f}% / 长电{best_sharpe[2]*100:.0f}%  (夏普 {best_sharpe[0]:.2f})")
    print(f"最低波动组合: 港交所{best_vol[1]*100:.0f}% / 长电{best_vol[2]*100:.0f}%  (波动 {best_vol[0]:.1f}%)")

    # 重点权重明细
    print("\n── 重点权重组合（含股息再投资总回报）──")
    for (w, wc) in [(0.3, 0.7), (0.4, 0.6), (0.5, 0.5), (0.6, 0.4)]:
        print(combos[(w, wc)])

    # 保存结果 JSON 供报告使用
    out = {
        'period': f"{df.index[0].date()} ~ {df.index[-1].date()}",
        'months': len(ret),
        'corr': round(float(corr), 4),
        'single': {r['资产']: r for r in rows},
        'combos': {f"{int(w*100)}/{int((1-w)*100)}": combos[(w,1-w)] for w in weights},
        'best_sharpe': {'w_hk': best_sharpe[1], 'w_cn': best_sharpe[2], 'sharpe': best_sharpe[0]},
        'best_vol': {'w_hk': best_vol[1], 'w_cn': best_vol[2], 'vol': best_vol[0]},
    }
    import json
    Path('backtest_tr_result.json').write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
    print("\n已写出 backtest_tr_result.json")


if __name__ == '__main__':
    main()
