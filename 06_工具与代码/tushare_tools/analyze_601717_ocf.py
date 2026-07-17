import sys
from pathlib import Path
sys.path.insert(0, '/Users/luzilong/Work/dayOne/06_工具与代码/tushare_tools')
from tushare_helper import init_pro
pro = init_pro()
ts = '601717.SH'

for p in ['20251231','20241231','20231231']:
    cf = pro.cashflow(ts_code=ts, period=p)
    print(f'=== CF {p} columns ===')
    print(list(cf.columns))
    cf = cf.iloc[0]
    for c in ['net_profit','n_cashflow_act','c_fr_sale_sg','c_paid_goods_sg',
              'c_paid_to_for_empl','c_paid_for_taxes','stot_inflows_oper','stot_outflows_oper']:
        if c in cf.index:
            print(f'  {c}: {cf[c]}')

for p in ['20251231','20241231','20231231']:
    bs = pro.balancesheet(ts_code=ts, period=p)
    print(f'=== BS {p} columns(count={len(bs.columns)}) ===')
    bs = bs.iloc[0]
    for c in ['total_assets','total_liab','accounts_receiv','notes_receiv',
              'accounts_payable','notes_payable','inventories','advance_receipts',
              'prepayments','contract_asset','contract_liab']:
        if c in bs.index:
            print(f'  {c}: {bs[c]}')
