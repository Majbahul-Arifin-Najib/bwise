"""Importing a project's material estimation from Excel (feature 1.2).

Reading a file saves nothing: it returns the rows with any problems flagged, the user
corrects them in the browser, and only then are they saved, checked again.
"""
import re
import zipfile
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from io import BytesIO

from flask import Blueprint, jsonify, request, send_file
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from . import ApiError
from .auth import require_role
from .matching import kind_of
from .models import Estimation, EstimationItem, db, now
from .projects import get_open_project
from .validation import OPTIONS, read_estimation

bp = Blueprint("estimations", __name__, url_prefix="/api")

UNITS = OPTIONS["estimateUnits"]
ALIASES = OPTIONS["unitAliases"]
CATEGORY_LABELS = OPTIONS["itemCategories"]
FIELDS = ("item", "quantity", "unit", "category")
TEMPLATE_HEADERS = ("Item", "Category", "Unit", "Quantity")
# Common materials, in units that marketplace products are sold in.
TEMPLATE_ROWS = [
    ("Portland Composite Cement (50 kg)", "raw_material", "bag"),
    ("Deformed Steel Rod (10 mm)", "raw_material", "ton"),
    ("Deformed Steel Rod (12 mm)", "raw_material", "ton"),
    ("Deformed Steel Rod (16 mm)", "raw_material", "ton"),
    ("Deformed Steel Rod (20 mm)", "raw_material", "ton"),
    ("First Class Bricks", "raw_material", "piece"),
    ("Coarse Sand", "raw_material", "cft"),
    ("Fine Sand", "raw_material", "cft"),
    ("Stone Chips (3/4 inch)", "raw_material", "cft"),
    ("Ceramic Wash Basin", "sanitaryware", "piece"),
    ("Commode", "sanitaryware", "piece"),
    ("Basin Mixer Tap", "sanitaryware", "piece"),
    ("uPVC Water Pipe (1 inch)", "sanitaryware", "piece"),
    ("Pipe Fittings", "sanitaryware", "piece"),
]
HEADER_PATTERNS = {
    "quantity": r"\b(qty|quantity|quantities|qnty)\b",
    "unit": r"^(units?|uom|unit of measure(ment)?)$",
    "category": r"\b(category|type|group)\b",
    "item": r"\b(items?|materials?|description|particulars?|names?|products?)\b",
}
HEADER_SCAN, MAX_SCAN, MAX_COLUMNS = 20, 2000, 26
MAX_ITEMS = 500
MAX_QUANTITY = Decimal(10) ** 11


# ---- Template ----


@bp.get("/estimation-template")
@require_role("project_manager")
def template():
    book = Workbook()
    sheet = book.active
    sheet.title = "Estimation"
    sheet.append(TEMPLATE_HEADERS)
    for name, category, unit in TEMPLATE_ROWS:
        sheet.append((name, CATEGORY_LABELS[category], unit, None))
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="CC4A12")
    for column, width in zip("ABCD", (42, 18, 10, 14)):
        sheet.column_dimensions[column].width = width
    for cell in sheet["D"][1:]:
        cell.fill = PatternFill("solid", fgColor="FFF1E8")
    sheet.freeze_panes = "A2"

    last = 500
    lists = (
        ("B", ",".join(CATEGORY_LABELS.values())),
        ("C", ",".join(UNITS)),
    )
    for column, values in lists:
        rule = DataValidation(type="list", formula1=f'"{values}"', allow_blank=True)
        rule.add(f"{column}2:{column}{last}")
        sheet.add_data_validation(rule)
    quantity_rule = DataValidation(type="decimal", operator="greaterThan", formula1="0", allow_blank=True)
    quantity_rule.error = "Enter a number greater than 0."
    quantity_rule.add(f"D2:D{last}")
    sheet.add_data_validation(quantity_rule)

    notes = book.create_sheet("How to use")
    notes.column_dimensions["A"].width = 100
    for line in (
        "1. Enter the quantity you need in the Quantity column of the Estimation sheet.",
        "2. Leave the quantity empty for materials you do not need. BuildWise lets you remove those rows.",
        "3. Add rows below the list for other materials. Category: Raw material or Sanitaryware.",
        f"4. Units: {', '.join(UNITS)}.",
        "5. Save the file and upload it on the Import Estimation page of your project.",
    ):
        notes.append((line,))
    notes["A1"].alignment = Alignment(wrap_text=True)

    data = BytesIO()
    book.save(data)
    data.seek(0)
    return send_file(
        data,
        as_attachment=True,
        download_name="BuildWise estimation template.xlsx",
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


# ---- Reading a file ----


def cell_value(value):
    """Plain text or a number, so rows can be sent to the browser as JSON."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, (int, float, Decimal)):
        return value
    if isinstance(value, (datetime, date)):
        return value.isoformat()[:10]
    return str(value).strip()


def is_blank(value):
    return value == ""


def find_header(grid):
    """Index of the header row: the first row naming a known column, else the first row with text."""
    first_text = None
    for index, row in enumerate(grid[:HEADER_SCAN]):
        texts = [v for v in row if isinstance(v, str) and v]
        if len(texts) < 2:
            continue
        if first_text is None:
            first_text = index
        if any(re.search(pattern, t.lower()) for t in texts for pattern in HEADER_PATTERNS.values()):
            return index
    return first_text


def guess_mapping(headers):
    mapping, used = {}, set()
    for field, pattern in HEADER_PATTERNS.items():
        for index, header in enumerate(headers):
            if index not in used and re.search(pattern, header.strip().lower()):
                mapping[field] = index
                used.add(index)
                break
    return mapping


def read_mapping(width, guessed):
    """Column choices sent with the file override the guesses. '' means 'not in the file'."""
    mapping, errors = dict(guessed), {}
    for field in FIELDS:
        value = request.form.get(field)
        if value is None:
            continue
        if value == "":
            mapping.pop(field, None)
        elif value.isdigit() and int(value) < width:
            mapping[field] = int(value)
        else:
            errors[field] = "Choose a column from the list."
    chosen = [mapping[f] for f in FIELDS if f in mapping]
    if len(chosen) != len(set(chosen)):
        errors["mapping"] = "Choose a different column for each field."
    if errors:
        raise ApiError("Please check the column choices.", 400, errors)
    return mapping


def normal_unit(text):
    key = str(text).strip().lower().rstrip(".")
    key = re.sub(r"\s+", " ", key)
    if key in UNITS:
        return key
    return ALIASES.get(key) or ALIASES.get(key + ".")


def normal_category(text, name):
    """'raw_material' or 'sanitaryware' from a category cell, or a guess from the item name."""
    key = str(text).strip().lower()
    if key:
        if "sanitar" in key or key in (c.lower() for c in OPTIONS["categories"]["sanitaryware"]):
            return "sanitaryware"
        if "raw" in key or key in (c.lower() for c in OPTIONS["categories"]["raw_material"]):
            return "raw_material"
        return None
    if name and kind_of(name, "sanitaryware") and not kind_of(name, "raw_material"):
        return "sanitaryware"
    return "raw_material"


def parse_quantity(value):
    """(number, problem). Numeric cells are rounded to 3 decimals; text must be a plain number."""
    if is_blank(value):
        return None, "Quantity is missing."
    if isinstance(value, str):
        text = value.replace(",", "").strip()
        if not re.fullmatch(r"\d+(\.\d{1,3})?", text):
            return None, "Quantity must be a number, with at most 3 decimal places."
        number = Decimal(text)
    else:
        try:
            number = round(Decimal(str(value)), 3)
        except InvalidOperation:
            return None, "Quantity must be a number."
        if not number.is_finite():
            return None, "Quantity must be a number."
    if not 0 < number < MAX_QUANTITY:
        return None, "Quantity must be greater than 0."
    return number, None


def check_row(values):
    """One estimation row as the browser shows it, with a problem message per field."""
    name, category_cell, quantity_cell, unit_cell = (values.get(f, "") for f in ("item", "category", "quantity", "unit"))
    name = str(name).strip()
    problems = {}
    if not name:
        problems["name"] = "Item name is missing."
    elif len(name) > 200:
        problems["name"] = "Item name must be 200 characters or fewer."

    category = normal_category(category_cell, name)
    if category is None:
        problems["category"] = f'Category "{category_cell}" is not Raw material or Sanitaryware.'

    quantity, problem = parse_quantity(quantity_cell)
    if problem:
        problems["quantity"] = problem

    unit = normal_unit(unit_cell) if not is_blank(unit_cell) else None
    if is_blank(unit_cell):
        problems["unit"] = "Unit is missing."
    elif unit is None:
        problems["unit"] = f'Unit "{unit_cell}" is not recognised.'

    return {
        "name": name,
        "category": category or "",
        "quantity": float(quantity) if quantity is not None else str(quantity_cell),
        "unit": unit or "",
        "problems": problems,
    }


def open_workbook(upload):
    if upload is None or not upload.filename:
        raise ApiError("Choose an Excel file.", 400, {"file": "Choose an Excel file."})
    if not upload.filename.lower().endswith((".xlsx", ".xlsm")):
        message = "Upload an Excel workbook (.xlsx). Save older .xls files as .xlsx first."
        raise ApiError(message, 400, {"file": message})
    try:
        return load_workbook(BytesIO(upload.read()), read_only=True, data_only=True)
    except (zipfile.BadZipFile, OSError, KeyError, ValueError, TypeError) as error:
        message = "This file could not be read as an Excel workbook."
        raise ApiError(message, 400, {"file": message}) from error


def read_grid(sheet):
    grid = []
    for row in sheet.iter_rows(max_row=MAX_SCAN, max_col=MAX_COLUMNS, values_only=True):
        grid.append([cell_value(v) for v in row])
    return grid


@bp.post("/projects/<code>/estimations/read")
@require_role("project_manager")
def read_file(code):
    get_open_project(code)
    book = open_workbook(request.files.get("file"))
    try:
        names = book.sheetnames
        wanted = request.form.get("sheet") or None
        if wanted is not None and wanted not in names:
            raise ApiError("Choose a sheet from the list.", 400, {"sheet": "Choose a sheet from the list."})
        # Without a choice, use the first sheet that has a header row.
        candidates = [wanted] if wanted else names
        grid, header, sheet_name = [], None, candidates[0]
        for name in candidates:
            grid = read_grid(book[name])
            header = find_header(grid)
            sheet_name = name
            if header is not None:
                break
    finally:
        book.close()

    if header is None:
        message = "No table was found in this sheet. Put column names such as Item and Quantity in the first row."
        raise ApiError(message, 400, {"file": message})
    rows = grid[header + 1 :]
    width = max((i + 1 for row in grid[header:] for i, v in enumerate(row) if not is_blank(v)), default=0)
    headers = [str(v) if not is_blank(v) else "" for v in (grid[header] + [""] * width)[:width]]
    columns = [
        {"index": i, "letter": get_column_letter(i + 1), "header": h or f"Column {get_column_letter(i + 1)}"}
        for i, h in enumerate(headers)
    ]
    mapping = read_mapping(width, guess_mapping(headers))

    items, skipped = [], 0
    ready = "item" in mapping and "quantity" in mapping
    if ready:
        for offset, row in enumerate(rows):
            row = row + [""] * (width - len(row))
            values = {field: row[index] for field, index in mapping.items()}
            if all(is_blank(v) for v in values.values()):
                skipped += 1
                continue
            items.append(check_row(values) | {"row": header + offset + 2})
    truncated = len(items) > MAX_ITEMS or len(grid) >= MAX_SCAN
    return jsonify(
        fileName=request.files["file"].filename,
        sheets=names,
        sheet=sheet_name,
        columns=columns,
        mapping=mapping,
        ready=ready,
        items=items[:MAX_ITEMS],
        truncated=truncated,
        skipped=skipped,
    )


# ---- Saving ----


@bp.post("/projects/<code>/estimations")
@require_role("project_manager")
def save(code):
    title, items = read_estimation()
    project = get_open_project(code)
    at = now()
    estimation = Estimation(project_id=project.id, title=title, status="saved", created_at=at)
    db.session.add(estimation)
    db.session.flush()
    db.session.add_all(
        EstimationItem(
            estimation_id=estimation.id,
            item_name=item["name"],
            category=item["category"],
            quantity=item["quantity"],
            unit=item["unit"],
        )
        for item in items
    )
    project.log("edit", f"Estimation imported: {title} ({len(items)} items)", at)
    project.updated_at = at
    db.session.commit()
    return jsonify(id=estimation.id, title=title, itemCount=len(items), project=project.to_json()), 201
