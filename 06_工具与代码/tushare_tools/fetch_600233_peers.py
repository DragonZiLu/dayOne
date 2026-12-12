#!/usr/bin/env python3
"""快递同业 2026Q3 / 2025 财务对比（圆通/顺丰/韵达/申通/德邦）。"""
import sys
import json
from pathlib import Path
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from tushare_helper import init_pro, rate_limit_wait  # noqa: E402

PEERS = {
    '600233.SH': '圆通速递',
    '002352.SZ': '顺丰控股',
    '002120.SZ': '韵达股份',
    '002468.SZ': '申通快递',
    '603056.SH': '德邦股份',
}
INC = ('ts_code,end_date,total_revenue,revenue,oper_cost,operate_profit,'
       'n_income_attr_p,total_profit')
CF = 'ts_code,end_date,n_cashflow_act,c_pay_acq_const_fiolta'
PERIODS = ['20260930', '20250930', '20251231', '20241231']


def main():
    pro = init_pro()
    rows = []
    for code, name in PEERS.items():
        for per in PERIODS:
            rate_limit_wait()
            try:
                inc = pro.query('income', ts_code=code, period=per, fields=INC)
                cf = pro.query('cashflow', ts_code=code, period=per, fields=CF)
                if inc is None or inc.empty:
                    continue
                i = inc.sort_values('end_date').iloc[0]
                rev = float(i['revenue'] or 0)
                cost = float(i['oper_cost'] or 0)
                ni = float(i['n_income_attr_p'] or 0)
                ocf = float(cf.iloc[0]['n_cashflow_act'] or 0) if cf is not None and not cf.empty else 0
                cap = float(cf.iloc[0]['c_pay_acq_const_fiolta'] or 0) if cf is not None and not cf.empty else 0
                rows.append({
                    '公司': name, '代码': code, '期间': per,
                    '营收亿': round(rev / 1e8, 1),
                    '毛利率%': round((rev - cost) / rev * 100, 2) if rev else None,
                    '营业利润率%': round(float(i['operate_profit'] or 0) / rev * 100, 2) if rev else None,
                    '归母净利亿': round(ni / 1e8, 2),
                    '净利率%': round(ni / rev * 100, 2) if rev else None,
                    '经营现金流亿': round(ocf / 1e8, 2),
                    '资本开支亿': round(cap / 1e8, 2),
                    'FCF亿': round((ocf - cap) / 1e8, 2),
                })
            except Exception as e:
                print(f'warn {code} {per}: {e}')
    df = pd.DataFrame(rows)
    print(df.to_string(index=False))
    out = Path(__file__).parent / 'output' / '600233_peers_fin.csv'
    out.parent.mkdir(exist_ok=True)
    df.to_csv(out, index=False, encoding='utf-8-sig')
    print(f'\nsaved {out}')
    # 同比
    print('\n=== 2026Q3 累计同比（vs 2025Q3）===')
    for code, name in PEERS.items():
        a = df[(df['代码'] == code) & (df['期间'] == '20260930')]
        b = df[(df['代码'] == code) & (df['期间'] == '20250930')]
        if a.empty or b.empty:
            continue
        a, b = a.iloc[0], b.iloc[0]
        print(f"{name}: 营收 {b['营收亿']:.0f}→{a['营收亿']:.0f}亿 ({a['营收亿']/b['营收亿']*100-100:+.1f}%) | "
              f"归母 {b['归母净利亿']:.2f}→{a['归母净利亿']:.2f}亿 ({a['归母净利亿']/b['归母净利亿']*100-100:+.1f}%) | "
              f"净利率 {b['净利率%']:.2f}%→{a['净利率%']:.2f}% | 毛利率 {b['毛利率%']:.2f}%→{a['毛利率%']:.2f}%")


if __name__ == '__main__':
    main()
