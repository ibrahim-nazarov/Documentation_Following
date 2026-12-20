"""Əmr faylından (PDF, Word, şəkil) məlumatların avtomatik tapılması.

Mətn olan PDF-dən mətn birbaşa götürülür. Skan olunmuş PDF və şəkillər üçün OCR (tesseract,
Azərbaycan dili) istifadə olunur. OCR serverdə quraşdırılmayıbsa, sadəcə mətn olmayan fayllar
avtomatik doldurulmur. Tapılan hər şey yalnız təklifdir: admin yoxlayıb təsdiqləyir.
"""
import io
import re
import shutil
from datetime import date

AZ_MONTHS = {
    "yanvar": 1, "fevral": 2, "mart": 3, "aprel": 4, "may": 5, "iyun": 6, "iyul": 7,
    "avqust": 8, "sentyabr": 9, "oktyabr": 10, "noyabr": 11, "dekabr": 12,
}

# Sıra vacibdir: daha dəqiq olan əvvəldə (məs. "akademik məzuniyyət" adi "məzuniyyət"dən əvvəl)
KIND_RULES = [
    ("Akademik məzuniyyət", [r"akademik\s+məzuniyyət"]),
    ("Məzuniyyət", [r"məzuniyyət"]),
    ("Ezamiyyət", [r"ezamiyyət", r"ezam\s+edil"]),
    ("Əvəzçilik", [r"əvəzçilik"]),
    ("İşdən azad etmə", [r"işdən\s+azad", r"vəzifədən\s+azad", r"əmək\s+müqaviləsi\s+.{0,40}xitam"]),
    ("İşə qəbul", [r"işə\s+qəbul", r"vəzifəsinə\s+qəbul"]),
    ("Vəzifəyə təyin", [r"təyin\s+edil"]),
    ("Mükafatlandırma", [r"mükafat"]),
    ("Töhmət / intizam", [r"töhmət", r"intizam\s+tənbeh"]),
    ("Tədris yükü", [r"tədris\s+yük"]),
    ("Dərs cədvəli", [r"dərs\s+cədvəl"]),
    ("Tələbə: bərpa", [r"bərpa\s+edil"]),
    ("Tələbə: xaric", [r"xaric\s+edil"]),
    ("Tələbə: köçürmə", [r"köçürül"]),
    ("Təcrübə", [r"təcrübə"]),
    ("İmtahan / sessiya", [r"imtahan", r"sessiya"]),
    ("Komissiya yaradılması", [r"komissiya"]),
]

_UP = "A-ZƏÖÜĞÇŞİI"
_LO = "a-zəöüğçşıi"
_NAME = rf"[{_UP}][{_LO}]+"
PERSON_RE = re.compile(
    rf"\b({_NAME}(?:ov|ev|yev|ova|eva|yeva|li|lı|lu|lü|zadə|beyli|bəyli)[{_LO}]{{0,4}})\s+({_NAME})\s+({_NAME}?)\s*"
    r"(oğlu|qızı)", re.U)
NUMBER_RE = re.compile(r"(?:№|N[oº°]\.?|Nr\.?)\s*([0-9]{1,6}(?:\s*[/\-–]\s*[0-9A-Za-zƏəİıÖöÜüĞğÇçŞş]{1,6})?)", re.U)
DATE_NUM_RE = re.compile(r"\b([0-3]?\d)[./-]([01]?\d)[./-](20\d\d)\b")
DATE_TXT_RE = re.compile(r"[\"“”«»']?\s*([0-3]?\d)\s*[\"“”«»']?\s+(" + "|".join(AZ_MONTHS) + r")[a-zəı]*\s+(20\d\d)", re.I | re.U)


def _lower(text):
    return text.replace("İ", "i").replace("I", "ı").lower()


def _looks_garbled(text):
    """Skanerin öz (keyfiyyətsiz) mətn qatı: Azərbaycan mətnində "ə" çox olur, burada demək olar yoxdur."""
    letters = len(re.findall(r"[^\W\d_]", text))
    return letters > 200 and text.lower().count("ə") / letters < 0.01


def ocr_available():
    return shutil.which("tesseract") is not None


def _ocr_images(images):
    import pytesseract
    langs = pytesseract.get_languages(config="")
    lang = "aze+eng" if "aze" in langs else "eng"
    return "\n".join(pytesseract.image_to_string(img, lang=lang) for img in images)


def text_of(data, name, max_pages=4):
    """Faylın mətni və mənbəyi ("text" / "ocr" / "")."""
    ext = (re.search(r"\.([A-Za-z0-9]+)$", name or "") or [None, ""])[1].lower()
    if ext == "pdf":
        import pypdfium2 as pdfium
        doc = pdfium.PdfDocument(data)
        n = min(len(doc), max_pages)
        text = "\n".join(doc[i].get_textpage().get_text_range() for i in range(n))
        if len(re.sub(r"\s", "", text)) >= 40 and not _looks_garbled(text):
            return text, "text"
        if not ocr_available():
            return "", ""
        images = [doc[i].render(scale=2.2).to_pil().convert("L") for i in range(n)]
        return _ocr_images(images), "ocr"
    if ext == "docx":
        import docx
        d = docx.Document(io.BytesIO(data))
        parts = [p.text for p in d.paragraphs]
        for t in d.tables:
            for r in t.rows:
                parts.append(" ".join(c.text for c in r.cells))
        return "\n".join(parts), "text"
    if ext in ("jpg", "jpeg", "png") and ocr_available():
        from PIL import Image
        return _ocr_images([Image.open(io.BytesIO(data)).convert("L")]), "ocr"
    return "", ""


TITLE_RE = re.compile(r"^\s*([^\"“”«»'\n].{6,140}?\bhaqq[ıi]nda)\s*$", re.M | re.U)
FULL_NUMBER_RE = re.compile(r"\b(\d{1,2}-\d{1,3}-\d{1,3}/\d{1,2}-\d{1,2}[A-ZƏ]{1,2}-\d{1,4}/20\d\d)\b")
FILE_CORE_RE = re.compile(r"(\d{1,2}\s*-\s*\d{1,2}\s*[A-Za-zƏə]{1,2})\s*-\s*(\d{1,4})")
FILE_DATE_RE = re.compile(r"\b([0-3]\d)[._-]([01]\d)[._-](20\d\d)\b")


def find_title(text):
    """Əmrin başlığı ("... haqqında"): növ kimi istifadə olunur."""
    for m in TITLE_RE.finditer(text[:4000]):
        t = re.sub(r"\s+", " ", m.group(1)).strip(" .:-")
        if len(t.split()) >= 2:
            return t[0].upper() + t[1:]
    return ""


def header_of(text):
    """Başlığa qədər olan hissə (nömrə və tarix burada olur, "Əsas" sətrindəki başqa əmrin nömrəsi yox)."""
    m = TITLE_RE.search(text[:4000])
    return text[: m.start()] if m else text[:1200]


def number_from_filename(name):
    m = FILE_CORE_RE.search(name or "")
    if not m:
        return ""
    return re.sub(r"\s+", "", m.group(1)).upper().replace("Ə", "Ə") + "-" + m.group(2)


def date_from_filename(name):
    m = FILE_DATE_RE.search(name or "")
    if not m:
        return None
    try:
        return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    except ValueError:
        return None


def complete_number(core, known_numbers, year):
    """Fayl adındakı qısa nömrəni (məs. 3-1D-237) əvvəlki əmrlərə baxaraq tam formaya salır:
    3-25-45/3-1D-237/2026. Tapılmasa, qısa nömrə olduğu kimi qalır."""
    if not core:
        return "", False
    series = core.rsplit("-", 1)[0]
    pat = re.compile(r"^(.*/)?" + re.escape(series) + r"-\d+(/\d{4})?$", re.I)
    for n in known_numbers:  # ən yenidən köhnəyə
        m = pat.match(re.sub(r"\s+", "", n))
        if m:
            prefix = m.group(1) or ""
            suffix = f"/{year}" if (m.group(2) and year) else (m.group(2) or "")
            return prefix + core + suffix, True
    return core, False


def find_number(text):
    head = text[:3000]
    m = NUMBER_RE.search(head)
    if not m:
        return ""
    return re.sub(r"\s+", "", m.group(1)).replace("–", "-")


def find_date(text):
    head = text[:3000]
    found = []
    for m in DATE_NUM_RE.finditer(head):
        try:
            found.append((m.start(), date(int(m.group(3)), int(m.group(2)), int(m.group(1)))))
        except ValueError:
            pass
    for m in DATE_TXT_RE.finditer(head):
        word = _lower(m.group(2))
        month = next((v for k, v in AZ_MONTHS.items() if word.startswith(k)), None)
        try:
            found.append((m.start(), date(int(m.group(3)), month, int(m.group(1)))))
        except (TypeError, ValueError):
            pass
    if not found:
        return None
    found.sort()
    return found[0][1]


def find_kind(text, kinds):
    low = _lower(text)
    best, best_score = "", 0
    for idx, (kind, pats) in enumerate(KIND_RULES):
        score = sum(len(re.findall(p, low)) for p in pats)
        if score and (score > best_score):
            best, best_score = kind, score
            if idx == 0:  # "akademik məzuniyyət" tapılıbsa, ona üstünlük verilir
                break
    return best


def _stem(name):
    s = _lower(name).strip()
    return s[:-1] if s[-1:] in "ıi" and len(s) > 4 else s


def find_kafedras(text, kafedras):
    low = re.sub(r"\s+", " ", _lower(text))
    found = []
    for k in sorted(kafedras, key=len, reverse=True):  # uzun adlar əvvəl ("Dünya iqtisadiyyatı" > "İqtisadiyyat")
        pat = re.escape(_stem(k)) + r"[a-zəöüğçşı]{0,5}\s+kafedra"
        m = re.search(pat, low)
        if m:
            found.append(k)
            low = low[:m.start()] + " " * (m.end() - m.start()) + low[m.end():]
    return found


ROLE_WORDS = (r"doktorant[ıi]?|dissertant[ıi]?|magistrant[ıi]?|tələbəsi|tələbə|müəllimi|baş\s+müəllimi|dosenti|"
              r"professoru|assistenti|laborant[ıi]|əməkdaşı|işçisi|müdiri|dekanı|metodisti|tyutoru|kuratoru|"
              r"inspektoru|katibi|mütəxəssisi|direktoru|rəhbəri")
ROLE_PERSON_RE = re.compile(rf"\b(?:{ROLE_WORDS})\s+((?:[{_UP}][{_LO}A-Za-z'’-]+\s+){{1,4}}[{_UP}][{_LO}A-Za-z'’-]+)", re.U)
_CASE_SUFFIX = re.compile(r"(?:yə|ya|nə|na|nı|ni|nu|nü|ə)$")
_STOP = {"bakı", "dövlət", "universiteti", "universitetinin", "azərbaycan", "respublikası", "beynəlxalq", "fakültəsinin"}


SIGN_RE = re.compile(r"(?:^|\n)\s*(?:Rektor|Prorektor|Dekan|Direktor|Rəhbər|Sədr|Baş\s+direktor|"
                     r"Rektor\s+əvəzi|Rektoru|İmza)\b", re.I | re.U)
BASIS_RE = re.compile(r"(?:^|\n)\s*Əsas\s*:", re.U)


def body_of(text):
    """Əmrin əsas hissəsi: başlıqdan sonra, "Əsas:" və imza (Rektor ... möhür) hissəsindən əvvəl.
    Sonda imzalayan şəxsin adı şəxslər siyahısına düşmür."""
    t = TITLE_RE.search(text[:4000])
    start = t.end() if t else 0
    end = len(text)
    for rx in (BASIS_RE, SIGN_RE):
        for m in rx.finditer(text, start):
            if m.start() > start + 50:
                end = min(end, m.start())
                break
    return text[start:end]


def find_persons(text):
    """Əvvəl "Soyad Ad Ata oğlu/qızı", sonra vəzifə sözündən sonra gələn adlar (əcnəbi adlar üçün)."""
    out = []
    flat = re.sub(r"\s+", " ", body_of(text))
    for m in PERSON_RE.finditer(flat):
        sur, first, father, suffix = m.groups()
        full = " ".join([sur, first] + ([father] if father else []) + [suffix])
        if full not in out:
            out.append(full)
    for m in ROLE_PERSON_RE.finditer(flat):
        words = m.group(1).split()
        if any(w.lower() in _STOP for w in words):
            continue
        if len(words[-1]) > 4:
            words[-1] = _CASE_SUFFIX.sub("", words[-1])
        full = " ".join(words)
        if not any(p.lower().startswith(full.lower()) or full.lower().startswith(p.lower()) for p in out):
            out.append(full)
    return out


def extract(data, name, kinds, kafedras):
    """Fayldan təkliflər. "number_core" fayl adından gələn qısa nömrədir (tətbiq onu tam formaya salır)."""
    try:
        text, source = text_of(data, name)
    except Exception:
        text, source = "", ""
    file_date = date_from_filename(name)
    file_core = number_from_filename(name)
    if not text.strip():
        return {"source": source or "none", "order_date": file_date, "number_core": file_core}
    head = header_of(text)
    full = FULL_NUMBER_RE.search(re.sub(r"\s+", "", head))
    number = full.group(1) if full else ""
    if not number and not file_core:
        number = find_number(head)
    return {
        "source": source,
        "number": number,
        "number_core": "" if number else file_core,
        "order_date": file_date or find_date(head),
        "kind": find_title(text) or find_kind(text, kinds),
        "kafedras": find_kafedras(text, kafedras),
        "persons": find_persons(text),
    }
