#!/usr/bin/env python3
"""补充获取分众传媒财务指标(ROE/EPS/每股股利)与总股本"""
import sys, json
from pathlib import Path
_PROJ = Path(__file__).parent
sys.path.insert(0, str(_PROJ))
from config import tushare_cfg
from tushare_helper import init_pro

pro = init_pro()
ts_code = '002027.SZ'

# 总股本
basic = pro.stock_basic(ts_code=ts_code, fields='ts_code,name,total_share,float_share,total_mv')
print('=== STOCK BASIC ===')
print(basic.to_string())

# 财务指标
fi = pro.fina_indicator(ts_code=ts_code, start_date='20190101', end_date='20261231',
    fields='ts_code,ann_date,end_date,roe,roe_dt,eps,bps,dividend,profit_dt,ocfgrow_rate,debt_to_assets,current_ratio,quick_ratio')
print('\n=== FINA INDICATOR COLUMNS ===')
print(list(fi.columns))
print('\n=== FINA INDICATOR (available cols) ===')
if fi is not None and not fi.empty:
    fi = fi.copy()
    fi['ed'] = fi['end_date'].astype(str).str.replace('-','',regex=False).str[:8]
    want = ['ed','roe','roe_dt','eps','bps','dividend','profit_dt','ocfgrow_rate','debt_to_assets','current_ratio','quick_ratio']
    have = [c for c in want if c in fi.columns]
    print(fi[have].to_string())

# 合并进 cache
cache_file = _PROJ/'cache'/f'{ts_code}_research_data.json'
with open(cache_file) as f:
    data = json.load(f)
data['fina_indicator'] = fi.to_dict('records') if fi is not None else None
data['stock_basic'] = basic.to_dict('records') if basic is not None else None
with open(cache_file,'w',encoding='utf-8') as f:
    json.dump(data, f, ensure_ascii=False, indent=2, default=str)
print(f'\nMERGED -> {cache_file}')
