import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px

st.title("三角相図ジェネレーター")
st.markdown("Excelファイルの1列目から化合物候補を自動抽出し、基底変換された三角相図を作成します。")

uploaded_file = st.file_uploader("Excelファイルをアップロード（列順：ラベル, Sr, Mo, O）", type=["xlsx"])

# 三角相図描画用関数
def draw_ternary(df, labels, coords, title, axis_names):
    colors = px.colors.qualitative.Vivid
    color_map = {label: colors[i % len(colors)] for i, label in enumerate(labels)}

    fig = go.Figure()
    for i in range(len(coords)):
        fig.add_trace(go.Scatterternary(
            a=[coords[i, 0]],
            b=[coords[i, 1]],
            c=[coords[i, 2]],
            mode='markers',
            marker=dict(
                symbol='circle',
                size=10,
                color=color_map[labels.iloc[i]],
                line=dict(width=2, color='black')
            ),
            name=labels.iloc[i],
            cliponaxis=False
        ))

    fig.update_layout(
        title=title,
        ternary=dict(
            sum=1,
            aaxis=dict(title=axis_names[0]),
            baxis=dict(title=axis_names[1]),
            caxis=dict(title=axis_names[2])
        ),
        font=dict(size=14)
    )
    return fig

if uploaded_file is not None:
    try:
        df = pd.read_excel(uploaded_file)
        labels = df.iloc[:, 0]
        sr = df.iloc[:, 1]
        mo = df.iloc[:, 2]
        o = df.iloc[:, 3]
        compositions = np.vstack([sr, mo, o]).T
        normalized = compositions / compositions.sum(axis=1, keepdims=True)

        # --- Sr-Mo-O三角相図 ---
        st.subheader("① Sr-Mo-O三角相図")
        fig_default = draw_ternary(df, labels, normalized, "Sr-Mo-O三角相図", ["Sr", "Mo", "O"])
        st.plotly_chart(fig_default, use_container_width=True)

        # --- カスタム基底選択と変換 ---
        st.subheader("② カスタム基底による変換三角相図")

        compound_names = df.iloc[:, 0].unique().tolist()

        def get_composition_by_label(label):
            match = df[df.iloc[:, 0] == label]
            if not match.empty:
                return match.iloc[0, 1:4].tolist()
            return [None, None, None]

        name_a = st.selectbox("化合物Aを選択", compound_names, key="a")
        name_b = st.selectbox("化合物Bを選択", compound_names, key="b")
        name_c = st.selectbox("化合物Cを選択", compound_names, key="c")

        compound_A = get_composition_by_label(name_a)
        compound_B = get_composition_by_label(name_b)
        compound_C = get_composition_by_label(name_c)

        if None in (compound_A + compound_B + compound_C):
            st.info("すべての化合物を正しく選択してください。")
        else:
            basis_matrix = np.array([compound_A, compound_B, compound_C]).T
            if np.linalg.matrix_rank(basis_matrix) < 3:
                st.error("選ばれた3つの化合物は線形独立ではありません。別の組み合わせを選んでください。")
            else:
                inv_basis = np.linalg.inv(basis_matrix)
                new_coords = compositions @ inv_basis.T
                valid = np.all(new_coords >= 0, axis=1) & (np.sum(new_coords, axis=1) > 0)
                new_coords = new_coords[valid]
                labels_valid = labels[valid]
                new_coords /= new_coords.sum(axis=1, keepdims=True)
                fig_custom = draw_ternary(df, labels_valid, new_coords, "変換三角相図", [name_a, name_b, name_c])
                st.plotly_chart(fig_custom, use_container_width=True)

    except Exception as e:
        st.error(f"エラーが発生しました: {e}")
