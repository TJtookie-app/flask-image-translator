"""言語ごとの「代表の場所」（start 画面の背景エフェクトと「おすすめ」用。v1.17.33、場所を首都などに置き直したのは v1.17.35）。

形: code: (緯度, 経度, "国コード ...")。場所は、旗の国の首都（または、その言語の中心の都市）。国コードは、その言語を使う人が多い国（先頭が中心の国）。
少数の地域の言語（ウイグル語・呉語など）は、国コードを空にして、国から「おすすめ」には出さない。
あくまで目安。1つの言語を地図の1点で表すので、アラビア語・スペイン語のように広い範囲の言語は、代表の1か所にしている。
"""
from languages import LANGUAGES

GEO = {
    "ja-JP": (35.68, 139.69, "JP"),
    "en-US": (38.9, -77.04, "US GB CA AU NZ IE SG PH ZA IN NG KE"),
    "zh-CN": (39.9, 116.41, "CN SG"),
    "zh-TW": (25.03, 121.57, "TW HK MO"),
    "ko-KR": (37.57, 126.98, "KR KP"),
    "es-ES": (40.42, -3.7, "ES MX AR CO CL PE VE EC GT CU BO DO HN PY SV NI CR PA UY PR"),
    "fr-FR": (48.86, 2.35, "FR BE CH LU MC CA SN CI CM CD ML BF NE TG BJ GN HT MG"),
    "de-DE": (52.52, 13.4, "DE AT CH LI LU"),
    "it-IT": (41.9, 12.5, "IT SM VA CH"),
    "pt-BR": (-15.79, -47.88, "BR PT AO MZ"),
    "ru-RU": (55.76, 37.62, "RU BY KZ KG UA"),
    "ar-SA": (24.71, 46.68, "SA AE QA KW BH OM JO IQ SY LB YE LY DZ TN SD PS EG MA"),
    "hi-IN": (28.61, 77.21, "IN"),
    "bn-BD": (23.81, 90.41, "BD IN"),
    "ta-IN": (13.08, 80.27, "IN LK SG"),
    "ur-PK": (33.69, 73.05, "PK IN"),
    "fa-IR": (35.69, 51.39, "IR AF TJ"),
    "he-IL": (31.77, 35.22, "IL"),
    "tr-TR": (39.93, 32.86, "TR CY"),
    "id-ID": (-6.21, 106.85, "ID"),
    "ms-MY": (3.14, 101.69, "MY BN SG"),
    "fil-PH": (14.6, 120.98, "PH"),
    "th-TH": (13.76, 100.5, "TH"),
    "vi-VN": (21.03, 105.85, "VN"),
    "nl-NL": (52.37, 4.9, "NL BE SR"),
    "pl-PL": (52.23, 21.01, "PL"),
    "uk-UA": (50.45, 30.52, "UA"),
    "cs-CZ": (50.08, 14.44, "CZ"),
    "sk-SK": (48.15, 17.11, "SK"),
    "hu-HU": (47.5, 19.04, "HU"),
    "ro-RO": (44.43, 26.1, "RO MD"),
    "bg-BG": (42.7, 23.32, "BG"),
    "el-GR": (37.98, 23.73, "GR CY"),
    "hr-HR": (45.81, 15.98, "HR BA"),
    "sr-RS": (44.79, 20.45, "RS BA ME"),
    "sv-SE": (59.33, 18.07, "SE FI"),
    "nb-NO": (59.91, 10.75, "NO"),
    "da-DK": (55.68, 12.57, "DK GL"),
    "fi-FI": (60.17, 24.94, "FI"),
    "ca-ES": (41.39, 2.17, "AD"),
    "sw-KE": (-1.29, 36.82, "KE TZ UG CD"),
    "mr-IN": (19.08, 72.88, "IN"),
    "te-IN": (17.39, 78.49, "IN"),
    "ha-NG": (12.0, 8.52, "NG NE GH"),
    "pa-IN": (30.73, 76.78, "IN PK"),
    "jv-ID": (-7.8, 110.36, "ID"),
    "gu-IN": (23.02, 72.57, "IN"),
    "am-ET": (9.03, 38.74, "ET"),
    "kn-IN": (12.97, 77.59, "IN"),
    "my-MM": (16.87, 96.2, "MM"),
    "yo-NG": (7.38, 3.95, "NG BJ"),
    "or-IN": (20.3, 85.82, "IN"),
    "ml-IN": (9.93, 76.27, "IN"),
    "su-ID": (-6.92, 107.61, "ID"),
    "zu-ZA": (-29.86, 31.02, "ZA"),
    "ig-NG": (6.46, 7.55, "NG"),
    "uz-UZ": (41.31, 69.28, "UZ"),
    "sd-PK": (24.86, 67.01, "PK IN"),
    "ne-NP": (27.72, 85.32, "NP"),
    "ps-AF": (34.53, 69.17, "AF PK"),
    "om-ET": (8.54, 39.27, "ET KE"),
    "az-AZ": (40.41, 49.87, "AZ"),
    "ceb-PH": (10.32, 123.89, "PH"),
    "ku-TR": (37.91, 40.24, "TR IQ SY IR"),
    "so-SO": (2.05, 45.32, "SO DJ"),
    "as-IN": (26.14, 91.74, "IN"),
    "mg-MG": (-18.88, 47.51, "MG"),
    "xh-ZA": (-31.59, 28.78, "ZA"),
    "af-ZA": (-33.92, 18.42, "ZA NA"),
    "km-KH": (11.56, 104.93, "KH"),
    "si-LK": (6.93, 79.86, "LK"),
    "kk-KZ": (51.17, 71.45, "KZ"),
    "ny-MW": (-13.96, 33.77, "MW ZM MZ"),
    "rw-RW": (-1.95, 30.06, "RW"),
    "sn-ZW": (-17.83, 31.05, "ZW"),
    "ht-HT": (18.54, -72.34, "HT"),
    "ug-CN": (43.83, 87.62, ""),
    "tg-TJ": (38.56, 68.77, "TJ"),
    "sq-AL": (41.33, 19.82, "AL XK"),
    "lo-LA": (17.97, 102.6, "LA"),
    "mn-MN": (47.89, 106.91, "MN"),
    "ka-GE": (41.72, 44.79, "GE"),
    "hy-AM": (40.18, 44.51, "AM"),
    "lt-LT": (54.69, 25.28, "LT"),
    "sl-SI": (46.06, 14.51, "SI"),
    "lv-LV": (56.95, 24.11, "LV"),
    "et-EE": (59.44, 24.75, "EE"),
    "mk-MK": (41.99, 21.43, "MK"),
    "gl-ES": (42.88, -8.54, ""),
    "zh-HK": (22.32, 114.17, "HK MO"),
    "wuu-CN": (31.23, 121.47, ""),
    "nan-TW": (22.99, 120.21, ""),
    "hak-TW": (24.8, 120.97, ""),
    "bho-IN": (25.32, 82.97, ""),
    "mai-IN": (26.17, 85.9, ""),
    "awa-IN": (26.85, 80.95, ""),
    "skr-PK": (30.2, 71.47, ""),
    "pcm-NG": (4.82, 7.05, ""),
    "ar-EG": (30.04, 31.24, "EG"),
    "ar-MA": (33.57, -7.59, "MA"),
}


def start_geo():
    """start 画面に渡す表: {言語名: [緯度, 経度, "国コード ...", 言語コード]}（言語名は画面のボタンの value と同じ）"""
    out = {}
    for lang in LANGUAGES:
        lat, lon, countries = GEO[lang["code"]]
        out[lang["name"]] = [lat, lon, countries, lang["code"]]
    return out


def earth_url():
    """Earth（丸い地球）の背景の画像（static/earth/earth.webp）があれば、その URL。なければ ""（そのときは、Earth の選択肢を出さない）。
    画像は NASA の Blue Marble から tools/build_earth.py で作る（容量が大きいので、リポジトリには、作ったものを入れる）"""
    import os
    from flask import current_app, url_for
    if not os.path.isfile(os.path.join(current_app.static_folder, "earth", "earth.webp")):
        return ""
    return url_for("static", filename="earth/earth.webp", v=current_app.config.get("ASSET_V", "dev"))
