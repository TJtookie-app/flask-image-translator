"""v1.17.32: 60 → 100 言語の、残り40言語のデータ（languages.py と language_meta.py から読む）。
並びは、通常の言語（世界の使用者数の順）→「β」の言語（方言・クレオールに近い言語。言語選択の最後のグループ）。
追加するときは、RAW_MORE に1行・FLAGS_MORE・REGION_MORE（β は BETA）・必要なら CODES_MORE / ALIASES を足す"""

# (name, code, native, rtl)  name は Gemini への指示に使う英語名
RAW_MORE = [
    ("Oromo", "om-ET", "Afaan Oromoo", False), ("Azerbaijani", "az-AZ", "Azərbaycanca", False), ("Cebuano", "ceb-PH", "Cebuano", False),
    ("Kurdish (Kurmanji)", "ku-TR", "Kurdî", False), ("Somali", "so-SO", "Soomaali", False), ("Assamese", "as-IN", "অসমীয়া", False),
    ("Malagasy", "mg-MG", "Malagasy", False), ("Xhosa", "xh-ZA", "isiXhosa", False), ("Afrikaans", "af-ZA", "Afrikaans", False),
    ("Khmer", "km-KH", "ខ្មែរ", False), ("Sinhala", "si-LK", "සිංහල", False), ("Kazakh", "kk-KZ", "Қазақша", False),
    ("Chichewa", "ny-MW", "Chichewa", False), ("Kinyarwanda", "rw-RW", "Kinyarwanda", False), ("Shona", "sn-ZW", "chiShona", False),
    ("Haitian Creole", "ht-HT", "Kreyòl ayisyen", False), ("Uyghur", "ug-CN", "ئۇيغۇرچە", True), ("Tajik", "tg-TJ", "Тоҷикӣ", False),
    ("Albanian", "sq-AL", "Shqip", False), ("Lao", "lo-LA", "ລາວ", False), ("Mongolian", "mn-MN", "Монгол", False),
    ("Georgian", "ka-GE", "ქართული", False), ("Armenian", "hy-AM", "Հայերեն", False), ("Lithuanian", "lt-LT", "Lietuvių", False),
    ("Slovenian", "sl-SI", "Slovenščina", False), ("Latvian", "lv-LV", "Latviešu", False), ("Estonian", "et-EE", "Eesti", False),
    ("Macedonian", "mk-MK", "Македонски", False), ("Galician", "gl-ES", "Galego", False),
    # ↓ β（方言・クレオールに近い言語。書き言葉や AI の訳の質にばらつきがある）
    ("Cantonese", "zh-HK", "廣東話", False), ("Wu Chinese", "wuu-CN", "吳語", False), ("Hokkien (Southern Min)", "nan-TW", "閩南語", False),
    ("Hakka", "hak-TW", "客家話", False), ("Bhojpuri", "bho-IN", "भोजपुरी", False), ("Maithili", "mai-IN", "मैथिली", False),
    ("Awadhi", "awa-IN", "अवधी", False), ("Saraiki", "skr-PK", "سرائیکی", True), ("Nigerian Pidgin", "pcm-NG", "Naijá", False),
    ("Egyptian Arabic", "ar-EG", "مصرى", True), ("Moroccan Arabic", "ar-MA", "الدارجة", True),
]
BETA = [r[0] for r in RAW_MORE[29:]]

FLAGS_MORE = {
    "Oromo": "🇪🇹", "Azerbaijani": "🇦🇿", "Cebuano": "🇵🇭", "Somali": "🇸🇴", "Assamese": "🇮🇳", "Malagasy": "🇲🇬", "Xhosa": "🇿🇦",
    "Afrikaans": "🇿🇦", "Khmer": "🇰🇭", "Sinhala": "🇱🇰", "Kazakh": "🇰🇿", "Chichewa": "🇲🇼", "Kinyarwanda": "🇷🇼", "Shona": "🇿🇼",
    "Haitian Creole": "🇭🇹", "Tajik": "🇹🇯", "Albanian": "🇦🇱", "Lao": "🇱🇦", "Mongolian": "🇲🇳", "Georgian": "🇬🇪", "Armenian": "🇦🇲",
    "Lithuanian": "🇱🇹", "Slovenian": "🇸🇮", "Latvian": "🇱🇻", "Estonian": "🇪🇪", "Macedonian": "🇲🇰",
    "Cantonese": "🇭🇰", "Wu Chinese": "🇨🇳", "Hokkien (Southern Min)": "🇹🇼", "Hakka": "🇨🇳", "Bhojpuri": "🇮🇳", "Maithili": "🇮🇳",
    "Awadhi": "🇮🇳", "Saraiki": "🇵🇰", "Nigerian Pidgin": "🇳🇬", "Egyptian Arabic": "🇪🇬", "Moroccan Arabic": "🇲🇦",
}   # クルド語・ウイグル語・ガリシア語は、国旗の絵文字が無い

REGION_MORE = {
    "east_asia": ["Mongolian"],
    "southeast_asia": ["Khmer", "Lao", "Cebuano"],
    "south_asia": ["Assamese", "Sinhala"],
    "middle_east": ["Azerbaijani", "Kazakh", "Kurdish (Kurmanji)", "Tajik", "Uyghur", "Georgian", "Armenian"],
    "europe_americas": ["Albanian", "Lithuanian", "Slovenian", "Latvian", "Estonian", "Macedonian", "Galician", "Haitian Creole"],
    "africa": ["Oromo", "Somali", "Malagasy", "Xhosa", "Afrikaans", "Chichewa", "Kinyarwanda", "Shona"],
}

# AI が3文字コードで返してきたときの対応
CODES_MORE = {
    "orm": "Oromo", "aze": "Azerbaijani", "azj": "Azerbaijani", "kur": "Kurdish (Kurmanji)", "kmr": "Kurdish (Kurmanji)", "som": "Somali",
    "asm": "Assamese", "mlg": "Malagasy", "xho": "Xhosa", "afr": "Afrikaans", "khm": "Khmer", "sin": "Sinhala", "kaz": "Kazakh",
    "nya": "Chichewa", "kin": "Kinyarwanda", "sna": "Shona", "hat": "Haitian Creole", "uig": "Uyghur", "tgk": "Tajik", "sqi": "Albanian",
    "alb": "Albanian", "mon": "Mongolian", "khk": "Mongolian", "kat": "Georgian", "geo": "Georgian", "hye": "Armenian", "arm": "Armenian",
    "lit": "Lithuanian", "slv": "Slovenian", "lav": "Latvian", "est": "Estonian", "mkd": "Macedonian", "mac": "Macedonian", "glg": "Galician",
    "yue": "Cantonese", "wuu": "Wu Chinese", "nan": "Hokkien (Southern Min)", "hak": "Hakka", "bho": "Bhojpuri", "mai": "Maithili",
    "awa": "Awadhi", "skr": "Saraiki", "pcm": "Nigerian Pidgin", "arz": "Egyptian Arabic", "ary": "Moroccan Arabic",
}

# AI が別の呼び名で返してきたときの対応（小文字）。「Chinese」を含むものは、中国語（簡体・繁体）と取り違えないよう、ここで先に決める
ALIASES = {
    "kurdish": "Kurdish (Kurmanji)", "kurmanji": "Kurdish (Kurmanji)", "northern kurdish": "Kurdish (Kurmanji)", "haitian": "Haitian Creole",
    "nyanja": "Chichewa", "chewa": "Chichewa", "oromo (afaan oromoo)": "Oromo", "azeri": "Azerbaijani", "sinhalese": "Sinhala", "uighur": "Uyghur",
    "cambodian": "Khmer", "yue chinese": "Cantonese", "yue": "Cantonese", "wu": "Wu Chinese", "shanghainese": "Wu Chinese",
    "hokkien": "Hokkien (Southern Min)", "taiwanese": "Hokkien (Southern Min)", "southern min": "Hokkien (Southern Min)",
    "min nan": "Hokkien (Southern Min)", "minnan": "Hokkien (Southern Min)", "hakka chinese": "Hakka", "naija": "Nigerian Pidgin",
    "pidgin": "Nigerian Pidgin", "egyptian": "Egyptian Arabic", "masri": "Egyptian Arabic", "moroccan": "Moroccan Arabic",
    "ar-eg": "Egyptian Arabic", "ar-ma": "Moroccan Arabic",   # 音声用コード（ar-SA の Arabic と区別する）
    "darija": "Moroccan Arabic", "moroccan arabic (darija)": "Moroccan Arabic",
}

# AI への指示文で使う、言語の補足（β の言語は、どの書き方で書くかを添えないと、標準語や別の文字で返ってくる）。ここに無い言語は名前のまま
PROMPT_HINT = {
    "Cantonese": "Cantonese (colloquial Hong Kong Cantonese, written with Traditional Chinese characters)",
    "Wu Chinese": "Wu Chinese (Shanghainese, written with Chinese characters)",
    "Hokkien (Southern Min)": "Hokkien (Taiwanese Southern Min, written with Chinese characters)",
    "Hakka": "Hakka (Hakka Chinese, written with Chinese characters)",
    "Egyptian Arabic": "Egyptian Arabic (colloquial, written in Arabic script)",
    "Moroccan Arabic": "Moroccan Arabic (Darija, written in Arabic script)",
    "Saraiki": "Saraiki (written in Shahmukhi, the Arabic script)",
    "Nigerian Pidgin": "Nigerian Pidgin (Naijá, written in the Latin alphabet)",
    "Kurdish (Kurmanji)": "Kurdish (Kurmanji, written in the Latin alphabet)",
    "Uyghur": "Uyghur (written in the Arabic script)",
}


def prompt_lang(name):
    """AI への指示文に入れる言語名（補足つき）"""
    return PROMPT_HINT.get(name, name)
