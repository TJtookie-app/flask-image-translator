"""v1.17.31: 言語が60に増えた（世界の使用者数の上位60）・地域グループ・読み上げなしマーク"""
import re, pathlib
import languages as L
import language_meta as M
ROOT = pathlib.Path(__file__).resolve().parent.parent
NEW = ["Marathi", "Telugu", "Hausa", "Punjabi", "Javanese", "Gujarati", "Amharic", "Kannada", "Burmese", "Yoruba", "Odia", "Malayalam", "Sundanese", "Zulu", "Igbo", "Uzbek", "Sindhi", "Nepali", "Pashto"]


def test_hundred_languages_unique_and_complete():
    names = [l["name"] for l in L.LANGUAGES]
    assert len(names) == 100 and len(set(names)) == 100 and set(NEW) <= set(names)
    assert len({l["code"] for l in L.LANGUAGES}) == 100
    for l in L.LANGUAGES:
        assert l["native"] and l["region"] != "other", l
        assert l["flag"] or l["name"] in ("Catalan", "Kurdish (Kurmanji)", "Uyghur", "Galician"), l                      # カタルーニャ語だけ、国旗の絵文字が無い（元からの仕様）


def test_rtl_flags_for_new_languages():
    rtl = {l["name"] for l in L.LANGUAGES if l["rtl"]}
    assert {"Sindhi", "Pashto", "Arabic", "Hebrew", "Persian"} <= rtl and not ({"Marathi", "Telugu", "Hausa"} & rtl)


def test_regions_cover_every_language_once():
    groups = L.language_groups()
    assert [k for k, _ in groups] == ["east_asia", "southeast_asia", "south_asia", "middle_east", "europe_americas", "africa", "beta"]
    assert [len(v) for _, v in groups] == [5, 11, 15, 13, 31, 14, 11]
    flat = [l["name"] for _, v in groups for l in v]
    assert sorted(flat) == sorted(l["name"] for l in L.LANGUAGES)
    assert set(M.REGION_NAMES_EN) >= {k for k, _ in groups}


def test_unknown_language_goes_to_other_group():
    extra = {"name": "Klingon", "code": "tlh", "native": "tlhIngan", "rtl": False, "flag": "", "region": "other"}
    groups = L.language_groups(L.LANGUAGES[:2] + [extra])
    assert groups[-1][0] == "other" and groups[-1][1] == [extra]
    assert all(v for _, v in groups)                                       # 空の地域は出さない


def test_normalize_new_languages_by_code_and_alias():
    cases = {"mr": "Marathi", "mar": "Marathi", "te": "Telugu", "ha": "Hausa", "pa": "Punjabi", "Punjabi (Gurmukhi)": "Punjabi", "jv": "Javanese",
             "gu": "Gujarati", "am": "Amharic", "kn": "Kannada", "my": "Burmese", "yo": "Yoruba", "or": "Odia", "Oriya": "Odia", "ml": "Malayalam",
             "su": "Sundanese", "zu": "Zulu", "ig": "Igbo", "uz": "Uzbek", "sd": "Sindhi", "ne": "Nepali", "ps": "Pashto"}
    for src, want in cases.items():
        assert L.normalize_language_name(src) == want, src
    assert L.normalize_language_name("Nigerian Pidgin") == "Nigerian Pidgin"      # v1.17.32 で「β」として追加
    assert L.normalize_language_name("Japanese") == "Japanese" and L.normalize_language_name("yue") == "Cantonese"


def test_picker_page_has_regions_marks_and_script(env):
    from conftest import start
    app = env[0]
    client = app.test_client(); start(client)
    html = client.get("/select-language?type=target").get_data(as_text=True)
    assert html.count('class="region-group"') >= 6 or html.count("region-group") >= 6
    assert len(set(re.findall(r'data-vcode="([^"]+)"', html))) == 100 and "lang_voice.js" in html and 'id="nv-note"' in html
    assert html.count('type="radio"') >= 100


def test_lang_voice_never_marks_everything_when_voices_are_missing():
    js = (ROOT / "static/js/lang_voice.js").read_text(encoding="utf-8")
    assert "found ? !haveVoice" in js and "mem.has(" in js              # 一覧が空なら、失敗を覚えた言語だけ
    assert "setInterval" in js and "voiceschanged" in js and "pageshow" in js   # 遅れて届く声を待つ
    assert "window.speechSynthesis" in js and len(js.splitlines()) <= 200
    media = (ROOT / "static/js/media.js").read_text(encoding="utf-8")
    assert "rememberNoVoice" in media and "tl_novoice_v1" in media and "language|voice" in media


def test_unsupported_mic_language_message_everywhere():
    for f in ("media.js", "earphone.js", "chat_voice.js"):
        js = (ROOT / "static/js" / f).read_text(encoding="utf-8")
        assert "language-not-supported" in js and "voice_lang_unsupported" in js, f
    from labels_ja import LABELS as ja
    from labels_en import LABELS as en
    for k in ["reg_east_asia", "reg_southeast_asia", "reg_south_asia", "reg_middle_east", "reg_europe_americas", "reg_africa", "reg_other", "lang_no_voice", "lang_no_voice_note", "voice_lang_unsupported"]:
        assert ja[k] and en[k], k


def test_new_language_labels_fall_back_to_english():
    import ui_i18n
    ui = ui_i18n.get_ui("Marathi") if hasattr(ui_i18n, "get_ui") else None
    if ui is not None:
        assert ui.get("lang_no_voice") and ui.get("reg_africa")


def test_populate_lang_select_works_without_region_constants():
    """/offline など scripts.html を読まないページでも、history.js が REGION_ORDER 未定義で止まらない（全 e2e の 'no page errors' で見つかった不具合）"""
    js = (ROOT / "static/js/history.js").read_text(encoding="utf-8")
    body = js[js.index("function populateLangSelect"):]
    assert "typeof REGION_ORDER" in body and "typeof REGION_LABELS" in body
    assert not re.search(r"(?<!typeof )\bREGION_ORDER\.", body)
