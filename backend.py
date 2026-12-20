"""Google Sheets + Google Drive ilə iş (və Google qoşulmayanda sınaq üçün DEMO rejimi).

Sheet quruluşu ("Main data" vərəqi, sütunlar mövqeyə görə oxunur):
  A Sistemə yerləşdirmə tarixi   B Fakültə               C Əmrin verilmə tarixi
  D Əmrin nömrəsi                E Əmrin növü            F Kafedra
  G Əmrdə olan şəxs(lər)         H Əmrin linki
  I Fayl ID   J Status   K Orijinal fayl adı   L Yükləyən      <- tətbiq özü əlavə edir

"Daxil olmaq" vərəqi: Kafedra | Login | Parol
"""
from __future__ import annotations

import io
import re
import threading
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo

import streamlit as st

BAKU = ZoneInfo("Asia/Baku")

MAIN_SHEET = "Main data"
USERS_SHEET = "Daxil olmaq"

COLS = ["placed_at", "faculty", "order_date", "number", "kind", "kafedra", "persons",
        "link", "file_id", "status", "orig_name", "uploader"]
HEADERS = ["Sistemə yerləşdirmə tarixi: ", "Fakültə", "Əmrin verilmə tarixi:", "Əmrin nömrəsi",
           "Əmrin növü", "Kafedra", "Əmrdə olan şəxs və ya şəxslər", "Əmrin linki",
           "Fayl ID", "Status", "Orijinal fayl adı", "Yükləyən"]
LAST_COL = "L"

STATUS_PENDING = "Gözləyir"
STATUS_DONE = "Tamamlandı"

KAFEDRA_SEP = ", "

_DRIVE_ID_RE = re.compile(r"(?:/d/|[?&]id=)([\w-]{20,})")


def now_str():
    return datetime.now(BAKU).strftime("%d.%m.%Y %H:%M")


def file_id_from_link(link):
    m = _DRIVE_ID_RE.search(link or "")
    return m.group(1) if m else ""


def split_kafedra(text):
    return [k.strip() for k in str(text or "").split(",") if k.strip()]


def row_to_order(values, row_no):
    values = list(values) + [""] * (len(COLS) - len(values))
    o = {c: str(values[i] or "").strip() for i, c in enumerate(COLS)}
    o["row"] = row_no
    if not o["file_id"]:
        o["file_id"] = file_id_from_link(o["link"])
    if not o["status"]:
        o["status"] = STATUS_DONE if (o["number"] and o["kafedra"]) else STATUS_PENDING
    o["kafedras"] = split_kafedra(o["kafedra"])
    return o


def order_to_row(o):
    return [o.get(c, "") for c in COLS]


# ======================================================================
#  Google
# ======================================================================

DRIVE_SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]


def _credentials():
    """OAuth (şəxsi Gmail hesabı) varsa onu, yoxdursa service account-u istifadə edir."""
    if "google_oauth" in st.secrets:
        from google.oauth2.credentials import Credentials
        cfg = st.secrets["google_oauth"]
        return Credentials(
            token=None,
            refresh_token=cfg["refresh_token"],
            client_id=cfg["client_id"],
            client_secret=cfg["client_secret"],
            token_uri="https://oauth2.googleapis.com/token",
            scopes=DRIVE_SCOPES,
        )
    from google.oauth2.service_account import Credentials
    return Credentials.from_service_account_info(dict(st.secrets["gcp_service_account"]), scopes=DRIVE_SCOPES)


class GoogleBackend:
    demo = False

    def __init__(self):
        import gspread
        self.creds = _credentials()
        self.gc = gspread.authorize(self.creds)
        self.sheet_id = st.secrets["app"]["sheet_id"]
        self.folder_id = st.secrets["app"]["folder_id"]
        self._lock = threading.Lock()
        self._headers_checked = False

    # ---- Sheets ----
    def _book(self):
        return self.gc.open_by_key(self.sheet_id)

    def _main(self):
        ws = self._book().worksheet(MAIN_SHEET)
        if not self._headers_checked:
            head = ws.row_values(1)
            if len(head) < len(HEADERS) or any(not str(h).strip() for h in head[8:12]):
                ws.update(range_name=f"I1:{LAST_COL}1", values=[HEADERS[8:]])
            self._headers_checked = True
        return ws

    def list_users(self):
        rows = self._book().worksheet(USERS_SHEET).get_all_values()
        out = []
        for r in rows[1:]:
            r = list(r) + ["", "", ""]
            if r[1].strip():
                out.append({"kafedra": r[0].strip(), "login": r[1].strip(), "password": r[2].strip()})
        return out

    def list_orders(self):
        rows = self._main().get_all_values()
        out = []
        for i, r in enumerate(rows[1:], start=2):
            if not any(str(c).strip() for c in r[:len(COLS)]):
                continue
            out.append(row_to_order(r, i))
        return out

    def _find_row(self, ws, file_id):
        ids = ws.col_values(9)
        for i, v in enumerate(ids, start=1):
            if i > 1 and v.strip() == file_id:
                return i
        links = ws.col_values(8)
        for i, v in enumerate(links, start=1):
            if i > 1 and file_id_from_link(v) == file_id:
                return i
        return None

    # ---- Drive ----
    def _drive(self):
        from googleapiclient.discovery import build
        return build("drive", "v3", credentials=self.creds, cache_discovery=False)

    def upload(self, data, orig_name, mime, uploader, fields=None, final_name=None):
        from googleapiclient.http import MediaIoBaseUpload
        temp_name = final_name or f"YENİ {datetime.now(BAKU):%Y-%m-%d %H-%M} — {orig_name}"
        media = MediaIoBaseUpload(io.BytesIO(data), mimetype=mime or "application/octet-stream", resumable=True)
        f = self._drive().files().create(
            body={"name": temp_name, "parents": [self.folder_id]},
            media_body=media, fields="id,name,webViewLink", supportsAllDrives=True,
        ).execute()
        order = {c: "" for c in COLS}
        order.update(placed_at=now_str(), link=f.get("webViewLink", ""), file_id=f["id"],
                     status=STATUS_PENDING, orig_name=orig_name, uploader=uploader)
        if fields:
            order.update(fields)
            order["status"] = STATUS_DONE
        with self._lock:
            self._main().append_row(order_to_row(order), value_input_option="RAW",
                                    insert_data_option="INSERT_ROWS", table_range=f"A1:{LAST_COL}1")
        return order

    def update(self, file_id, fields, new_name=None):
        if new_name:
            self._drive().files().update(fileId=file_id, body={"name": new_name}, supportsAllDrives=True).execute()
        with self._lock:
            ws = self._main()
            row = self._find_row(ws, file_id)
            if row is None:
                raise RuntimeError("Sheet-də bu fayla uyğun sətir tapılmadı.")
            current = row_to_order(ws.row_values(row), row)
            current.update(fields)
            current["file_id"] = file_id
            current["status"] = STATUS_DONE
            ws.update(range_name=f"A{row}:{LAST_COL}{row}", values=[order_to_row(current)],
                      value_input_option="RAW")

    def delete(self, file_id):
        try:  # Drive-da zibil qutusuna atılır (30 gün ərzində bərpa oluna bilər)
            self._drive().files().update(fileId=file_id, body={"trashed": True}, supportsAllDrives=True).execute()
        except Exception:
            pass
        with self._lock:
            ws = self._main()
            row = self._find_row(ws, file_id)
            if row:
                ws.delete_rows(row)

    def file_meta(self, file_id):
        return self._drive().files().get(fileId=file_id, fields="name,mimeType,size",
                                         supportsAllDrives=True).execute()

    def download(self, file_id):
        from googleapiclient.http import MediaIoBaseDownload
        buf = io.BytesIO()
        req = self._drive().files().get_media(fileId=file_id, supportsAllDrives=True)
        dl = MediaIoBaseDownload(buf, req, chunksize=8 * 1024 * 1024)
        done = False
        while not done:
            _, done = dl.next_chunk()
        return buf.getvalue()


# ======================================================================
#  DEMO (Google qoşulmayıb): məlumatlar yaddaşda saxlanılır
# ======================================================================

DEMO_KAFEDRAS = [
    "Beynəlxalq münasibətlər", "Diplomatiya və müasir inteqrasiya prosesləri", "Riyazi iqtisadiyyat",
    "Dünya iqtisadiyyatı", "Politologiya və sosiologiya", "Maliyyə və menecment", "İqtisadiyyat",
]


class DemoBackend:
    demo = True

    def __init__(self):
        self.users = [{"kafedra": k, "login": f"kaf{i + 1}", "password": "demo"} for i, k in enumerate(DEMO_KAFEDRAS)]
        self.users += [
            {"kafedra": "Admin", "login": "admin", "password": "demo"},
            {"kafedra": "Dekanlıq", "login": "dekan", "password": "demo"},
            {"kafedra": "İş icraçısı", "login": "icraci", "password": "demo"},
        ]
        self.rows, self.files, self.names = [], {}, {}
        self._lock = threading.Lock()

    def list_users(self):
        return list(self.users)

    def list_orders(self):
        return [row_to_order(order_to_row(o), i + 2) for i, o in enumerate(self.rows)]

    def upload(self, data, orig_name, mime, uploader, fields=None, final_name=None):
        fid = "demo" + uuid.uuid4().hex
        with self._lock:
            self.files[fid] = data
            self.names[fid] = final_name or f"YENİ {datetime.now(BAKU):%Y-%m-%d %H-%M} — {orig_name}"
            order = {c: "" for c in COLS}
            order.update(placed_at=now_str(), link=f"https://drive.google.com/file/d/{fid}/view", file_id=fid,
                         status=STATUS_PENDING, orig_name=orig_name, uploader=uploader)
            if fields:
                order.update(fields)
                order["status"] = STATUS_DONE
            self.rows.append(order)
        return order

    def update(self, file_id, fields, new_name=None):
        with self._lock:
            for o in self.rows:
                if o["file_id"] == file_id:
                    o.update(fields)
                    o["status"] = STATUS_DONE
            if new_name:
                self.names[file_id] = new_name

    def delete(self, file_id):
        with self._lock:
            self.rows = [o for o in self.rows if o["file_id"] != file_id]
            self.files.pop(file_id, None)

    def file_meta(self, file_id):
        return {"name": self.names.get(file_id, "fayl"), "size": len(self.files.get(file_id, b""))}

    def download(self, file_id):
        return self.files.get(file_id, b"")


@st.cache_resource(show_spinner=False)
def get_backend():
    try:
        has_google = "app" in st.secrets and ("google_oauth" in st.secrets or "gcp_service_account" in st.secrets)
    except Exception:
        has_google = False
    return GoogleBackend() if has_google else DemoBackend()
