# 导入数据分析库：用于生成Excel报告
import pandas as pd
# 导入可视化库：用于绘制交易金额柱状图
import matplotlib.pyplot as plt

# -------------------------- 全局配置：解决中文乱码问题（固定写法） --------------------------
plt.rcParams["font.sans-serif"] = ["SimHei"]  # 设置黑体显示中文
plt.rcParams["axes.unicode_minus"] = False    # 解决负号显示方框问题

# -------------------------- 自定义工具函数：以太坊单位转换 --------------------------
def zhuan(hao):
    """
    功能：将以太坊最小单位wei 转换为 ETH
    公式：1 ETH = 10^18 wei
    """
    return int(hao) / 1000000000000000000

# -------------------------- 原始数据：模拟链上获取的以太坊交易数据 --------------------------
yuan_shi_shu_ju = {
    "result": [
        {"hash":"0x123...","from":"0x7a250d56...","to":"0x12345678...","value":"12500000000000000000","time":"2026-05-05 08:12:34"},
        {"hash":"0x456...","from":"0x87654321...","to":"0x7a250d56...","value":"3780000000000000000","time":"2026-05-05 07:45:21"},
        {"hash":"0x789...","from":"0xabcdef12...","to":"0x7a250d56...","value":"520000000000000000","time":"2026-05-05 07:23:10"},
        {"hash":"0xabc...","from":"0x7a250d56...","to":"0xfedcba09...","value":"89000000000000000000","time":"2026-05-05 06:58:45"},
        {"hash":"0xdef...","from":"0x11111111...","to":"0x7a250d56...","value":"21000000000000000000","time":"2026-05-05 06:32:17"},
        {"hash":"0xghi...","from":"0x7a250d56...","to":"0x22222222...","value":"450000000000000000","time":"2026-05-05 06:15:09"},
        {"hash":"0xjkl...","from":"0x33333333...","to":"0x7a250d56...","value":"67000000000000000000","time":"2026-05-05 05:48:33"},
        {"hash":"0xmno...","from":"0x7a250d56...","to":"0x44444444...","value":"1300000000000000000","time":"2026-05-05 05:21:56"},
        {"hash":"0xpqr...","from":"0x55555555...","to":"0x7a250d56...","value":"9800000000000000000","time":"2026-05-05 04:55:22"},
        {"hash":"0xstu...","from":"0x7a250d56...","to":"0x66666666...","value":"32000000000000000000","time":"2026-05-05 04:28:47"},
        {"hash":"0xvwx...","from":"0x77777777...","to":"0x7a250d56...","value":"4100000000000000000","time":"2026-05-05 04:02:14"},
        {"hash":"0xyz...","from":"0x7a250d56...","to":"0x88888888...","value":"76000000000000000000","time":"2026-05-05 03:35:59"}
    ]
}

# 提取交易列表数据
jiao_yi = yuan_shi_shu_ju["result"]

# -------------------------- 初始化统计变量 & 数据存储列表 --------------------------
zong_s = 0               # 总交易笔数计数器
da_e = 0                 # 大额交易(>5ETH)笔数计数器
da_z = 0                 # 大额交易总金额累加器
chu_li_hou = []          # 存储所有交易信息（用于生成完整交易Excel表）
da_e_jiao_yi = []        # 仅存储大额交易金额（用于画图）

# -------------------------- 遍历处理每一笔链上交易 --------------------------
for da in jiao_yi:
    zong_s += 1
    # 转换交易金额单位
    jiao_e = zhuan(da["value"])
    
    # 把单条交易整理成规范格式，存入总列表
    chu_li_hou.append({
        "交易时间": da["time"],
        "转出地址": da["from"],
        "转入地址": da["to"],
        "金额(ETH)": jiao_e
    })
    
    # 筛选：仅保留金额大于5ETH的大额交易
    if jiao_e > 5:
        print(jiao_e)
        da_z += jiao_e
        da_e += 1
        da_e_jiao_yi.append(jiao_e)

# 计算平均大额交易金额
da_p = da_z / da_e

# 控制台打印统计结果
print(f"\n大额交易数：{da_e}")
print(f"总交易数：{zong_s}")
print(f"大额交易总金额：{da_z} ETH")
print(f"平均大额交易金额：{da_p:.2f} ETH")

# -------------------------- 新增：交易按金额降序排序 --------------------------
# 对所有交易列表，按金额(ETH)从大到小排序
chu_li_hou = sorted(chu_li_hou, key=lambda x: x["金额(ETH)"], reverse=True)

# -------------------------- 功能2：统计转出金额最多的前3个地址 --------------------------
# 用字典记录每个地址的总转出金额
zhuan_chu_tong_ji = {}
for dan in chu_li_hou:
    di_zhi = dan["转出地址"]
    jin_e = dan["金额(ETH)"]
    # 如果地址已经在字典里，就累加金额；不在就新建
    if di_zhi in zhuan_chu_tong_ji:
        zhuan_chu_tong_ji[di_zhi] += jin_e
    else:
        zhuan_chu_tong_ji[di_zhi] = jin_e

# 把字典转换成列表，按总金额从大到小排序
zhuan_chu_pai_xu = sorted(zhuan_chu_tong_ji.items(), key=lambda x: x[1], reverse=True)

# 打印前3名
print("\n--- 转出金额最多的前3个地址 ---")
for i, (di_zhi, zong_jin_e) in enumerate(zhuan_chu_pai_xu[:3]):
    print(f"第{i+1}名：{di_zhi}，总转出：{zong_jin_e:.2f} ETH")

# -------------------------- 生成Excel日报文件（双工作表） --------------------------
# 工作表1：完整交易记录
biao_jiao_yi = pd.DataFrame(chu_li_hou)
# 工作表2：统计汇总数据
biao_tong_ji = pd.DataFrame([
    {"统计项": "总交易数", "数值": zong_s},
    {"统计项": "大额交易数(>5 ETH)", "数值": da_e},
    {"统计项": "大额交易总金额(ETH)", "数值": da_z},
    {"统计项": "平均大额交易金额(ETH)", "数值": round(da_p, 2)}
])

# 把统计结果也加到Excel的统计表里
biao_tong_ji.loc[len(biao_tong_ji)] = {"统计项": "转出最多地址", "数值": f"{zhuan_chu_pai_xu[0][0]} ({zhuan_chu_pai_xu[0][1]:.2f} ETH)"}

# 写入Excel，两个工作表
with pd.ExcelWriter("每日大额交易报告.xlsx") as writer:
    biao_jiao_yi.to_excel(writer, sheet_name="所有交易记录", index=False)
    biao_tong_ji.to_excel(writer, sheet_name="统计结果", index=False)

print("\n✅ Excel报告已生成：每日大额交易报告.xlsx")

# -------------------------- 绘制1：大额交易柱状图 --------------------------
xu_hao = [f"第{i+1}笔大额" for i in range(len(da_e_jiao_yi))]
plt.figure(figsize=(10, 5))  # 设置图片大小
plt.bar(xu_hao, da_e_jiao_yi, color="#ff6b6b")
plt.title("5月5日以太坊大额交易金额分布", fontsize=14)
plt.xlabel("交易序号", fontsize=12)
plt.ylabel("金额(ETH)", fontsize=12)
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig("大额交易柱状图.png", dpi=300)
print("✅ 柱状图已生成：大额交易柱状图.png")

# -------------------------- 绘制2：交易金额区间占比饼图 --------------------------
# 统计不同金额区间的交易数量
xiao = 0  # 0-5 ETH
zhong = 0 # 5-20 ETH
da = 0    # 20-50 ETH
chao_da = 0 # 50 ETH以上

for dan in chu_li_hou:
    jin_e = dan["金额(ETH)"]
    if jin_e < 5:
        xiao +=1
    elif jin_e < 20:
        zhong +=1
    elif jin_e < 50:
        da +=1
    else:
        chao_da +=1

# 饼图数据
biao_qian = ["小额(<5ETH)", "中额(5-20ETH)", "大额(20-50ETH)", "超大额(>50ETH)"]
shu_liang = [xiao, zhong, da, chao_da]
yan_se = ["#4ecdc4", "#45b7d1", "#ff6b6b", "#ffd166"]

# 画饼图
plt.figure(figsize=(8, 8))
plt.pie(shu_liang, labels=biao_qian, colors=yan_se, autopct="%1.1f%%", startangle=90)
plt.title("5月5日交易金额区间占比", fontsize=14)
plt.axis("equal")  # 保证饼图是正圆形

plt.savefig("交易金额占比饼图.png", dpi=300)
print("✅ 饼图已生成：交易金额占比饼图.png")

# 显示所有图表
plt.show()