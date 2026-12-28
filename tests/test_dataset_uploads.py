"""Independent end-to-end upload fixtures using the actual desktop and HTTP handler."""
from __future__ import annotations

import base64
import csv
import datetime as dt
import io
import importlib.util
import json
import math
import tempfile
import time
import unittest
import zipfile
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from openpyxl import Workbook
from retail import COLUMNS
import test_http


def csv_file(path, rows, columns=COLUMNS):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer=csv.writer(stream)
        writer.writerow(columns)
        writer.writerows(rows)
    return path


def independent_total(rows):
    """Do not call the application's metric or date functions for expected totals."""
    return float(sum((Decimal(str(r[3]))*Decimal(str(r[5])) for r in rows), Decimal(0)))


def fixtures(folder):
    clean=[
        ["1001","S001","Tea",2,"2025-01-01",10,"11","France"],
        ["1002","S002","Coffee",3,"2025-01-05",5,"12","UK"],
        ["1003","S001","Tea",1,"2025-02-03",10,"11","France"],
        ["C1004","S001","Tea",-1,"2025-02-06",10,"11","France"],
        ["1005","S003","Mug",4,"2025-02-09",2.5,"13","Germany"],
        ["1006","S002","Coffee",2,"2025-03-02",5,"12","UK"],
        ["1007","S003","Mug",1,"2025-03-10",2.5,"13","Germany"],
        ["1008","S004","Cocoa",4,"2025-03-20",3.25,"14","France"],
    ]
    dirty=[
        ["1","A","Tea",2,"2025-01-01",10,"11","France"],
        [" 1 "," A "," Tea ",2,"2025-01-01",10,"11","France"],
        ["2","B","Coffee",3,"2025-01-15",5,"",""],
        ["C3","A","Tea",-1,"2025-02-03",10,"11","France"],
        ["4","B","Coffee",2,"2025-02-05",-1,"12","UK"],
        ["5","B","Coffee",0,"2025-02-06",5,"12","UK"],
        ["6","A","Tea",100,"2025-03-01",1,"13","Germany"],
        ["7","A","Tea","not-a-number","2025-03-01",1,"13","Germany"],
        ["8","A","Tea",10,"invalid-date",1,"13","Germany"],
        ["","A","Tea",10,"2025-03-01",1,"13","Germany"],
        ["10","A","",1,"2025-03-02",2,"13","Germany"],
    ]
    excel_rows=[
        [101,"X101","Café",3,dt.datetime(2025,1,2,15,30),7.5,101,"France"],
        [102,"X102","Notebook",2,dt.datetime(2025,2,1,11),4,102,"Spain"],
        ["C103","X101","Café",-1,"03/02/2025",7.5,101,"France"],
    ]
    excel=folder/"mixed_dates_aliases.xlsx"
    book=Workbook();sheet=book.active
    sheet.append(["Invoice Number","Product Code","Description","Quantity","Date","Price","Customer ID","Country"])
    for row in excel_rows:sheet.append(row)
    book.save(excel);book.close()
    large=[]
    for i in range(5000):
        d=dt.date(2024,1,1)+dt.timedelta(days=i%180)
        qty=-(i%5+1) if i%37==0 else i%5+1
        large.append([("C" if qty<0 else "")+str(20000+i),f"P{i%25:03}",f"Item {i%25:03}",qty,d.isoformat(),Decimal(i%21+1)/4,str(30000+i%100),["France","Germany","UK","Spain"][i%4]])
    returns=[["C9001","R100","Scarf",-2,"2024-12-01",5,"21","France"],["C9002","R200","Cap",-3,"2025-01-15",2.5,"22","UK"]]
    result={
        "clean":(csv_file(folder/"clean_retail.csv",clean),8,independent_total(clean),{}),
        "dirty":(csv_file(folder/"dirty_retail.csv",dirty),7,independent_total([dirty[i] for i in (0,2,3,4,5,6,10)]),{"deduplicate":True}),
        "excel":(excel,3,independent_total(excel_rows),{"day_first":True}),
        "large":(csv_file(folder/"large_retail_5000.csv",large),5000,independent_total(large),{}),
        "returns":(csv_file(folder/"returns_only.csv",returns),2,independent_total(returns),{}),
    }
    invalid=[
        (folder/"empty.csv","empty"),(csv_file(folder/"missing_columns.csv",[[1,2]],["x","y"]),"Missing required"),
        (folder/"damaged.xlsx","Invalid or damaged"),(csv_file(folder/"headers_only.csv",[]),"no transaction rows"),
        (csv_file(folder/"all_invalid.csv",[["1","A","Tea","bad","invalid",10,"1","France"]]),"No valid transactions"),
        (csv_file(folder/"ambiguous_header.csv",[clean[0]+[100]],COLUMNS+["Quantity"]),"ambiguous"),
    ]
    invalid[0][0].write_bytes(b"");invalid[2][0].write_bytes(b"not a workbook")
    return result,invalid


class DatasetUploadTests(unittest.TestCase):
    """Files are written to disk then sent through production upload handling."""
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.folder=Path(cls.temp.name)
        cls.valid,cls.invalid=fixtures(cls.folder)

    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def upload(self, name):
        path,count,total,opts=self.valid[name]
        client=test_http.HandlerTests()
        client.setUp()
        data=client.unpack("/api/upload",{"filename":path.name,"data":base64.b64encode(path.read_bytes()).decode(),**opts})["dataset"]
        self.assertEqual(data["profile"]["retained_rows"],count)
        self.assertEqual(data["kpis"]["net_revenue"],total)
        return client,data

    def ask(self,client,question):
        return client.unpack("/api/ask",{"question":question})["run"]

    def value(self,client,question,expected):
        r=self.ask(client,question)
        self.assertEqual(r["status"],"completed",r["answer"])
        self.assertEqual(r["results"][0]["meta"]["selected_value"],expected)
        return r

    def export(self,client,count):
        code,body=client.request("/api/cleaned");self.assertEqual(code,200)
        self.assertEqual(len(list(csv.DictReader(io.StringIO(body.decode("utf-8-sig"))))),count)
        code,body=client.request("/api/export");self.assertEqual(code,200)
        with zipfile.ZipFile(io.BytesIO(body)) as archive:
            self.assertIsNone(archive.testzip())
            self.assertIn("report.html",archive.namelist())
            self.assertEqual(json.loads(archive.read("dataset_profile.json"))["retained_rows"],count)
            return json.loads(archive.read("report.json"))

    def test_clean_csv_full_reporting(self):
        c,d=self.upload("clean")
        self.assertEqual(d["kpis"]["gross_sales"],80.5)
        self.assertEqual(d["kpis"]["return_revenue"],-10)
        self.value(c,"Revenue for France only",33)
        r=self.ask(c,"Compare January and February 2025 revenue")
        self.assertEqual(r["results"][0]["meta"]["absolute_change"],-25)
        r=self.ask(c,"Show monthly revenue and top two products")
        self.assertEqual(r["status"],"completed",r["answer"])
        monthly=next(x for x in r["results"] if x["tool"]=="monthly")
        self.assertEqual([x["net_revenue"] for x in monthly["rows"]],[35,10,25.5])
        products=next(x for x in r["results"] if x["tool"]=="products")
        self.assertEqual([x["stock_code"] for x in products["rows"]],["S002","S001"])
        self.assertTrue(products.get("chart_data"))
        self.assertEqual(self.export(c,8)["status"],"completed")

    def test_dirty_csv_cleaning(self):
        c,d=self.upload("dirty");a=d["audit"]
        self.assertEqual((a["input_rows"],a["duplicates_removed"],a["invalid_rows_removed"],a["retained_rows"]),(11,1,3,7))
        self.assertEqual((a["missing_customer_ids"],a["unknown_country_rows"]),(1,1))
        self.assertEqual((d["kpis"]["gross_sales"],d["kpis"]["return_revenue"],d["kpis"]["adjustment_revenue"]),(137,-10,-2))
        self.value(c,"Revenue for stock code A",112)
        r=self.ask(c,"Show a monthly revenue trend")
        self.assertEqual(r["status"],"completed",r["answer"])
        self.assertEqual(sum(x["net_revenue"] for x in r["results"][0]["rows"]),125)
        self.export(c,7)

    def test_excel_aliases_and_mixed_dates(self):
        c,d=self.upload("excel")
        self.assertEqual([x["net_revenue"] for x in d["monthly"]],[22.5,.5])
        self.value(c,"Revenue for France only",15)
        r=self.ask(c,"Show dataset profile")
        self.assertEqual(r["status"],"completed")
        for row in r["results"][0]["rows"]:
            self.assertNotEqual(row["cleaned_type"],"-",row)
        self.export(c,3)

    def test_large_csv_and_exports(self):
        c,d=self.upload("large")
        self.assertEqual(len(d["monthly"]),6)
        self.value(c,"Total net revenue",self.valid["large"][2])
        self.assertEqual(self.ask(c,"Show top five products by revenue")["status"],"completed")
        self.export(c,5000)

    @unittest.skipUnless(importlib.util.find_spec("sklearn"),"Optional scikit-learn extension is not installed")
    def test_optional_ml_on_uploaded_large_dataset(self):
        c,_=self.upload("large")
        for question,tool in [("Forecast next 28 days","forecast"),("Customer segments","segments"),("Unusual days","anomalies")]:
            with self.subTest(tool=tool):
                run=c.unpack("/api/ask",{"question":question,"allow_ml":True})["run"]
                self.assertEqual(run["status"],"completed",run["answer"])
                result=next(x for x in run["results"] if x["tool"]==tool)
                self.assertTrue(result["meta"]["experimental"])
                self.assertTrue(result.get("chart_data"))
                if tool=="forecast":
                    self.assertEqual(len(result["rows"]),3)
                    self.assertTrue(all(math.isfinite(x["absolute_error"]) for x in result["rows"]))
                    self.assertEqual(sum(x["next_28_days"] is not None for x in result["rows"]),1)
                elif tool=="segments":
                    self.assertEqual(len(result["rows"]),3)
                    self.assertEqual(sum(x["customers"] for x in result["rows"]),100)
                else:self.assertEqual(len(result["rows"]),10)

    def test_returns_only(self):
        c,d=self.upload("returns")
        self.assertEqual(d["kpis"]["gross_sales"],0)
        self.assertEqual(d["kpis"]["return_lines"],2)
        r=self.ask(c,"Compare November and December 2024 revenue")
        rows=r["results"][0]["rows"]
        self.assertIsNone(rows[0]["net_revenue"])
        self.assertIsNone(r["results"][0]["meta"]["absolute_change"])
        self.export(c,2)

    def test_formula_like_product_text_is_safe_in_report_csv(self):
        path=csv_file(self.folder/"formula_like_product.csv",[["1","P100","=SUM(1,1)",2,"2025-01-01",10,"11","France"]])
        c=test_http.HandlerTests();c.setUp()
        c.unpack("/api/upload",{"filename":path.name,"data":base64.b64encode(path.read_bytes()).decode()})
        r=self.ask(c,"Top products by revenue")
        self.assertEqual(r["status"],"completed")
        code,body=c.request("/api/export");self.assertEqual(code,200)
        with zipfile.ZipFile(io.BytesIO(body)) as archive:
            rows=list(csv.DictReader(io.StringIO(archive.read("01_products.csv").decode("utf-8-sig"))))
            self.assertEqual(rows[0]["product"],"'=SUM(1,1)")

    def test_invalid_uploads_are_rejected_and_previous_data_preserved(self):
        c,_=self.upload("clean")
        for path,expected in self.invalid:
            with self.subTest(file=path.name):
                status,body=c.request("/api/upload",{"filename":path.name,"data":base64.b64encode(path.read_bytes()).decode()})
                self.assertEqual(status,400,body[:300])
                self.assertIn(expected.lower(),json.loads(body)["error"].lower())
                self.assertEqual(c.unpack("/api/state")["dataset"]["profile"]["retained_rows"],8)

    def test_unknown_entity_plus_date_is_not_silently_ignored(self):
        c,_=self.upload("clean")
        for q in ("Revenue for Atlantis in February 2025","Revenue in February 2025 for Atlantis","Revenue for France and Atlantis in February 2025"):
            with self.subTest(question=q):self.assertEqual(self.ask(c,q)["status"],"clarification_required")
        self.value(c,"Revenue for France in February 2025",0)
        self.value(c,"Revenue for UK in January 2025",15)

    def test_actual_desktop_file_picker_and_exports(self):
        import tkinter as tk
        from desktop_app import Desktop
        try:root=tk.Tk()
        except tk.TclError as exc:self.skipTest("Tk desktop unavailable: "+str(exc)[:100])
        root.withdraw()
        try:
            ui=Desktop(root)
            for name,(path,count,total,opts) in self.valid.items():
                with self.subTest(dataset=name):
                    ui.dedup.set(opts.get("deduplicate",False));ui.dayfirst.set(opts.get("day_first",False))
                    # Only the OS picker is controlled; the real Choose CSV/XLSX callback reads the file.
                    with patch("desktop_app.filedialog.askopenfilename",return_value=str(path)):
                        ui.choose()
                    self.assertEqual(ui.ds.source,path.name)
                    self.assertEqual(len(ui.ds.data),count)
                    self.assertIsNone(ui.latest)
                    ui.question.delete("1.0","end");ui.question.insert("1.0","Total net revenue")
                    ui.runbutton.invoke()
                    deadline=time.monotonic()+20
                    while ui.busy and time.monotonic()<deadline:
                        root.update();time.sleep(.025)
                    self.assertFalse(ui.busy)
                    self.assertEqual(ui.latest["status"],"completed",ui.latest["answer"])
                    self.assertEqual(ui.latest["results"][0]["meta"]["selected_value"],total)
                    self.assertGreater(len(ui.result_tabs.tabs()),1)
                    out=self.folder/(name+"_desktop_report.zip")
                    with patch("desktop_app.filedialog.asksaveasfilename",return_value=str(out)):ui.export_report()
                    with zipfile.ZipFile(out) as archive:self.assertIsNone(archive.testzip())
            for path,expected in self.invalid:
                with self.subTest(invalid=path.name),patch("desktop_app.filedialog.askopenfilename",return_value=str(path)),patch("desktop_app.messagebox.showerror") as show:
                    ui.choose()
                    show.assert_called_once()
                    self.assertIn(expected.lower(),show.call_args.args[1].lower())
                    self.assertEqual(ui.ds.source,self.valid["returns"][0].name)
        finally:root.destroy()
