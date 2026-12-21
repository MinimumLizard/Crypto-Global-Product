# US macro figures (us_macro)

## What it shows

Crypto prices are often discussed alongside the US economy: how much money the Federal Reserve has put into the
financial system, what US government bonds pay, and how fast prices are rising. This model gathers those figures
from the US agencies that publish them, so they can be read beside the crypto charts. It describes the past. It does
not forecast prices and it is not a signal to do anything.

## Inputs (`macro.observation`)

- **Federal Reserve Board, H.4.1 release** (weekly, Thursdays): total assets and reverse repurchase agreements, both
  Wednesday levels, in millions of dollars. Public domain; the Board asks to be cited.
- **US Treasury, Daily Treasury Statement** (each business day, Fiscal Data API): the Treasury General Account's
  closing balance (the government's account at the Fed), in millions of dollars. Free for commercial use.
- **US Treasury, daily par yield curve**: yields of US government debt from 1 month to 30 years, in percent.
- **Bureau of Labor Statistics** (monthly): the consumer price index for all urban consumers, all items and all items
  less food and energy (not seasonally adjusted), and the unemployment rate (seasonally adjusted). Public domain; BLS
  asks to be cited, and "BLS.gov cannot vouch for the data or analyses derived from these data after the data have
  been retrieved from BLS.gov."

## Method (version 1.0.0)

- **Net liquidity**, each Wednesday: the Fed's total assets − the Treasury General Account − reverse repurchase
  agreements. The Treasury's balance is the one for that Wednesday, or the latest in the 5 days before when the
  Treasury published none that day (a holiday). A widely used way of summarising how much of the Fed's balance sheet
  is left for banks and markets once the government's own cash and the money parked back at the Fed are taken out.
  It is a simplification: it leaves out other items of the balance sheet and says nothing about cause and effect.
- **Yields** are copied as published. **Spreads**: the 10-year yield − the 2-year yield, and the 10-year yield − the
  3-month yield, in percentage points. A negative spread is what people call an inverted curve.
- **Inflation**: the change of the consumer price index over 12 months, in percent, for all items and for all items
  less food and energy. **Unemployment**: the published rate.

Balances are stored in US dollars. A month's figures are dated the month's last day; the BLS publishes them about two
weeks later. A Wednesday's H.4.1 figures are published the next day.

## Point in time

Every value for day D uses figures dated D or earlier, so it does not change when later figures arrive (the tests
check this). The agencies occasionally revise a figure; the collectors never write over a stored figure and record
the difference for a person to look at.

## Limits

- The figures are dated by the day or month they describe, not by the day they were published.
- Net liquidity is one summary among several; the Fed's balance sheet has many other lines.
- CPI is not seasonally adjusted, which is the usual basis for the change over 12 months.
