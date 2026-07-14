#!/usr/bin/env python3
"""补充获取分众传媒: 2025Q1营收(同比) + 历年每股分红"""
import sys, json
from pathlib import Path
_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
from config import tushare_cfg
from tushare_helper import init_pro

pro = init_pro()
ts_code = '002027.SZ'

# 1) 2025Q1 / 2024Q1 营收同比
df = pro.income(ts_code=ts_code, start_date='20240101', end_date='20261231',
    fields='ts_code,ann_date,end_date,revenue,n_income_attr_p,operate_profit')
df['ed'] = df['end_date'].astype(str).str.replace('-','',regex=False).str[:8]
print('=== QUARTERLY REVENUE (亿) ===')
for ed in ['20230331','20240331','20250331','20260331']:
    r = df[df['ed']==ed]
    if not r.empty:
        row = r.sort_values('ann_date', ascending=False).iloc[0]
        rev = row['revenue']/1e8; ni = row['n_income_attr_p']/1e8
        print(f'  {ed}: revenue={rev:.2f}  ni_attr={ni:.2f}')

# 2) 历年每股分红 (stk_div 税前)
try:
    dv = pro.stk_div(ts_code=ts_code, start_date='20191201', end_date='20261231',
        fields='ts_code,end_date,stk_div,div_paydate,cash_div,tax_cut')
    print('\n=== STK_DIV (每股分红 税前) ===')
    if dv is not None and not dv.empty:
        dv = dv.copy()
        dv['ed'] = dv['end_date'].astype(str).str.replace('-','',regex=False).str[:8]
        # 取每个报告期最新(实施)的分红
        print(dv[['ed','stk_div','cash_div','div_paydate']].to_string())
        # 合并进 cache
        cache_file = _PROJ/'cache'/f'{ts_code}_research_data.json'
        with open(cache_file) as f:
            data = json.load(f)
        data['stk_div'] = dv.to_dict('records')
        with open(cache_file,'w',encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2, default=str)
        print(f'MERGED -> {cache_file}')
    else:
        print('  无 stk_div 数据')
except Exception as e:
    print(f'  stk_div 获取失败: {e}')
