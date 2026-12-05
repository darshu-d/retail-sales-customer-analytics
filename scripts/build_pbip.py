"""Generate the Power BI project (PBIP) for the retail star schema.

Writes powerbi/RetailSales.pbip with
  RetailSales.SemanticModel  - 5 tables (Power Query over powerbi/model/*.csv), relationships,
                               marked date table and 16 DAX measures (TMDL)
  RetailSales.Report         - 2 report pages (PBIR JSON)

Open powerbi/RetailSales.pbip in Power BI Desktop and click Refresh.
Run:  python scripts/build_pbip.py
"""
import json
import shutil
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PBI = ROOT / "powerbi"
NAME = "RetailSales"
SM = PBI / f"{NAME}.SemanticModel"
RP = PBI / f"{NAME}.Report"
DATA_DIR = str((PBI / "model").resolve()) + "\\"
THEME = "Fluent2-CY26SU11"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric"

# ----------------------------------------------------------------- tables
# column -> (tmdl dataType, summarizeBy, formatString or None)
I, D, F, S, T = "int64", "decimal", "double", "string", "dateTime"
TABLES = {
    "fact_sales": {
        "order_item_id": (I, "none", None), "order_id": (I, "none", None),
        "order_date": (T, "none", "yyyy-mm-dd"), "customer_id": (I, "none", None),
        "store_id": (I, "none", None), "product_id": (I, "none", None),
        "quantity": (I, "sum", "#,0"), "unit_price": (D, "none", "€#,0.00"),
        "discount": (F, "none", "0%"), "revenue": (D, "sum", "€#,0.00"), "cost": (D, "sum", "€#,0.00"),
    },
    "dim_product": {
        "product_id": (I, "none", None), "product_name": (S, "none", None), "category": (S, "none", None),
        "list_price": (D, "none", "€#,0.00"), "unit_cost": (D, "none", "€#,0.00"),
    },
    "dim_store": {
        "store_id": (I, "none", None), "store_name": (S, "none", None), "city": (S, "none", None),
        "region_name": (S, "none", None), "channel": (S, "none", None),
        "opened_date": (T, "none", "yyyy-mm-dd"),
    },
    "dim_customer": {
        "customer_id": (I, "none", None), "first_name": (S, "none", None), "last_name": (S, "none", None),
        "gender": (S, "none", None), "age": (I, "none", None), "signup_date": (T, "none", "yyyy-mm-dd"),
        "home_region": (S, "none", None), "age_band": (S, "none", None),
    },
    "dim_date": {
        "date": (T, "none", "yyyy-mm-dd"), "year": (I, "none", "0"), "quarter": (S, "none", None),
        "month_num": (I, "none", None), "month": (S, "none", None), "year_month": (S, "none", None),
        "weekday": (S, "none", None),
    },
}
M_TYPE = {I: "Int64.Type", D: "Currency.Type", F: "type number", S: "type text", T: "type date"}

MEASURES = [  # name, DAX, format
    ("Total Revenue", "SUM ( fact_sales[revenue] )", "€#,0"),
    ("Total Cost", "SUM ( fact_sales[cost] )", "€#,0"),
    ("Total Profit", "[Total Revenue] - [Total Cost]", "€#,0"),
    ("Profit Margin %", "DIVIDE ( [Total Profit], [Total Revenue] )", "0.0%"),
    ("Total Orders", "DISTINCTCOUNT ( fact_sales[order_id] )", "#,0"),
    ("Avg Order Value", "DIVIDE ( [Total Revenue], [Total Orders] )", "€#,0.00"),
    ("Units Sold", "SUM ( fact_sales[quantity] )", "#,0"),
    ("Active Customers", "DISTINCTCOUNT ( fact_sales[customer_id] )", "#,0"),
    ("Revenue per Customer", "DIVIDE ( [Total Revenue], [Active Customers] )", "€#,0"),
    ("Repeat Customer Rate", """VAR CustomerOrders =
    ADDCOLUMNS (
        VALUES ( fact_sales[customer_id] ),
        "@Orders", CALCULATE ( DISTINCTCOUNT ( fact_sales[order_id] ) )
    )
VAR RepeatCustomers = COUNTROWS ( FILTER ( CustomerOrders, [@Orders] > 1 ) )
RETURN
    DIVIDE ( RepeatCustomers, COUNTROWS ( CustomerOrders ) )""", "0.0%"),
    ("Revenue PY", "CALCULATE ( [Total Revenue], SAMEPERIODLASTYEAR ( dim_date[date] ) )", "€#,0"),
    ("YoY Revenue Growth %", """VAR LatestYear = MAX ( dim_date[year] )
VAR CurrentRevenue = CALCULATE ( [Total Revenue], dim_date[year] = LatestYear )
VAR PreviousRevenue = CALCULATE ( [Total Revenue], dim_date[year] = LatestYear - 1 )
RETURN
    DIVIDE ( CurrentRevenue - PreviousRevenue, PreviousRevenue )""", "+0.0%;-0.0%;0.0%"),
    ("Revenue YTD", "TOTALYTD ( [Total Revenue], dim_date[date] )", "€#,0"),
    ("Revenue 3M Moving Avg", """CALCULATE (
    [Total Revenue],
    DATESINPERIOD ( dim_date[date], MAX ( dim_date[date] ), -3, MONTH )
) / 3""", "€#,0"),
    ("Category Revenue Share %", """DIVIDE (
    [Total Revenue],
    CALCULATE ( [Total Revenue], ALL ( dim_product[category] ) )
)""", "0.0%"),
    ("Product Rank in Category", """IF (
    HASONEVALUE ( dim_product[product_name] ),
    RANKX ( ALLEXCEPT ( dim_product, dim_product[category] ), [Total Revenue], , DESC, DENSE )
)""", "0"),
]

RELATIONSHIPS = [
    ("fact_sales.order_date", "dim_date.date"),
    ("fact_sales.product_id", "dim_product.product_id"),
    ("fact_sales.store_id", "dim_store.store_id"),
    ("fact_sales.customer_id", "dim_customer.customer_id"),
]


def q(name: str) -> str:
    """Quote a TMDL object name when needed."""
    return f"'{name}'" if any(c in name for c in " %-.'") else name


def indent(text: str, n: int) -> str:
    return "\n".join("\t" * n + line for line in text.splitlines())


def table_tmdl(table: str, cols: dict) -> str:
    out = [f"table {table}"]
    if table == "dim_date":
        out.append("\tdataCategory: Time")
    out.append("")
    if table == "fact_sales":
        for name, dax, fmt in MEASURES:
            if "\n" in dax:
                out.append(f"\tmeasure {q(name)} = ```\n{indent(dax, 3)}\n\t\t\t```")
            else:
                out.append(f"\tmeasure {q(name)} = {dax}")
            out.append(f"\t\tformatString: {fmt}")
            out.append("")
    for col, (dtype, summ, fmt) in cols.items():
        out.append(f"\tcolumn {q(col)}")
        out.append(f"\t\tdataType: {dtype}")
        if fmt:
            out.append(f"\t\tformatString: {fmt}")
        if table == "dim_date" and col == "date":
            out.append("\t\tisKey")
        if table == "dim_date" and col == "month":
            out.append("\t\tsortByColumn: month_num")
        out.append(f"\t\tsummarizeBy: {summ}")
        out.append(f"\t\tsourceColumn: {col}")
        out.append("")
    types = ", ".join(f'{{"{c}", {M_TYPE[t]}}}' for c, (t, _, _) in cols.items())
    m = f"""let
    Source = Csv.Document(File.Contents(DataFolder & "{table}.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Promoted, {{{types}}}, "en-US")
in
    Typed"""
    out.append(f"\tpartition {table} = m")
    out.append("\t\tmode: import")
    out.append(f"\t\tsource = ```\n{indent(m, 4)}\n\t\t\t\t```")
    out.append("")
    return "\n".join(out) + "\n"


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_json(path: Path, obj) -> None:
    write(path, json.dumps(obj, indent=2, ensure_ascii=False))


def build_model() -> None:
    d = SM / "definition"
    write_json(SM / "definition.pbism", {"version": "4.2", "settings": {}})
    write_json(SM / ".platform", {
        "$schema": f"{SCHEMA}/gitIntegration/platformProperties/2.0.0/schema.json",
        "metadata": {"type": "SemanticModel", "displayName": NAME},
        "config": {"version": "2.0", "logicalId": str(uuid.uuid5(uuid.NAMESPACE_URL, NAME + ".sm"))},
    })
    write(d / "database.tmdl", "database\n\tcompatibilityLevel: 1606\n")
    refs = "\n".join(f"ref table {t}" for t in TABLES)
    write(d / "model.tmdl", f"""model Model
\tculture: en-US
\tdefaultPowerBIDataSourceVersion: powerBI_V3
\tsourceQueryCulture: en-US
\tvalueFilterBehavior: independent
\tdataAccessOptions
\t\tlegacyRedirects
\t\treturnErrorValuesAsNull

annotation __PBI_TimeIntelligenceEnabled = 0

annotation PBI_ProTooling = ["DevMode"]

{refs}

ref cultureInfo en-US
""")
    write(d / "cultures" / "en-US.tmdl", "cultureInfo en-US\n")
    write(d / "expressions.tmdl",
          f'expression DataFolder = "{DATA_DIR}" meta [IsParameterQuery = true, Type = "Text", '
          f'IsParameterQueryRequired = true]\n\n\tannotation PBI_ResultType = Text\n')
    rels = []
    for frm, to in RELATIONSHIPS:
        rid = uuid.uuid5(uuid.NAMESPACE_URL, frm + to)
        rels.append(f"relationship {rid}\n\tfromColumn: {frm}\n\ttoColumn: {to}\n")
    write(d / "relationships.tmdl", "\n".join(rels))
    for t, cols in TABLES.items():
        write(d / "tables" / f"{t}.tmdl", table_tmdl(t, cols))


# ----------------------------------------------------------------- report
def measure(name, display=None):
    p = {"field": {"Measure": {"Expression": {"SourceRef": {"Entity": "fact_sales"}}, "Property": name}},
         "queryRef": f"fact_sales.{name}", "nativeQueryRef": name}
    if display:
        p["displayName"] = display
    return p


def column(ref, display=None):
    table, col = ref.split(".")
    p = {"field": {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": col}},
         "queryRef": ref, "nativeQueryRef": col}
    if display:
        p["displayName"] = display
    return p


def lit(v):
    return {"expr": {"Literal": {"Value": v}}}


def title(text):
    return {"title": [{"properties": {"show": lit("true"), "text": lit(f"'{text}'")}}],
            "subTitle": [{"properties": {"show": lit("false")}}]}


class Page:
    def __init__(self, pid, display):
        self.pid, self.display, self.visuals = pid, display, []

    def add(self, vid, vtype, box, roles=None, sort=None, objects=None, container=None):
        x, y, w, h = box
        visual = {"visualType": vtype}
        if roles:
            visual["query"] = {"queryState": {r: {"projections": p} for r, p in roles.items()}}
            if sort:
                field, direction = sort
                visual["query"]["sortDefinition"] = {
                    "sort": [{"field": field["field"], "direction": direction}], "isDefaultSort": True}
        if objects:
            visual["objects"] = objects
        if container:
            visual["visualContainerObjects"] = container
        visual["drillFilterOtherVisuals"] = True
        self.visuals.append({
            "$schema": f"{SCHEMA}/item/report/definition/visualContainer/2.4.0/schema.json",
            "name": vid,
            "position": {"x": x, "y": y, "z": len(self.visuals) * 1000, "width": w, "height": h,
                         "tabOrder": len(self.visuals) * 1000},
            "visual": visual,
        })

    def textbox(self, vid, text, box):
        x, y, w, h = box
        self.visuals.append({
            "$schema": f"{SCHEMA}/item/report/definition/visualContainer/2.4.0/schema.json",
            "name": vid,
            "position": {"x": x, "y": y, "z": len(self.visuals) * 1000, "width": w, "height": h,
                         "tabOrder": len(self.visuals) * 1000},
            "visual": {"visualType": "textbox", "objects": {"general": [{"properties": {"paragraphs": [
                {"textRuns": [{"value": text, "textStyle": {"fontWeight": "bold", "fontSize": "20pt"}}]}]}}]},
                "drillFilterOtherVisuals": True},
        })

    def slicers(self):
        for i, (ref, label) in enumerate([("dim_date.year", "Year"), ("dim_store.region_name", "Region"),
                                          ("dim_product.category", "Category"), ("dim_store.channel", "Channel")]):
            self.add(f"slicer_{i}", "slicer", (16, 64 + i * 84, 176, 76), {"Values": [column(ref)]},
                     objects={"data": [{"properties": {"mode": lit("'Dropdown'")}}],
                              "header": [{"properties": {"show": lit("false")}}]},
                     container=title(label))

    def write(self):
        base = RP / "definition" / "pages" / self.pid
        write_json(base / "page.json", {
            "$schema": f"{SCHEMA}/item/report/definition/page/2.1.0/schema.json",
            "name": self.pid, "displayName": self.display, "displayOption": "FitToPage",
            "height": 720, "width": 1280,
        })
        for v in self.visuals:
            write_json(base / "visuals" / v["name"] / "visual.json", v)


def build_report() -> None:
    write_json(RP / "definition.pbir", {"version": "4.0",
                                        "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
    write_json(RP / ".platform", {
        "$schema": f"{SCHEMA}/gitIntegration/platformProperties/2.0.0/schema.json",
        "metadata": {"type": "Report", "displayName": NAME},
        "config": {"version": "2.0", "logicalId": str(uuid.uuid5(uuid.NAMESPACE_URL, NAME + ".rp"))},
    })
    d = RP / "definition"
    write_json(d / "version.json", {"$schema": f"{SCHEMA}/item/report/definition/versionMetadata/1.0.0/schema.json",
                                    "version": "2.0.0"})
    write_json(d / "report.json", {
        "$schema": f"{SCHEMA}/item/report/definition/report/3.4.0/schema.json",
        "themeCollection": {"baseTheme": {"name": THEME, "reportVersionAtImport":
                                          {"visual": "2.15.0", "report": "3.4.0", "page": "2.3.1"},
                                          "type": "SharedResources"}},
        "resourcePackages": [{"name": "SharedResources", "type": "SharedResources", "items": [
            {"name": THEME, "path": f"BaseThemes/{THEME}.json", "type": "BaseTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True, "exportDataMode": "AllowSummarized",
                     "defaultDrillFilterOtherVisuals": True, "allowChangeFilterTypes": True,
                     "useEnhancedTooltips": True, "useDefaultAggregateDisplayName": True},
    })

    # Page 1 - Sales Overview
    p1 = Page("sales_overview", "Sales Overview")
    p1.textbox("title", "Retail Sales Overview · 2023-2024", (16, 8, 900, 48))
    p1.slicers()
    kpis = ["Total Revenue", "Total Profit", "Profit Margin %", "Total Orders", "Avg Order Value",
            "Units Sold", "Active Customers", "Revenue per Customer", "Repeat Customer Rate",
            "YoY Revenue Growth %"]
    for i, k in enumerate(kpis):
        row, col = divmod(i, 5)
        p1.add(f"kpi_{i}", "card", (208 + col * 212, 64 + row * 98, 204, 92), {"Values": [measure(k)]},
               objects={"labels": [{"properties": (
                   {"labelDisplayUnits": lit("1000000D"), "labelPrecision": lit("2L")}
                   if k in ("Total Revenue", "Total Profit") else {"labelDisplayUnits": lit("1D")})}]})
    p1.add("trend", "lineChart", (208, 264, 640, 220),
           {"Category": [column("dim_date.year_month")],
            "Y": [measure("Total Revenue"), measure("Revenue 3M Moving Avg")]},
           container=title("Monthly revenue and 3-month moving average"))
    rev = measure("Total Revenue")
    p1.add("by_category", "barChart", (856, 264, 408, 220),
           {"Category": [column("dim_product.category")], "Y": [rev]}, sort=(rev, "Descending"),
           objects={"labels": [{"properties": {"show": lit("true")}}]},
           container=title("Revenue by category"))
    p1.add("region_channel", "columnChart", (208, 492, 640, 220),
           {"Category": [column("dim_store.region_name")], "Y": [rev], "Series": [column("dim_store.channel")]},
           container=title("Revenue by region and channel"))
    p1.add("treemap", "treemap", (856, 492, 408, 220),
           {"Group": [column("dim_product.category")], "Values": [rev]},
           container=title("Revenue mix by category"))
    p1.write()

    # Page 2 - Products & Customers
    p2 = Page("products_customers", "Products & Customers")
    p2.textbox("title", "Products & Customers", (16, 8, 900, 48))
    p2.slicers()
    p2.add("matrix", "pivotTable", (208, 64, 640, 400),
           {"Rows": [column("dim_product.category", "Category / product"), column("dim_product.product_name")],
            "Values": [measure(m, d) for m, d in [("Total Revenue", "Revenue"), ("Total Profit", "Profit"),
                                                  ("Profit Margin %", "Margin"), ("Units Sold", "Units"),
                                                  ("Category Revenue Share %", "Share"),
                                                  ("Product Rank in Category", "Rank")]]},
           sort=(rev, "Descending"), container=title("Category and product performance"))
    p2.add("scatter", "scatterChart", (856, 64, 408, 400),
           {"Category": [column("dim_product.category")], "X": [measure("Total Revenue")],
            "Y": [measure("Profit Margin %")]},
           objects={"categoryLabels": [{"properties": {"show": lit("true")}}]},
           container=title("Category revenue vs profit margin"))
    p2.add("age_band", "clusteredColumnChart", (208, 472, 420, 240),
           {"Category": [column("dim_customer.age_band")], "Y": [measure("Revenue per Customer")]},
           container=title("Revenue per customer by age band"))
    p2.add("yoy_months", "lineChart", (636, 472, 628, 240),
           {"Category": [column("dim_date.month")], "Y": [rev], "Series": [column("dim_date.year")]},
           container=title("Monthly revenue: 2023 vs 2024"))
    p2.write()

    write_json(d / "pages" / "pages.json", {
        "$schema": f"{SCHEMA}/item/report/definition/pagesMetadata/1.1.0/schema.json",
        "pageOrder": [p1.pid, p2.pid], "activePageName": p1.pid})


def main() -> None:
    theme = RP / "StaticResources" / "SharedResources" / "BaseThemes" / f"{THEME}.json"
    keep = theme.read_bytes() if theme.exists() else None
    for p in (SM, RP):
        if p.exists():
            shutil.rmtree(p)
    if keep is None:
        raise SystemExit(f"Base theme missing: {theme}")
    theme.parent.mkdir(parents=True, exist_ok=True)
    theme.write_bytes(keep)
    write_json(PBI / f"{NAME}.pbip", {"version": "1.0", "artifacts": [{"report": {"path": f"{NAME}.Report"}}],
                                      "settings": {"enableAutoRecovery": True}})
    build_model()
    build_report()
    print(f"Wrote {PBI / (NAME + '.pbip')}")


if __name__ == "__main__":
    main()
