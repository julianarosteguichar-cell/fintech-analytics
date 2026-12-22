"""Simulación local de pagos y conciliación por cohorte de origen."""
from pathlib import Path
import sqlite3
import numpy as np
import pandas as pd

METHODS = ["Crédito", "Débito", "Transferencia", "Billetera"]
REASONS = ["Saldo insuficiente", "Datos inválidos", "Límite excedido", "Error de red"]
QUERY = (Path(__file__).parent / "sql/reconcile.sql").read_text(encoding="utf8")


def simulate(n=100_000, seed=42):
    rng = np.random.default_rng(seed)
    method = rng.choice(4, n, p=[.41, .24, .20, .15])
    days = rng.integers(0, 90, n)
    hour = rng.choice([0, 1], n, p=[.08, .92])
    hour = np.where(hour, rng.integers(6, 24, n), rng.integers(0, 6, n))
    time = pd.Timestamp("2026-07-01") + pd.to_timedelta(days * 1440 + hour * 60 +
                                                        rng.integers(0, 60, n), unit="m")
    amount = np.rint(np.clip(rng.lognormal(10.1, .91, n), 500, 950000)).astype("int64") * 100
    incident = (days == 67) & (method == 0)
    ok = rng.random(n) > np.choose(method, [.105, .075, .03, .05]) + incident * .33
    reason = rng.choice(REASONS, n, p=[.5, .15, .23, .12])
    fee = (amount * np.choose(method, [350, 230, 100, 175]) + 5000) // 10000
    cost = (amount * np.choose(method, [240, 150, 55, 105]) + 5000) // 10000
    p = pd.DataFrame(dict(
        id=np.arange(1, n+1), fecha=time, medio=np.take(METHODS, method),
        rubro=rng.choice(["Hogar", "Tecnología", "Moda", "Alimentos", "Viajes"], n),
        importe=amount, estado=np.where(ok, "Aprobado", "Rechazado"),
        motivo=np.where(ok, "", np.where(incident, "Error de red", reason)),
        comision=fee * ok, costo=cost * ok,
        dispositivo_nuevo=rng.random(n) < .18, madrugada=hour < 6))
    draws = rng.random(n)
    paid = ok & (draws >= .008)
    net = amount - fee
    abono = np.where((draws >= .008) & (draws < .015), net - net // 10, net)
    s = pd.DataFrame({"id": p.id[paid], "abono": abono[paid]})
    duplicates = s[s.id.isin(p.id[(draws >= .015) & (draws < .019)])]
    return p, pd.concat([s, duplicates], ignore_index=True)


def reconcile(p, s):
    if not p.id.is_unique or not s.id.isin(p.loc[p.estado.eq("Aprobado"), "id"]).all():
        raise ValueError("Revisar IDs repetidos en pagos o abonos sin pago aprobado")
    db = sqlite3.connect(":memory:")
    try:
        p.to_sql("pagos", db, index=False)
        s.to_sql("liquidaciones", db, index=False)
        return pd.read_sql_query(QUERY, db, parse_dates=["fecha"])
    finally:
        db.close()


def signals(a, threshold):
    return a[(a.importe >= threshold * 100) &
             (a.dispositivo_nuevo.eq(1) | a.madrugada.eq(1))].sort_values("importe", ascending=False)


def money(cents):
    return "$ " + f"{cents / 100:,.2f}".translate(str.maketrans(",.", ".,"))


def export(frame):
    data = frame.copy()
    for name in ["importe", "comision", "costo", "recibido", "esperado", "diferencia", "abono"]:
        if name in data:
            data[name + "_ars"] = data.pop(name) / 100
    return data.to_csv(index=False, sep=";", decimal=",", float_format="%.2f").encode("utf-8-sig")
