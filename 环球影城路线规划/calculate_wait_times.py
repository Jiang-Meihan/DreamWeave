"""Calculate average waiting times from the cleaned USS CSV, without route search."""
import csv
from datetime import datetime, timezone, timedelta
from pathlib import Path
import math

ROOT = Path(__file__).resolve().parent
CSV_NAME = 'uss_30min_interval_avg_waittimes.csv'
CSV_FILE = ROOT / CSV_NAME
if not CSV_FILE.exists():
    CSV_FILE = ROOT / 'data' / CSV_NAME
EXCEL_FILE = ROOT / 'output' / 'ride_average_waittimes.xlsx'

# Singapore public holidays (same historical calendar as the previous program).
PUBLIC_HOLIDAYS = {
    2023: '01-01 01-02 01-22 01-23 01-24 04-07 04-22 05-01 06-02 06-29 08-09 09-01 11-12 11-13 12-25'.split(),
    2024: '01-01 02-10 02-11 02-12 03-29 04-10 05-01 05-22 06-17 08-09 10-31 12-25'.split()
}


def classify_day(day):
    if day.strftime('%m-%d') in PUBLIC_HOLIDAYS[day.year]:
        return 2  # Public holiday (takes precedence)
    if day.weekday() >= 5:
        return 1  # Ordinary weekend
    return 0      # Ordinary weekday


def calculate(csv_file):
    totals, counts = {}, {}
    with open(csv_file, encoding='utf-8-sig', newline='') as file:
        for row in csv.DictReader(file):
            ride = row['Ride'].strip()
            dt = datetime.fromisoformat(row['Date Time'])
            if dt.tzinfo is not None:
                dt = dt.astimezone(timezone(timedelta(hours=8)))
            minute = dt.hour * 60 + dt.minute
            if not 600 <= minute <= 1200:
                continue
            wait = float(row['Waittime'])
            if not math.isfinite(wait) or wait < 0:
                raise ValueError('Invalid wait: ' + str(row))
            if wait == 0:
                continue
            if ride not in totals:
                totals[ride] = [0.0, 0.0, 0.0]
                counts[ride] = [0, 0, 0]
            group = classify_day(dt.date())
            totals[ride][group] += wait
            counts[ride][group] += 1
    return totals, counts



def export_excel(totals, counts, filename):
    from openpyxl import Workbook

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = 'Ride Averages'

    sheet.append(['Ride', 'Weekday (min)', 'Weekend (min)', 'Public Holiday (min)'])

    for ride in sorted(totals):
        row = [ride]
        for group in range(3):
            if counts[ride][group] > 0:
                average = totals[ride][group] / counts[ride][group]
                row.append(round(average, 2))
            else:
                row.append(None)
        sheet.append(row)

    sheet.column_dimensions['A'].width = 56
    sheet.column_dimensions['B'].width = 20
    sheet.column_dimensions['C'].width = 20
    sheet.column_dimensions['D'].width = 24

    for row in sheet.iter_rows(min_row=2, min_col=2, max_col=4):
        for cell in row:
            cell.number_format = '0.00'

    workbook.save(filename)


if __name__ == '__main__':
    totals, counts = calculate(CSV_FILE)
    EXCEL_FILE.parent.mkdir(exist_ok=True)
    export_excel(totals, counts, EXCEL_FILE)
    print('Excel generated:', EXCEL_FILE)
