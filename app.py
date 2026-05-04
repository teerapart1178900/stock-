from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Optional
import csv
import os
from datetime import datetime

app = FastAPI(title="ระบบสต็อกสินค้า")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

CSV_FILE = "inventory.csv"
FIELDNAMES = ["id", "name", "category", "quantity", "unit", "min_stock", "price", "updated_at"]

# --- CSV Helpers ---

def init_csv():
    if not os.path.exists(CSV_FILE):
        with open(CSV_FILE, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
            writer.writeheader()
            # Sample data
            sample = [
                {"id": "1", "name": "กระดาษ A4", "category": "เครื่องเขียน", "quantity": "50", "unit": "รีม", "min_stock": "10", "price": "120", "updated_at": datetime.now().isoformat()},
                {"id": "2", "name": "หมึกพิมพ์", "category": "อุปกรณ์สำนักงาน", "quantity": "5", "unit": "ชิ้น", "min_stock": "8", "price": "350", "updated_at": datetime.now().isoformat()},
                {"id": "3", "name": "ปากกาลูกลื่น", "category": "เครื่องเขียน", "quantity": "200", "unit": "แท่ง", "min_stock": "50", "price": "15", "updated_at": datetime.now().isoformat()},
                {"id": "4", "name": "แฟ้มเอกสาร", "category": "เครื่องเขียน", "quantity": "30", "unit": "อัน", "min_stock": "20", "price": "45", "updated_at": datetime.now().isoformat()},
                {"id": "5", "name": "น้ำดื่ม", "category": "สวัสดิการ", "quantity": "3", "unit": "แพ็ค", "min_stock": "10", "price": "60", "updated_at": datetime.now().isoformat()},
            ]
            writer.writerows(sample)

def read_all():
    init_csv()
    with open(CSV_FILE, "r", encoding="utf-8") as f:
        return list(csv.DictReader(f))

def write_all(items):
    with open(CSV_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(items)

def next_id(items):
    if not items:
        return "1"
    return str(max(int(i["id"]) for i in items) + 1)

# --- Models ---

class ProductCreate(BaseModel):
    name: str
    category: str
    quantity: float
    unit: str
    min_stock: float
    price: float

class ProductUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    quantity: Optional[float] = None
    unit: Optional[str] = None
    min_stock: Optional[float] = None
    price: Optional[float] = None

class StockAdjust(BaseModel):
    delta: float  # positive = เพิ่ม, negative = ลด
    note: Optional[str] = ""

# --- Routes ---

@app.get("/")
def serve_index():
    return FileResponse("index.html")

@app.get("/api/products")
def get_products():
    return read_all()

@app.get("/api/products/low-stock")
def get_low_stock():
    items = read_all()
    return [i for i in items if float(i["quantity"]) <= float(i["min_stock"])]

@app.get("/api/products/summary")
def get_summary():
    items = read_all()
    total_items = len(items)
    low_stock = [i for i in items if float(i["quantity"]) <= float(i["min_stock"])]
    total_value = sum(float(i["quantity"]) * float(i["price"]) for i in items)
    categories = list(set(i["category"] for i in items))
    return {
        "total_items": total_items,
        "low_stock_count": len(low_stock),
        "total_value": round(total_value, 2),
        "categories": categories,
    }

@app.get("/api/products/{product_id}")
def get_product(product_id: str):
    items = read_all()
    for item in items:
        if item["id"] == product_id:
            return item
    raise HTTPException(status_code=404, detail="ไม่พบสินค้า")

@app.post("/api/products", status_code=201)
def create_product(product: ProductCreate):
    items = read_all()
    new_item = {
        "id": next_id(items),
        "name": product.name,
        "category": product.category,
        "quantity": str(product.quantity),
        "unit": product.unit,
        "min_stock": str(product.min_stock),
        "price": str(product.price),
        "updated_at": datetime.now().isoformat(),
    }
    items.append(new_item)
    write_all(items)
    return new_item

@app.put("/api/products/{product_id}")
def update_product(product_id: str, product: ProductUpdate):
    items = read_all()
    for item in items:
        if item["id"] == product_id:
            if product.name is not None: item["name"] = product.name
            if product.category is not None: item["category"] = product.category
            if product.quantity is not None: item["quantity"] = str(product.quantity)
            if product.unit is not None: item["unit"] = product.unit
            if product.min_stock is not None: item["min_stock"] = str(product.min_stock)
            if product.price is not None: item["price"] = str(product.price)
            item["updated_at"] = datetime.now().isoformat()
            write_all(items)
            return item
    raise HTTPException(status_code=404, detail="ไม่พบสินค้า")

@app.patch("/api/products/{product_id}/adjust")
def adjust_stock(product_id: str, body: StockAdjust):
    items = read_all()
    for item in items:
        if item["id"] == product_id:
            new_qty = float(item["quantity"]) + body.delta
            if new_qty < 0:
                raise HTTPException(status_code=400, detail="สต็อกไม่เพียงพอ")
            item["quantity"] = str(new_qty)
            item["updated_at"] = datetime.now().isoformat()
            write_all(items)
            return item
    raise HTTPException(status_code=404, detail="ไม่พบสินค้า")

@app.delete("/api/products/{product_id}")
def delete_product(product_id: str):
    items = read_all()
    new_items = [i for i in items if i["id"] != product_id]
    if len(new_items) == len(items):
        raise HTTPException(status_code=404, detail="ไม่พบสินค้า")
    write_all(new_items)
    return {"message": "ลบสินค้าเรียบร้อย"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
