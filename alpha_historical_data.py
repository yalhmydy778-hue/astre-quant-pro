"""Validate single-asset historical CSV data for ASTRE backtest."""
import argparse
import csv
import math

FIELDS = ('timestamp', 'price', 'volume', 'liquidity', 'change24h')


def load_historical_data(filename):
    rows = []
    previous = None
    with open(filename, newline='', encoding='utf-8-sig') as f:
        reader = csv.DictReader(f)
        if not set(FIELDS).issubset(reader.fieldnames or []):
            raise ValueError('Missing CSV columns')
        for line, raw in enumerate(reader, 2):
            try:
                row = {k: float(raw[k]) for k in FIELDS}
                if not all(map(math.isfinite, row.values())):
                    raise ValueError('Non-finite value')
                t = row['timestamp']
                if t < 0 or row['price'] <= 0 or row['volume'] < 0 or row['liquidity'] < 0:
                    raise ValueError('Invalid market data')
                if previous is not None and t <= previous:
                    raise ValueError('Timestamps must increase')
            except (ValueError, TypeError, KeyError) as exc:
                raise ValueError(f'CSV line {line}: {exc}') from exc
            rows.append(row)
            previous = t
    if not rows:
        raise ValueError('No historical data')
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv_file')
    args = parser.parse_args()
    rows = load_historical_data(args.csv_file)
    print(f'Validated {len(rows)} historical rows')


if __name__ == '__main__':
    main()
