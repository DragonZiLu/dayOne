#!/usr/bin/env python3
"""新能源制造板块：出口退税归零 + 电池消费税翻倍的 A 股影响测算。

政策（财政部公告）：
  - 出口退税：2026/4/1 电池 9%→6%；2027/1/1 起取消（归零）；光伏 2026/4/1 直接 9%→0
  - 消费税：2026/9/1 锂电 2%；2027/9/1 升至 4%；钠电/固态/燃料电池免征至 2028-12-31
  - 光伏消费税：2027/4/1 起 2%，2028/4/1 起 4%

测算口径（2027 年，税前→税后按 15% 高新税率）：
  出口退税冲击 = 境外收入 × 6%
  消费税冲击   = 营业收入 × 2%（2027 年仅 9-12 月生效 → ×4/12）
"""
import sys
import time
from pathlib import Path

import pandas as pd

_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
from tushare_helper import init_pro  # noqa: E402

OUT = _PROJ / 'output' / 'policy_2027'
OUT.mkdir(parents=True, exist_ok=True)

COMPANIES = [
    # (代码, 名称, 板块)
    ('300750.SZ', '宁德时代', '动力电池'),
    ('300014.SZ', '亿纬锂能', '动力/储能电池'),
    ('002074.SZ', '国轩高科', '动力电池'),
    ('300207.SZ', '欣旺达', '消费/动力电池'),
    ('688567.SH', '孚能科技', '动力电池'),
    ('300438.SZ', '鹏辉能源', '储能电池'),
    ('688063.SH', '派能科技', '储能电池'),
    ('300068.SZ', '南都电源', '储能电池'),
    ('002245.SZ', '蔚蓝锂芯', '消费电池'),
    ('688819.SH', '天能股份', '铅酸/锂电'),
    ('688772.SH', '珠海冠宇', '消费电池'),
    ('000049.SZ', '德赛电池', '消费电池'),
    ('300073.SZ', '当升科技', '正极材料'),
    ('300919.SZ', '中伟股份', '前驱体'),
    ('002812.SZ', '恩捷股份', '隔膜'),
    ('002709.SZ', '天赐材料', '电解液'),
    ('300037.SZ', '新宙邦', '电解液'),
    ('002460.SZ', '赣锋锂业', '锂资源'),
    ('300450.SZ', '先导智能', '锂电设备'),
    ('688006.SH', '杭可科技', '锂电设备'),
    ('601012.SH', '隆基绿能', '光伏组件'),
    ('600438.SH', '通威股份', '光伏硅料/电池'),
    ('002459.SZ', '晶澳科技', '光伏组件'),
    ('688599.SH', '天合光能', '光伏组件'),
    ('688223.SH', '晶科能源', '光伏组件'),
    ('300274.SZ', '阳光电源', '逆变器/储能'),
    ('002129.SZ', 'TCL中环', '光伏硅片'),
]


def main():
    pro = init_pro()
    rows = []

    for code, name, sector in COMPANIES:
        print(f'-- {code} {name}')
        rec = {'ts_code': code, 'name': name, 'sector': sector}
        time.sleep(0.35)

        # 最新估值
        try:
            db = pro.daily_basic(ts_code=code, start_date='20261101', end_date='20261113',
                                 fields='trade_date,close,pe_ttm,pb,ps_ttm,total_mv')
            if db is not None and not db.empty:
                db = db.sort_values('trade_date').iloc[-1]
                rec['pe_ttm'] = float(db['pe_ttm']) if pd.notna(db['pe_ttm']) else None
                rec['pb'] = float(db['pb']) if pd.notna(db['pb']) else None
                rec['total_mv_yi'] = float(db['total_mv']) / 1e4
        except Exception as e:
            print('   db err', e)

        # 2025 年报财务
        time.sleep(0.35)
        try:
            inc = pro.income(ts_code=code, period='20251231',
                             fields='ts_code,end_date,total_revenue,n_income_attr_p')
            if inc is not None and not inc.empty:
                inc = inc.drop_duplicates('end_date').iloc[0]
                rec['rev_yi'] = float(inc['total_revenue']) / 1e8
                rec['np_yi'] = float(inc['n_income_attr_p']) / 1e8
                rec['net_margin'] = rec['np_yi'] / rec['rev_yi'] * 100 if rec['rev_yi'] else None
        except Exception as e:
            print('   inc err', e)

        # 境外收入
        time.sleep(0.35)
        try:
            mb = pro.fina_mainbz(ts_code=code, period='20251231', type='D')
            if mb is not None and not mb.empty:
                ov = mb[mb['bz_item'].astype(str).str.contains('境外|海外|国外|外销', regex=True)]
                dm = mb[mb['bz_item'].astype(str).str.contains('境内|国内|内销', regex=True)]
                if not ov.empty:
                    rec['overseas_rev_yi'] = float(ov['bz_sales'].sum()) / 1e8
                if not dm.empty:
                    rec['domestic_rev_yi'] = float(dm['bz_sales'].sum()) / 1e8
                if rec.get('overseas_rev_yi') and rec.get('rev_yi'):
                    rec['overseas_pct'] = rec['overseas_rev_yi'] / rec['rev_yi'] * 100
        except Exception as e:
            print('   mainbz err', e)

        # 测算
        rev = rec.get('rev_yi')
        np_ = rec.get('np_yi')
        ovs = rec.get('overseas_rev_yi')
        if rev and np_ and np_ > 0:
            tax_adj = 0.85   # 15% 高新所得税
            rebate = (ovs * 0.06 * tax_adj) if ovs else 0      # 2027 全年退税率 6%→0
            excise = rev * 0.02 * (4 / 12) * tax_adj           # 2027 仅 9-12 月，2%→4%
            rec['rebate_hit_yi'] = rebate
            rec['excise_hit_yi'] = excise
            rec['rebate_pct_np'] = rebate / np_ * 100
            rec['excise_pct_np'] = excise / np_ * 100
            rec['total_pct_np'] = (rebate + excise) / np_ * 100
            rec['np_after_yi'] = np_ - rebate - excise
            rec['np_after_pct'] = (1 - (rebate + excise) / np_) * 100
        rows.append(rec)

    df = pd.DataFrame(rows)
    order = ['ts_code', 'name', 'sector', 'total_mv_yi', 'pe_ttm', 'rev_yi', 'np_yi', 'net_margin',
             'overseas_rev_yi', 'overseas_pct', 'rebate_hit_yi', 'excise_hit_yi',
             'rebate_pct_np', 'excise_pct_np', 'total_pct_np', 'np_after_yi', 'np_after_pct']
    df = df[[c for c in order if c in df.columns]]
    df.to_csv(OUT / 'policy_2027_impact.csv', index=False, encoding='utf-8-sig')

    pd.set_option('display.width', 250)
    pd.set_option('display.max_columns', 50)
    print('\n' + '=' * 130)
    show = df[['name', 'sector', 'rev_yi', 'np_yi', 'net_margin', 'overseas_pct',
               'rebate_pct_np', 'excise_pct_np', 'total_pct_np', 'np_after_pct', 'pe_ttm']].copy()
    for c in ['rev_yi', 'np_yi', 'net_margin', 'overseas_pct', 'rebate_pct_np',
              'excise_pct_np', 'total_pct_np', 'np_after_pct', 'pe_ttm']:
        show[c] = pd.to_numeric(show[c], errors='coerce').round(1)
    print(show.sort_values('total_pct_np', ascending=False).to_string(index=False))
    print('=' * 130)
    print(f'💾 {OUT / "policy_2027_impact.csv"}')


if __name__ == '__main__':
    main()
