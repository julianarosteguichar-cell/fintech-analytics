import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from engine import simulate, reconcile, money, signals, export, METHODS, QUERY

st.set_page_config(page_title="Fintech Analytics · Pagos", page_icon="◈", layout="wide")
st.markdown("""<style>
.block-container {max-width:1400px;padding-top:2.6rem}
.hero{background:#102b43;color:white;border-radius:18px;padding:24px 30px;margin:0 0 18px;
background-image:radial-gradient(ellipse at top right,#135b64,transparent 65%)}
.hero b{font-size:12px;letter-spacing:2px;color:#86e2cd}
.hero h1{color:white;font-size:34px;letter-spacing:-1px;padding:5px 0}
.hero span{font-size:15px;color:#d4e7ef}
[data-testid="stMetricValue"]{font-size:clamp(19px,2vw,29px);font-weight:650}
[data-testid="stMetric"]{background:white;border-radius:14px}
</style><div class="hero"><b>◈ &nbsp; FINTECH ANALYTICS &nbsp; / &nbsp; DEMO CON DATOS SINTÉTICOS</b>
<h1>Operaciones de pago</h1><span>100.000 intentos · Argentina · Importes en ARS · Julio a septiembre de 2026</span></div>""",
            unsafe_allow_html=True)


@st.cache_data(show_spinner="Conciliando los abonos en SQL…")
def load():
    p, s = simulate()
    return p, reconcile(p, s), s


p, a, s = load()
lo, hi = p.fecha.min().date(), p.fecha.max().date()
c1, c2, c3 = st.columns([1.4, 1, 1])
dates = c1.date_input("Período del pago", (lo, hi), min_value=lo, max_value=hi, format="DD/MM/YYYY")
method = c2.selectbox("Medio de pago", ["Todos"] + METHODS)
sector = c3.selectbox("Rubro", ["Todos"] + sorted(p.rubro.unique()))
if len(dates) != 2:
    st.info("Elegí la fecha final del período.")
    st.stop()
mask = (p.fecha >= pd.Timestamp(dates[0])) & (p.fecha < pd.Timestamp(dates[1]) + pd.Timedelta(days=1))
if method != "Todos":
    mask &= p.medio == method
if sector != "Todos":
    mask &= p.rubro == sector
p = p[mask]
a = a[a.id.isin(p.id)]
if p.empty:
    st.info("Sin operaciones para estos filtros.")
    st.stop()
bad = a[a.resultado != "Conciliado"].copy()
rejected = p[p.estado == "Rechazado"]


def count(n):
    return f"{n:,}".replace(",", ".")


def pct(x):
    return f"{x:.2%}".replace(".", ",")


def cards(*pairs):
    for col, (name, val) in zip(st.columns(len(pairs)), pairs):
        col.metric(name, val, border=True)


def table(df, name):
    nice = df.copy()
    for key in ["importe", "esperado", "recibido", "diferencia", "comision", "costo", "abono"]:
        if key in nice:
            nice[key] = nice[key].map(money)
    nice.columns = [k.replace("_", " ").capitalize() for k in nice]
    st.dataframe(nice, hide_index=True, width="stretch", height="auto")
    st.download_button("Descargar CSV · " + name, export(df), name + ".csv", "text/csv")


cards(("Intentos", count(len(p))), ("Aprobación", pct(len(a)/len(p))),
      ("Volumen aprobado", "$ " + f"{a.importe.sum()/1e8:,.2f}".translate(str.maketrans(",.", ".,")) + " M"),
      ("Pagos con diferencia", count(len(bad))))
page = st.segmented_control("Análisis", ["Resumen", "Conciliación", "Riesgo", "Margen", "Método"],
                            default="Resumen", label_visibility="collapsed")
if page in (None, "Resumen"):
    daily = p.assign(aprobado=p.estado.eq("Aprobado")).groupby(p.fecha.dt.normalize()).aprobado.agg(["mean", "size"])
    low = daily["mean"].idxmin()
    peak = rejected[rejected.fecha.dt.normalize() == low]
    left, right = st.columns([1.8, 1])
    with left.container(border=True):
        st.subheader("Aprobación diaria")
        st.caption("Porcentaje de intentos aprobados · mínimo del período en naranja")
        fig = go.Figure(go.Scatter(x=daily.index, y=daily["mean"], fill="tozeroy",
            mode="lines+markers", marker_size=5, line_color="#00877c", fillcolor="rgba(0,135,124,.09)",
            hovertemplate="%{x|%d/%m} · %{y:.2%}<extra></extra>"))
        fig.add_scatter(x=[low], y=[daily.loc[low,"mean"]], mode="markers",
                        marker=dict(size=12, color="#de772c"), hoverinfo="skip")
        fig.update_layout(showlegend=False, height=265, margin=dict(l=5,r=12,t=10,b=5),
                          xaxis=dict(tickformat="%d/%m", nticks=7),
                          yaxis=dict(tickformat=".0%", range=[max(0,daily["mean"].min()-.05),1]))
        st.plotly_chart(fig, width="stretch", config={"displayModeBar":False})
    with right.container(border=True):
        st.subheader("Motivos de rechazo")
        st.caption(count(len(rejected)) + " intentos rechazados en el período")
        for reason, n in rejected.motivo.value_counts().items():
            st.progress(float(n/len(rejected)), text=f"{reason} · {count(n)}")
    if len(peak):
        st.info(f"El {low:%d/%m} se aprobó el {pct(daily.loc[low,'mean'])} de los {count(daily.loc[low,'size'])} intentos. "
                f"Principal motivo de rechazo ese día en el segmento elegido: {peak.motivo.mode().iloc[0].lower()}.")
    with st.expander("Explorar rechazos por medio de pago"):
        table(rejected[["id","fecha","medio","rubro","importe","motivo"]], "rechazos")
elif page == "Conciliación":
    st.subheader("Cruce de pagos y liquidaciones")
    st.caption("Recibido menos esperado. Un saldo negativo indica que falta dinero por acreditar al comercio.")
    kind = st.radio("Tipo de caso", ["Todos", "Faltante", "Duplicado", "Importe distinto"], horizontal=True)
    if kind != "Todos":
        bad = bad[bad.resultado == kind]
    cards(("Casos", count(len(bad))), ("Desvío absoluto", money(bad.diferencia.abs().sum())),
          ("Saldo neto", money(bad.diferencia.sum())))
    if bad.empty:
        st.success("No hay diferencias para esta selección.")
    else:
        bad = bad.sort_values("diferencia", key=abs, ascending=False)
        case = st.selectbox("Inspeccionar ID de pago · mayor desvío primero", bad.id.tolist())
        row = bad[bad.id == case].iloc[0]
        st.write(f"**{row.resultado}** · Pago {money(row.importe)} − comisión {money(row.comision)} "
                 f"= esperado {money(row.esperado)}. Recibido {money(row.recibido)} en {row.movimientos} abonos.")
        with st.expander("Ver abonos originales"):
            if row.movimientos:
                table(s[s.id == case], "abonos")
            else:
                st.write("No se registró ningún abono.")
        table(bad[["id","fecha","medio","resultado","esperado","recibido","diferencia"]], "diferencias")
elif page == "Riesgo":
    st.subheader("Operaciones para revisión")
    st.caption("Regla ilustrativa sobre pagos aprobados. Una señal no confirma fraude.")
    threshold = st.slider("Importe mínimo en ARS", 50000, 500000, 150000, 25000)
    flagged = signals(a, threshold)
    st.write(f"**{count(len(flagged))} pagos** superan o igualan el umbral y se hicieron desde un dispositivo nuevo o entre las 00:00 y las 05:59.")
    table(flagged[["id","fecha","medio","importe","dispositivo_nuevo","madrugada"]], "revision")
elif page == "Margen":
    st.subheader("Economía por medio de pago")
    st.caption("Margen de contribución sobre pagos aprobados antes de costos fijos, impuestos y ajustes de liquidación.")
    group = a.groupby("medio")[["importe","comision","costo"]].sum()
    group["margen"] = group.comision - group.costo
    cards(("Comisiones", money(group.comision.sum())), ("Costos variables", money(group.costo.sum())),
          ("Contribución", money(group.margen.sum())))
    st.bar_chart(group.margen/100, color="#00877c", horizontal=True, x_label="Contribución en ARS", height=240)
    detail = group.reset_index()
    detail["margen_ars"] = detail.pop("margen") / 100
    table(detail, "margen")
else:
    st.subheader("Cómo leer la demo")
    st.write("Simulación reproducible con semilla 42. Cada intento tiene un ID único. Los abonos son brutos de ajustes y netos de comisión. Se supone que venció el plazo de liquidación de todos los pagos.")
    st.write("El 06/09 se simuló una falla de red en crédito. Filtrá ese medio en Resumen para medir su impacto. En Conciliación, los duplicados tienen prioridad sobre diferencias de importe.")
    st.write("El desvío absoluto suma las diferencias sin compensarlas. El saldo neto sí compensa excedentes con faltantes. Ninguna de estas métricas equivale por sí sola a una pérdida.")
    st.code(QUERY, language="sql")
    st.download_button("Exportar intentos filtrados", export(p), "pagos.csv", "text/csv")
    st.download_button("Exportar abonos de esos pagos", export(s[s.id.isin(p.id)]), "abonos.csv", "text/csv")
