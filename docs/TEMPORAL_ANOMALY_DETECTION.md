# Temporal anomaly detection
Transaction features compute strictly preceding 7/30/90/180/365-day payment counts and log cumulative outgoing cash. Thirty-day frequency is compared with the preceding 150 days at an equivalent rate; recent cash is compared with the preceding 30-day period. Prior vendor/agency means, rolling vendor median/volatility and previous-payment interval provide additional context.

Transactions sharing a date are ordered deterministically for output, but none enter another same-day baseline. Actual payment settlement and recorded dates must already be available at the observation date. Future invoice/contract/measurement values cannot enter ratios. Future-settlement and same-day regressions enforce this.

These features feed the same versioned detector pipeline; there is no separately validated seasonal/change-point model. Inflation, holidays, sector seasonality and lifecycle-adjusted expected growth remain unimplemented. Behavioral change alone is not misconduct.

