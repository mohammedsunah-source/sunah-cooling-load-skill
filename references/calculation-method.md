# Calculation method

Components per room: walls, roof, glazing conduction, glazing solar, people (sensible+latent), lighting, equipment, ventilation (sensible+latent), infiltration if applicable. Then room, apartment/zone, floor, building totals in kW, BTU/h, TR (1 TR = 3.517 kW = 12,000 BTU/h).

Method honesty: RTS or Heat Balance may be named only if the full procedure (radiant/convective split, time series/weighting factors, hourly solar and temperature profiles) was executed with its inputs. Otherwise state the method actually used (e.g. steady-state design-condition approach, CLTD-type) and its limitation.

Avoid double counting (ventilation vs infiltration; lighting heat vs equipment). State peak hour/month if computed; building peak is not the sum of room peaks unless shown to be coincident.

Airflow: Q = sensible load / (rho * cp * deltaT_supply-room), with stated air conditions and altitude. Latent check via humidity ratio difference.

Sanity-check ranges (W/m2) are for review only and never replace the result.
