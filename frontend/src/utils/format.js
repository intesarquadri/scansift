// src/utils/format.js
export const fmt = {
  price: (n) => `$${Number(n).toFixed(2)}`,
  date:  (iso) => new Date(iso).toLocaleDateString("en-AU", { day:"numeric", month:"short", year:"numeric", hour:"2-digit", minute:"2-digit" }),
  timeAgo: (iso) => {
    const diff = Date.now() - new Date(iso).getTime();
    const mins = Math.floor(diff / 60000);
    if (mins < 1)  return "Just now";
    if (mins < 60) return `${mins}m ago`;
    const hrs = Math.floor(mins / 60);
    if (hrs < 24)  return `${hrs}h ago`;
    return `${Math.floor(hrs / 24)}d ago`;
  },
};

export const CATEGORIES = [
  "Dairy","Bakery","Meat","Seafood","Produce",
  "Pantry","Beverages","Frozen","Snacks","Other",
];

export function parseCSVText(text) {
  const lines   = text.trim().split("\n");
  const headers = lines[0].split(",").map(h => h.trim().toLowerCase().replace(/^"|"$/g,""));
  const required = ["barcode_id","name","price"];
  const missing  = required.filter(r => !headers.includes(r));
  if (missing.length) throw new Error(`Missing columns: ${missing.join(", ")}`);
  const rows = [];
  for (let i = 1; i < lines.length; i++) {
    const vals = lines[i].split(",").map(v => v.trim().replace(/^"|"$/g,""));
    const obj  = Object.fromEntries(headers.map((h,j) => [h, vals[j] || ""]));
    const price = parseFloat(obj.price);
    if (!obj.barcode_id || !obj.name || isNaN(price)) continue;
    rows.push({ barcode_id: obj.barcode_id, name: obj.name, price, category: obj.category || "Other",
                unit: obj.unit || "", sku: obj.sku || "", compare_price: obj.compare_price ? parseFloat(obj.compare_price) : null });
  }
  return rows;
}

export const sampleCSV = `barcode_id,name,price,category,unit,compare_price
5901234123457,Organic Full Cream Milk 2L,4.50,Dairy,2L,5.00
4006381333931,Free Range Eggs 12pk,7.99,Dairy,12pk,
9310015508509,Sourdough Bread 700g,5.50,Bakery,700g,6.50`;
