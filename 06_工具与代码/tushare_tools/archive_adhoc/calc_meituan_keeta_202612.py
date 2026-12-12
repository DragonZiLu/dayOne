#!/usr/bin/env python3
"""美团 03690.HK —— Keeta 海外利润池与估值贡献拆解（2026-12-12）
触发：公众号《美团Keeta，滴滴99food，Prosus ifood 及巴西市场》
所有假设显式列出，便于复算与证伪。
"""
import pandas as pd

FX_HKD_CNY = 0.855      # 2026-12-12 exchangerate-api
FX_USD_CNY = 7.15       # HKD/USD 0.128 -> 7.8125 HKD/USD -> CNY 约 7.15
PRICE = 71.90           # 2026-12-11 收盘
SHARES = 61.75          # 亿股
TTM_REV = 4029.1        # 亿元，Q4'25+Q1-Q3'26
NET_CASH = 776.5        # 亿元，2026Q3 全口径（含优先票据）
EQUITY = 1638.4         # 亿元，归母权益 2026-09-30

print("=" * 90)
print("【1】当前估值水位（2026-12-11 收盘）")
print("=" * 90)
mcap_hkd = PRICE * SHARES
mcap_cny = mcap_hkd * FX_HKD_CNY
ev_cny = mcap_cny - NET_CASH
bvps_cny = EQUITY / SHARES
bvps_hkd = bvps_cny / FX_HKD_CNY
print(f"市值        : {mcap_hkd:,.1f} 亿HKD = {mcap_cny:,.1f} 亿CNY")
print(f"PS(TTM)     : {mcap_cny/TTM_REV:.3f}x")
print(f"EV          : {ev_cny:,.1f} 亿CNY")
print(f"EV/Sales    : {ev_cny/TTM_REV:.3f}x")
print(f"每股净资产  : {bvps_cny:.2f} CNY = {bvps_hkd:.2f} HKD")
print(f"PB          : {PRICE/bvps_hkd:.3f}x")
print(f"净现金/市值 : {NET_CASH/mcap_cny*100:.1f}%")

print()
print("=" * 90)
print("【2】巴西外卖市场的真实规模（iFood 一手数据反推）")
print("=" * 90)
# Prosus H1 FY27 (2026-04~09): iFood 收入 US$1.1bn, 9月订单 9,200万/月, 月活买家 2,800万
ifood_rev_h1 = 1.10       # US$bn
ifood_orders_m = 9200     # 万单/月（2026-09）
ifood_buyers_m = 2800     # 万月活买家
aebitda_h1 = 0.028        # US$bn
aebitda_h1_adj = -0.051   # 剔除 Perse 税收抵免后
orders_h1 = ifood_orders_m / 10000 * 6   # 亿单（半年）
print(f"iFood FY27H1 收入      : US${ifood_rev_h1:.2f}bn = {ifood_rev_h1*FX_USD_CNY*10:.0f} 亿元")
print(f"iFood 2026-09 月订单   : {ifood_orders_m:,} 万单 -> 年 {ifood_orders_m*12/10000:.1f} 亿单")
print(f"iFood 月活买家         : {ifood_buyers_m:,} 万人（人均 {ifood_orders_m/ifood_buyers_m:.2f} 单/月）")
print(f"aEBITDA(报表)          : US${aebitda_h1*1000:.0f}m ; 剔除税收抵免 US${aebitda_h1_adj*1000:.0f}m")
print(f"半年度单均 aEBITDA     : 报表 {aebitda_h1*1e9/(orders_h1*1e8)*FX_USD_CNY:+.3f} 元/单"
      f" | 剔除后 {aebitda_h1_adj*1e9/(orders_h1*1e8)*FX_USD_CNY:+.3f} 元/单")
print(f"对比：文章引用的 FY25 单均 EBIT US$0.18 = {0.18*FX_USD_CNY:.2f} 元/单")
print("=> 战争已把这个市场从「每单赚 1.3 元」打到「每单亏 0.66 元」（剔除税收抵免）")

print()
print("=" * 90)
print("【3】巴西成熟态利润池（三情景）")
print("=" * 90)
# 中国年单量 365 亿单; 巴西人口 2.1 亿 = 中国 1/7 -> 同人均 = 52 亿单
scen = pd.DataFrame([
    # 年订单(亿单), 单均利润(元), 说明
    (20, 0.50, "渗透慢、竞争长期化"),
    (30, 0.80, "买家 2800万->5500万，频次持平"),
    (50, 1.00, "达到中国人均水平"),
], columns=["年订单_亿单", "单均利润_元", "情景"])
scen["利润池_亿元"] = (scen["年订单_亿单"] * scen["单均利润_元"]).round(1)
scen["vs中国单量"] = (scen["年订单_亿单"] / 365 * 100).round(1).astype(str) + "%"
print(scen.to_string(index=False))
print(f"注：即使 50 亿单/年，也只是中国单量的 {50/365*100:.0f}%")

print()
print("=" * 90)
print("【4】Keeta 巴西的股东价值（DCF 未折现 + 折现到 2027）")
print("=" * 90)
DISC_YEARS, R = 6, 0.10          # 2033 成熟
df_disc = 1 / (1 + R) ** DISC_YEARS
INVEST_USD = 1.0                  # 五年 10 亿美元
invest_pv = INVEST_USD * FX_USD_CNY * 10 * 0.85  # 分5年投入，粗略 0.85 折现系数
rows = []
for pool, label in [(10.0, "悲观"), (24.0, "中性"), (50.0, "乐观")]:
    for share in (0.10, 0.20, 0.30):
        profit = pool * share
        ev_now = profit * 20
        ev_pv = ev_now * df_disc
        net = ev_pv - invest_pv
        rows.append({"情景": label, "利润池": pool, "Keeta份额": f"{share:.0%}",
                     "成熟态利润": round(profit, 1), "20x估值": round(ev_now, 0),
                     "折现2033": round(ev_pv, 0), "减投入": round(net, 0),
                     "每股HKD": round(net / SHARES / FX_HKD_CNY, 2)})
print(pd.DataFrame(rows).to_string(index=False))
print(f"投入现值约 {invest_pv:.0f} 亿元（US$10亿分5年，x0.85）")

print()
print("=" * 90)
print("【5】中东+香港（已盈利市场）的股东价值")
print("=" * 90)
mature = pd.DataFrame([
    ("沙特", 3500, 0.17, 4.0, 0.30, 2.2),
    ("海湾其余(阿联酋/科威特/卡塔尔/巴林/阿曼)", 4000, 0.12, 3.5, 0.15, 1.8),
    ("中国香港", 750, 0.45, 4.0, 0.55, 1.5),
], columns=["市场", "人口_万", "买家渗透", "频次_单月", "Keeta份额", "单均利润_元"])
mature["年订单_亿单"] = (mature["人口_万"] * mature["买家渗透"] * mature["频次_单月"] * 12 / 10000).round(2)
mature["利润_亿元"] = (mature["年订单_亿单"] * mature["单均利润_元"] * mature["Keeta份额"]).round(2)
mature["20x估值"] = (mature["利润_亿元"] * 20).round(0)
mature["折3年"] = (mature["20x估值"] * (1 / 1.10 ** 3)).round(0)
print(mature.to_string(index=False))
tgt = mature[["20x估值", "折3年"]].sum()
print(f"合计：20x 估值 {tgt['20x估值']:.0f} 亿元 | 折现后 {tgt['折3年']:.0f} 亿元 "
      f"| 每股 {tgt['折3年']/SHARES/FX_HKD_CNY:.2f} HKD")

print()
print("=" * 90)
print("【6】海外总价值 vs 1000 亿美元 GMV 目标可行性")
print("=" * 90)
brazil_gmv = (30 * 55, 50 * 55)                 # 亿单 x AOV(元) -> 亿元
mena_gmv = mature["年订单_亿单"].sum() * 90      # 海外 AOV 更高
print(f"巴西成熟 GMV   : {brazil_gmv[0]:,.0f} ~ {brazil_gmv[1]:,.0f} 亿元 (@AOV 55元)")
print(f"中东+港 GMV    : {mena_gmv:,.0f} 亿元 (@AOV 90元)")
total_gmv = brazil_gmv[0] + mena_gmv, brazil_gmv[1] + mena_gmv
print(f"合计（100%份额）: {total_gmv[0]:,.0f} ~ {total_gmv[1]:,.0f} 亿元 = "
      f"US${total_gmv[0]/FX_USD_CNY/10:.0f}~{total_gmv[1]/FX_USD_CNY/10:.0f} 亿")
print(f"王兴目标 US$1,000 亿 GMV => 覆盖度仅 "
      f"{total_gmv[0]/(1000*FX_USD_CNY)*100:.0f}% ~ {total_gmv[1]/(1000*FX_USD_CNY)*100:.0f}%")
print("=> 即使把巴西+中东+香港 100% 全吃掉，也只到目标的 30-45%；缺口必须靠欧洲/印度/北美")

print()
print("【7】现价隐含了什么")
implied = pd.DataFrame([(16, ev_cny / 16), (18, ev_cny / 18), (20, ev_cny / 20)],
                       columns=["给定PE", "隐含2027经调整净利_亿元"])
print(implied.round(1).to_string(index=False))
print(f"参考：2026Q3 经调整净利 18.50 亿，年化 {18.5*4:.0f} 亿")
print(f"折现后三情景中性值：{66.4/1.10**1.05:.1f} HKD；现价 {PRICE} HKD => "
      f"溢价 {(PRICE/(66.4/1.10**1.05)-1)*100:+.1f}%")
