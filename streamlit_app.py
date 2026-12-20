"""Əmrlərin qeydiyyatı portalı (Streamlit).

Axın:
  1. İş icraçısı (və ya Admin) əmr faylını yükləyir -> fayl Google Drive qovluğuna düşür,
     "Main data" vərəqinə "Gözləyir" statuslu sətir əlavə olunur.
  2. Admin "Gözləyən əmrlər" bölməsində məlumatları doldurur -> Sheet yenilənir,
     Drive-dakı faylın adı avtomatik dəyişir (məs. "145-k - 20.12.2026 - Məzuniyyət.pdf").
  3. Kafedralar yalnız özlərinə aid əmrləri, Dekanlıq isə bütün əmrləri görür və həmin adla endirir.
"""
import hmac
import io
import re
import threading
import zipfile
from collections import OrderedDict
from datetime import date, datetime
from html import escape

import streamlit as st

import backend as B
import extractor as X
from theme import theme_css

st.set_page_config(page_title="Əmrlərin qeydiyyatı", page_icon="📜", layout="wide")

# ---------------- Parametrlər ----------------
APP_TITLE = "ƏMRLƏRİN QEYDİYYATI"
APP_SUB = "Elektron əmr portalı"
ALL_KAFEDRAS = "Bütün kafedralar"
DEAN_LABEL = "Dekanlıq"   # həmişə defolt seçilir
OTHER_KIND = "Digər (özüm yazım)"
ORDER_KINDS = [
    "Məzuniyyət", "Ezamiyyət", "İşə qəbul", "İşdən azad etmə", "Vəzifəyə təyin", "Köçürmə",
    "Əvəzçilik", "Mükafatlandırma", "Töhmət / intizam", "Tədris yükü", "Dərs cədvəli",
    "Tələbə: bərpa", "Tələbə: xaric", "Tələbə: köçürmə", "Akademik məzuniyyət", "Təcrübə",
    "İmtahan / sessiya", "Komissiya yaradılması",
]
ALLOWED_TYPES = ["pdf", "doc", "docx", "jpg", "jpeg", "png", "xls", "xlsx"]
MAX_MB = 25
PAGE_SIZE = 20
AUTO_READ_FIRST = 3   # gözləyən əmrlərdən ilk neçəsi avtomatik oxunur (qalanı düymə ilə)


def _secret(section, key, default):
    try:
        return st.secrets[section].get(key, default)
    except Exception:
        return default


DEFAULT_FACULTY = _secret("app", "faculty", "Beynəlxalq münasibətlər və iqtisadiyyat")
NAME_TEMPLATE = _secret("app", "name_template", "{number} - {order_date} - {kind}")

ROLE_ADMIN, ROLE_DEAN, ROLE_CLERK, ROLE_KAF = "admin", "dean", "clerk", "kafedra"
ROLE_LABEL = {ROLE_ADMIN: "Admin", ROLE_DEAN: "Dekanlıq", ROLE_CLERK: "İş icraçısı", ROLE_KAF: "Kafedra"}

db = B.get_backend()


# ---------------- Köməkçilər ----------------
def esc(v):
    return escape(str(v if v is not None else ""))


_LATIN = str.maketrans({"ş": "s", "ç": "c", "ı": "i", "ə": "e", "ğ": "g", "ö": "o", "ü": "u", "\u0307": None})


def norm(text):
    return str(text or "").strip().lower().translate(_LATIN)


def role_of(kafedra_name):
    n = norm(kafedra_name)
    if n == "admin":
        return ROLE_ADMIN
    if n.startswith("dekan"):
        return ROLE_DEAN
    if n.startswith("is icraci"):
        return ROLE_CLERK
    return ROLE_KAF


def parse_date(text):
    for fmt in ("%d.%m.%Y", "%d.%m.%Y %H:%M", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(str(text).strip(), fmt).date()
        except ValueError:
            pass
    return None


_BAD_CHARS = re.compile(r'[\\/:*?"<>|\r\n\t]+')


def safe_name(text):
    return re.sub(r"\s+", " ", _BAD_CHARS.sub("-", str(text))).strip(" .-") or "emr"


def ext_of(name):
    m = re.search(r"\.([A-Za-z0-9]{1,5})$", name or "")
    return "." + m.group(1).lower() if m else ""


def template_hint():
    return (NAME_TEMPLATE.replace("{number}", "[nömrə]").replace("{order_date}", "[tarix]")
            .replace("{kind}", "[növ]").replace("{kafedra}", "[kafedra]").replace("{faculty}", "[fakültə]"))


def build_file_name(o):
    base = NAME_TEMPLATE.format(
        number=o.get("number", ""), order_date=o.get("order_date", ""), kind=o.get("kind", ""),
        kafedra=o.get("kafedra", ""), faculty=o.get("faculty", ""),
    )
    return safe_name(base)[:150] + ext_of(o.get("orig_name", ""))


@st.cache_data(ttl=60, show_spinner=False)
def load_users():
    return db.list_users()


@st.cache_data(ttl=20, show_spinner=False)
def load_orders():
    return db.list_orders()


@st.cache_data(ttl=3600, show_spinner=False)
def drive_name(file_id):
    try:
        return db.file_meta(file_id).get("name", "")
    except Exception:
        return ""


def refresh():
    load_orders.clear()
    load_users.clear()


def download_name(o):
    if o["status"] == B.STATUS_DONE and o["number"]:
        name = build_file_name(o)
        if ext_of(name):
            return name
        real = drive_name(o["file_id"]) if o["file_id"] else ""
        return name + ext_of(real)
    return o["orig_name"] or drive_name(o["file_id"]) or "emr"


def kafedra_list():
    return [u["kafedra"] for u in load_users() if role_of(u["kafedra"]) == ROLE_KAF]


def norm_number(text):
    """Əmr nömrəsini müqayisə üçün təmizləyir: bütün boşluqlar (öndə, sonda, ortada) və № işarəsi silinir."""
    return re.sub(r"\s+", "", str(text or "")).replace("№", "").lower()


def find_duplicates(number, exclude_file_id=None, exclude_row=None):
    key = norm_number(number)
    if not key:
        return []
    return [o for o in load_orders() if norm_number(o["number"]) == key
            and not (exclude_file_id and o["file_id"] == exclude_file_id)
            and not (exclude_row and o["row"] == exclude_row)]


def duplicate_notice(dups):
    items = "".join(
        f"<li><b>№ {esc(o['number'])}</b> · {esc(o['order_date'])} · {esc(o['kind'])}"
        f"{' · ' + esc(', '.join(kafedra_chips(o))) if kafedra_chips(o) else ''}</li>" for o in dups[:5])
    st.markdown('<div class="notice notice-closed"><div class="card-title">⚠️ Bu nömrəli əmr artıq mövcuddur</div>'
                f'<div class="card-meta"><ul style="margin:6px 0 0 18px; padding:0">{items}</ul></div></div>',
                unsafe_allow_html=True)


def kafedra_chips(o):
    return [k for k in o["kafedras"] if norm(k) != norm(DEAN_LABEL)]


def visible_orders(user):
    orders = [o for o in load_orders()]
    if user["role"] in (ROLE_ADMIN, ROLE_DEAN, ROLE_CLERK):
        return orders
    done = [o for o in orders if o["status"] == B.STATUS_DONE]
    targets = {norm(user["kafedra"]), norm(ALL_KAFEDRAS)}
    return [o for o in done if targets & {norm(k) for k in o["kafedras"]}]


def sort_key(o):
    d = parse_date(o["order_date"]) or date.min
    p = parse_date(o["placed_at"]) or date.min
    return (d, p, o["row"])


# Endirmə: fayl baytları kiçik yaddaşda saxlanılır (callable ayrıca axında işləyir)
_DL_CACHE, _DL_LOCK = OrderedDict(), threading.Lock()


def fetch_bytes(file_id):
    with _DL_LOCK:
        if file_id in _DL_CACHE:
            _DL_CACHE.move_to_end(file_id)
            return _DL_CACHE[file_id]
    data = db.download(file_id)
    with _DL_LOCK:
        _DL_CACHE[file_id] = data
        while sum(len(v) for v in _DL_CACHE.values()) > 200 * 1024 * 1024 and len(_DL_CACHE) > 1:
            _DL_CACHE.popitem(last=False)
    return data


def zip_of(orders):
    def build():
        buf = io.BytesIO()
        used = set()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for o in orders:
                if not o["file_id"]:
                    continue
                name = download_name(o)
                base, ext, n = name, "", 2
                if ext_of(name):
                    base, ext = name[: -len(ext_of(name))], ext_of(name)
                while name in used:
                    name = f"{base} ({n}){ext}"
                    n += 1
                used.add(name)
                try:
                    z.writestr(name, fetch_bytes(o["file_id"]))
                except Exception:
                    pass
        return buf.getvalue()
    return build


# ---------------- Dizayn hissələri ----------------
def banner_html():
    return (
        '<div class="reg-banner"><div class="reg-banner-icon">📜</div>'
        f'<div class="reg-banner-title">{APP_TITLE}</div><div class="reg-banner-line"></div>'
        f'<div class="reg-banner-sub">{APP_SUB}</div></div>'
    )


def paper_header():
    now = datetime.now(B.BAKU)
    st.markdown(
        '<div class="ex-paper">'
        f'<div class="ex-paper-org">{APP_TITLE}</div>'
        f'<div class="ex-paper-fac">{esc(DEFAULT_FACULTY.upper())}</div>'
        '<div class="ex-paper-seal">🏛️</div>'
        '<div class="ex-paper-title">SİSTEMƏ GİRİŞ</div>'
        '<div class="ex-paper-kind">KAFEDRA · DEKANLIQ · ADMİN</div>'
        '<div class="ex-paper-rule"></div>'
        '<div class="ex-paper-greet">Xoş gəlmisiniz</div>'
        '<div class="ex-paper-sub">Login və parolunuzu daxil edin</div>'
        '<div class="ex-paper-meta">'
        f'<span>Sənəd № ƏM-{now:%Y%m%d}</span><span>Giriş səhifəsi</span><span>Tarix: {now:%d.%m.%Y}</span>'
        '</div></div>',
        unsafe_allow_html=True,
    )


def topbar(eyebrow, title, subtitle=""):
    sub = f"<p>{esc(subtitle)}</p>" if subtitle else ""
    st.markdown(f'<div class="topbar"><div class="eyebrow">{esc(eyebrow)}</div><h1>{esc(title)}</h1>{sub}</div>',
                unsafe_allow_html=True)


def stat_tiles(items):
    cells = "".join(f'<div class="stat"><div class="v">{esc(v)}</div><div class="l">{esc(l)}</div></div>'
                    for v, l in items)
    st.markdown(f'<div class="stats">{cells}</div>', unsafe_allow_html=True)


def empty_box(text, emoji="📭"):
    st.markdown(f'<div class="empty-box"><div class="e">{emoji}</div>{esc(text)}</div>', unsafe_allow_html=True)


def status_pill(o):
    if o["status"] == B.STATUS_DONE:
        return '<span class="pill pill-done">✅ Tamamlandı</span>'
    return '<span class="pill pill-pending">⏳ Məlumat gözləyir</span>'


def order_card_html(o, show_status=False):
    if o["status"] == B.STATUS_DONE and o["number"]:
        title = f"Əmr № {o['number']}"
        sub = " · ".join(x for x in [o["order_date"], o["kind"]] if x)
    else:
        title = o["orig_name"] or "Yeni yüklənmiş fayl"
        sub = "Admin tərəfindən məlumatların doldurulması gözlənilir"
    chips = "".join(f'<span class="ex-chip k">🏛️ {esc(k)}</span>' for k in kafedra_chips(o))
    if o["faculty"]:
        chips += f'<span class="ex-chip">🎓 {esc(o["faculty"])}</span>'
    if o["placed_at"]:
        chips += f'<span class="ex-chip">🗓️ Sistemə: {esc(o["placed_at"])}</span>'
    if show_status and o["uploader"]:
        chips += f'<span class="ex-chip">👤 Yükləyən: {esc(o["uploader"])}</span>'
    persons = f'<div class="ex-persons">👥 {esc(o["persons"])}</div>' if o["persons"] else ""
    pill = f'<div class="pills">{status_pill(o)}</div>' if show_status else ""
    return (
        '<div class="ex-card"><div class="head"><div class="ex-card-top" style="margin-bottom:6px">'
        '<div class="ex-avatar">📄</div><div>'
        f'<div class="ex-name">{esc(title)}</div><div class="ex-sub">{esc(sub)}</div></div></div>{pill}</div>'
        f'{persons}<div class="ex-chips">{chips}</div></div>'
    )


def file_buttons(o, key):
    if o["file_id"]:
        fid = o["file_id"]
        st.download_button("⬇️ Endir", data=lambda fid=fid: fetch_bytes(fid), file_name=download_name(o),
                           key=f"dl_{key}", on_click="ignore", width="stretch")


MAX_PREVIEW_PAGES = 15


@st.cache_data(show_spinner=False, max_entries=30)
def pdf_pages(data, max_pages=MAX_PREVIEW_PAGES):
    """PDF səhifələrini şəkilə çevirir: istənilən brauzerdə (telefonda da) açılır."""
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument(data)
    total = len(doc)
    out = []
    for i in range(min(total, max_pages)):
        img = doc[i].render(scale=1.6).to_pil()
        buf = io.BytesIO()
        img.convert("RGB").save(buf, format="JPEG", quality=85)
        out.append(buf.getvalue())
    return out, total


@st.cache_data(show_spinner=False, max_entries=30)
def docx_html(data):
    import docx
    d = docx.Document(io.BytesIO(data))
    parts = []
    for p in d.paragraphs:
        t = p.text.strip()
        if not t:
            continue
        style = (p.style.name or "").lower() if p.style is not None else ""
        bold = style.startswith("heading") or style.startswith("title") or all(r.bold for r in p.runs if r.text.strip())
        parts.append(f"<p>{'<b>' + esc(t) + '</b>' if bold else esc(t)}</p>")
    for tbl in d.tables:
        rows = "".join("<tr>" + "".join(f"<td>{esc(c.text)}</td>" for c in r.cells) + "</tr>" for r in tbl.rows)
        parts.append(f"<table>{rows}</table>")
    return "".join(parts)


def preview(data, name, key):
    """Faylın sayt daxilində ilkin baxışı: PDF (səhifələr şəkil kimi), şəkil, Word (.docx), Excel."""
    ext = ext_of(name)
    try:
        if ext == ".pdf":
            pages, total = pdf_pages(data)
            if not pages:
                st.info("ℹ️ PDF boşdur.")
            for i, img in enumerate(pages, start=1):
                st.markdown(f'<div class="page-no">Səhifə {i} / {total}</div>', unsafe_allow_html=True)
                st.image(img, width="stretch")
            if total > len(pages):
                st.caption(f"Yalnız ilk {len(pages)} səhifə göstərilir. Qalanını görmək üçün faylı endirin.")
        elif ext in (".jpg", ".jpeg", ".png"):
            st.image(data, width="stretch")
        elif ext == ".docx":
            html = docx_html(data)
            st.markdown(f'<div class="doc-view">{html or "<i>Mətn tapılmadı</i>"}</div>', unsafe_allow_html=True)
        elif ext in (".xlsx", ".xls"):
            import pandas as pd
            sheets = pd.read_excel(io.BytesIO(data), sheet_name=None, header=None)
            for sname, df in sheets.items():
                st.caption(f"Vərəq: {sname}")
                st.dataframe(df.fillna(""), hide_index=True, width="stretch")
        else:
            st.info("ℹ️ Köhnə .doc formatı üçün baxış yoxdur. Faylı endirib açın və ya PDF/DOCX kimi yükləyin.")
    except Exception as e:
        st.warning(f"⚠️ Baxış göstərilə bilmədi ({e}). Faylı endirib yoxlaya bilərsiniz.")


def view_toggle(o, key, label="👁️ Bax"):
    """Hər kəs üçün: fayl saytın içində açılır (Drive səhifəsi açılmır)."""
    if not o["file_id"]:
        return
    if st.toggle(label, key=f"pv_{key}"):
        file_view(o, key, height=560)


def file_view(o, key, height=700):
    try:
        with st.spinner("Fayl açılır…"):
            data = fetch_bytes(o["file_id"])
    except Exception as e:
        st.error(f"❌ Fayl açılmadı: {e}")
        return
    with st.container(height=height, border=True):
        preview(data, o["orig_name"] or download_name(o), key)


# ---------------- Giriş ----------------
def login_page():
    st.markdown(banner_html(), unsafe_allow_html=True)
    if db.demo:
        st.markdown('<div class="demo-note">🧪 DEMO rejimi: Google hələ qoşulmayıb. Sınaq girişləri: '
                    '<b>admin</b>, <b>dekan</b>, <b>icraci</b>, <b>kaf1</b>…<b>kaf7</b> — parol hamısında '
                    '<b>demo</b>.</div>', unsafe_allow_html=True)
    _, mid, _ = st.columns([1, 1.5, 1])
    with mid:
        paper_header()
        with st.form("login_form"):
            login = st.text_input("Login", placeholder="Loginizi yazın")
            pw = st.text_input("Parol", type="password", placeholder="Parolunuzu yazın")
            ok = st.form_submit_button("🔓 Daxil ol", type="primary", width="stretch")
        if ok:
            try:
                users = load_users()
            except Exception as e:
                st.error(f"Giriş məlumatları oxunmadı: {e}")
                return
            login_n = login.strip().lower()
            for u in users:
                if u["login"].lower() == login_n and hmac.compare_digest(u["password"].encode(), pw.strip().encode()):
                    st.session_state["user"] = {"login": u["login"], "kafedra": u["kafedra"],
                                                "role": role_of(u["kafedra"])}
                    st.rerun()
            st.error("❌ Login və ya parol yanlışdır.")


def header(user):
    left, right = st.columns([4, 1.4])
    with right:
        st.markdown(f'<div class="who">👤 {esc(user["kafedra"])}</div>', unsafe_allow_html=True)
        b1, b2 = st.columns(2)
        if b1.button("🔄", help="Məlumatları yenilə", width="stretch"):
            refresh()
            st.rerun()
        if b2.button("Çıxış", width="stretch"):
            st.session_state.clear()
            st.rerun()
    with left:
        if db.demo:
            st.markdown('<div class="demo-note">🧪 DEMO rejimi — məlumatlar yalnız yaddaşda saxlanılır.</div>',
                        unsafe_allow_html=True)
    role = user["role"]
    if role == ROLE_KAF:
        topbar("Kafedra paneli", user["kafedra"], "Kafedranıza aid bütün əmrlər burada görünür və endirilə bilər")
    elif role == ROLE_DEAN:
        topbar("Dekanlıq paneli", "Bütün əmrlər", "Bütün kafedraların əmrləri, axtarış və toplu endirmə")
    elif role == ROLE_CLERK:
        topbar("İş icraçısı paneli", "Əmr yükləmə", "Əmr faylını yükləyin və bütün əmrləri izləyin")
    else:
        topbar("Admin paneli", "Əmrlərin idarə olunması",
               "Yüklənmiş əmrlərin məlumatlarını doldurun — fayl adı avtomatik dəyişəcək")


# ---------------- Əmr formu (admin) ----------------
@st.cache_data(show_spinner=False, max_entries=60, ttl=6 * 3600)
def _extract_cached(data, name, kafs):
    return X.extract(data, name, ORDER_KINDS, list(kafs))


def suggest_for_bytes(data, name, kafs):
    sug = dict(_extract_cached(data, name, kafs))
    if not sug.get("number") and sug.get("number_core"):
        # Fayl adındakı qısa nömrə (3-1D-237) əvvəlki əmrlərə əsasən tam formaya salınır
        known = [o["number"] for o in sorted(load_orders(), key=lambda o: o["row"], reverse=True) if o["number"]]
        year = sug["order_date"].year if sug.get("order_date") else datetime.now(B.BAKU).year
        number, guessed = X.complete_number(sug["number_core"], known, year)
        sug["number"], sug["number_guess"] = number, True
    return sug


def suggest_for_order(o):
    if not o["file_id"]:
        return {}
    try:
        data = fetch_bytes(o["file_id"])
    except Exception:
        return {}
    return suggest_for_bytes(data, o["orig_name"] or download_name(o), tuple(kafedra_list()))


def apply_suggestion(o, sug):
    """Boş sahələri fayldan tapılan məlumatla doldurur (admin yazdığı heç vaxt dəyişmir)."""
    o = dict(o)
    if sug.get("number") and not o["number"]:
        o["number"] = sug["number"]
    if sug.get("order_date") and not o["order_date"]:
        o["order_date"] = sug["order_date"].strftime("%d.%m.%Y")
    if sug.get("kind") and not o["kind"]:
        o["kind"] = sug["kind"]
    if sug.get("kafedras") and not [k for k in o["kafedras"] if k != DEAN_LABEL]:
        o["kafedras"] = [DEAN_LABEL] + sug["kafedras"]
    if sug.get("persons") and not o["persons"]:
        o["persons"] = "\n".join(sug["persons"])
    return o


def suggestion_banner(sug):
    if not sug:
        return
    if sug.get("source") in ("none", "") and not (sug.get("number") or sug.get("order_date")):
        msg = ("Fayldan mətn oxunmadı (skan şəkil və ya köhnə .doc). Məlumatları əllə doldurun."
               if X.ocr_available() or sug.get("source") == "none" else
               "Bu skan faylı oxumaq üçün serverdə OCR yoxdur. Məlumatları əllə doldurun.")
        st.markdown(f'<div class="auto-box off">✍️ {esc(msg)}</div>', unsafe_allow_html=True)
        return
    found = []
    if sug.get("number"):
        found.append("nömrə (fayl adından, mütləq yoxlayın)" if sug.get("number_guess") else "nömrə")
    if sug.get("order_date"):
        found.append("tarix")
    if sug.get("kind"):
        found.append("növ")
    if sug.get("kafedras"):
        found.append(f"{len(sug['kafedras'])} kafedra")
    if sug.get("persons"):
        found.append(f"{len(sug['persons'])} şəxs")
    src = " (skan mətn tanıma ilə)" if sug.get("source") == "ocr" else ""
    if found:
        st.markdown(f'<div class="auto-box">🤖 <b>Avtomatik dolduruldu{src}:</b> {esc(", ".join(found))}. '
                    'Yoxlayın, lazım olsa düzəldin və <b>Təsdiqlə</b> düyməsini basın.</div>', unsafe_allow_html=True)
    else:
        st.markdown('<div class="auto-box off">✍️ Fayl oxundu, amma uyğun məlumat tapılmadı. Əllə doldurun.</div>',
                    unsafe_allow_html=True)


def order_form(o, key, submit_label):
    kafs = kafedra_list()
    kaf_opts = [DEAN_LABEL, ALL_KAFEDRAS] + kafs
    extra = [k for k in o["kafedras"] if k not in kaf_opts]
    kaf_opts += extra
    kinds = ORDER_KINDS + [k for k in [o["kind"]] if k and k not in ORDER_KINDS] + [OTHER_KIND]
    with st.form(f"form_{key}", clear_on_submit=False, enter_to_submit=False):
        c1, c1b, c2 = st.columns([1.2, 0.75, 1.3], vertical_alignment="bottom")
        number = c1.text_input("Əmrin nömrəsi *", value=o["number"], placeholder="məs. 145/k")
        search = c1b.form_submit_button("🔎 Axtar", width="stretch")
        d = parse_date(o["order_date"]) or datetime.now(B.BAKU).date()
        odate = c2.date_input("Əmrin verilmə tarixi *", value=d, format="DD.MM.YYYY")
        c3, c4 = st.columns([1.7, 1])
        kind_idx = kinds.index(o["kind"]) if o["kind"] in kinds else 0
        kind_sel = c3.selectbox("Əmrin növü *", kinds, index=kind_idx)
        kind_other = c4.text_input("Siyahıda yoxdursa, növü yazın", placeholder="«Digər» seçin və burada yazın")
        default_kaf = [DEAN_LABEL] + [k for k in o["kafedras"] if k != DEAN_LABEL]
        kafedras = st.multiselect("Kafedra(lar) *", kaf_opts, default=default_kaf,
                                  placeholder="Əmrin aid olduğu kafedranı seçin")
        st.caption("ℹ️ Dekanlıq həmişə seçilidir. Admin, Dekanlıq və İş icraçısı bütün əmrləri avtomatik görür.")
        faculty = st.text_input("Fakültə", value=o["faculty"] or DEFAULT_FACULTY)
        persons = st.text_area("Əmrdə olan şəxs və ya şəxslər", value=o["persons"],
                               placeholder="Hər şəxsi yeni sətirdə yazın", height=90)
        force = st.checkbox("Eyni nömrəli əmr olsa da yadda saxla", key=f"force_{key}")
        go = st.form_submit_button(submit_label, type="primary", width="stretch")
    number = re.sub(r"\s+", " ", number).strip()
    dups = find_duplicates(number, exclude_file_id=o.get("file_id") or None, exclude_row=o.get("row") or None)
    if search:
        if not number:
            st.warning("⚠️ Axtarmaq üçün əmrin nömrəsini yazın.")
        elif dups:
            duplicate_notice(dups)
        else:
            st.success(f"✅ № {number} nömrəli əmr sistemdə yoxdur. Davam edə bilərsiniz.")
        return None
    if not go:
        if dups:
            duplicate_notice(dups)
        return None
    if dups and not force:
        duplicate_notice(dups)
        st.error("Yadda saxlanılmadı. Nömrəni yoxlayın və ya «Eyni nömrəli əmr olsa da yadda saxla» qutusunu işarələyin.")
        return None
    kind = kind_other.strip() if (kind_sel == OTHER_KIND or kind_other.strip()) else kind_sel
    errors = []
    if not number.strip():
        errors.append("Əmrin nömrəsini yazın.")
    if not kind or kind == OTHER_KIND:
        errors.append("Əmrin növünü seçin və ya yazın.")
    if DEAN_LABEL not in kafedras:
        kafedras = [DEAN_LABEL] + kafedras
    if errors:
        for e in errors:
            st.error("⚠️ " + e)
        return None
    return {
        "number": number, "order_date": odate.strftime("%d.%m.%Y"), "kind": kind,
        "kafedra": B.KAFEDRA_SEP.join(kafedras), "faculty": faculty.strip(),
        "persons": "\n".join(x.strip() for x in persons.splitlines() if x.strip()),
    }


def save_order(o, fields):
    merged = {**o, **fields}
    new_name = build_file_name(merged)
    if not ext_of(new_name) and o["file_id"]:
        new_name += ext_of(drive_name(o["file_id"]))
    try:
        with st.spinner("Yadda saxlanılır və Drive-da faylın adı dəyişdirilir…"):
            db.update(o["file_id"], {**fields, "link": o["link"]}, new_name=new_name if o["file_id"] else None)
    except Exception as e:
        st.error(f"❌ Xəta: {e}")
        return
    refresh()
    drive_name.clear()
    st.session_state["flash"] = f"✅ Yadda saxlanıldı. Yeni fayl adı: {new_name}"
    st.rerun()


def delete_block(o, key):
    with st.popover("🗑️ Sil", width="stretch"):
        st.caption("Fayl Drive-da zibil qutusuna atılacaq (30 gün ərzində bərpa oluna bilər) və sətir Sheet-dən silinəcək.")
        if st.button("Bəli, sil", key=f"del_{key}", type="primary", width="stretch"):
            try:
                db.delete(o["file_id"])
            except Exception as e:
                st.error(f"❌ Xəta: {e}")
                return
            refresh()
            st.session_state["flash"] = "🗑️ Əmr silindi."
            st.rerun()


def show_flash():
    msg = st.session_state.pop("flash", None)
    if msg:
        st.success(msg)


# ---------------- Yükləmə ----------------
def upload_tab(user):
    st.markdown('<div class="info-note">📤 Əmr faylını (PDF, Word, şəkil) seçin, aşağıda <b>ilkin baxışda</b> yoxlayın və '
                '<b>Yüklə</b> düyməsini basın. Fayl avtomatik sistemə yerləşəcək. Admin məlumatları doldurduqdan sonra '
                'faylın adı avtomatik dəyişəcək və əmr müvafiq kafedralarda görünəcək.</div>', unsafe_allow_html=True)
    fill_now = False
    if user["role"] == ROLE_ADMIN:
        fill_now = st.toggle("Məlumatları elə indi doldur (tək fayl, avtomatik oxunur)", key="fill_now")
    gen = st.session_state.setdefault("up_gen", 0)  # yükləmədən sonra seçimi təmizləmək üçün

    if fill_now:
        up = st.file_uploader("Əmr faylı", type=ALLOWED_TYPES, key=f"up_single_{gen}")
        files = [up] if up is not None else []
    else:
        files = st.file_uploader("Əmr fayl(lar)ı", type=ALLOWED_TYPES, accept_multiple_files=True,
                                 key=f"up_multi_{gen}") or []

    big = [f.name for f in files if f.size > MAX_MB * 1024 * 1024]
    for name in big:
        st.error(f"⚠️ {name}: fayl {MAX_MB} MB-dan böyükdür.")
    files = [f for f in files if f.name not in big]

    if files:
        with st.expander(f"👁️ İlkin baxış ({len(files)} fayl)", expanded=False):
            if len(files) == 1:
                with st.container(height=520, border=False):
                    preview(files[0].getvalue(), files[0].name, f"up_{gen}_0")
            else:
                for i, tab in enumerate(st.tabs([f"📄 {f.name}" for f in files])):
                    with tab, st.container(height=520, border=False):
                        preview(files[i].getvalue(), files[i].name, f"up_{gen}_{i}")

    if fill_now:
        blank = {**{c: "" for c in B.COLS}, "kafedras": [], "row": 0}
        sug = {}
        if files:
            with st.spinner("🤖 Fayl oxunur və məlumatlar axtarılır…"):
                sug = suggest_for_bytes(files[0].getvalue(), files[0].name, tuple(kafedra_list()))
            suggestion_banner(sug)
        fields = order_form(apply_suggestion(blank, sug), "newfull", "📤 Təsdiqlə və yüklə")
        if fields is None:
            return
        if not files:
            st.error("⚠️ Əvvəlcə faylı seçin.")
            return
        up = files[0]
        name = build_file_name({**fields, "orig_name": up.name})
        try:
            with st.spinner("Yüklənir…"):
                db.upload(up.getvalue(), up.name, up.type, user["kafedra"], fields=fields, final_name=name)
        except Exception as e:
            st.error(f"❌ Yükləmə alınmadı: {e}")
            return
        refresh()
        st.session_state["up_gen"] = gen + 1
        st.session_state["flash"] = f"✅ Yükləndi və yadda saxlanıldı: {name}"
        st.rerun()

    if not st.button("📤 Yüklə", type="primary", width="stretch", disabled=not files, key="up_go"):
        return
    ok, bad = [], []
    with st.spinner("Fayllar yüklənir…"):
        for f in files:
            try:
                db.upload(f.getvalue(), f.name, f.type, user["kafedra"])
                ok.append(f.name)
            except Exception as e:
                bad.append(f"{f.name}: {e}")
    refresh()
    if ok and not bad:
        st.session_state["up_gen"] = gen + 1
        if user["role"] == ROLE_ADMIN:
            st.session_state["nav_admin_next"] = "pending"
        st.session_state["flash"] = f"✅ {len(ok)} fayl yükləndi: " + ", ".join(ok)
        st.rerun()
    if ok:
        st.success(f"✅ {len(ok)} fayl yükləndi: " + ", ".join(ok))
    for b in bad:
        st.error("❌ " + b)


def my_uploads_tab(user):
    mine = [o for o in load_orders() if o["uploader"] == user["kafedra"]]
    mine.sort(key=lambda o: (parse_date(o["placed_at"]) or date.min, o["row"]), reverse=True)
    if not mine:
        empty_box("Hələ fayl yükləməmisiniz.")
        return
    stat_tiles([(len(mine), "Yüklənib"),
                (sum(o["status"] == B.STATUS_PENDING for o in mine), "Məlumat gözləyir"),
                (sum(o["status"] == B.STATUS_DONE for o in mine), "Tamamlanıb")])
    for o in mine[:100]:
        st.markdown(order_card_html(o, show_status=True), unsafe_allow_html=True)


# ---------------- Admin: gözləyənlər ----------------
def pending_tab():
    pending = [o for o in load_orders() if o["status"] == B.STATUS_PENDING]
    pending.sort(key=lambda o: o["row"], reverse=True)
    if not pending:
        empty_box("Məlumat gözləyən əmr yoxdur. Hamısı doldurulub! 🎉", "✅")
        return
    st.markdown(f'<div class="section">Məlumat gözləyən əmrlər: {len(pending)}</div>', unsafe_allow_html=True)
    for i, o in enumerate(pending):
        key = o["file_id"] or f"r{o['row']}"
        label = f"🆕 {o['orig_name'] or 'Fayl'}  ·  {o['placed_at']}" + (f"  ·  {o['uploader']}" if o["uploader"] else "")
        with st.expander(label, expanded=(i == 0)):
            t1, t2, t3 = st.columns([2, 1, 0.8], vertical_alignment="center")
            show = t1.toggle("👁️ Faylı yanda göstər", value=True, key=f"side_{key}")
            with t2:
                file_buttons(o, f"p_{key}")
            with t3:
                delete_block(o, f"p_{key}")
            sug = {}
            if i < AUTO_READ_FIRST or st.session_state.get(f"auto_{key}"):
                with st.spinner("🤖 Fayl oxunur və məlumatlar axtarılır…"):
                    sug = suggest_for_order(o)
            elif o["file_id"]:
                if st.button("🤖 Fayldan avtomatik oxu", key=f"autobtn_{key}"):
                    st.session_state[f"auto_{key}"] = True
                    st.rerun()
            filled = apply_suggestion(o, sug)
            if show and o["file_id"]:
                left, right = st.columns([1, 1.05], gap="medium")
            else:
                left, right = st.container(), None
            with left:
                suggestion_banner(sug)
                fields = order_form(filled, f"p_{key}", "✅ Təsdiqlə və faylın adını dəyiş")
                st.markdown(f'<div class="fname">Yeni ad şablonu: {esc(template_hint())}{esc(ext_of(o["orig_name"]))}</div>',
                            unsafe_allow_html=True)
            if right is not None:
                with right:
                    file_view(o, f"p_{key}", height=760)
            if fields is not None:
                save_order(o, fields)


# ---------------- Siyahı (hamı) ----------------
def orders_tab(user, admin_tools=False):
    full_view = user["role"] in (ROLE_ADMIN, ROLE_DEAN, ROLE_CLERK)
    orders = visible_orders(user)
    if full_view:
        orders = [o for o in orders if o["status"] == B.STATUS_DONE]
    orders.sort(key=sort_key, reverse=True)

    if not orders:
        empty_box("Hələlik heç bir əmr yoxdur.")
        return

    this_year = datetime.now(B.BAKU).year
    kinds_all = sorted({o["kind"] for o in orders if o["kind"]})
    tiles = [(len(orders), "Cəmi əmr"),
             (sum((parse_date(o["order_date"]) or date.min).year == this_year for o in orders), "Bu il"),
             (len(kinds_all), "Əmr növü")]
    if full_view:
        tiles.append((len({k for o in orders for k in kafedra_chips(o)}), "Kafedra"))
    stat_tiles(tiles)

    # Filtrlər
    pre = f"f_{user['role']}_{int(admin_tools)}"
    c1, c2, c3 = st.columns([2, 1.3, 1])
    q = c1.text_input("🔎 Axtarış", placeholder="Nömrə, şəxs adı, növ…", key=f"{pre}_q")
    kinds = c2.multiselect("Əmrin növü", kinds_all, key=f"{pre}_k", placeholder="Hamısı")
    years = sorted({d.year for d in (parse_date(o["order_date"]) for o in orders) if d}, reverse=True)
    year = c3.selectbox("İl", ["Hamısı"] + years, key=f"{pre}_y")
    kaf_sel = []
    if full_view:
        kaf_sel = st.multiselect("Kafedra", [ALL_KAFEDRAS] + kafedra_list(), key=f"{pre}_kf", placeholder="Hamısı")

    ql = q.strip().lower()
    res = []
    for o in orders:
        if ql and ql not in " ".join([o["number"], o["persons"], o["kind"], o["kafedra"], o["order_date"],
                                      o["orig_name"]]).lower():
            continue
        if kinds and o["kind"] not in kinds:
            continue
        if year != "Hamısı" and (parse_date(o["order_date"]) or date.min).year != year:
            continue
        if kaf_sel and not set(kaf_sel) & set(o["kafedras"]):
            continue
        res.append(o)

    cnt, zcol = st.columns([3, 1.3])
    cnt.markdown(f'<div class="section">Tapıldı: {len(res)} əmr</div>', unsafe_allow_html=True)
    if res:
        zcol.download_button(f"🗜️ Hamısını ZIP endir ({len(res)})", data=zip_of(res),
                             file_name=f"emrler_{datetime.now(B.BAKU):%Y%m%d_%H%M}.zip", mime="application/zip",
                             key=f"{pre}_zip", on_click="ignore", width="stretch")
    if not res:
        empty_box("Filtrə uyğun əmr tapılmadı.", "🔍")
        return

    mode = st.segmented_control("📂 Bölmələr", GROUP_MODES, default=GROUP_MODES[0], required=True,
                                key=f"{pre}_grp", width="stretch")
    groups = group_orders(res, mode)
    open_all = bool(ql or kinds or kaf_sel or year != "Hamısı") or len(groups) == 1
    for gi, (gname, items) in enumerate(groups):
        if mode == GROUP_FLAT:
            render_order_list(items, f"{pre}_g{gi}", admin_tools)
            continue
        with st.expander(f"📂 {gname}  ·  {len(items)} əmr", expanded=open_all):
            render_order_list(items, f"{pre}_g{gi}", admin_tools)


GROUP_KIND, GROUP_KAF, GROUP_MONTH, GROUP_FLAT = "Növə görə", "Kafedraya görə", "Aya görə", "Siyahı"
GROUP_MODES = [GROUP_KIND, GROUP_KAF, GROUP_MONTH, GROUP_FLAT]
AZ_MONTH_NAMES = ["Yanvar", "Fevral", "Mart", "Aprel", "May", "İyun", "İyul", "Avqust", "Sentyabr", "Oktyabr",
                  "Noyabr", "Dekabr"]


def group_orders(orders, mode):
    """Əmrləri bölmələrə ayırır. Sıra: ən çox əmri olan bölmə (növ/kafedra) və ya ən yeni ay əvvəldə."""
    if mode == GROUP_FLAT:
        return [("", orders)]
    buckets = OrderedDict()
    for o in orders:
        if mode == GROUP_KIND:
            names = [o["kind"] or "Növ göstərilməyib"]
        elif mode == GROUP_KAF:
            names = kafedra_chips(o) or ["Yalnız Dekanlıq"]
        else:
            d = parse_date(o["order_date"])
            names = [f"{AZ_MONTH_NAMES[d.month - 1]} {d.year}" if d else "Tarixsiz"]
        for n in names:
            buckets.setdefault(n, []).append(o)
    items = list(buckets.items())
    if mode == GROUP_MONTH:
        return items  # əmrlər artıq tarixə görə sıralanıb: aylar da yenidən köhnəyə gedir
    if mode == GROUP_KAF:
        items.sort(key=lambda kv: (kv[0] != ALL_KAFEDRAS, -len(kv[1]), kv[0]))
    else:
        items.sort(key=lambda kv: (-len(kv[1]), kv[0]))
    return items


def render_order_list(items, pre, admin_tools):
    limit_key = f"{pre}_lim"
    limit = st.session_state.get(limit_key, PAGE_SIZE)
    for o in items[:limit]:
        key = f"{pre}_{o['file_id'] or o['row']}"
        st.markdown(order_card_html(o), unsafe_allow_html=True)
        file_buttons(o, key)
        view_toggle(o, key)
        if admin_tools and st.toggle("✏️ Redaktə et", key=f"edit_{key}"):
            with st.container(border=True):
                fields = order_form(o, f"e_{key}", "💾 Yadda saxla")
                if fields is not None:
                    save_order(o, fields)
                delete_block(o, f"e_{key}")
        st.markdown('<div style="height:10px"></div>', unsafe_allow_html=True)
    if len(items) > limit:
        if st.button(f"⬇️ Daha çox göstər ({len(items) - limit} qalıb)", width="stretch", key=f"{pre}_more"):
            st.session_state[limit_key] = limit + PAGE_SIZE
            st.rerun()


# ---------------- Əsas ----------------
def nav(key, pages):
    """Bölmə seçimi. Tab-lardan fərqli olaraq Enter/yenilənmə zamanı seçilmiş bölmə yerində qalır."""
    nxt = st.session_state.pop(f"{key}_next", None)
    if nxt in pages:
        st.session_state[key] = nxt
    if st.session_state.get(key) not in pages:
        st.session_state[key] = next(iter(pages))
    choice = st.segmented_control("Bölmə", list(pages), format_func=lambda k: pages[k], key=key, required=True,
                                  label_visibility="collapsed", width="stretch")
    st.markdown('<div style="height:6px"></div>', unsafe_allow_html=True)
    return choice or next(iter(pages))



def main():
    st.markdown(theme_css(), unsafe_allow_html=True)
    user = st.session_state.get("user")
    if not user:
        login_page()
        return

    header(user)
    show_flash()
    try:
        orders = load_orders()
    except Exception as e:
        st.error(f"❌ Google Sheet oxunmadı: {e}")
        return

    role = user["role"]
    if role == ROLE_ADMIN:
        n_pending = sum(o["status"] == B.STATUS_PENDING for o in orders)
        page = nav("nav_admin", {"pending": f"⏳ Gözləyən əmrlər ({n_pending})", "upload": "📤 Əmr yüklə",
                                 "all": "📚 Bütün əmrlər"})
        if page == "pending":
            pending_tab()
        elif page == "upload":
            upload_tab(user)
        else:
            orders_tab(user, admin_tools=True)
    elif role == ROLE_CLERK:
        page = nav("nav_clerk", {"upload": "📤 Əmr yüklə", "all": "📚 Bütün əmrlər", "mine": "🗂️ Yüklədiklərim"})
        if page == "upload":
            upload_tab(user)
        elif page == "all":
            orders_tab(user)
        else:
            my_uploads_tab(user)
    else:
        orders_tab(user)


main()
