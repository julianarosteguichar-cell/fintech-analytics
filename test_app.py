import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest
from engine import simulate, reconcile, signals, export


def test_reconciliation():
    p, s = simulate()
    a = reconcile(p, s)
    assert len(a) == p.estado.eq("Aprobado").sum()
    assert a.id.is_unique
    assert a.recibido.sum() == s.abono.sum()
    assert (a.esperado == a.importe - a.comision).all()
    assert a.diferencia.sum() == s.abono.sum() - a.esperado.sum()
    assert a.resultado.value_counts().to_dict() == {
        "Conciliado": 90747, "Duplicado": 383, "Faltante": 751, "Importe distinto": 663}
    assert a.loc[a.resultado == "Conciliado","diferencia"].eq(0).all()
    assert a.loc[a.resultado == "Duplicado","movimientos"].eq(2).all()
    assert a.loc[a.resultado == "Faltante","recibido"].eq(0).all()
    assert a.diferencia.abs().sum() == 4302920217


def test_orphan():
    p, s = simulate(100)
    s.loc[0, "id"] = -1
    with pytest.raises(ValueError):
        reconcile(p, s)


def test_threshold():
    df = pd.DataFrame(dict(importe=[9999,10000,10000,10000], madrugada=[1,1,0,0],
                           dispositivo_nuevo=[1,0,1,0]))
    assert set(signals(df, 100).index) == {1,2}
    assert "100,00" in export(df).decode("utf-8-sig")


def test_demo():
    app = AppTest.from_file("app.py", default_timeout=45).run()
    assert not app.exception
    assert app.metric[0].value == "100.000"
    app.selectbox[0].select("Crédito").run()
    assert "53,72%" in app.info[0].value
    for page in ["Conciliación","Riesgo","Margen","Método"]:
        app.segmented_control[0].set_value(page).run()
        assert not app.exception
        if page == "Conciliación":
            app.radio[0].set_value("Duplicado").run()
            assert not app.exception
            assert app.metric[4].value != "0"
        if page == "Riesgo":
            app.slider[0].set_value(500000).run()
            assert not app.exception
