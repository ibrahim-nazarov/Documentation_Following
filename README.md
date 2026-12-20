# 📜 Əmrlərin qeydiyyatı portalı (Streamlit)

## Necə işləyir

| Rol (Sheet → "Daxil olmaq") | Nə edir |
|---|---|
| **İş icraçısı** | Əmr faylını (PDF/Word/şəkil, bir neçəsini birdən) əvvəlcə ilkin baxışda yoxlayır, sonra yükləyir → fayl avtomatik Drive qovluğuna düşür, Sheet-ə "Gözləyir" statuslu sətir yazılır. "Yüklədiklərim" bölməsində statusu izləyir. |
| **Admin** | "Gözləyən əmrlər" bölməsində nömrə, tarix, növ, kafedra(lar), fakültə və şəxsləri doldurur → Sheet doldurulur, **Drive-dakı faylın adı avtomatik dəyişir** (məs. `145-k - 20.12.2026 - Məzuniyyət.pdf`). Özü də yükləyə bilər (istəsə məlumatları elə yükləyərkən doldurur), hər əmri redaktə edə və ya silə bilər. **🔎 Axtar** düyməsi eyni nömrəli əmrin olub-olmadığını yoxlayır (boşluqlar nəzərə alınmır); təkrar nömrə ilə yadda saxlamaq üçün ayrıca təsdiq lazımdır. |
| **Dekanlıq** | Həmişə seçilidir. Bütün kafedraların əmrlərini görür, axtarır, filtrləyir (növ, il, kafedra), tək-tək və ya ZIP olaraq endirir. |
| **Kafedra** | Yalnız öz kafedrasına (və "Bütün kafedralar" seçilmiş) əmrləri görür və endirir. |

Endirilən fayl Drive-dakı yeni adla eyni adla gəlir. Giriş məlumatları birbaşa Sheet-in **"Daxil olmaq"** vərəqindən oxunur: yeni kafedra əlavə etmək üçün oraya sətir yazmaq kifayətdir. Rolu "Kafedra" sütunundakı ad təyin edir: `Admin`, `Dekanlıq`, `İş icraçısı`; qalan hər ad kafedra sayılır.

"Main data" vərəqində tətbiq A–H sütunlarından əlavə **I–L** sütunlarını özü yaradır (Fayl ID, Status, Orijinal fayl adı, Yükləyən). Onları silməyin.

## Avtomatik doldurma
Admin "Gözləyən əmrlər"i açanda fayl avtomatik oxunur (`extractor.py`): **nömrə** (№ 1245/k), **tarix** (15.12.2026 və ya "15" dekabr 2026), **növ** (açar sözlərə görə), **kafedralar** ("... kafedrası") və **şəxslər** ("Soyad Ad Ata oğlu/qızı") formaya yazılır. Admin yalnız yoxlayıb **Təsdiqlə** basır. Skan PDF/şəkillər `packages.txt`-dəki tesseract OCR (Azərbaycan dili) ilə oxunur. Fayl solda forma, sağda baxış kimi göstərilir.

## Fayllar
```
streamlit_app.py       əsas tətbiq
backend.py             Google Sheets + Drive (Google qoşulmayanda DEMO rejimi)
extractor.py           fayldan məlumatların avtomatik tapılması (PDF mətni + OCR)
packages.txt           Streamlit Cloud üçün OCR proqramı (tesseract)
theme.py               dizayn (25% portalının yaşıl xalça fonu, banner, kartlar)
requirements.txt
.streamlit/config.toml yaşıl tema, 25 MB yükləmə limiti
.streamlit/secrets.toml.example
get_refresh_token.py   Google girişi üçün bir dəfəlik skript
```

## Quraşdırma (bir dəfə)

> Vacib: şəxsi Gmail-də **service account Drive-a fayl yükləyə bilmir** (yaddaş kvotası yoxdur). Ona görə burada öz Google hesabınızla OAuth istifadə olunur. Fayllar sizin Drive qovluğunuza, sizin adınızla yüklənir.

1. **Google Cloud Console** → yeni layihə → *APIs & Services → Library*: **Google Drive API** və **Google Sheets API**-ni aktiv edin.
2. *OAuth consent screen*: User type **External**, öz e-poçtunuzu yazın, sonra **Publish app → In production** edin. (Əks halda "Testing" rejimində token 7 gündən sonra işləməz. Təsdiqlənməmiş tətbiq xəbərdarlığı çıxsa, *Advanced → davam et* basın; bu sizin öz tətbiqinizdir.)
3. *Credentials → Create credentials → OAuth client ID → Desktop app* → JSON-u `client_secret.json` adı ilə yükləyin.
4. Öz kompüterinizdə:
   ```bash
   pip install google-auth-oauthlib
   python get_refresh_token.py client_secret.json
   ```
   Brauzer açılacaq. Sheet və Drive qovluğuna sahib olan hesabla daxil olun. Terminalda `[google_oauth]` bloku çıxacaq.
5. **GitHub**: bu qovluğu repo kimi yükləyin (`client_secret.json` və `secrets.toml` YÜKLƏNMƏSİN, `.gitignore` buna baxır).
6. **share.streamlit.io** → *Create app* → repo, `streamlit_app.py` → *Advanced settings → Secrets*: `secrets.toml.example`-dəki `[app]` blokunu və 4-cü addımdakı `[google_oauth]` blokunu yapışdırın → Deploy.

Secrets yazılmayıbsa tətbiq **DEMO rejimində** açılır (giriş: `admin` / `dekan` / `icraci` / `kaf1`…`kaf7`, parol `demo`). Belə ki dizaynı Google-u qoşmadan da yoxlaya bilərsiniz. Lokal: `pip install -r requirements.txt && streamlit run app.py`.

## Təhlükəsizlik
- Hazırda Sheet **"linki olan hər kəs"** üçün açıqdır və "Daxil olmaq" vərəqindəki bütün parollar görünür. Tətbiq qoşulduqdan sonra Sheet-in və Drive qovluğunun paylaşımını **"Restricted"** edin: tətbiq onsuz da sizin hesabınızla işləyir. Kafedralar faylları tətbiqdən endirir.
- Paylaşım açıq olduğu müddətdə parolları dəyişmək məsləhətdir.

## Tənzimləmələr
- **Fayl adı şablonu**: Secrets-də `name_template` (sahələr: `{number} {order_date} {kind} {kafedra} {faculty}`).
- **Əmr növləri siyahısı**: `app.py` → `ORDER_KINDS`. Siyahıda olmayan növü admin formada əllə yaza bilər.
- **Fakültə** (defolt): Secrets-də `faculty`.
