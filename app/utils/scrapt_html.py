import requests
import csv

def get_item_html(item_name):
    url = "https://growtopia.fandom.com/api.php"
    
    # Menggunakan action=parse untuk mendapatkan HTML
    params = {
        "action": "parse",
        "format": "json",
        "page": item_name,
        "prop": "text",
        "disableeditsection": 1,
    }
    
    headers = {'User-Agent': 'GT_HTML_Collector/1.0'}
    
    try:
        response = requests.get(url, params=params, headers=headers)
        data = response.json()
        
        if "error" in data:
            print(f"Error: {data['error']['info']}")
            return None
            
        # Mengambil HTML murni dari dalam JSON
        html_content = data['parse']['text']['*']
        return html_content
        
    except Exception as e:
        print(f"Terjadi kesalahan: {e}")
        return None

# --- Eksekusi ---
item = "Window"
html_raw = get_item_html(item)

if html_raw:
    # 1. Simpan ke file .html untuk Anda buka di browser
    with open(f"{item.lower()}_page.html", "w", encoding="utf-8") as f:
        # Menambahkan tag dasar agar bisa dibuka rapi di browser
        f.write(f"<html><body>{html_raw}</body></html>")
    
    # 2. Simpan ke file .csv untuk keperluan database/Firebase
    with open("gt_items_html.csv", "w", newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(["Item Name", "HTML Content"])
        writer.writerow([item, html_raw])

    print(f"Selesai! File '{item.lower()}_page.html' dan 'gt_items_html.csv' telah dibuat.")