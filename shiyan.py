import os
import sqlite3
import matplotlib.pyplot as plt
import pandas as pd
import mplcursors
import matplotlib.dates as mdates

plt.rcParams['font.sans-serif'] = ['SimHei']  # 使用黑体显示中文
plt.rcParams['axes.unicode_minus'] = False  # 负号显示正常

# 连接 SQLite3 数据库
conn = sqlite3.connect('stocks.db')


def load_data(csv_file, table_name):

    if not os.path.exists(csv_file):
        print(f"文件 {csv_file} 不存在，请检查路径")
        return

    try:
        data = pd.read_csv(csv_file, encoding='gbk')
        data.to_sql(table_name, conn, if_exists='replace', index=False)
        print(f"数据成功保存至表 {table_name}.")
    except Exception as e:
        print(f"加载数据时出错: {e}")

def clean_and_load_data(csv_file, table_name, stock_code, stock_name):
    """
    清洗并加载股票数据
    """
    if not os.path.exists(csv_file):
        print(f"文件 {csv_file} 不存在，请检查路径")
        return

    try:
        data = pd.read_csv(csv_file, encoding='gbk', skiprows=1)
        data.columns = ['日期', '开盘价', '最高价', '最低价', '收盘价', '成交量', '成交金额']

        data["股票代码"] = stock_code
        data["名称"] = stock_name

        data['日期'] = pd.to_datetime(data['日期'], errors='coerce')
        data.sort_values(by='日期', inplace=True)
        data.dropna(subset=['日期'], inplace=True)

        data['前收盘'] = data['收盘价'].shift(1)
        data['前收盘'] = data['收盘价'].shift(1)
        data['涨跌额'] = data['收盘价'] - data['前收盘']
        data['涨跌幅'] = (data['涨跌额'] / data['前收盘']) * 100

        # 如果 "前收盘" 为空，将其填充为 0，"涨跌额" 和 "涨跌幅" 也填充为 0
        data.loc[data['前收盘'].isna(), ['前收盘', '涨跌额', '涨跌幅']] = 0

        with conn:
            for _, row in data.iterrows():
                date_str = row['日期'].strftime('%Y-%m-%d')
                cursor = conn.cursor()
                cursor.execute(f"SELECT COUNT(*) FROM {table_name} WHERE 日期 = ?", (date_str,))
                if cursor.fetchone()[0] == 0:
                    cursor.execute(f"""
                        INSERT INTO {table_name} (日期, 开盘价, 最高价, 最低价, 收盘价, 成交量, 成交金额, 股票代码, 名称, 前收盘, 涨跌额, 涨跌幅) 
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                                   (date_str, row['开盘价'], row['最高价'], row['最低价'], row['收盘价'],
                                    row['成交量'], row['成交金额'], stock_code, stock_name, row['前收盘'],
                                    row['涨跌额'], row['涨跌幅']))
                else:
                    cursor.execute(f"""
                        UPDATE {table_name} 
                        SET 开盘价 = ?, 最高价 = ?, 最低价 = ?, 收盘价 = ?, 成交量 = ?, 成交金额 = ?, 前收盘 = ?, 
                            涨跌额 = ?, 涨跌幅 = ? 
                        WHERE 日期 = ?""",
                                   (row['开盘价'], row['最高价'], row['最低价'], row['收盘价'],
                                    row['成交量'], row['成交金额'], row['前收盘'],
                                    row['涨跌额'], row['涨跌幅'], date_str))

        print(f"数据成功更新至表 {table_name}.")
    except Exception as e:
        print(f"处理数据时出错: {e}")

def show_data_by_date(conn, stock_name, date):
    query = f"SELECT * FROM [{stock_name}] WHERE 日期 = ?"
    result = pd.read_sql_query(query, conn, params=(date,))
    if not result.empty:
        print(result[['日期', '股票代码', '名称', '开盘价', '最高价', '最低价', '收盘价', '成交量', '成交金额']])
    else:
        print("没有找到该日期的数据。")


def show_dates_above_close_price(conn, stock_name, price):
    query = f"SELECT 日期, 收盘价 FROM [{stock_name}] WHERE 收盘价 > ?"
    result = pd.read_sql_query(query, conn, params=(price,))
    if not result.empty:
        print(result)
    else:
        print("没有收盘价高于该价格的日期。")


def show_dates_above_price_volatility(conn, stock_name, volatility):
    query = f"SELECT 日期, (最高价 - 最低价) AS 波动 FROM [{stock_name}] WHERE (最高价 - 最低价) > ?"
    result = pd.read_sql_query(query, conn, params=(volatility,))
    if not result.empty:
        print(result)
    else:
        print("没有股价波动高于该值的日期。")


def show_dates_above_volume(conn, stock_name, volume):
    query = f"SELECT 日期, 成交量 FROM [{stock_name}] WHERE 成交量 > ?"
    result = pd.read_sql_query(query, conn, params=(volume,))
    if not result.empty:
        print(result)
    else:
        print("没有成交量高于该值的日期。")


def show_dates_above_turnover(conn, stock_name, turnover):
    query = f"SELECT 日期, 成交金额 FROM [{stock_name}] WHERE 成交金额 > ?"
    result = pd.read_sql_query(query, conn, params=(turnover,))
    if not result.empty:
        print(result)
    else:
        print("没有成交额高于该值的日期。")


def plot_close_prices(conn, stock_name):
    query = f"SELECT 日期, 收盘价 FROM [{stock_name}]"
    result = pd.read_sql_query(query, conn)

    if not result.empty:
        result['日期'] = pd.to_datetime(result['日期'])
        result.dropna(subset=['收盘价'], inplace=True)

        # 确保数据按照日期排序
        result.sort_values(by='日期', inplace=True)

        # 分段绘图，避免跨表连接
        plt.figure(figsize=(12, 6))
        plt.plot(result['日期'], result['收盘价'], label=f'{stock_name} 收盘价', color='blue')
        plt.title(f"{stock_name} 的所有日期收盘价格")
        plt.xlabel('日期')
        plt.ylabel('收盘价')

        # 美化时间轴
        plt.xticks(rotation=45)
        plt.gca().xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m-%d'))
        plt.gca().xaxis.set_major_locator(mdates.DayLocator(interval=365))

        # 添加鼠标悬停信息
        cursor = mplcursors.cursor(hover=True)
        cursor.connect("add", lambda sel: sel.annotation.set_text(
            f"日期: {result['日期'].iloc[int(sel.index)]}\n价格: {result['收盘价'].iloc[int(sel.index)]:,.2f}"
        ))

        plt.legend()
        plt.tight_layout()
        plt.savefig(f"{stock_name}_close_prices.png")
        plt.show()
    else:
        print("没有可用的收盘价格数据。")


def plot_weekly_close_prices(conn, stock_name):
    query = f"SELECT 日期, 收盘价 FROM [{stock_name}]"
    result = pd.read_sql_query(query, conn)
    result['日期'] = pd.to_datetime(result['日期'])

    if not result.empty:
        # 清理数据，去除NaN
        result.dropna(subset=['收盘价'], inplace=True)  # 去除收盘价为空的行

        weekly_last = result.set_index('日期').resample('W-Mon').last()

        plt.figure(figsize=(12, 6))
        plt.plot(weekly_last.index, weekly_last['收盘价'], label='每周最后交易日收盘价', color='orange')
        plt.title(f"{stock_name} 每周最后交易日的收盘价格")
        plt.xlabel('日期')
        plt.ylabel('收盘价')

        plt.xticks(rotation=45)

        cursor = mplcursors.cursor(hover=True)
        cursor.connect("add", lambda sel: sel.annotation.set_text(
            f"日期: {weekly_last.index[int(sel.index)]}\n价格: {weekly_last['收盘价'].iloc[int(sel.index)]:,.2f}"
        ))

        plt.legend()
        plt.tight_layout()
        plt.savefig(f"{stock_name}_weekly_close_prices.png")
        plt.show()
    else:
        print("没有可用的每周收盘价格数据。")


def plot_monthly_close_prices(conn, stock_name):
    query = f"SELECT 日期, 收盘价 FROM [{stock_name}]"
    result = pd.read_sql_query(query, conn)
    result['日期'] = pd.to_datetime(result['日期'])

    if not result.empty:
        # 清理数据，去除NaN
        result.dropna(subset=['收盘价'], inplace=True)  # 去除收盘价为空的行

        monthly_last = result.set_index('日期').resample('ME').last()

        plt.figure(figsize=(12, 6))
        plt.plot(monthly_last.index, monthly_last['收盘价'], label='每月最后交易日收盘价', color='green')
        plt.title(f"{stock_name} 每月最后交易日的收盘价格")
        plt.xlabel('日期')
        plt.ylabel('收盘价')

        plt.xticks(rotation=45)

        cursor = mplcursors.cursor(hover=True)
        cursor.connect("add", lambda sel: sel.annotation.set_text(
            f"日期: {monthly_last.index[int(sel.index)]}\n价格: {monthly_last['收盘价'].iloc[int(sel.index)]:,.2f}"
        ))

        plt.legend()
        plt.tight_layout()
        plt.savefig(f"{stock_name}_monthly_close_prices.png")
        plt.show()
    else:
        print("没有可用的每月收盘价格数据。")


def main():
    db_file = "stocks.db"
    csv_files = ["600519.csv", "000858.csv"]
    new_csv_files = ["600519_new.csv", "000858_new.csv"]
    stock_codes = ["600519", "000858"]
    stock_names = ["贵州茅台", "五粮液"]

    # 加载旧数据到 SQLite 数据库
    for csv_file, table_name in zip(csv_files, stock_codes):
        load_data(csv_file, f"stock_data_{table_name}")

    # 加载新数据到 SQLite 数据库
    for csv_file, table_name, stock_code, stock_name in zip(new_csv_files, stock_codes, stock_codes, stock_names):
        clean_and_load_data(csv_file, f"stock_data_{table_name}", stock_code, stock_name)

    with sqlite3.connect(db_file) as conn:
        while True:
            stock_choice = input("请选择股票（600519, 000858）或输入 'exit' 退出: ")
            if stock_choice in ['600519', '000858']:
                stock_name = f"stock_data_{stock_choice}"
                while True:
                    print("\n选择功能:")
                    print("1. 显示某个日期的当日数据")
                    print("2. 显示收盘价高于某个价格的所有日期")
                    print("3. 显示股价波动高于某个值的所有日期")
                    print("4. 显示成交量高于某个值的所有日期")
                    print("5. 显示成交额高于某个值的所有日期")
                    print("6. 绘制所有日期的收盘价格")
                    print("7. 绘制每周最后一个有效交易日的收盘价格")
                    print("8. 绘制每月最后一个有效交易日的收盘价格")
                    print("9. 返回股票选择")

                    choice = input("请输入您的选择（1-9）：")

                    if choice == '1':
                        date = input("请输入日期（格式: YYYY-MM-DD）：")
                        show_data_by_date(conn, stock_name, date)
                    elif choice == '2':
                        price = float(input("请输入收盘价："))
                        show_dates_above_close_price(conn, stock_name, price)
                    elif choice == '3':
                        volatility = float(input("请输入波动值："))
                        show_dates_above_price_volatility(conn, stock_name, volatility)
                    elif choice == '4':
                        volume = int(input("请输入成交量："))
                        show_dates_above_volume(conn, stock_name, volume)
                    elif choice == '5':
                        turnover = float(input("请输入成交额："))
                        show_dates_above_turnover(conn, stock_name, turnover)
                    elif choice == '6':
                        plot_close_prices(conn, stock_name)
                    elif choice == '7':
                        plot_weekly_close_prices(conn, stock_name)
                    elif choice == '8':
                        plot_monthly_close_prices(conn, stock_name)
                    elif choice == '9':
                        break
                    else:
                        print("无效选择，请重新输入。")
            elif stock_choice.lower() == 'exit':
                print("退出程序。")
                break
            else:
                print("无效的股票选择，请重新输入。")


if __name__ == "__main__":
    main()
