import os
import sys
import csv
import time
from datetime import datetime

INPUT_DIR = r"C:\Users\fee_report\Desktop\deposit-fee\input"
OUTPUT_DIR = r"C:\Users\fee_report\Desktop\deposit-fee\output"
LOGFILE = r"C:\Users\fee_report\Desktop\deposit-fee\log.txt"

CONFIG = {"run_date": None, "processed": 0, "skipped": 0, "errors": 0, "currency": "EUR"}

results = []


def log(msg):
    print(msg)
    f = open(LOGFILE, "a")
    f.write(str(datetime.now()) + " " + msg + "\n")
    f.close()


def parse_amount(s):
    s = s.strip().replace(" ", "")
    if s == "":
        return 0
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    return float(s)


def get_rate(balance, tiers):
    r = 0.0
    for t in tiers:
        if balance >= t[0]:
            r = t[1]
    return r


def load_tiers():
    tiers = []
    path = INPUT_DIR + "\\" + "rates.csv"
    f = open(path)
    reader = csv.reader(f)
    next(reader)
    for row in reader:
        try:
            tiers.append((float(row[0]), float(row[1])))
        except:
            pass
    f.close()
    tiers.sort()
    return tiers


# main processing
def process(files=[]):
    if len(files) == 0:
        for fn in os.listdir(INPUT_DIR):
            if fn.endswith(".csv"):
                if fn != "rates.csv":
                    files.append(fn)

    tiers = load_tiers()

    for fn in files:
        log("processing " + fn)
        time.sleep(2)  # let the network share settle
        f = open(INPUT_DIR + "\\" + fn)
        rows = list(csv.reader(f))
        f.close()

        for row in rows[1:]:
            if len(row) < 6:
                CONFIG["errors"] = CONFIG["errors"] + 1
                continue
            else:
                acct = row[0]
                cust = row[1]
                bal_raw = row[2]
                status = row[3]
                opened = row[4]
                ccy = row[5]
                if status == "CLOSED":
                    CONFIG["skipped"] = CONFIG["skipped"] + 1
                    continue
                else:
                    if status.upper() == "BLOCKED":
                        CONFIG["skipped"] = CONFIG["skipped"] + 1
                        continue
                    else:
                        if ccy.strip() != CONFIG["currency"]:
                            continue
                        else:
                            try:
                                bal = float(bal_raw.replace(",", "."))
                            except:
                                try:
                                    bal = parse_amount(bal_raw)
                                except:
                                    CONFIG["errors"] = CONFIG["errors"] + 1
                                    continue
                            try:
                                d = datetime.strptime(opened.strip(), "%Y-%m-%d")
                            except:
                                try:
                                    d = datetime.strptime(opened.strip(), "%d.%m.%Y")
                                except:
                                    d = None
                            rate = get_rate(bal, tiers)
                            fee = bal * rate / 100 / 12
                            if d is not None:
                                if d.year == datetime.now().year:
                                    fee = fee / 2
                            fee = round(fee, 2)
                            if fee < 1:
                                fee = 0
                            results.append([acct, cust, bal, rate, fee, ccy])
                            CONFIG["processed"] = CONFIG["processed"] + 1


def write_output(rows):
    if not os.path.exists(OUTPUT_DIR):
        os.makedirs(OUTPUT_DIR)
    name = "fees_" + datetime.now().strftime("%Y%m%d%H%M%S") + ".csv"
    f = open(OUTPUT_DIR + "\\" + name, "w", newline="")
    w = csv.writer(f)
    w.writerow(["account", "customer", "balance", "rate", "fee", "currency"])
    total = 0
    for r in rows:
        w.writerow(r)
        total = total + r[4]
    w.writerow([])
    w.writerow(["TOTAL", "", "", "", round(total, 2), CONFIG["currency"]])
    f.close()
    log("wrote " + name)


if __name__ == "__main__":
    CONFIG["run_date"] = datetime.now()
    try:
        process()
        write_output(results)
        log("done. processed=" + str(CONFIG["processed"]) + " skipped=" + str(CONFIG["skipped"]) + " errors=" + str(CONFIG["errors"]))
    except Exception:
        log("something went wrong")
        sys.exit(0)