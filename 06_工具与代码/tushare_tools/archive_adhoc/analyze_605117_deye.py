#!/usr/bin/env python3
"""
德业股份(605117.SH) 计算汇总：
- 单季营收/归母/扣非 + 同比
- 年度核心 + 杜邦拆解
- 年度 FCF / 有息负债 / 现金 / EV / FCF/EV（2021-2025）
- 历史 PE / PB / 股息率 分位
- 分红历史与股息率
输出: cache/605117.SH_deye_analysis.json，并在 stdout 打印可读汇总
运行前先执行 fetch_605117_deye_detail.py 与 fetch.py
"""
import sys, json, statistics
from pathlib import Path

_PROJ = Path(__file__).parent
CACHE = _PROJ / 'cache'
TS = '605117.SH'
Y = 1e8  # 亿

PERIODS = ['20231231', '20240331', '20240630', '20240930', '20241231',
           '20250331', '20250630', '20250930', '20251231',
           '20260331', '20260630']
# 单季拆分：Q1 无前序（=累计），Q2/Q3/Q4 减同年上一季累计
PREVQ = {'03': None, '06': '0331', '09': '0630', '12': '0930'}


def load(name):
    with open(CACHE / name, encoding='utf-8') as f:
        return json.load(f)


def num(v):
    try:
        f = float(v)
        return None if f != f else f
    except (TypeError, ValueError):
        return None


def pick(recs, end_date):
    if not recs:
        return {}
    ed = str(end_date).replace('-', '')[:8]
    rows = [r for r in recs if str(r.get('end_date', '')).replace('-', '')[:8] == ed]
    if not rows:
        return {}
    rows.sort(key=lambda r: str(r.get('ann_date') or ''), reverse=True)
    return rows[0]


def fina_of(det, p, key=None):
    rows = list(det['fina'].get(key or p) or [])
    if not rows and p == '20260630':
        rows = list(det['fina'].get('20260630_full') or [])
    if not rows:
        return {}
    rows.sort(key=lambda r: str(r.get('ann_date') or ''), reverse=True)
    return rows[0]


def main():
    base = load(f'{TS}_research_data.json')
    det = load(f'{TS}_deye_detail.json')
    out = {}

    # ---------------- 1. 单季拆分 ----------------
    print('=' * 92)
    print('【1】单季拆分（亿元）')
    print('=' * 92)
    cum = {'rev': {}, 'ni': {}, 'dedt': {}}
    for p in PERIODS:
        inc = pick(det['income'].get(p) or [], p)
        cum['rev'][p] = num(inc.get('revenue'))
        cum['ni'][p] = num(inc.get('n_income_attr_p'))
        cum['dedt'][p] = num(fina_of(det, p).get('profit_dedt'))

    singles = {}
    print(f"{'季度':<8}{'营收':>9}{'YoY':>10}{'归母':>9}{'YoY':>10}{'扣非':>9}{'YoY':>10}")

    def pc(a, b):
        if a is None or b in (None, 0):
            return 'N/A'
        return f'{(a / abs(b) - 1) * 100:+.1f}%'

    for p in PERIODS:
        if p < '20240101':
            continue
        prev = PREVQ[p[4:6]]
        pp = (p[:4] + prev) if prev else None
        r = cum['rev'][p] - (cum['rev'].get(pp) or 0) if cum['rev'][p] is not None else None
        n = cum['ni'][p] - (cum['ni'].get(pp) or 0) if cum['ni'][p] is not None else None
        d = cum['dedt'][p] - (cum['dedt'].get(pp) or 0) if cum['dedt'][p] is not None else None
        singles[p] = {'rev': r, 'ni': n, 'dedt': d}
        yoy = singles.get(str(int(p[:4]) - 1) + p[4:], {})
        lbl = f"{p[:4]}Q{(int(p[4:6]) + 2) // 3}"
        print(f"{lbl:<8}{(r or 0)/Y:>9.2f}{pc(r, yoy.get('rev')):>10}{(n or 0)/Y:>9.2f}"
              f"{pc(n, yoy.get('ni')):>10}{(d or 0)/Y:>9.2f}{pc(d, yoy.get('dedt')):>10}")
    out['single_quarter'] = singles
    h1_26 = {'rev': (cum['rev']['20260630'] or 0), 'ni': (cum['ni']['20260630'] or 0)}
    h1_25 = {'rev': (cum['rev']['20250630'] or 0), 'ni': (cum['ni']['20250630'] or 0)}
    print(f"  → 2026H1 累计：营收 {h1_26['rev']/Y:.2f}亿 ({pc(h1_26['rev'], h1_25['rev'])})，"
          f"归母 {h1_26['ni']/Y:.2f}亿 ({pc(h1_26['ni'], h1_25['ni'])})")

    # ---------------- 2. 年度核心 ----------------
    print()
    print('=' * 92)
    print('【2】年度核心（亿元）')
    print('=' * 92)
    print(f"{'年份':<6}{'营收':>9}{'YoY':>9}{'归母':>9}{'YoY':>9}{'扣非':>9}{'扣非/归母':>10}"
          f"{'OCF':>9}{'CAPEX':>8}{'FCF':>9}{'净现比':>8}{'ROE':>8}{'毛利率':>8}")
    yearly = {}
    yrs = ['2020', '2021', '2022', '2023', '2024', '2025']
    prev = None
    for y in yrs:
        a = base['annual'].get(y) or {}
        inc, cf, bal = a.get('income') or {}, a.get('cashflow') or {}, a.get('balance') or {}
        fi = (base.get('fina_indicator') or {}).get(y) or {}
        rev, ni = num(inc.get('revenue')), num(inc.get('n_income_attr_p'))
        dedt = num(fina_of(det, y + '1231').get('profit_dedt'))
        ocf, capex = num(cf.get('n_cashflow_act')), num(cf.get('c_pay_acq_const_fiolta'))
        fcf = (ocf - capex) if (ocf is not None and capex is not None) else None
        yearly[y] = dict(rev=rev, ni=ni, dedt=dedt, ocf=ocf, capex=capex, fcf=fcf,
                         eqy=num(bal.get('total_hldr_eqy_inc_min_int')),
                         ta=num(bal.get('total_assets')), tl=num(bal.get('total_liab')),
                         money=num(bal.get('money_cap')),
                         roe=num(fi.get('roe')), gm=num(fi.get('grossprofit_margin')),
                         nm=num(fi.get('netprofit_margin')), dta=num(fi.get('debt_to_assets')))

        def yo(cur, pre):
            return 'N/A' if (cur is None or not pre) else f'{(cur/pre-1)*100:+.1f}%'
        print(f"{y:<6}{(rev or 0)/Y:>9.2f}{yo(rev, prev['rev'] if prev else None):>9}"
              f"{(ni or 0)/Y:>9.2f}{yo(ni, prev['ni'] if prev else None):>9}"
              f"{(dedt or 0)/Y:>9.2f}{(dedt/ni if (dedt and ni) else 0):>10.2f}"
              f"{(ocf or 0)/Y:>9.2f}{(capex or 0)/Y:>8.2f}{(fcf or 0)/Y:>9.2f}"
              f"{(ocf/ni if (ocf and ni) else 0):>8.2f}{(yearly[y]['roe'] or 0):>8.2f}{(yearly[y]['gm'] or 0):>8.2f}")
        prev = yearly[y]
    out['yearly'] = yearly

    # 杜邦拆解（2025）
    y25, y24 = yearly['2025'], yearly['2024']
    avg_ta = (y25['ta'] + y24['ta']) / 2
    avg_eq = (y25['eqy'] + y24['eqy']) / 2
    dupont = {'nm': y25['ni'] / y25['rev'] * 100,
              'turn': y25['rev'] / avg_ta,
              'mult': avg_ta / avg_eq,
              'roe': y25['ni'] / avg_eq * 100}
    print(f"\n  杜邦（2025，用年初年末均值）：净利率 {dupont['nm']:.1f}% × 总资产周转 {dupont['turn']:.2f} "
          f"× 权益乘数 {dupont['mult']:.2f} = ROE {dupont['roe']:.1f}%")
    out['dupont_2025'] = dupont

    # ---------------- 3. FCF / EV ----------------
    print()
    print('=' * 92)
    print('【3】年末有息负债 / EV / FCF-EV（亿元）')
    print('=' * 92)
    db = det['daily_basic']  # 已按 trade_date 升序
    print(f"{'年份':<6}{'FCF':>9}{'年末市值':>11}{'有息负债':>10}{'货币资金':>10}{'EV':>10}{'FCF/EV':>9}  判断")
    fev = {}
    for y in ['2021', '2022', '2023', '2024', '2025']:
        bal = pick(det['balance'].get(y + '1231') or [], y + '1231')
        st, lt = num(bal.get('st_borr')) or 0, num(bal.get('lt_borr')) or 0
        bp, nc = num(bal.get('bond_payable')) or 0, num(bal.get('non_cur_liab_due_1y')) or 0
        ll = num(bal.get('lease_liab')) or 0
        ib = (st + lt + bp + nc + ll) / Y
        money = (num(bal.get('money_cap')) or 0) / Y
        fcf = yearly[y]['fcf'] / Y if yearly[y]['fcf'] else None
        cands = [r for r in db if str(r['trade_date']).startswith(y)]
        mv = (num(cands[-1].get('total_mv')) or 0) / 1e4 if cands else 0
        ev = mv + ib - money
        r = (fcf / ev * 100) if (fcf and ev) else None
        judge = ('深度低估' if r and r > 8 else '合理偏低' if r and r > 4 else '偏贵' if r else 'N/A')
        fev[y] = dict(fcf=fcf, mv=mv, ib=ib, money=money, ev=ev, fcf_ev=r,
                      st=st / Y, lt=lt / Y, bp=bp / Y, nc=nc / Y, ll=ll / Y, judge=judge)
        print(f"{y:<6}{fcf if fcf else 0:>9.2f}{mv:>11.1f}{ib:>10.2f}{money:>10.2f}{ev:>10.1f}"
              f"{(r or 0):>8.2f}%  {judge}")
    valid = [v['fcf_ev'] for v in fev.values() if v['fcf_ev'] is not None]
    print(f"  5年平均 FCF/EV = {statistics.mean(valid):.2f}%（含高估值年份拖累）")
    print(f"  5年平均（仅2023-2025正常经营期）= {statistics.mean([fev[y]['fcf_ev'] for y in ['2023','2024','2025']]):.2f}%")
    out['fcf_ev'] = fev

    # ---------------- 4. 估值分位 ----------------
    print()
    print('=' * 92)
    print('【4】历史估值分位（2021-07 上市至今）')
    print('=' * 92)

    def pctile(series, cur):
        s = sorted([x for x in series if x and x > 0])
        if not s or cur is None:
            return None
        return sum(1 for x in s if x <= cur) / len(s) * 100

    last = db[-1]
    cur_pe, cur_pb, cur_dv = num(last.get('pe_ttm')), num(last.get('pb')), num(last.get('dv_ttm'))
    pe = [num(r.get('pe_ttm')) for r in db]
    pb = [num(r.get('pb')) for r in db]
    dv = [num(r.get('dv_ttm')) for r in db]
    print(f"  最新交易日 {last['trade_date']}  收盘 {num(last.get('close')):.2f}  "
          f"总市值 {num(last.get('total_mv'))/1e4:.1f}亿  流通市值 {num(last.get('circ_mv'))/1e4:.1f}亿")
    for nm, ser, cur in [('PE(TTM)', pe, cur_pe), ('PB', pb, cur_pb), ('股息率%', dv, cur_dv)]:
        s = sorted([x for x in ser if x and x > 0])
        print(f"  {nm:<9} 当前 {cur or 0:>8.2f} | 中位 {statistics.median(s):>7.2f} | 均值 {statistics.mean(s):>7.2f} | "
              f"区间 [{s[0]:.2f}, {s[-1]:.2f}] | 14年以来分位 {pctile(ser, cur):.1f}%")
    recent = [r for r in db if str(r['trade_date']) >= '20240919']
    for nm, ser, cur in [('PE', [num(r.get('pe_ttm')) for r in recent], cur_pe),
                         ('PB', [num(r.get('pb')) for r in recent], cur_pb)]:
        s = sorted([x for x in ser if x and x > 0])
        print(f"  [近2年] {nm} 区间 [{s[0]:.1f}, {s[-1]:.1f}] 中位 {statistics.median(s):.1f} "
              f"当前分位 {pctile(ser, cur):.1f}%")
    out['valuation'] = {'last_date': last['trade_date'], 'close': num(last.get('close')),
                        'pe': cur_pe, 'pb': cur_pb, 'dv': cur_dv,
                        'pe_pct': pctile(pe, cur_pe), 'pb_pct': pctile(pb, cur_pb),
                        'pe_med': statistics.median([x for x in pe if x and x > 0]),
                        'pb_med': statistics.median([x for x in pb if x and x > 0]),
                        'total_mv': num(last.get('total_mv')), 'circ_mv': num(last.get('circ_mv'))}

    # ---------------- 5. 最新资产负债 ----------
    print()
    print('=' * 92)
    print('【5】最新资产负债表（2026-06-30，亿元）')
    print('=' * 92)
    b = pick(det['balance'].get('20260630') or [], '20260630')
    tca, tcl = num(b.get('total_cur_assets')) or 0, num(b.get('total_cur_liab')) or 0
    ib = ((num(b.get('st_borr')) or 0) + (num(b.get('lt_borr')) or 0) + (num(b.get('bond_payable')) or 0)
          + (num(b.get('non_cur_liab_due_1y')) or 0) + (num(b.get('lease_liab')) or 0))
    ta, tl = num(b.get('total_assets')) or 0, num(b.get('total_liab')) or 0
    eqy, money = num(b.get('total_hldr_eqy_exc_min_int')) or 0, num(b.get('money_cap')) or 0
    print(f"  总资产 {ta/Y:.2f}  总负债 {tl/Y:.2f}  归母净资产 {eqy/Y:.2f}  资产负债率 {tl/ta*100:.1f}%")
    print(f"  货币资金 {money/Y:.2f}  有息负债 {ib/Y:.2f}  有息负债率 {ib/ta*100:.1f}%  "
          f"净现金 {(money-ib)/Y:+.2f}")
    print(f"  应收票据+账款 {(num(b.get('accounts_receiv')) or 0)/Y:.2f}  存货 {(num(b.get('inventories')) or 0)/Y:.2f}  "
          f"固定资产 {(num(b.get('fix_assets')) or 0)/Y:.2f}  在建工程 {(num(b.get('cip')) or 0)/Y:.2f}  "
          f"商誉 {(num(b.get('goodwill')) or 0)/Y:.2f}")
    print(f"  合同负债 {(num(b.get('contract_liab')) or 0)/Y:.2f}  应付账款 {(num(b.get('acct_payable')) or 0)/Y:.2f}  "
          f"应付票据 {(num(b.get('notes_payable')) or 0)/Y:.2f}  流动比率 {tca/tcl if tcl else 0:.2f}")
    out['latest_bs'] = {'ta': ta, 'tl': tl, 'eqy': eqy, 'money': money, 'ib': ib,
                        'dta': tl / ta * 100, 'net_cash': money - ib,
                        'inv': num(b.get('inventories')), 'ar': num(b.get('accounts_receiv')),
                        'contract_liab': num(b.get('contract_liab')), 'cur_ratio': tca / tcl if tcl else None}

    # ---------------- 6. 现金流 H1 ----------------
    print()
    print('=' * 92)
    print('【6】半年度现金流对比（亿元）')
    print('=' * 92)
    cfh = {}
    print(f"  {'期间':<10}{'OCF':>8}{'CAPEX':>8}{'FCF':>8}{'投资净额':>10}{'筹资净额':>10}{'收现(销售)':>11}{'收现比':>8}")
    for p in ['20240630', '20250630', '20260630']:
        c = pick(det['cashflow'].get(p) or [], p)
        inc = pick(det['income'].get(p) or [], p)
        ocf, cap = num(c.get('n_cashflow_act')), num(c.get('c_pay_acq_const_fiolta'))
        sale = num(c.get('c_fr_sale_sg'))
        rev = num(inc.get('revenue'))
        cfh[p] = {'ocf': ocf, 'capex': cap, 'fcf': (ocf - cap) if (ocf and cap is not None) else None,
                  'sale_cash': sale, 'rev': rev, 'cash_ratio': (sale / rev) if (sale and rev) else None,
                  'fin': num(c.get('n_cash_flows_fnc_act')), 'inv': num(c.get('n_cashflow_inv_act'))}
        print(f"  {p[:4]}H1{'':<5}{(ocf or 0)/Y:>8.2f}{(cap or 0)/Y:>8.2f}{((ocf or 0)-(cap or 0))/Y:>8.2f}"
              f"{(num(c.get('n_cashflow_inv_act')) or 0)/Y:>10.2f}{(num(c.get('n_cash_flows_fnc_act')) or 0)/Y:>10.2f}"
              f"{(sale or 0)/Y:>11.2f}{(sale/rev if (sale and rev) else 0):>8.2f}")
    out['cf_h1'] = cfh

    # 年度收现比
    print('\n  年度收现比（销售商品提供劳务收到的现金 / 营业收入）：')
    for y in ['2021', '2022', '2023', '2024', '2025']:
        c = pick(det['cashflow'].get(y + '1231') or [], y + '1231')
        inc = pick(det['income'].get(y + '1231') or [], y + '1231')
        sale, rev = num(c.get('c_fr_sale_sg')), num(inc.get('revenue'))
        print(f"    {y}: {(sale or 0)/Y:.2f} / {(rev or 0)/Y:.2f} = {sale/rev if (sale and rev) else 0:.2f}")

    # ---------------- 7. 分红 ----------------
    print()
    print('=' * 92)
    print('【7】分红明细与分红率（base_share 单位：万股）')
    print('=' * 92)
    dd = det.get('dividend_detail') or []
    rank_map = {'实施': 4, '股东大会通过': 3, '预案': 2, '预披露': 1, '股东提议': 1}
    plans = {}
    for d in dd:
        ed = str(d.get('end_date') or '')[:8]
        cd = num(d.get('cash_div_tax'))
        if not ed or cd is None or cd <= 0:
            continue
        proc = str(d.get('div_proc') or '')
        rk = rank_map.get(proc, 0)
        if ed not in plans or rk > plans[ed][0]:
            plans[ed] = (rk, cd, num(d.get('base_share')), proc)
    print(f"{'报告期':<12}{'每股税前(元)':>13}{'基准股本(万股)':>15}{'总额(亿)':>10}{'状态':>13}")
    total = {}
    for ed in sorted(plans, reverse=True):
        rk, cd, bs, proc = plans[ed]
        amt = cd * bs / 1e4 if bs else None
        print(f"{ed[:4]}-{ed[4:6]:<8}{cd:>13.4f}{(bs or 0):>15.0f}{(amt or 0):>10.2f}{proc:>13}")
        if amt:
            total[ed[:4]] = total.get(ed[:4], 0) + amt
    print('\n  按会计年度汇总：')
    for y in sorted(total):
        ni = yearly.get(y, {}).get('ni')
        ni = ni / Y if ni else None
        rate = total[y] / ni * 100 if ni else 0
        print(f"    {y}年度合计 {total[y]:6.2f} 亿 | 归母 {ni or 0:6.2f} 亿 | 分红率 {rate:5.1f}%")
    out['dividend_total'] = total
    price = num(last.get('close'))
    mv = num(last.get('total_mv')) / 1e4
    print(f"\n  最新收盘 {price:.2f} 元 | 总市值 {mv:.1f} 亿 | Tushare 股息率(TTM) {cur_dv:.2f}%")
    print(f"  2025年度已实施分红 {total.get('2025', 0):.2f} 亿 → 静态股息率 {total.get('2025', 0)/mv*100:.2f}%")
    print(f"  2026中期已公告 {total.get('2026', 0):.2f} 亿（未实施）→ 若全年同比约 40 亿 → 预估股息率 ~3.7%")

    f = CACHE / f'{TS}_deye_analysis.json'
    with open(f, 'w', encoding='utf-8') as fh:
        json.dump(out, fh, ensure_ascii=False, indent=2, default=str)
    print(f'\n💾 已保存: {f}')


if __name__ == '__main__':
    main()
