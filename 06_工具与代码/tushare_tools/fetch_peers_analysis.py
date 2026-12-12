#!/usr/bin/env python3
"""批量拉取同行对比数据：基本面 + 历史估值分位。输出 cache/peer_analysis.json 并打印汇总。"""
import sys, json
import numpy as np
from pathlib import Path

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
from tushare_helper import init_pro, get_stock_basic_info, rate_limit_wait


def _to_native(v):
    if hasattr(v, 'item'):
        try:
            return v.item()
        except Exception:
            return v
    return v


PEERS = {
    '600989.SH': '宝丰能源',
    '600426.SH': '华鲁恒升',
    '000830.SZ': '鲁西化工',
    '601088.SH': '中国神华',
    '601898.SH': '中煤能源',
    '600188.SH': '兖矿能源',
}
YEARS = [2021, 2022, 2023, 2024, 2025]
INC_YEARS = [2023, 2024, 2025]


def main():
    pro = init_pro()
    out = {}
    for code, name in PEERS.items():
        print(f"\n=== {name} {code} ===")
        rate_limit_wait()
        b = get_stock_basic_info(pro, code) or {}
        # 财务指标
        fi = {}
        for y in YEARS:
            rate_limit_wait()
            try:
                df = pro.fina_indicator(ts_code=code, period=f"{y}1231",
                                        fields='ts_code,roe,roe_dt,debt_to_assets,grossprofit_margin,netprofit_margin,dividend,netprofit_yoy,ocf_to_revenue')
                if df is not None and not df.empty:
                    fi[str(y)] = {k: _to_native(v) for k, v in df.iloc[0].items()}
                    print(f"  {y}: ROE={fi[str(y)].get('roe')} 负债率={fi[str(y)].get('debt_to_assets')} 毛利率={fi[str(y)].get('grossprofit_margin')} 分红率={fi[str(y)].get('dividend')} 净利增速={fi[str(y)].get('netprofit_yoy')}")
            except Exception as e:
                print(f"  ⚠️ fina {y}: {e}")
        # 利润表
        inc = {}
        for y in INC_YEARS:
            rate_limit_wait()
            try:
                df = pro.income(ts_code=code, period=f"{y}1231",
                                fields='ts_code,total_revenue,n_income_attr_p')
                if df is not None and not df.empty:
                    r = df.iloc[0]
                    inc[str(y)] = {'rev': _to_native(r.get('total_revenue')),
                                   'np': _to_native(r.get('n_income_attr_p'))}
            except Exception as e:
                print(f"  ⚠️ income {y}: {e}")
        # 估值历史分位
        rate_limit_wait()
        val = {}
        try:
            df = pro.daily_basic(ts_code=code, start_date='20210101', end_date='20260728',
                                 fields='trade_date,pe_ttm,pb')
            df = df.dropna(subset=['pe_ttm', 'pb']).sort_values('trade_date')
            pe = df['pe_ttm']; pb = df['pb']
            val = {
                'pe_now': round(float(pe.iloc[-1]), 2),
                'pe_p25': round(float(np.percentile(pe, 25)), 2),
                'pe_med': round(float(np.percentile(pe, 50)), 2),
                'pe_pct': round(float((pe < pe.iloc[-1]).mean() * 100), 1),
                'pb_now': round(float(pb.iloc[-1]), 2),
                'pb_med': round(float(np.percentile(pb, 50)), 2),
                'pb_pct': round(float((pb < pb.iloc[-1]).mean() * 100), 1),
                'len': int(len(df)),
            }
            print(f"  估值: PE={val['pe_now']}(5y分位{val['pe_pct']}%) PB={val['pb_now']}(分位{val['pb_pct']}%)")
        except Exception as e:
            print(f"  ⚠️ daily_basic: {e}")

        out[code] = {
            'name': name,
            'basic': {k: b.get(k) for k in ['pe_ttm', 'pb', 'dv_ttm', 'total_mv', 'industry', 'area']},
            'fina': fi, 'income': inc, 'val': val,
        }

    out_dir = _PROJ / 'cache'
    out_dir.mkdir(parents=True, exist_ok=True)
    with open(out_dir / 'peer_analysis.json', 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=2, default=str)
    print(f"\n💾 已保存 cache/peer_analysis.json")


if __name__ == '__main__':
    main()
