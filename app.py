"""
工程材料碳足跡計算工具
Integrated Hybrid LCA — Streamlit 主程式
"""

import streamlit as st
import numpy as np
import pandas as pd
import plotly.express as px
import io
import logging

from core.calculator import HybridLCACalculator, Material, Product
from utils.data_loader import load_io_data, validate_io_data
from utils.exporter import export_to_excel, result_to_dataframes

logging.basicConfig(level=logging.INFO)

st.set_page_config(
    page_title="碳足跡計算工具",
    page_icon="🌿",
    layout="wide",
)

st.title("🌿 工程材料碳足跡計算工具")
st.caption("Integrated Hybrid LCA")

EMPTY_ROW = lambda: {"name": "", "unit": "", "sector": 0, "qty": None, "price": None}

if "calculator" not in st.session_state:
    st.session_state.calculator = None
if "result" not in st.session_state:
    st.session_state.result = None
if "sector_options" not in st.session_state:
    st.session_state.sector_options = [f"{i+1:03d}" for i in range(163)]
if "raw_rows" not in st.session_state:
    st.session_state.raw_rows = [EMPTY_ROW()]
if "energy_rows" not in st.session_state:
    st.session_state.energy_rows = [EMPTY_ROW()]
if "bpb_data" not in st.session_state:
    st.session_state.bpb_data = None
if "widget_version" not in st.session_state:
    st.session_state.widget_version = 0

with st.sidebar:
    st.header("IO 資料庫")
    from utils.template_generator import create_io_template, create_userinput_template

    # ── ① 預設值 ────────────────────────────
    st.markdown("**① 使用預設值**")
    st.caption("台灣主計總處 110 年產業關聯表（163 部門）")
    if st.button("載入預設 IO 資料", use_container_width=True):
        try:
            import numpy as np_lib, json
            from pathlib import Path
            data_dir = Path(__file__).parent / "data"
            npz = np_lib.load(data_dir / "tw110_io.npz")
            with open(data_dir / "tw110_sectors.json", encoding="utf-8") as _f:
                sector_names = json.load(_f)
            A_matrix = npz["A"].astype(float)
            B_IO_vec = npz["B"].astype(float)
            st.session_state.calculator     = HybridLCACalculator(A_matrix, B_IO_vec, sector_names)
            st.session_state.sector_options = sector_names
            st.success(f"✓ 預設資料載入完成（{len(sector_names)} 部門）")
        except Exception as e:
            st.error(f"載入失敗：{e}")

    st.divider()

    # ── ② 上傳自訂 IO 資料（含下載範本）──────
    st.markdown("**② 上傳自訂 IO 資料**")
    st.download_button(
        label="⬇️ 下載 IO 填報範本",
        data=create_io_template(),
        file_name="IO填報範本.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True,
    )
    io_file = st.file_uploader("上傳填妥的 IO Excel（含 IO_A、B_IO、Sector）", type=["xlsx", "xls"], key="io_upload")
    if io_file:
        try:
            with st.spinner("讀取中..."):
                A_matrix, B_IO_vec, sector_names = load_io_data(io_file)
                warns = validate_io_data(A_matrix, B_IO_vec, sector_names)
            for w in warns:
                st.warning(w)
            st.session_state.calculator     = HybridLCACalculator(A_matrix, B_IO_vec, sector_names)
            st.session_state.sector_options = sector_names
            st.success(f"✓ 載入完成（{len(sector_names)} 部門）")
        except Exception as e:
            st.error(f"載入失敗：{e}")


def render_material_table(rows_key, prefix):
    rows = st.session_state[rows_key]
    v = st.session_state.widget_version

    col_add, col_clr, _ = st.columns([1, 1, 4])
    with col_add:
        if st.button("＋ 新增", use_container_width=True, key=f"{prefix}_add"):
            rows.append(EMPTY_ROW())
            st.rerun()
    with col_clr:
        if st.button("清除全部", use_container_width=True, key=f"{prefix}_clr"):
            st.session_state[rows_key] = [EMPTY_ROW()]
            st.rerun()

    h1, h2, h3, h4, h5, h6 = st.columns([2, 3, 1, 1.2, 1.5, 0.5])
    h1.markdown("**名稱**"); h2.markdown("**對應 IO 部門**"); h3.markdown("**單位**")
    h4.markdown("**數量**"); h5.markdown("**單價 ($NTD/單位)**"); h6.markdown("**刪除**")

    to_delete = []
    for idx, row in enumerate(rows):
        c1, c2, c3, c4, c5, c6 = st.columns([2, 3, 1, 1.2, 1.5, 0.5])
        with c1:
            row["name"] = st.text_input("名稱", value=row["name"],
                label_visibility="collapsed", key=f"{prefix}_n{v}_{idx}")
        with c2:
            row["sector"] = st.selectbox("部門",
                range(len(st.session_state.sector_options)),
                format_func=lambda x: st.session_state.sector_options[x],
                index=min(row["sector"], len(st.session_state.sector_options) - 1),
                label_visibility="collapsed", key=f"{prefix}_s{v}_{idx}")
        with c3:
            row["unit"] = st.text_input("單位", value=row.get("unit", ""),
                label_visibility="collapsed", placeholder="單位",
                key=f"{prefix}_u{v}_{idx}")
        with c4:
            row["qty"] = st.number_input("數量", value=row["qty"],
                label_visibility="collapsed", placeholder="數量",
                key=f"{prefix}_q{v}_{idx}")
        with c5:
            row["price"] = st.number_input("單價", value=row["price"], min_value=0.0,
                label_visibility="collapsed", placeholder="單價",
                key=f"{prefix}_p{v}_{idx}")
        with c6:
            if st.button("✕", key=f"{prefix}_d{v}_{idx}", use_container_width=True):
                to_delete.append(idx)

    if to_delete:
        st.session_state[rows_key] = [
            r for i, r in enumerate(rows) if i not in to_delete
        ]
        st.rerun()


tab1, tab2, tab3 = st.tabs(["📋 輸入投入&產出資訊", "📊 計算結果", "🔍 明細"])

with tab1:

    # ── 匯入投入產出 Excel ──────────────────────
    with st.expander("📂 匯入投入產出 Excel", expanded=False):
        dl_col, up_col = st.columns(2)
        with dl_col:
            st.download_button(
                label="⬇️ 下載投入產出範本",
                data=create_userinput_template(),
                file_name="投入產出填報範本.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )
        with up_col:
            upload_ui = st.file_uploader("上傳填妥的 Excel", type=["xlsx"], key="ui_upload")

        if upload_ui:
            try:
                from utils.data_loader import parse_user_input
                prod_imp, raw_imp, energy_imp = parse_user_input(upload_ui)
                n_prod = 1 if prod_imp else 0
                st.success(f"讀取到：產品 {n_prod} 項，原物料 {len(raw_imp)} 項，能資源 {len(energy_imp)} 項")
                if st.button("套用"):
                    if prod_imp:
                        # 產品資訊帶入 session state，讓介面顯示
                        st.session_state["imp_product"] = prod_imp
                    st.session_state.raw_rows = [
                        {"name": m.name, "unit": m.unit,
                         "sector": m.sector_id,
                         "qty": m.quantity, "price": m.price}
                        for m in raw_imp
                    ] or [EMPTY_ROW()]
                    st.session_state.energy_rows = [
                        {"name": m.name, "unit": m.unit,
                         "sector": m.sector_id,
                         "qty": m.quantity, "price": m.price}
                        for m in energy_imp
                    ] or [EMPTY_ROW()]
                    st.session_state.widget_version += 1
                    st.rerun()
            except Exception as e:
                st.error(f"匯入失敗：{e}")

    st.divider()
    st.subheader("產品資訊")
    st.caption("📌 本系統用於分析 **1 單位產品** 的碳足跡，數量請填 1，單位請填宣告單位（如 M³、kg、件）。")

    # 若有匯入的產品資訊，帶入預設值
    imp_prod = st.session_state.get("imp_product", None)
    default_prod_name   = imp_prod["name"]    if imp_prod else "建設工程"
    default_prod_sector = imp_prod["sector"]  if imp_prod else 0
    default_prod_unit   = imp_prod["unit"]    if imp_prod else ""
    default_prod_qty    = imp_prod["qty"]     if imp_prod else 1.0
    default_prod_price  = imp_prod["price"]   if imp_prod else None

    v = st.session_state.widget_version
    c1, c2, c3, c4, c5 = st.columns([2, 3, 1, 1.2, 1.5])
    with c1:
        product_name = st.text_input("產品名稱", value=default_prod_name, key=f"prod_name_{v}")
    with c2:
        product_sector = st.selectbox(
            "對應 IO 部門",
            options=list(range(len(st.session_state.sector_options))),
            format_func=lambda x: st.session_state.sector_options[x],
            index=min(default_prod_sector, len(st.session_state.sector_options)-1),
            key=f"prod_sector_{v}",
        )
    with c3:
        product_unit = st.text_input("單位", value=default_prod_unit,
                                     placeholder="單位", key=f"prod_unit_{v}")
    with c4:
        product_qty = st.number_input("數量", min_value=0.0, max_value=1.0,
                                      value=1.0, key=f"prod_qty_{v}")
        if product_qty != 1.0:
            st.warning("數量請填 1，本系統僅分析 1 單位產品的碳足跡")
    with c5:
        product_price = st.number_input("單價 ($NTD/單位)", min_value=0.0,
                                        value=default_prod_price,
                                        placeholder="單價", step=1.0, key=f"prod_price_{v}")

    st.divider()
    st.subheader("原物料投入")
    st.caption("📌 請填入生產 **1 單位產品** 所需的各項原物料投入量。")
    render_material_table("raw_rows", "raw")

    st.divider()
    st.subheader("能資源投入")
    st.caption("📌 請填入生產 **1 單位產品** 所需的各項能源及資源投入量。")
    render_material_table("energy_rows", "energy")

    st.divider()

    # ── 步驟 1：產生 Bpb ─────────────────────
    if st.button("📊 產生 Bpb 矩陣", use_container_width=True):
        if not st.session_state.calculator:
            st.error("請先在左側載入 IO 資料庫")
        else:
            all_rows = st.session_state.raw_rows + st.session_state.energy_rows
            valid = [r for r in all_rows if r["name"] and (r["qty"] or 0) >= 0 and (r["price"] or 0) >= 0]
            if not valid:
                st.error("請至少輸入一項有效材料")
            else:
                calc = st.session_state.calculator
                prod_sid = product_sector + 1
                # 計算每個製程的 Bpb = price × B_IO[sector]
                bpb_rows = []
                for r in valid:
                    sid = r["sector"] + 1
                    price = float(r["price"] or 0)
                    bio = float(calc.B_IO[sid - 1]) if sid - 1 < len(calc.B_IO) else 0.0
                    bpb_rows.append({
                        "名稱": r["name"],
                        "Bpb": round(price * bio, 8),
                    })
                # 產品
                prod_price = float(product_price or 0)
                prod_bio   = float(calc.B_IO[prod_sid - 1]) if prod_sid - 1 < len(calc.B_IO) else 0.0
                bpb_rows.append({
                    "名稱": product_name,
                    "Bpb": round(prod_price * prod_bio, 8),
                })
                st.session_state.bpb_data = bpb_rows
                st.session_state.result = None  # 清除舊結果

    # ── 步驟 2：顯示 Bpb 表格，讓使用者確認/修改 ──
    if st.session_state.bpb_data:
        st.divider()
        st.subheader("Bpb 矩陣確認")
        st.caption("請確認或修改各製程的碳強度（Bpb），確認後按「開始計算碳足跡」。")

        edited = st.data_editor(
            pd.DataFrame(st.session_state.bpb_data),
            use_container_width=True,
            hide_index=True,
            disabled=["名稱"],   # 名稱不可編輯，Bpb 可修改
            column_config={
                "Bpb": st.column_config.NumberColumn(
                    "Bpb",
                    format="%.8f",
                    help="price × B_IO，可直接修改",
                )
            },
            key="bpb_editor",
        )
        st.session_state.bpb_data = edited.to_dict("records")

        st.divider()
        if st.button("🚀 開始計算碳足跡", type="primary", use_container_width=True):
            try:
                with st.spinner("計算中..."):
                    calc = st.session_state.calculator
                    all_rows = st.session_state.raw_rows + st.session_state.energy_rows
                    valid = [r for r in all_rows if r["name"] and (r["qty"] or 0) >= 0 and (r["price"] or 0) >= 0]
                    product = Product(product_name, product_sector + 1, float(product_price or 0))
                    materials = [
                        Material(
                            name=r["name"],
                            sector_id=r["sector"] + 1,
                            quantity=float(r["qty"] or 0),
                            price=float(r["price"] or 0),
                            unit=r.get("unit", ""),
                        ) for r in valid
                    ]

                    # 用使用者修改後的 Bpb 覆蓋計算器的 Bpb
                    bpb_values = [row["Bpb"] for row in st.session_state.bpb_data]
                    import numpy as np_bpb
                    custom_Bpb = np_bpb.array(bpb_values, dtype=float)

                    # 直接呼叫計算流程，注入自訂 Bpb
                    result = calc.calculate_with_custom_bpb(materials, product, custom_Bpb)
                    result.n_raw = len([r for r in st.session_state.raw_rows if r["name"]])
                    st.session_state.result = result
                st.success("✓ 計算完成！請切換至「計算結果」分頁")
            except Exception as e:
                st.error(f"計算錯誤：{e}")

with tab2:
    if not st.session_state.result:
        st.info("尚未計算，請至「輸入投入&產出資訊」分頁完成設定")
    else:
        r = st.session_state.result
        n_raw = getattr(r, "n_raw", len(r.material_names))

        # ── 1. 產品資訊卡 ────────────────────────────
        imp_prod = st.session_state.get("imp_product", None)
        prod_unit_display = st.session_state.get(
            f"prod_unit_{st.session_state.widget_version}", "")
        prod_qty_display = st.session_state.get(
            f"prod_qty_{st.session_state.widget_version}", 1.0)

        info_col1, info_col2, info_col3, info_col4 = st.columns(4)
        info_col1.metric("產品名稱", r.product_name)
        info_col2.metric("宣告單位", prod_unit_display or "—")
        info_col3.metric("數量", f"{prod_qty_display}")
        info_col4.metric("評估邊界", "搖籃到大門")

        st.divider()

        # ── 2. KPI（無箭頭、無 delta）───────────────
        k1, k2, k3 = st.columns(3)
        k1.metric("總碳排放量", f"{r.total_emission:,.4f} kg CO₂e")
        k2.metric("PBLCA", f"{r.process_total:,.4f} kg CO₂e")
        k3.metric("IOLCA", f"{r.io_total:,.4f} kg CO₂e")

        st.divider()

        # 分類能資源：部門 107（電力及蒸汽）算 Scope 2，其餘算 Scope 3
        ELEC_SECTOR_ID = 107
        raw_names = r.material_names[:n_raw]
        raw_em    = r.material_emissions[:n_raw]
        eng_names = r.material_names[n_raw:]
        eng_em    = r.material_emissions[n_raw:]

        energy_rows = st.session_state.get("energy_rows", [])
        scope2_em = 0.0
        scope3_eng_em = 0.0
        for i, (name, em) in enumerate(zip(eng_names, eng_em)):
            sid = (energy_rows[i]["sector"] + 1) if i < len(energy_rows) else 0
            if sid == ELEC_SECTOR_ID:
                scope2_em += float(em)
            else:
                scope3_eng_em += float(em)

        scope1 = r.product_emission
        scope2 = scope2_em
        scope3 = sum(float(e) for e in raw_em) + scope3_eng_em + float(r.io_total)

        # ── Scope 1/2/3 總覽 ─────────────────────────
        scope_df = pd.DataFrame({
            "Scope": ["Scope 1", "Scope 2", "Scope 3"],
            "說明": [
                "產品製造的直接排放",
                "產品製造的間接排放（電力）",
                "產品製造的其他上游間接排放",
            ],
            "碳排放量 (kg CO₂e)": [round(scope1, 4), round(scope2, 4), round(scope3, 4)],
        })
        st.subheader("Scope 1 / 2 / 3 總覽")
        st.dataframe(scope_df, use_container_width=True, hide_index=True,
                     column_config={"碳排放量 (kg CO₂e)": st.column_config.NumberColumn(format="%.4f")})

        st.divider()

        # ── 生命週期階段分析 ──────────────────────────
        TRANSPORT_IDX = list(range(120, 125))
        transport_em = sum(float(r.sector_emissions[i]) for i in TRANSPORT_IDX if i < len(r.sector_emissions))
        manufacture_em = r.product_emission + scope2  # 產品製造 + 電力（Scope 2）
        non_transport_io = sum(float(e) for i, e in enumerate(r.sector_emissions) if i not in TRANSPORT_IDX)
        raw_material_em = sum(float(e) for e in raw_em) + scope3_eng_em + non_transport_io

        lifecycle_df = pd.DataFrame({
            "生命週期階段": ["原物料生產", "原物料運輸", "製造"],
            "碳排放量 (kg CO₂e)": [round(raw_material_em, 4), round(transport_em, 4), round(manufacture_em, 4)],
        })
        st.subheader("生命週期階段分析")
        st.dataframe(lifecycle_df, use_container_width=True, hide_index=True,
                     column_config={"碳排放量 (kg CO₂e)": st.column_config.NumberColumn(format="%.4f")})

        st.divider()

        # ── 碳排放熱點 ────────────────────────────────
        st.subheader("碳排放熱點")

        proc_names = [f"{n}製造" for n in r.material_names] + [f"{r.product_name}製造"]
        proc_em    = [float(e) for e in r.material_emissions] + [r.product_emission]
        io_names   = list(r.sector_names)
        io_em      = [float(e) for e in r.sector_emissions]

        all_df = pd.DataFrame({
            "名稱": proc_names + io_names,
            "碳排放量 (kg CO₂e)": [round(e, 6) for e in proc_em + io_em],
        }).sort_values("碳排放量 (kg CO₂e)", ascending=False).reset_index(drop=True)
        all_df.index += 1

        top20 = all_df.head(20)
        fig_bar = px.bar(
            top20.sort_values("碳排放量 (kg CO₂e)"),
            x="碳排放量 (kg CO₂e)", y="名稱", orientation="h",
            color="碳排放量 (kg CO₂e)", color_continuous_scale="Blues",
        )
        fig_bar.update_layout(yaxis_title="", coloraxis_showscale=False, height=520)
        st.plotly_chart(fig_bar, use_container_width=True)
        st.dataframe(all_df.head(20), use_container_width=True,
                     column_config={"碳排放量 (kg CO₂e)": st.column_config.NumberColumn(format="%.6f")})

with tab3:
    if not st.session_state.result:
        st.info("尚未計算")
    else:
        r = st.session_state.result
        n_raw = getattr(r, "n_raw", len(r.material_names))

        raw_names = r.material_names[:n_raw]
        raw_em    = r.material_emissions[:n_raw]
        eng_names = r.material_names[n_raw:]
        eng_em    = r.material_emissions[n_raw:]

        # 建立明細 DataFrame，依照使用者分類
        rows_detail = []
        for name, em in zip(raw_names, raw_em):
            rows_detail.append({"類別": "原物料投入", "名稱": f"{name}製造", "碳排放量 (kg CO₂e)": round(float(em), 6)})
        for name, em in zip(eng_names, eng_em):
            rows_detail.append({"類別": "能資源投入", "名稱": f"{name}製造", "碳排放量 (kg CO₂e)": round(float(em), 6)})
        rows_detail.append({"類別": "產品", "名稱": f"{r.product_name}製造", "碳排放量 (kg CO₂e)": round(r.product_emission, 6)})
        for name, em in zip(r.sector_names, r.sector_emissions):
            rows_detail.append({"類別": "IO 部門", "名稱": name, "碳排放量 (kg CO₂e)": round(float(em), 6)})

        summary = pd.DataFrame(rows_detail)

        f1, f2, _ = st.columns([1, 1, 2])
        with f1:
            cats = st.multiselect("類別篩選", ["原物料投入", "能資源投入", "產品", "IO 部門"],
                                  default=["原物料投入", "能資源投入", "產品", "IO 部門"])
        with f2:
            sort_by = st.radio("排序", ["原始順序", "碳排放量大→小"], horizontal=True)

        df = summary[summary["類別"].isin(cats)].copy()
        if sort_by == "碳排放量大→小":
            df = df.sort_values("碳排放量 (kg CO₂e)", ascending=False)

        st.caption(f"共 {len(df)} 筆，非零 {(df['碳排放量 (kg CO₂e)'] != 0).sum()} 筆")
        st.dataframe(df, use_container_width=True, hide_index=True,
                     column_config={"碳排放量 (kg CO₂e)": st.column_config.NumberColumn(format="%.6f")})
