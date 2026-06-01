import streamlit as st
import pandas as pd
import plotly.express as px
import re
import numpy as np

# --- Función Auxiliar para formatear números grandes ---
def formato_dinero(numero):
    if numero >= 1_000_000_000:
        return f"${numero/1_000_000_000:.2f}B"
    elif numero >= 1_000_000:
        return f"${numero/1_000_000:.2f}M"
    else:
        return f"${numero:,.2f}"

# ──────────────────────────────────────────────────────────────────────────────
# 1. Configuración de la página
# ──────────────────────────────────────────────────────────────────────────────
st.set_page_config(page_title="Dashboard Pricing B2B", layout="wide")
st.title("📊 Centro de Mando: Análisis de Inventario y Pricing")

# ──────────────────────────────────────────────────────────────────────────────
# 2. Ingesta de Datos (cacheada – se lee el Excel una sola vez)
# ──────────────────────────────────────────────────────────────────────────────
@st.cache_data
def cargar_datos():
    df = pd.read_excel('base_datos.xlsx', engine='openpyxl')
    df['Margen_Actual_%'] = (
        ((df['Vpl'] - df['Cpl']) / df['Vpl'].replace(0, 1)) * 100
    ).round(2)
    return df

df_principal = cargar_datos()

# ──────────────────────────────────────────────────────────────────────────────
# 3. Filtros Dinámicos (Sidebar) – compartidos por ambas pestañas
# ──────────────────────────────────────────────────────────────────────────────
st.sidebar.header("🎛️ Filtros Dinámicos")
proveedores = st.sidebar.multiselect("Proveedor", df_principal['Proveedor'].unique())
lineas      = st.sidebar.multiselect("Línea",     df_principal['Linea'].unique())
familias    = st.sidebar.multiselect("Familia",   df_principal['Familia'].unique())

df_filtrado = df_principal.copy()
if proveedores:
    df_filtrado = df_filtrado[df_filtrado['Proveedor'].isin(proveedores)]
if lineas:
    df_filtrado = df_filtrado[df_filtrado['Linea'].isin(lineas)]
if familias:
    df_filtrado = df_filtrado[df_filtrado['Familia'].isin(familias)]

# ──────────────────────────────────────────────────────────────────────────────
# 4. Pestañas principales
# ──────────────────────────────────────────────────────────────────────────────
tab1, tab2, tab3 = st.tabs([
    "📊 Visión Global",
    "💼 Simulador B2B",
    "🆕 Referencias Creadas"
])

# ══════════════════════════════════════════════════════════════════════════════
# TAB 1 – DASHBOARD / VISIÓN GLOBAL
# ══════════════════════════════════════════════════════════════════════════════
with tab1:

    # --- KPIs ---
    st.markdown("### Indicadores Clave")
    col1, col2, col3, col4 = st.columns(4)

    valor_inventario_total = df_filtrado['Importe_Stock_Fisico'].sum()
    stock_nacional_total   = df_filtrado['Stock_Nacional'].sum()
    cobertura_promedio     = df_filtrado['Cobertura'].mean()

    vpl_total = df_filtrado['Vpl'].sum()
    cpl_total = df_filtrado['Cpl'].sum()
    margen_promedio_global = ((vpl_total - cpl_total) / vpl_total * 100) if vpl_total > 0 else 0

    col1.metric("Valor Inventario Físico",    formato_dinero(valor_inventario_total))
    col2.metric("Margen Promedio",             f"{margen_promedio_global:.2f}%")
    col3.metric("Stock Nacional (Unidades)",   f"{stock_nacional_total:,.0f}")
    col4.metric("Cobertura Promedio",          f"{cobertura_promedio:.2f} Meses")

    st.markdown("---")

    # --- Gráficos principales ---
    col_graf1, col_graf2 = st.columns(2)

    with col_graf1:
        st.markdown("#### Valor de Inventario por Proveedor (Treemap)")
        df_prov_inv = (
            df_filtrado.groupby('Proveedor')['Importe_Stock_Fisico']
            .sum()
            .reset_index()
        )
        df_prov_inv = df_prov_inv[df_prov_inv['Importe_Stock_Fisico'] > 0]
        fig_tree = px.treemap(df_prov_inv, path=['Proveedor'], values='Importe_Stock_Fisico')
        st.plotly_chart(fig_tree, use_container_width=True)

    with col_graf2:
        st.markdown("#### Margen Promedio por Línea")
        df_linea_margen = df_filtrado.groupby('Linea')[['Vpl', 'Cpl']].sum().reset_index()
        df_linea_margen['Margen_Ponderado_%'] = (
            ((df_linea_margen['Vpl'] - df_linea_margen['Cpl'])
             / df_linea_margen['Vpl'].replace(0, 1)) * 100
        ).round(2)
        fig_bar = px.bar(df_linea_margen, x='Linea', y='Margen_Ponderado_%', text_auto='.2f')
        st.plotly_chart(fig_bar, use_container_width=True)

    st.markdown("---")

    # --- Rankings operativos ---
    st.markdown("### Rankings Operativos")
    col_top1, col_top2 = st.columns(2)
    cols_ranking = ['Item', 'Descripción', 'Proveedor', 'Cobertura', 'Stock_Nacional']

    with col_top1:
        st.markdown("**🔥 Top 10: Mayor Stock (Unidades)**")
        st.dataframe(df_filtrado.nlargest(10, 'Stock_Nacional')[cols_ranking],
                     hide_index=True)

    with col_top2:
        st.markdown("**⚠️ Top 10: Coberturas Altas (Meses de Stock)**")
        st.dataframe(df_filtrado.nlargest(10, 'Cobertura')[cols_ranking],
                     hide_index=True)

    st.markdown("---")

    # --- Detalle completo ---
    st.markdown("### Detalle de Materiales Filtrados")
    columnas_vista = [
        'Item', 'Descripción', 'Proveedor', 'Linea', 'Familia',
        'Stock_Nacional', 'Importe_Stock_Fisico', 'Cobertura',
        'Cpl', 'Vpl', 'Margen_Actual_%'
    ]
    st.dataframe(df_filtrado[columnas_vista], use_container_width=True, hide_index=True)


# ══════════════════════════════════════════════════════════════════════════════
# TAB 2 – SIMULADOR B2B
# ══════════════════════════════════════════════════════════════════════════════
with tab3:

    st.markdown("### 🆕 Referencias Creadas (Últimos 7 días)")

    try:

        df_ref = df_principal.copy()

        df_ref['Fecha_creación'] = pd.to_datetime(
            df_ref['Fecha_creación'],
            errors='coerce'
        )

        hoy = pd.Timestamp.today().normalize()
        fecha_inicio = hoy - pd.Timedelta(days=7)

        df_ref = df_ref[
            (df_ref['Fecha_creación'] >= fecha_inicio) &
            (df_ref['Fecha_creación'] <= hoy)
        ].copy()

        # Calcular margen
        df_ref['Margen_%'] = np.where(
            df_ref['Vpl'] > 0,
            ((df_ref['Vpl'] - df_ref['Cpl']) / df_ref['Vpl']) * 100,
            0
        ).round(2)

        # Validar diferencias entre divisiones
        df_ref['Diferencia_Div'] = np.where(
            df_ref['Cdiv'] != df_ref['Vdiv'],
            '⚠️ Diferente',
            'OK'
        )

        st.metric(
            "Referencias creadas últimos 7 días",
            len(df_ref)
        )

        # KPI diferencias
        diferencias = (df_ref['Cdiv'] != df_ref['Vdiv']).sum()

        st.metric(
            "Referencias con división diferente",
            diferencias
        )

        columnas_ref = [
            'Item',
            'Alterno',
            'CAV',
            'Linea',
            'Familia',
            'Nombre_Proveedor',
            'Fecha_creación',
            'Cdiv',
            'Cpl',
            'Vdiv',
            'Vpl',
            'Margen_%',
            'Diferencia_Div'
        ]

        # Función de colores para margen
        def colorear_margen(valor):

            if pd.isna(valor):
                return ''

            if valor < 0:
                return 'background-color:#ffb3b3;color:black'

            elif valor <= 12:
                return 'background-color:#ffd699;color:black'

            else:
                return 'background-color:#b7f0b1;color:black'

        # Función para diferencias de división
        def colorear_div(valor):

            if valor == '⚠️ Diferente':
                return 'background-color:#ff4d4d;color:white;font-weight:bold'

            return ''

        st.dataframe(
            df_ref[columnas_ref]
            .style
            .map(colorear_margen, subset=['Margen_%'])
            .map(colorear_div, subset=['Diferencia_Div']),
            use_container_width=True,
            hide_index=True
        )

    except Exception as e:

        st.error(
            f"Error al cargar referencias creadas: {e}"
        )