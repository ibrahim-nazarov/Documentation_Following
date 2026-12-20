"""Dizayn: 25% portalının yaşıl xalça fonu, banner, kartlar (orijinal skriptdən götürülüb)."""
import base64


def _tile_uri(kind, color, opacity):
    """Xalça (carpet) və kilim (kilim) naxışının SVG data-URI-si."""
    if kind == "carpet":
        svg = (f"<svg xmlns='http://www.w3.org/2000/svg' width='48' height='48' viewBox='0 0 48 48'>"
               f"<g opacity='{opacity}'><g fill='none' stroke='{color}' stroke-width='1.1'>"
               "<path d='M24 2 L46 24 L24 46 L2 24 Z'/><path d='M24 9 L39 24 L24 39 L9 24 Z'/>"
               "<path d='M0 0h5v5H0zM43 0h5v5h-5zM0 43h5v5H0zM43 43h5v5h-5z'/>"
               "<path d='M24 15 C31 17 32 26 24 32 C18 27 19 20 24 15 Z'/></g>"
               f"<g fill='{color}'><circle cx='24' cy='24' r='1.8'/><circle cx='24' cy='2' r='1.3'/><circle cx='24' cy='46' r='1.3'/>"
               "<circle cx='2' cy='24' r='1.3'/><circle cx='46' cy='24' r='1.3'/></g></g></svg>")
    else:
        svg = (f"<svg xmlns='http://www.w3.org/2000/svg' width='32' height='14' viewBox='0 0 32 14'>"
               f"<g opacity='{opacity}'><g fill='none' stroke='{color}' stroke-width='1.2'>"
               "<path d='M0 7 L8 1 L16 7 L24 1 L32 7'/><path d='M0 7 L8 13 L16 7 L24 13 L32 7'/></g>"
               f"<g fill='{color}'><path d='M8 5 L10 7 L8 9 L6 7Z'/><path d='M24 5 L26 7 L24 9 L22 7Z'/></g></g></svg>")
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")


def _skyline_uri(color, opacity):
    """Bakı siluetinin (Qız Qalası, Heydər Əliyev Mərkəzi, Alov Qüllələri) tək rəngli SVG-si."""
    def rect(x, w, h):
        return f"M{x} 114 V{114 - h} H{x + w} V114 Z"
    left = "".join(rect(x, w, h) for x, w, h in [(8, 12, 8), (24, 14, 14), (42, 12, 10), (58, 16, 22), (78, 12, 16), (94, 18, 26), (116, 12, 18), (130, 16, 30)])
    right = "".join(rect(x, w, h) for x, w, h in [(754, 16, 30), (774, 12, 18), (790, 18, 26), (812, 12, 16), (830, 16, 22), (850, 12, 10), (866, 14, 14), (884, 12, 8)])
    center = (
        "M6 94 V80 H22 V94 Z M26 94 V70 H40 V94 Z M44 94 V84 H62 V94 Z M66 94 V74 H80 V94 Z M84 94 V86 H104 V94 Z M108 94 V78 H122 V94 Z M126 94 V88 H142 V94 Z "
        "M158 94 L161 46 H191 L194 94 Z M157 46 V41 H195 V46 Z M163 41 V31 H189 V41 Z M165 31 L176 21 L187 31 Z M194 94 V58 L203 64 V94 Z "
        "M222 94 C230 76 248 72 264 68 C288 62 304 52 322 42 C336 34 348 40 352 54 C356 68 364 84 372 94 Z "
        "M398 94 L400 44 C401 28 410 16 416 4 C423 18 428 32 428 48 L430 94 Z "
        "M434 94 L435 56 C436 42 442 32 448 20 C454 32 458 44 458 58 L460 94 Z "
        "M464 94 L465 66 C466 54 471 46 476 36 C481 46 484 56 484 68 L486 94 Z "
        "M494 94 V80 H508 V94 Z M512 94 V68 H524 V94 Z M533 94 V52 H536 V94 Z M531 52 L534.5 42 L538 52 Z "
        "M546 94 V82 H576 V94 Z M548 82 C550 70 574 70 576 82 Z M584 94 V84 H600 V94 Z"
    )
    svg = (f"<svg xmlns='http://www.w3.org/2000/svg' width='900' height='120' viewBox='0 0 900 120'>"
           f"<g fill='{color}' opacity='{opacity}'><path d='M0 114 H900 V120 H0 Z'/><path d='{left}'/><path d='{right}'/>"
           f"<g transform='translate(150 20)'><path d='{center}'/></g></g></svg>")
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode("utf-8")).decode("ascii")


def _layer_css(sel, color, o_bg, o_edge, sky=None):
    """Elementin arxasına xalça naxışı və (ixtiyari) Bakı siluetini qoyur. Mətn üstündə qalır."""
    a = _tile_uri("carpet", color, o_bg)
    b = _tile_uri("kilim", color, o_edge)
    bg = f"url('{b}') repeat-x left top / 32px 14px, url('{b}') repeat-x left bottom / 32px 14px"
    pad = ""
    if sky:
        sky_hex, sky_op, sky_rgba, pad_d, pad_m = sky
        c = _skyline_uri(sky_hex, sky_op)
        bg = (f"url('{c}') no-repeat center bottom 12px / min(100%, 560px) auto, "
              f"linear-gradient({sky_rgba}, {sky_rgba}) no-repeat left bottom 12px / 100% 5px, " + bg)
        pad = (f"{sel} {{ padding-bottom: {pad_d}px !important; }}\n"
               f"@media (max-width: 560px) {{ {sel} {{ padding-bottom: {pad_m}px !important; }} }}\n")
    return (f"{sel} {{ position: relative; overflow: hidden; isolation: isolate; }}\n"
            f"{sel}::before {{ content: ''; position: absolute; inset: 0; z-index: -1; pointer-events: none; background-image: url('{a}'); background-size: 48px 48px; }}\n"
            f"{sel}::after {{ content: ''; position: absolute; inset: 0; z-index: -1; pointer-events: none; background: {bg}; }}\n"
            + pad)


def _page_bg_css():
    """Səhifənin fonu: yaşıl qradient, xalça və kilim naxışı, mərkəzdə yarı-şəffaf "vərəq"."""
    carpet = _tile_uri("carpet", "#047857", 0.55)
    kilim = _tile_uri("kilim", "#047857", 0.80)
    css = """
.stApp { isolation: isolate; background: radial-gradient(ellipse 95% 75% at 50% 28%, #ECFDF3 0%, #BFF3D2 55%, #7DDCA0 100%) !important;
  --text-color: #1F2937 !important; --background-color: #FFFFFF !important; --secondary-background-color: #FFFFFF !important; }
[data-testid="stAppViewContainer"], [data-testid="stMain"], section.main { background: transparent !important; }
[data-testid="stHeader"] { background: url('__K__') repeat-x left bottom / 32px 14px, #ECFDF3 !important; border-bottom: 1px solid rgba(16,185,129,.25); }
.stApp::before { content: ''; position: fixed; inset: 0; z-index: -1; pointer-events: none; background: url('__C__') 0 0 / 48px 48px;
  -webkit-mask-image: radial-gradient(ellipse 70% 60% at 50% 35%, rgba(0,0,0,.30) 0%, rgba(0,0,0,.48) 45%, #000 100%); mask-image: radial-gradient(ellipse 70% 60% at 50% 35%, rgba(0,0,0,.30) 0%, rgba(0,0,0,.48) 45%, #000 100%); }
.stApp::after { content: ''; position: fixed; inset: 0; z-index: -1; pointer-events: none; background: url('__K__') repeat-x left bottom / 32px 14px; }
@media (max-width: 700px) { .stApp::before { -webkit-mask-image: none; mask-image: none; opacity: .5; } }
.block-container, [data-testid="stMainBlockContainer"] { position: relative; padding-bottom: 5rem !important; }
.block-container::before, [data-testid="stMainBlockContainer"]::before { content: ''; position: absolute; inset: 0 0 1.5rem 0; z-index: -1; pointer-events: none; background: rgba(244,254,248,.88); border-radius: 0 0 28px 28px; box-shadow: 0 0 0 1px rgba(16,185,129,.28), 0 12px 44px rgba(6,78,59,.20); }
@media (min-width: 768px) { .block-container::before, [data-testid="stMainBlockContainer"]::before { left: -14px; right: -14px; } }
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] * { color: #134E4A !important; opacity: 1 !important; }
.stTabs [data-baseweb="tab"][aria-selected="false"] p { color: #134E4A !important; font-weight: 700; }
.stTabs [data-baseweb="tab"][aria-selected="true"] p { color: #047857 !important; font-weight: 800; }
[data-testid="stWidgetLabel"], [data-testid="stWidgetLabel"] * { color: #1F2937 !important; }
[data-testid="stCheckbox"] label, [data-testid="stCheckbox"] label *, [data-testid="stRadio"] label, [data-testid="stRadio"] label * { color: #1F2937 !important; }
.stDownloadButton > button, [data-testid="stDownloadButton"] button { background-color: #10B981 !important; color: #FFFFFF !important; border: none !important; border-radius: 10px !important; font-weight: 600 !important; font-size: 16px !important; min-height: 49px; }
.stDownloadButton > button *, [data-testid="stDownloadButton"] button * { color: #FFFFFF !important; }
.stDownloadButton > button:hover, [data-testid="stDownloadButton"] button:hover { background-color: #059669 !important; }
button[kind="primary"], [data-testid="stBaseButton-primary"] { background-color: #059669 !important; border-color: #059669 !important; }
button[kind="primary"]:hover, [data-testid="stBaseButton-primary"]:hover { background-color: #047857 !important; border-color: #047857 !important; }
""".replace("__C__", carpet).replace("__K__", kilim)
    return css


APP_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Manrope:wght@400;500;600;700;800;900&display=swap');
@import url('https://fonts.googleapis.com/css2?family=Noto+Serif:ital,wght@0,400;0,700;0,800;0,900;1,400;1,700&display=swap');

/* Dəyişənlər: hər səhifə öz rəng dəsti ilə (tələbə = yaşıl, tyutor = bənövşəyi) */
:root {
  --ink: #1F2937;
  --muted: #134E4A;
  --label: #047857;
  --accent: #047857;
  --num: #134E4A;
  --card-bg: #FFFFFF;
  --line: rgba(16,185,129,.28);
  --chip-bg: #ECFDF5;
}
html, body, .stApp { font-family: 'Manrope', 'Segoe UI', Roboto, sans-serif; }
#MainMenu, footer { visibility: hidden; }
.block-container { padding-top: 1.5rem; padding-bottom: 3rem; max-width: 1180px; }

/* Yazıların hamısı açıq fonda oxunaqlı olsun (qaranlıq mövzuda ağ rəng avtomatik gəlir) */
[data-testid="stWidgetLabel"], [data-testid="stWidgetLabel"] * { color: var(--ink) !important; opacity: 1 !important; }
[data-testid="stCheckbox"] label, [data-testid="stCheckbox"] label * { color: var(--ink) !important; }
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] * { color: var(--muted) !important; opacity: 1 !important; }
[data-testid="stVerticalBlockBorderWrapper"] { background: var(--card-bg) !important; border-radius: 18px !important; }
[data-testid="stForm"] { background: var(--card-bg) !important; border-radius: 18px !important; }
input, textarea { color: #1F2937 !important; }
[data-baseweb="input"], [data-baseweb="base-input"], [data-baseweb="textarea"], [data-baseweb="select"] > div { background-color: #FFFFFF !important; }
[data-baseweb="select"] span, [data-baseweb="select"] div { color: #1F2937 !important; }
[data-baseweb="menu"] *, [data-baseweb="popover"] li { color: #1F2937 !important; }
[data-testid="stFileUploaderDropzone"] { background-color: #FFFFFF !important; }
[data-testid="stFileUploaderDropzone"] * { color: #1F2937 !important; }
div[data-testid="stExpander"] { background: var(--card-bg) !important; border-radius: 16px !important; border: 1px solid var(--line) !important; margin-bottom: .6rem; overflow: hidden; }
div[data-testid="stExpander"] summary p { color: var(--ink) !important; font-weight: 700; font-size: .97rem; }
.stTabs [data-baseweb="tab"] p { color: var(--muted) !important; font-weight: 700 !important; }
.stTabs [data-baseweb="tab"][aria-selected="true"] p { color: var(--accent) !important; font-weight: 800 !important; }

/* Açıq fon: Streamlit qaranlıq mövzuda olsa belə, bütün widget-lər açıq və mətnləri oxunaqlı qalır */
:root, .stApp { color-scheme: light; }
.stApp { color: var(--ink); }
[data-testid="stMarkdownContainer"] p { color: var(--ink); }
[data-testid="stHeader"] { background: transparent !important; }
[data-testid="stHeader"] svg, [data-testid="stToolbar"] svg { fill: var(--ink) !important; color: var(--ink) !important; }
[data-testid="stDecoration"] { display: none !important; }
div[data-testid="stExpander"] details, div[data-testid="stExpander"] summary, div[data-testid="stExpander"] details > div { background-color: var(--card-bg) !important; color: var(--ink) !important; }
div[data-testid="stExpander"] summary svg { fill: var(--ink) !important; }
/* Yazılma sahələri: Streamlit-in daxili qutuları da daxil olmaqla hamısı açıq fonda, mətn tünd rəngdədir */
[data-testid="stTextInput"] div, [data-testid="stTextArea"] div, [data-testid="stNumberInput"] div, [data-testid="stTextInputRootElement"] { background-color: #FFFFFF !important; }
[data-testid="stTextInput"] input, [data-testid="stTextArea"] textarea, [data-testid="stNumberInput"] input { background-color: transparent !important; color: var(--ink) !important; -webkit-text-fill-color: var(--ink) !important; caret-color: var(--ink) !important; }
[data-testid="stTextInput"] input::selection, [data-testid="stTextArea"] textarea::selection { background-color: #DDD6FE; }
input::placeholder, textarea::placeholder { color: #6B7280 !important; opacity: 1 !important; -webkit-text-fill-color: #6B7280 !important; }
[data-testid="InputInstructions"] { color: #6B7280 !important; }
[data-baseweb="select"], [data-baseweb="select"] > div { background-color: #FFFFFF !important; border-color: var(--line) !important; }
[data-baseweb="select"] > div:has(input:disabled) { background-color: #F3F4F6 !important; }
[data-baseweb="select"] div, [data-baseweb="select"] span, [data-baseweb="select"] input { color: var(--ink) !important; -webkit-text-fill-color: var(--ink) !important; opacity: 1 !important; }
[data-baseweb="select"] input::placeholder { color: #6B7280 !important; -webkit-text-fill-color: #6B7280 !important; }
[data-baseweb="select"] svg { fill: var(--ink) !important; }
[data-baseweb="tag"] { background-color: var(--accent) !important; }
[data-baseweb="tag"] span, [data-baseweb="tag"] div { color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF !important; }
[data-baseweb="popover"] ul, [data-baseweb="menu"] ul, [data-baseweb="popover"] [data-baseweb="menu"] { background-color: #FFFFFF !important; }
[data-baseweb="popover"] li, [data-baseweb="menu"] li, [role="option"] { background-color: #FFFFFF !important; color: var(--ink) !important; }
[data-baseweb="popover"] li:hover, [role="option"]:hover, [role="option"][aria-selected="true"] { background-color: #F5F3FF !important; }
[data-testid="stPopoverBody"] { background-color: #FFFFFF !important; color: var(--ink) !important; }
[data-testid="stFileUploaderDropzone"] button { background-color: #FFFFFF !important; color: var(--ink) !important; border: 1px solid var(--line) !important; }
[data-testid="stFileUploaderDropzone"] button p { color: var(--ink) !important; }
[data-testid="stSlider"] [data-testid="stTickBarMin"], [data-testid="stSlider"] [data-testid="stTickBarMax"], [data-testid="stSlider"] [data-testid="stThumbValue"] { color: var(--ink) !important; }
[data-testid="stCheckbox"] label, [data-testid="stCheckbox"] label * { color: var(--ink) !important; }

/* Seçim qutuları (selectbox / multiselect): içindəki bütün hissələr açıq fonda, mətn tünd rəngdədir */
[data-testid="stSelectbox"] *, [data-testid="stMultiSelect"] * { background-color: #FFFFFF !important; color: var(--ink) !important; -webkit-text-fill-color: var(--ink) !important; }
[data-testid="stSelectbox"] input::placeholder, [data-testid="stMultiSelect"] input::placeholder { color: #6B7280 !important; -webkit-text-fill-color: #6B7280 !important; }
[data-testid="stSelectbox"] svg, [data-testid="stMultiSelect"] svg { fill: var(--ink) !important; }
[data-testid="stMultiSelect"] [data-baseweb="tag"] { background-color: var(--accent) !important; }
[data-testid="stMultiSelect"] [data-baseweb="tag"] * { background-color: transparent !important; color: #FFFFFF !important; -webkit-text-fill-color: #FFFFFF !important; }
[data-testid="stMultiSelect"] [data-baseweb="tag"] svg { fill: #FFFFFF !important; }

/* Bildirişlər (info / success / warning / error): açıq fon, tünd mətn */
/* Bildirişlər: hər şey ağ fonda, mətn tünd; yalnız rəng zolağı fərqlənir */
[data-testid="stAlert"], [data-testid="stAlertContainer"] { background-color: #FFFFFF !important; border: 1px solid var(--line) !important; border-radius: 14px !important; }
[data-testid="stAlert"] * { background-color: transparent !important; color: var(--ink) !important; -webkit-text-fill-color: var(--ink) !important; }
[data-testid="stAlertContentInfo"] { background-color: #EFF6FF !important; }
[data-testid="stAlertContentSuccess"] { background-color: #ECFDF5 !important; }
[data-testid="stAlertContentWarning"] { background-color: #FFFBEB !important; }
[data-testid="stAlertContentError"] { background-color: #FEF2F2 !important; }
/* Kömək (?) pəncərəsi: ağ fon, tünd mətn */
[data-baseweb="tooltip"], [data-baseweb="tooltip"] *, [data-testid="stTooltipContent"], [data-testid="stTooltipContent"] *, [role="tooltip"], [role="tooltip"] * { background-color: #FFFFFF !important; color: var(--ink) !important; -webkit-text-fill-color: var(--ink) !important; }
[data-testid="stAlert"] p, [data-testid="stAlert"] span, [data-testid="stAlert"] div, [data-testid="stAlert"] li { color: var(--ink) !important; }

/* Düymələr */
[data-testid="stBaseButton-secondary"], button[kind="secondary"] { background: var(--card-bg) !important; border: 1px solid var(--line) !important; border-radius: 12px !important; }
[data-testid="stBaseButton-secondary"] p, button[kind="secondary"] p { color: var(--ink) !important; font-weight: 700 !important; }
[data-testid="stBaseButton-primary"] p, button[kind="primary"] p { color: #FFFFFF !important; font-weight: 800 !important; }
.stButton > button, div[data-testid="stFormSubmitButton"] button { border-radius: 12px; font-weight: 700; }

/* Giriş banneri (yaşıl) */
.reg-banner { background: linear-gradient(135deg, #064E3B 0%, #16A34A 100%); padding: 16px 20px 30px 20px; border-radius: 18px; text-align: center; box-shadow: 0 10px 22px rgba(22,163,74,.22); margin-bottom: 12px; }
.reg-banner > * { position: relative; z-index: 1; }
.reg-banner-icon { font-size: 34px; margin-bottom: 2px; }
.reg-banner-title { color: #FFFFFF !important; font-size: 22px; font-weight: 900; letter-spacing: .6px; line-height: 1.2; margin: 0 0 4px 0; font-family: 'Manrope', 'Segoe UI', Roboto, sans-serif; text-wrap: balance; }
.reg-banner-line { border-top: 2px solid rgba(255,255,255,0.25); width: 80px; margin: 6px auto 8px auto; }
.reg-banner-sub { color: #FBBF24 !important; font-size: 15px; font-weight: 800; margin: 0; letter-spacing: 1px; text-shadow: 0px 2px 4px rgba(0,0,0,0.2); }
@media (max-width: 640px) { .reg-banner { padding: 12px 12px 24px 12px; } .reg-banner-icon { font-size: 28px; } .reg-banner-title { font-size: 18px; } }

/* Tyutor girişi: rəsmi sənəd görünüşü */
.ex-paper { position: relative; background: #FFFFFF; color: #1E1B4B; border: 1px solid #C4B5FD; outline: 3px double #6D28D9; outline-offset: -9px; border-radius: 6px; padding: 30px 26px 20px 26px; margin-bottom: 18px; text-align: center; box-shadow: 0 12px 28px rgba(76,29,149,.20); font-family: 'Noto Serif', 'Playfair Display', 'DejaVu Serif', Georgia, serif; }
.ex-paper-org { font-size: 13.5px; letter-spacing: 2.2px; font-weight: 800; color: #4C1D95 !important; }
.ex-paper-fac { font-size: 11.5px; letter-spacing: 1px; font-weight: 600; color: #6D28D9 !important; margin-top: 3px; }
.ex-paper-seal { width: 60px; height: 60px; border-radius: 50%; border: 2px solid #6D28D9; background: #F5F3FF; box-shadow: inset 0 0 0 4px #EDE9FE; display: flex; align-items: center; justify-content: center; font-size: 28px; margin: 14px auto 8px auto; }
.ex-paper-title { font-size: 26px; font-weight: 800; letter-spacing: 3px; color: #3B0764 !important; margin: 4px 0 0 0; }
.ex-paper-kind { font-size: 12px; letter-spacing: 3px; font-weight: 700; color: #7C3AED !important; margin-top: 2px; }
.ex-paper-rule { width: 72%; height: 4px; border-top: 2px solid #6D28D9; border-bottom: 1px solid #6D28D9; margin: 14px auto 12px auto; }
.ex-paper-greet { font-size: 19px; font-weight: 700; color: #4C1D95 !important; }
.ex-paper-sub { font-size: 14px; font-style: italic; color: #6B21A8 !important; margin-top: 4px; }
.ex-paper-meta { display: flex; justify-content: space-between; gap: 8px; flex-wrap: wrap; font-family: 'Courier New', monospace; font-size: 11.5px; color: #6B7280 !important; border-top: 1px dashed #C4B5FD; margin-top: 16px; padding-top: 10px; }

.info-note { background-color: #FFFFFF; border-left: 5px solid #059669; padding: 14px 18px; border-radius: 0 10px 10px 0; margin-bottom: 14px; font-size: 14.5px; line-height: 1.55; color: var(--muted); }
.custom-divider { height: 2px; background: linear-gradient(to right, transparent, rgba(4,120,87,.35), transparent); margin: 22px 0; border-radius: 5px; }

.reg-info { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-bottom: 8px; }
.reg-info > div { border-radius: 14px; padding: 8px 12px; background: var(--card-bg); border: 1px solid var(--line); box-shadow: 0 8px 20px -14px rgba(6,78,59,.4); }
.reg-cd-title { font-weight: 800; color: var(--accent); margin: 4px 0 2px 0; }
@media (max-width: 560px) { .reg-info { grid-template-columns: 1fr; } }

/* Tələbə paneli başlığı (yaşıl) */
.topbar { border-radius: 20px; padding: 24px 28px; margin-bottom: 1.25rem; background: radial-gradient(circle at 92% 0%, rgba(255,255,255,.22), transparent 42%), linear-gradient(120deg, #064E3B 0%, #047857 58%, #16A34A 100%); box-shadow: 0 16px 36px -18px rgba(6,78,59,.8); }
.topbar, .topbar * { color: #FFFFFF !important; }
.topbar .eyebrow { font-size: .72rem; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; opacity: .85; }
.topbar h1 { font-size: 1.6rem; font-weight: 800; margin: .25rem 0 0; letter-spacing: -.01em; }
.topbar p { margin: .3rem 0 0; opacity: .92; font-size: .93rem; }

/* Kartlar */
.card { border-radius: 16px; padding: 16px 18px; margin-bottom: 12px; border: 1px solid var(--line); background: var(--card-bg); color: var(--ink); box-shadow: 0 6px 16px rgba(15,23,42,.05); }
.card.k-ok { border-left: 5px solid #16a34a; }
.card.k-wait { border-left: 5px solid #eab308; }
.card.k-bad { border-left: 5px solid #dc2626; }
.card-title { font-weight: 800; font-size: 1.02rem; color: var(--ink); }
.card-meta { font-size: .88rem; color: var(--muted); margin-top: 3px; }
.gtitle { font-size: 1.25rem; font-weight: 800; color: var(--ink); }
.gsub { font-size: .88rem; color: var(--muted); margin: 4px 0 10px; }
.lbl { font-size: .72rem; text-transform: uppercase; letter-spacing: .08em; font-weight: 800; color: var(--label); }
.val { font-size: 1.15rem; font-weight: 800; margin: 2px 0 8px; color: var(--ink); }
.head { display: flex; justify-content: space-between; gap: 12px; align-items: flex-start; flex-wrap: wrap; }
.pills { display: flex; gap: 6px; flex-wrap: wrap; justify-content: flex-end; }
.pills.left { justify-content: flex-start; margin-top: 8px; }
.section { font-size: .8rem; text-transform: uppercase; letter-spacing: .1em; font-weight: 800; color: var(--label); margin: 1rem 0 .6rem; }

/* Statistika */
.stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; margin-bottom: 1rem; }
.stat { border-radius: 16px; padding: 14px 16px; border: 1px solid var(--line); background: var(--card-bg); box-shadow: 0 4px 12px rgba(15,23,42,.05); text-align: center; }
.stat .v { font-size: 1.6rem; font-weight: 900; line-height: 1.1; color: var(--num); }
.stat .l { font-size: .82rem; font-weight: 700; color: var(--muted); margin-top: 4px; }

/* Statuslar */
.pill { display: inline-flex; align-items: center; gap: 6px; padding: 4px 11px; border-radius: 999px; font-size: .78rem; font-weight: 700; white-space: nowrap; }
.pill-wait { background: #fef08a; color: #713f12; }
.pill-ok { background: #bbf7d0; color: #14532d; }
.pill-bad { background: #fecaca; color: #7f1d1d; }
.pill-neutral { background: #F1F5F9; color: #1F2937; }
.pill-receipt { background: #ede9fe; color: #5b21b6; }
.pill-received { background: #e0e7ff; color: #3730a3; }
.pill-review { background: #fef3c7; color: #92400e; }
.pill-approved { background: #dcfce7; color: #166534; }
.pill-cancelled { background: #fee2e2; color: #991b1b; }
.pill-kind25 { background: #FDE68A; color: #78350F; }
.pill-kindabs { background: #E9D5FF; color: #6B21A8; }

.steps { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; margin-top: 14px; }
.step { height: 6px; border-radius: 999px; background: #E5E7EB; }
.step.on { background: linear-gradient(90deg, #059669, #10B981); }
.step-labels { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; font-size: .76rem; color: var(--muted); margin-top: 6px; }

.notice { border-radius: 14px; padding: 10px 14px; margin-bottom: 8px; border: 1px solid var(--line); }
.notice-open { background: var(--card-bg); color: var(--ink); }
.notice-closed { background: #fee2e2; border-color: #fecaca; color: #7f1d1d; }
.notice-empty { background: #fef9c3; border-color: #fde68a; color: #713f12; }

/* Tyutor səhifəsi: tələbə və qrup kartları (referans ex-card üslubu) */
.ex-card { background: var(--card-bg); border: 1px solid var(--line); border-radius: 20px; padding: 16px 18px 12px 18px; margin-bottom: 10px; color: var(--ink); box-shadow: 0 8px 20px rgba(124,58,237,.08); }
.ex-card-top { display: flex; align-items: center; gap: 12px; margin-bottom: 10px; flex-wrap: wrap; }
.ex-avatar { width: 52px; height: 52px; flex-shrink: 0; border-radius: 50%; background: linear-gradient(135deg, #FBCFE8, #DDD6FE); display: flex; align-items: center; justify-content: center; font-size: 26px; }
.ex-name { font-size: 18px; font-weight: 800; color: var(--ink); line-height: 1.25; }
.ex-fin { font-size: 12.5px; font-weight: 700; color: var(--label); letter-spacing: 1px; }
.ex-chips { display: flex; flex-wrap: wrap; gap: 7px; margin-bottom: 8px; }
.ex-chip { background: var(--chip-bg); border: 1px solid var(--line); color: var(--ink); padding: 5px 11px; border-radius: 14px; font-size: 12.5px; font-weight: 600; }
.ex-group-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 12px 16px; border-radius: 16px; margin: 4px 0 10px 0; font-weight: 800; font-size: 16px; box-shadow: 0 6px 16px rgba(0,0,0,.12); }
.ex-group-head, .ex-group-head * { color: #FFFFFF !important; }
.ex-group-count { background: rgba(255,255,255,.28); padding: 3px 12px; border-radius: 20px; font-size: 13px; }

@media (max-width: 640px) {
  .block-container { padding: .75rem .75rem 2rem; }
  .topbar { padding: 18px; border-radius: 16px; }
  .topbar h1 { font-size: 1.3rem; }
  .ex-chip { font-size: 12px; }
  .stats { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
  .stat .v { font-size: 1.35rem; }
  .card, .ex-card, .info-note { padding: 14px; }
  .ex-avatar { width: 44px; height: 44px; font-size: 22px; }
  .ex-paper { padding: 22px 16px 16px 16px; }
  .ex-paper-title { font-size: 20px; letter-spacing: 2px; }
  .reg-banner-title { font-size: 18px; letter-spacing: .4px; }
  input, textarea { font-size: 16px !important; }
  .stButton > button, .stDownloadButton > button, div[data-testid="stFormSubmitButton"] button { min-height: 46px; font-size: 16px; }
  div[data-testid="stFormSubmitButton"] button { width: 100%; }
  .stTabs [data-baseweb="tab-list"] { overflow-x: auto; }
  .stTabs [data-baseweb="tab"] p { font-size: 14px; white-space: nowrap; }
  .ex-group-head { font-size: 15px; }
}
</style>
"""


# ---------- Əmrlər portalı üçün əlavələr (yaşıl "sənəd" və əmr kartları) ----------
EXTRA_CSS = """
<style>
.block-container, [data-testid="stMainBlockContainer"] { padding-top: 3.6rem !important; }
.ex-paper { border-color: #A7F3D0 !important; outline-color: #047857 !important; color: #064E3B !important; box-shadow: 0 12px 28px rgba(6,78,59,.20) !important; }
.ex-paper-org { color: #064E3B !important; }
.ex-paper-fac, .ex-paper-kind { color: #047857 !important; }
.ex-paper-seal { border-color: #047857 !important; background: #ECFDF5 !important; box-shadow: inset 0 0 0 4px #D1FAE5 !important; }
.ex-paper-title { color: #064E3B !important; }
.ex-paper-rule { border-color: #047857 !important; }
.ex-paper-greet { color: #065F46 !important; }
.ex-paper-sub { color: #047857 !important; }
.ex-paper-meta { border-top-color: #A7F3D0 !important; }

.ex-card { box-shadow: 0 8px 20px rgba(6,78,59,.08) !important; margin-bottom: 4px !important; }
.ex-avatar { background: linear-gradient(135deg, #D1FAE5, #A7F3D0) !important; }
.ex-sub { font-size: 13.5px; font-weight: 600; color: var(--muted); margin-top: 2px; }
.ex-chip.k { background: #064E3B; color: #FFFFFF !important; border-color: #064E3B; }
.ex-chip.p { background: #FFFBEB; border-color: #FDE68A; color: #78350F !important; }
.ex-persons { font-size: 13.5px; color: var(--ink); line-height: 1.5; margin: 2px 0 6px 0; white-space: pre-line; }
[data-testid="stLinkButton"] a { min-height: 49px; border-radius: 10px !important; font-weight: 600; }
.page-no { font-size: 12px; font-weight: 800; letter-spacing: .08em; color: var(--label); margin: 10px 0 4px 0; text-transform: uppercase; }
[data-testid="stImage"] img { border: 1px solid var(--line); border-radius: 10px; box-shadow: 0 8px 20px rgba(6,78,59,.12); background: #FFFFFF; }
.doc-view { background: #FFFFFF; border: 1px solid var(--line); border-radius: 12px; padding: 28px 34px; box-shadow: 0 8px 20px rgba(6,78,59,.10); font-family: 'Noto Serif', Georgia, serif; color: #111827; line-height: 1.6; max-height: 720px; overflow-y: auto; }
.doc-view p { margin: 0 0 8px 0; color: #111827 !important; }
.doc-view table { border-collapse: collapse; width: 100%; margin: 10px 0; }
.doc-view td { border: 1px solid #D1D5DB; padding: 4px 8px; font-size: 14px; }
.auto-box { background: linear-gradient(135deg, #ECFDF5, #D1FAE5); border: 1px solid #6EE7B7; border-left: 5px solid #059669; color: #064E3B; border-radius: 12px; padding: 10px 14px; font-size: 14px; margin-bottom: 10px; }
.auto-box.off { background: #FFFBEB; border-color: #FDE68A; border-left-color: #D97706; color: #78350F; }
.auto-box b { color: inherit; }
[data-testid="stButtonGroup"] button { min-height: 44px; font-weight: 700; background: #FFFFFF; }
[data-testid="stButtonGroup"] button[aria-checked="true"] { background: linear-gradient(120deg, #064E3B, #059669) !important; border-color: #064E3B !important; }
[data-testid="stButtonGroup"] button[aria-checked="true"] p, [data-testid="stButtonGroup"] button[aria-checked="true"] span { color: #FFFFFF !important; }
.pill-pending { background: #fef3c7; color: #92400e; }
.pill-done { background: #dcfce7; color: #166534; }
.fname { font-family: 'Courier New', monospace; font-size: 12.5px; background: #ECFDF5; border: 1px dashed #6EE7B7; color: #064E3B; padding: 6px 10px; border-radius: 10px; word-break: break-all; margin: 4px 0 8px 0; }
.who { text-align: right; font-size: 13px; font-weight: 700; color: var(--muted); padding-top: 8px; }
.empty-box { text-align: center; padding: 34px 16px; border: 2px dashed rgba(16,185,129,.35); border-radius: 18px; background: rgba(255,255,255,.75); color: var(--muted); font-weight: 600; }
.empty-box .e { font-size: 40px; }
.demo-note { background: #FEF3C7; border: 1px solid #FDE68A; color: #78350F; border-radius: 12px; padding: 8px 14px; font-size: 13.5px; font-weight: 600; margin-bottom: 10px; }
</style>
"""


def theme_css():
    return (
        APP_CSS
        + "<style>\n" + _page_bg_css()
        + _layer_css(".reg-banner", "#FFFFFF", 0.13, 0.38, ("#022C22", 0.55, "rgba(2,44,34,.55)", 104, 74))
        + _layer_css(".ex-paper", "#047857", 0.08, 0.30, ("#064E3B", 0.20, "rgba(6,78,59,.20)", 100, 74))
        + _layer_css(".topbar", "#FFFFFF", 0.08, 0.25)
        + "\n</style>"
        + EXTRA_CSS
    )
