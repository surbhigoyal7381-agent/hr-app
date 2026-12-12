import json, sys, datetime as dt
from openpyxl import load_workbook
D = dt.date
def fill(path, bad):
    wb = load_workbook("work/template.xlsx")
    L = wb["Loans and advances"]; S = wb["Loss recovery"]; I = wb["Incentives"]
    loans = [("Ramesh Kumar", 1021, None, "Loan", D(2026, 3, 1), 60000, 5000, 4, 8, 40000, "Yes"),
             ("Meena Joshi", 1022, None, "Advance", D(2026, 10, 1), 12000, 3000, 1, 3, 9000, "Yes"),
             ("Tarun Nair", 1023, None, "Loan", D(2026, 1, 1), 30000, 2500, 6, 6, 16000 if bad else 15000, "No")]
    for i, r in enumerate(loans, 2):
        for j, v in enumerate(r, 1): L.cell(row=i, column=j, value=v)
    loss = [("Pooja Singh", 1021 if bad else 1024, None, "Shortage in stock count", D(2026, 9, 15), 9000, 3000, 1000, 6, 6000)]
    for i, r in enumerate(loss, 2):
        for j, v in enumerate(r, 1): S.cell(row=i, column=j, value=v)
    inc = [("Amit Verma", 1025, None, "Festival sales", "Monthly", 2000, "2026-12", "2027-02"),
           ("Sunita Das", None, "HR-EMP-00008", "Diwali bonus", "One-time", 1500, "2027-01", "2027-01")]
    for i, r in enumerate(inc, 2):
        for j, v in enumerate(r, 1): I.cell(row=i, column=j, value=v)
    wb.save(path)
fill("work/old-balances-first-try.xlsx", True); fill("work/old-balances-fixed.xlsx", False); print("ok")
