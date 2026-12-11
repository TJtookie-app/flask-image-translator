"""v1.17.32: 60 → 100 言語。方言・クレオールに近い言語は「β」で、言語選択の最後のグループ"""
import re, pathlib
import languages as L
import language_more as M
ROOT = pathlib.Path(__file__).resolve().parent.parent
BETA = ["Cantonese", "Wu Chinese", "Hokkien (Southern Min)", "Hakka", "Bhojpuri", "Maithili", "Awadhi", "Saraiki", "Nigerian Pidgin", "Egyptian Arabic", "Moroccan Arabic"]


def test_beta_group_is_last_and_only_beta_languages_are_marked():
    assert M.BETA == BETA and len(M.RAW_MORE) == 40
    groups = L.language_groups()
    assert groups[-1][0] == "beta" and [l["name"] for l in groups[-1][1]] == BETA
    assert {l["name"] for l in L.LANGUAGES if l["beta"]} == set(BETA)
    assert [l["name"] for l in L.LANGUAGES][-11:] == BETA                  # β は、一覧の最後


def test_all_codes_unique_and_rtl_set_for_new_rtl_languages():
    assert len({l["code"] for l in L.LANGUAGES}) == 100
    rtl = {l["name"] for l in L.LANGUAGES if l["rtl"]}
    assert all(L.is_rtl(n) for n in ("Uyghur", "Saraiki", "Egyptian Arabic", "Moroccan Arabic")) and not L.is_rtl("Cantonese")
    assert {"Uyghur", "Saraiki", "Egyptian Arabic", "Moroccan Arabic"} <= rtl and not ({"Cantonese", "Wu Chinese", "Kazakh"} & rtl)


def test_cantonese_is_its_own_language_but_zh_hk_stays_traditional_chinese():
    n = L.normalize_language_name
    assert n("yue") == "Cantonese" and n("Cantonese") == "Cantonese" and n("Yue Chinese") == "Cantonese" and n("廣東話") == "Cantonese"
    assert n("zh-HK") == "Chinese (Traditional)" and n("zh-TW") == "Chinese (Traditional)" and n("Chinese (Traditional)") == "Chinese (Traditional)"
    assert n("Mandarin") == "Chinese (Simplified)" and n("zh") == "Chinese (Simplified)"
    assert L.intl_tag("zh-HK") == "yue" and L.intl_tag("zh-TW") == "zh-Hant" and L.intl_tag("ar-EG") == "ar-EG"
    assert L.get_lang_code("Cantonese") == "zh-HK"


def test_regional_chinese_and_arabic_names_do_not_fall_into_simplified_chinese_or_arabic():
    n = L.normalize_language_name
    assert n("Hakka Chinese") == "Hakka" and n("Wu") == "Wu Chinese" and n("Shanghainese") == "Wu Chinese" and n("Taiwanese") == "Hokkien (Southern Min)"
    assert n("Min Nan") == "Hokkien (Southern Min)" and n("Hokkien (Taiwan)") == "Hokkien (Southern Min)"
    assert n("Egyptian Arabic") == "Egyptian Arabic" and n("arz") == "Egyptian Arabic" and n("ar-EG") == "Egyptian Arabic" and n("ar-MA") == "Moroccan Arabic"
    assert n("Darija") == "Moroccan Arabic" and n("Arabic") == "Arabic" and n("ar") == "Arabic" and n("ar-SA") == "Arabic"


def test_beta_is_not_chosen_by_the_first_word_alone():
    assert L.normalize_language_name("Nigerian Fulfulde") is None           # Nigerian Pidgin ではない
    assert L.normalize_language_name("Nigerian Pidgin") == "Nigerian Pidgin" and L.normalize_language_name("pcm") == "Nigerian Pidgin"


def test_new_regular_languages_by_name_code_and_alias():
    cases = {"om": "Oromo", "az": "Azerbaijani", "ceb": "Cebuano", "ku": "Kurdish (Kurmanji)", "Kurdish": "Kurdish (Kurmanji)", "so": "Somali", "as": "Assamese",
             "mg": "Malagasy", "xh": "Xhosa", "af": "Afrikaans", "km": "Khmer", "si": "Sinhala", "Sinhalese": "Sinhala", "kk": "Kazakh", "ny": "Chichewa",
             "Nyanja": "Chichewa", "rw": "Kinyarwanda", "sn": "Shona", "ht": "Haitian Creole", "ug": "Uyghur", "Uighur": "Uyghur", "tg": "Tajik",
             "sq": "Albanian", "lo": "Lao", "mn": "Mongolian", "ka": "Georgian", "hy": "Armenian", "lt": "Lithuanian", "sl": "Slovenian",
             "lv": "Latvian", "et": "Estonian", "mk": "Macedonian", "gl": "Galician"}
    for src, want in cases.items():
        assert L.normalize_language_name(src) == want, src
    for l in L.LANGUAGES:                                                   # 100言語ぜんぶ、名前とその言語での名前で戻せる
        assert L.normalize_language_name(l["name"]) == l["name"] and L.normalize_language_name(l["native"]) == l["name"], l["name"]


def test_start_and_picker_pages_show_beta_group_and_badges(env):
    from conftest import start
    client = env[0].test_client(); start(client)
    pick = client.get("/select-language?type=target").get_data(as_text=True)
    assert pick.count('class="beta-badge"') == 11 and "reg_beta" not in pick and "β 方言・クレオールに近い言語" in pick
    st = client.get("/start").get_data(as_text=True)
    assert st.count('class="beta-badge"') == 11 and "β · Dialects &amp; creoles" in st and st.count('class="start-opt') == 100


def test_beta_label_and_js_regions():
    from labels_ja import LABELS as ja
    from labels_en import LABELS as en
    for k in ("reg_beta", "lang_beta_note"):
        assert ja[k] and en[k] and "β" in ja[k] and "β" in en[k]
    src = (ROOT / "templates/components/scripts.html").read_text(encoding="utf-8")
    assert "'africa', 'beta']" in src and "'beta': ui.reg_beta" in src
    assert "l.region === 'beta'" in (ROOT / "static/js/history.js").read_text(encoding="utf-8")
    assert "zh-hk" in (ROOT / "static/js/lang_voice.js").read_text(encoding="utf-8")        # 広東語は香港の声で判定


def test_language_files_stay_short():
    for f in ("languages.py", "language_meta.py", "language_more.py"):
        assert len((ROOT / f).read_text(encoding="utf-8").splitlines()) <= 200, f


def test_prompt_hints_for_beta_languages_reach_the_ai_but_not_other_languages():
    import translator
    seen = []
    translator._generate = lambda parts, system=None: (seen.append(parts[0]), '{"detected_language":"English","source_text":"hi","translation":"x","pronunciation":""}')[1]
    translator.translate_text("hi", "English", "Cantonese")
    translator.translate_text("hi", "Cantonese", "Japanese")
    translator.translate_text("hi", "English", "Spanish")
    assert "colloquial Hong Kong Cantonese, written with Traditional Chinese characters" in seen[0]
    assert "from Cantonese (colloquial" in seen[1] and "to Japanese." in seen[1]
    assert "from English to Spanish." in seen[2]                                    # 補足のない言語は、名前のまま
    assert set(M.PROMPT_HINT) <= {l["name"] for l in L.LANGUAGES}


def test_speak_does_not_break_when_utterance_has_no_add_event_listener():
    """読み上げ失敗を覚える処理（31b）が、addEventListener の無い環境で speak() ごと止めない（全 e2e の読み上げの確認で見つかった不具合）"""
    js = (ROOT / "static/js/media.js").read_text(encoding="utf-8")
    assert "typeof u.addEventListener === 'function'" in js
