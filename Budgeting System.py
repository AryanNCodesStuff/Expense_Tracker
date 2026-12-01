"""
Import all modules
Agent Email:expensetrackerancs@expense-tracker-513307.iam.gserviceaccount.com
"""
from PIL import Image,ImageOps # Image processing
import pytesseract # OCR (extract text from images)
pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
import gspread  # Google Sheets integration
from google.oauth2.service_account import Credentials
import os  # File and folder handling
from datetime import datetime  # Date formatting
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload
import re
"""
Sheets and Drive Connection
"""
sheet_url = "https://docs.google.com/spreadsheets/d/1y-wedJigA8WaK_w1XhuKeJgbLkPL404CeCfrU2WXHUY/edit?usp=sharing"
spreadsheet_id = sheet_url.split("/d/")[1].split("/")[0]
gc = gspread.service_account(filename="ExpenseTrackerAryan\\Expense_Tracker\\credentials.json")   # Authenticate with your service account
gc.http_client.set_timeout(60)
spreadsheet = gc.open_by_url(sheet_url)     # Open your existing spreadsheet
worksheet = spreadsheet.worksheet("Sheet1")      # Select your worksheet tab
print("Connected to Google Sheets successfully!")       #Testing Connection
print("Spreadsheet:", spreadsheet.title)
print("Worksheet:", worksheet.title)

SCOPES = ["https://www.googleapis.com/auth/drive"]      # Google Drive API permission
credentials = Credentials.from_service_account_file("ExpenseTrackerAryan\\Expense_Tracker\\credentials.json",scopes=SCOPES)   # Authenticate
drive_service = build("drive","v3",credentials=credentials)     # Connect to Google Drive
print("Connected to Google Drive successfully!")

def read_records():                         # Read all existing records
    data = worksheet.get_all_records()
    return data

# Folder IDs from Google Drive
pending_folder_id = "1ZCfpq1U2kI8pNL7kaBIIzN42_KU9VBON"
processed_folder_id = "1k_oyEomGkN45ul4SO4cALNiFLmvs2g-r"

def get_files(folder_id):
    results = drive_service.files().list(
        q=f"'{folder_id}' in parents and trashed=false",
        fields="files(id, name, mimeType)"
    ).execute()

    return results.get("files", [])
'''
def download_file(file_id, file_name):
    if not file_name.lower().endswith((".png", ".jpg", ".jpeg")):
        raise ValueError("Unsupported image format")
    request = drive_service.files().get_media(fileId=file_id)
    file_path = os.path.join("Downloaded", file_name)
    os.makedirs("Downloaded", exist_ok=True)
    with open(file_path, "wb") as f:
        downloader = MediaIoBaseDownload(f, request)
        done = False
        while not done:
            status, done = downloader.next_chunk()
        if status:
            print(f"Download progress: {int(status.progress() * 100)}%")
    return file_path
'''

EXT = {"image/png": ".png", "image/jpeg": ".jpg"}

def download_file(file_id, file_name, mime_type):
    if mime_type not in EXT:
        raise ValueError(f"Unsupported image format: {mime_type}")
    if not file_name.lower().endswith((".png", ".jpg", ".jpeg")):
        file_name += EXT[mime_type]
    request = drive_service.files().get_media(fileId=file_id)
    file_path = os.path.join("Downloaded", file_name)
    os.makedirs("Downloaded", exist_ok=True)
    with open(file_path, "wb") as f:
        downloader = MediaIoBaseDownload(f, request)
        done = False
        while not done:
            status, done = downloader.next_chunk()
    return file_path

def read_chip(img):
    g = img.convert("L")
    d = pytesseract.image_to_data(g, output_type=pytesseract.Output.DICT)
    idx = next((i for i, w in enumerate(d["text"]) if w.strip().lower().startswith("paid")), None)
    if idx is None:
        return ""
    h = d["height"][idx]
    top = d["top"][idx] + h + int(h*0.8)

    band = g.crop((g.width//4, top, g.width*3//4, top + int(h * 3)))
    band = band.resize((band.width * 4, band.height * 4), Image.LANCZOS)
    band = band.point(lambda p: 255 if p > 160 else 0)
    band = ImageOps.expand(band, border=30, fill=255)
    band.save("debug_chip.png")
    t = pytesseract.image_to_string(
        band, config="--psm 7 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ_"
    ).strip().upper()

    print("chip raw:", repr(t))
    t = re.sub(r"[^A-Z]", "", t)
    if t != "FROM" and re.fullmatch(r"[A-Z]{2,4}", t):
        return t[0]+"_"+t[1:]
    return ""

def extract_date(x):
    x=''.join(x.split())
    x=x+f" {datetime.now().year}"
    print(x)
    date = datetime.strptime(x, "%d%b,%I:%M%p %Y")

    if(date>datetime.now()):
        date=date.replace(year=year-1)
    print(date)
    return date.strftime("%d-%m-%Y")


def OCR(image_path,chip=""):                                                #OCR
    img = Image.open(image_path)    # Open the image
    transaction_data = pytesseract.image_to_string(img) # Extract text

    lines = [l.strip() for l in transaction_data.splitlines() if l.strip()]
    print(lines)
    print()

    merchant = lines[1]
    upiid = lines[2]
    amount = float(re.sub(r"[^\d.]", "", lines[3]))
    date_line = next((l for l in lines if re.search(r"ref\s*no", l, re.I)), None)
    if date_line is None:
        raise ValueError("No date/ref line found")
    
    print("Amount: ",amount)
    print("chip: ",chip)
    try:
        code, detail = chip.split("_")
    except ValueError:
        try:
            code, detail = chip.split("-")
        except ValueError:
            code, detail = "--", chip
    print("Code:", code)
    print("Details:", detail)
    date = extract_date(re.split(r"[|Il]?\s*ref", date_line, flags=re.I)[0].strip(" |"))
    print(date)
    return (date,amount,code,detail,merchant,upiid) 

def add_transaction(inp):
    # Find the last filled row in column A (Date)
    dates = worksheet.col_values(1)
    last_row = len(dates)
    # Insert the transaction in the next row
    worksheet.update(
        range_name=f"A{last_row + 1}:F{last_row + 1}",
        values=[inp]
    )

def move_to_processed(file_id):
    drive_service.files().update(
        fileId=file_id,
        addParents=processed_folder_id,
        removeParents=pending_folder_id,
        fields="id, name, parents"
    ).execute()
    print("File moved to Processed successfully!")

def Process_Transaction():
    pending_files = get_files(pending_folder_id)
    if not pending_files:
        print("No files found in Pending folder.")
        return
    print("Files waiting to be processed:")
    for file in pending_files:
        if not file["mimeType"].startswith("image/"):
            continue
        try:
            print("\nProcessing:", file["name"])
            imgpath = download_file(file["id"], file["name"], file["mimeType"])
            chip = read_chip(Image.open(imgpath))
            inp = OCR(imgpath,chip)
            add_transaction(inp)
            move_to_processed(file["id"])
        except Exception as e:
            print("Error processing", file["name"], ":", e)
            print("Leaving file in Pending folder.")

def manual_log():
    print("*"*21)
    print("  Manual Input Mode")
    print("*"*21)
    print()
    date = datetime.strptime(input("Enter date as dd-mm-yyy: "),"%d%m%Y")
    date=date.strftime("%d-%m-%Y")
    amount = input("Enter amount: ")
    code = input("Enter transaction category: ")
    detail = input("Enter transaction description: ")
    merchant = input("Enter receiver's name: ")
    upiid = input("Enter receiver's UPI ID: ")
    return (date,amount,code,detail,merchant,upiid)

Process_Transaction()