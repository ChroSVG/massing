
import httpx
import json
import csv
import os
import re
from bs4 import BeautifulSoup
import asyncio

def time_str_to_seconds(time_str):
    """Converts a time string like '1d 2h 3m 4s' to seconds."""
    seconds = 0
    time_str = time_str.lower()
    
    days = re.search(r'(\d+)\s*d', time_str)
    if days:
        seconds += int(days.group(1)) * 86400
        
    hours = re.search(r'(\d+)\s*h', time_str)
    if hours:
        seconds += int(hours.group(1)) * 3600
        
    minutes = re.search(r'(\d+)\s*m', time_str)
    if minutes:
        seconds += int(minutes.group(1)) * 60
        
    secs = re.search(r'(\d+)\s*s', time_str)
    if secs:
        seconds += int(secs.group(1))
        
    if not days and not hours and not minutes and not secs and time_str.strip().isdigit():
        seconds += int(time_str.strip())
        
    return seconds

async def get_online_html(item_name: str):
    """Fetches the HTML content of an item page from the wiki asynchronously."""
    url = "https://growtopia.fandom.com/api.php"
    params = {
        "action": "parse",
        "format": "json",
        "page": item_name,
        "prop": "text",
        "disableeditsection": 1,
    }
    headers = {'User-Agent': 'ScrapingBot/1.0'}
    
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url, params=params, headers=headers)
            response.raise_for_status()
            data = response.json()
            if "error" in data:
                # print(f"API Error: {data['error']['info']}")
                return None
            html_content = data['parse']['text']['*']
            return html_content
        except httpx.RequestError as e:
            # print(f"An error occurred while fetching the URL: {e}")
            return None

def extract_item_card_data(item_card):
    """Extracts data from the item card."""
    data = {}
    if not item_card:
        return data

    header = item_card.find('div', class_='card-header')
    if header:
        header_text = header.get_text(strip=True)
        if '(Rarity: ' in header_text:
            parts = header_text.split('(Rarity: ')
            data['name'] = parts[0].strip()
            data['rarity'] = parts[1].replace(')', '').strip()

    description_div = item_card.find('div', class_='card-text colorable')
    if description_div:
        data['description'] = description_div.get_text(strip=True)

    data_table = item_card.find('table', class_='card-field')
    if data_table:
        data['properties'] = {}
        for row in data_table.find_all('tr'):
            key_tag = row.find('th')
            value_tag = row.find('td')
            if key_tag and value_tag:
                key = key_tag.get_text(strip=True)
                value = value_tag.get_text(strip=True, separator=' ')
                data['properties'][key] = value

        processed_properties = {}
        if 'Hardness' in data['properties']:
            hardness_str = data['properties']['Hardness']
            hits = re.findall(r'(\d+)\s*Hits', hardness_str)
            processed_properties['hardness_normal'] = int(hits[0]) if len(hits) > 0 else None
            processed_properties['hardness_pickaxe'] = int(hits[1]) if len(hits) > 1 else None
            del data['properties']['Hardness']

        if 'Grow Time' in data['properties']:
            time_str = data['properties']['Grow Time']
            data['properties']['Grow Time'] = time_str_to_seconds(time_str)

        data['properties'].update(processed_properties)
    return data

def extract_splicing_data(content):
    """Extracts splicing data."""
    splicing = []
    recipe_boxes = content.find_all('div', class_='recipebox')
    for box in recipe_boxes:
        header = box.find('th')
        if header and 'Splicing' in header.get_text():
            rows = box.find_all('tr')
            for i, row in enumerate(rows):
                if 'mixing the following seeds' in row.get_text() and i + 1 < len(rows):
                    recipe_row = rows[i+1]
                    seed_links = recipe_row.find_all('a')
                    if seed_links and len(seed_links) >= 2:
                        item1_name = seed_links[0].get_text(strip=True).replace(" Seed", "")
                        item2_name = seed_links[1].get_text(strip=True).replace(" Seed", "")
                        splicing = [item1_name, item2_name]
                    break 
            break 
    return splicing

def extract_possibilities_data(content):
    """Extracts possibilities data from either a <ul> or a <table>."""
    possibilities = []
    possibilities_h = content.find(lambda tag: (tag.name == 'h2' or tag.name == 'h3') and tag.find('span', class_='mw-headline', id=re.compile(r'Possibilit')))

    if possibilities_h:
        next_node = possibilities_h.find_next_sibling()
        while next_node and next_node.name not in ['h2', 'h3']:
            if next_node.name == 'ul':
                for li in next_node.find_all('li'):
                    item_name_tag = li.find('a')
                    item_name = item_name_tag.get_text(strip=True) if item_name_tag else None
                    text = li.get_text(strip=True)
                    match = re.search(r'Up to (\d+) can be', text)
                    max_drop = int(match.group(1)) if match else None
                    if item_name and max_drop is not None:
                        possibilities.append({"item_name": item_name, "max_drop": max_drop})
                break

            elif next_node.name == 'table' and 'article-table' in next_node.get('class', []):
                for tr in next_node.find_all('tr')[1:]:
                    tds = tr.find_all('td')
                    if len(tds) == 2:
                        item_name_tag = tds[0].find('a')
                        item_name = item_name_tag.get_text(strip=True) if item_name_tag else None

                        recipe_text = tds[1].get_text(strip=True)
                        match = re.search(r'Up to (\d+) can be', recipe_text)
                        max_drop = int(match.group(1)) if match else None

                        if item_name and max_drop is not None:
                            possibilities.append({"item_name": item_name, "max_drop": max_drop})
                break

            next_node = next_node.find_next_sibling()
    return possibilities

def extract_data(soup):
    """Extracts and processes item data from the parsed HTML."""
    content = soup.find('div', class_='mw-parser-output')
    if not content:
        return {"error": "Main content not found"}

    item_card = content.find('div', class_='gtw-card item-card')
    data = extract_item_card_data(item_card)
    data['splicing'] = extract_splicing_data(content)
    data['possibilities'] = extract_possibilities_data(content)
    
    return data

def save_to_json(data, output_dir):
    """Saves data to a JSON file."""
    json_filename = os.path.join(output_dir, 'data.json')
    with open(json_filename, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=4, ensure_ascii=False)
    print(f"Successfully saved data to {json_filename}")

def save_to_csv(data, output_dir):
    """Saves data to a CSV file."""
    csv_filename = os.path.join(output_dir, 'data.csv')
    properties = data.get('properties', {})
    
    splicing_list = data.get('splicing', [])
    splicing_str = ""
    if len(splicing_list) == 2:
        splicing_str = f"{splicing_list[0]}+{splicing_list[1]}"

    possibilities_list = data.get('possibilities', [])
    possibilities_str = ", ".join([f"{p.get('item_name')}:{p.get('max_drop')}" for p in possibilities_list])
    
    flat_data = {
        'name': data.get('name_only', data.get('name')),
        'rarity': data.get('rarity'),
        'description': data.get('description'),
        **properties,
        'splicing': splicing_str,
        'possibilities': possibilities_str,
    }

    with open(csv_filename, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(flat_data.keys())
        writer.writerow(flat_data.values())
    print(f"Successfully saved data to {csv_filename}")

async def main():
    """Main function to fetch, parse, and save data."""
    item_to_scrap = input("nama item: ")
    item_to_scrap = item_to_scrap.title().replace(" ", "_")
    print(f"Attempting to scrap data for: {item_to_scrap}")

    html_content = await get_online_html(item_to_scrap)
    if not html_content:
        print(f"Item '{item_to_scrap}' tidak ditemukan.")
        return

    output_dir = os.path.join("output", item_to_scrap)
    os.makedirs(output_dir, exist_ok=True)

    soup = BeautifulSoup(f"<html><body>{html_content}</body></html>", 'html.parser')
    item_data = extract_data(soup)

    if "error" in item_data:
        print(f"Could not extract data: {item_data['error']}")
        return

    save_to_json(item_data, output_dir)
    save_to_csv(item_data, output_dir)

if __name__ == "__main__":
    asyncio.run(main())
