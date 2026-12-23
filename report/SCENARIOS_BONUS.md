# Scenarios and bonus

## Scenarios (8 weeks)

| scenario                                                                 |   night_orders |   cm_per_order |   cm_8wk_inr |   after_refunds_8wk_inr |
|:-------------------------------------------------------------------------|---------------:|---------------:|-------------:|------------------------:|
| A. Today (half waived)                                                   |          29343 |         -21.52 |      -631513 |                -1010512 |
| B. Waiver removed for all                                                |          27305 |         -13.49 |      -368266 |                 -722644 |
| C. B + pause Gurugram and Hyderabad                                      |          17678 |           3.59 |        63505 |                 -177186 |
| D. B + 2 night stores in Gurugram and Hyderabad (assumes no orders lost) |          27305 |           5.38 |       146934 |                 -207444 |

## Night CM per order with waiver removed, by city

| city      |   cm_no_waiver |   after_refunds |
|:----------|---------------:|----------------:|
| Bengaluru |           7.64 |           -6.06 |
| Gurugram  |         -46.43 |          -60.16 |
| Hyderabad |         -43.29 |          -53.19 |
| Mumbai    |          -1.11 |          -14.63 |

## Day orders: night users vs others (descriptive, not causal)

| group                  |   users |   day_per_week_before |   day_per_week_after |   change |
|:-----------------------|--------:|----------------------:|---------------------:|---------:|
| never ordered at night |   33032 |                0.4249 |               0.4297 |   0.0048 |
| night users            |    8968 |                0.4317 |               0.4299 |  -0.0019 |

## Forecast backtest (last 14 days held out)

| method                     |   backtest_mape_pct |
|:---------------------------|--------------------:|
| weekday mean, last 4 weeks |                3.7  |
| same day last week         |                3.91 |
| linear trend               |                4.38 |

## 4-week night forecast, weekly totals

|   week |   forecast |
|-------:|-----------:|
|      1 |       3569 |
|      2 |       3569 |
|      3 |       3569 |
|      4 |       3569 |
