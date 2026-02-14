import streamlit as st
import pandas as pd
import math

# --- 設定 ---
st.set_page_config(page_title="割り勘精算アプリ", layout="wide")

# メンバー設定 (画像の通り)
MEMBERS = ["秋山", "加藤", "川本", "近藤"]

# --- 初期データの作成 ---
# アプリ起動時にデータがなければ空のデータフレームを作成
if "df" not in st.session_state:
    # 列の定義
    columns = ["日付", "内容", "値段", "支払った人"] + MEMBERS
    
    # サンプルデータ（画像の1行目を再現）
    data = [
        ["2月13日", "MBarグラブ（時間）", 55120, "加藤", True, True, True, True],
        ["2月13日", "グラブ1（時間）", 55120, "川本", True, True, True, True],
    ]
    
    st.session_state.df = pd.DataFrame(data, columns=columns)

# --- タイトル ---
st.title("💰 割り勘精算・立替管理アプリ")
st.markdown("画像のようなUIで、日別の支払いを入力し、最終的な貸借を集計します。")

# --- メイン入力エリア (st.data_editor) ---
st.subheader("1. 支出の入力")
st.info("下の表に直接入力・追加・削除ができます。参加したメンバーにチェックを入れてください。")

# データエディタの設定
column_config = {
    "日付": st.column_config.TextColumn("日付", default="2月13日"),
    "内容": st.column_config.TextColumn("内容", width="medium"),
    "値段": st.column_config.NumberColumn("値段", format="%d 円", min_value=0),
    "支払った人": st.column_config.SelectboxColumn("支払った人", options=MEMBERS, required=True),
}

# メンバーの列はチェックボックスとして設定
for member in MEMBERS:
    column_config[member] = st.column_config.CheckboxColumn(member, default=True)

# 編集可能なデータフレームを表示
edited_df = st.data_editor(
    st.session_state.df,
    column_config=column_config,
    num_rows="dynamic", # 行の追加削除を許可
    use_container_width=True,
    hide_index=True
)

# セッション状態を更新
st.session_state.df = edited_df

# --- 計算ロジック ---
# 最終集計用のマトリクスを初期化 (行: 支払った人, 列: 消費した人)
final_matrix = pd.DataFrame(0.0, index=MEMBERS, columns=MEMBERS)

# 詳細計算用のリスト
details = []

for index, row in edited_df.iterrows():
    try:
        price = float(row["値段"])
        payer = row["支払った人"]
        
        # 参加者（チェックがついている人）を特定
        participants = [m for m in MEMBERS if row[m]]
        count = len(participants)
        
        if count > 0 and payer in MEMBERS:
            amount_per_person = price / count
            
            # 詳細ログ用データ
            detail_row = {
                "日付": row["日付"],
                "内容": row["内容"],
                "支払った人": payer,
                "総額": price,
                "一人当たり": amount_per_person
            }
            
            # マトリクスへの加算ロジック
            for member in MEMBERS:
                val = 0
                if member in participants:
                    val = amount_per_person
                    # payerがmemberのために払った金額を加算
                    # ※ 自分自身の分は債権債務にならないが、画像の「表計算」を再現するため計算に含める
                    final_matrix.loc[payer, member] += val
                
                # 詳細テーブル用
                detail_row[f"{member}(負担)"] = val if member in participants else 0
            
            details.append(detail_row)
            
    except (ValueError, TypeError):
        continue # 入力が不完全な行はスキップ

# --- 集計結果の表示 ---
st.divider()
st.subheader("2. 自動計算結果 (詳細)")

# 計算後の詳細テーブルを表示（画像のオレンジ色の部分のようなイメージ）
if details:
    details_df = pd.DataFrame(details)
    # 表示用にフォーマット
    st.dataframe(details_df.style.format(precision=0), use_container_width=True)

# --- 最終集計 (誰が誰に払うか) ---
st.divider()
st.subheader("3. 最終集計（貸借マトリクス）")
st.caption("行（横）が『立て替えた人』、列（縦）が『借りのある人』です。斜線は自分の分です。")

# 整数に丸める
final_matrix_int = final_matrix.astype(int)

# 斜線（自分自身の支払い）を表現するために文字型に変換して処理することも可能ですが、
# ここでは計算のために数値のまま表示し、スタイルでハイライトします。
def highlight_diagonal(x):
    df_styler = pd.DataFrame('', index=x.index, columns=x.columns)
    # 対角線（自分→自分）に色をつける、または「斜線」とみなすスタイル
    for i in range(len(df_styler.index)):
        df_styler.iloc[i, i] = 'background-color: #e6e6e6; color: #999999;' 
    return df_styler

st.dataframe(
    final_matrix_int.style.apply(highlight_diagonal, axis=None), 
    use_container_width=True
)

# --- おまけ：ネット清算額（相殺後） ---
st.subheader("4. 結局、誰が誰にいくら渡せばいい？（相殺後）")
st.caption("上記の表をすべて相殺し、最小限のお金の移動を計算します。")

net_balance = {m: 0 for m in MEMBERS}
for payer in MEMBERS:
    for debtor in MEMBERS:
        amount = final_matrix.loc[payer, debtor]
        if payer != debtor:
            net_balance[payer] += amount # 建て替えたのでプラス
            net_balance[debtor] -= amount # 借りたのでマイナス

# プラスの人は受け取る側、マイナスの人は払う側
receivers = {k: v for k, v in net_balance.items() if v > 0}
payers = {k: v for k, v in net_balance.items() if v < 0}

for p_name, p_amount in payers.items():
    amount_to_pay = abs(p_amount)
    for r_name in list(receivers.keys()):
        if amount_to_pay <= 0:
            break
        
        r_amount = receivers[r_name]
        if r_amount > 0:
            payment = min(amount_to_pay, r_amount)
            st.success(f"**{p_name}** は **{r_name}** に **{int(payment):,} 円** 渡す")
            
            amount_to_pay -= payment
            receivers[r_name] -= payment