-- Importes en centavos. Agrupar antes del JOIN evita inflar el volumen.
WITH resumen AS (
  SELECT id, COUNT(*) AS movimientos, SUM(abono) AS recibido
  FROM liquidaciones GROUP BY id
), cruce AS (
  SELECT p.*, COALESCE(movimientos, 0) AS movimientos,
         COALESCE(recibido, 0) AS recibido, importe - comision AS esperado
  FROM pagos p LEFT JOIN resumen r ON p.id = r.id
  WHERE estado = 'Aprobado'
)
SELECT *, recibido - esperado AS diferencia,
       CASE WHEN movimientos = 0 THEN 'Faltante'
            WHEN movimientos > 1 THEN 'Duplicado'
            WHEN recibido <> esperado THEN 'Importe distinto'
            ELSE 'Conciliado' END AS resultado
FROM cruce
