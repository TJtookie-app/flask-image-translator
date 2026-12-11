"""言語の付属データ（languages.py から読む）: 国旗・地域の区分・3文字の言語コード。言語を足すときは languages.py の _RAW（または language_more.py の RAW_MORE）と、ここの FLAGS・REGIONS（または language_more.py）を更新する"""
from language_more import BETA, FLAGS_MORE, REGION_MORE, CODES_MORE

# 国旗（絵文字）。国旗のない言語（カタルーニャ語など）は入れない。言語と国は 1 対 1 ではないので、使う人が多い国を選んでいる
FLAGS = {
    "Japanese": "🇯🇵", "English": "🇺🇸", "Chinese (Simplified)": "🇨🇳", "Chinese (Traditional)": "🇹🇼", "Korean": "🇰🇷",
    "Spanish": "🇪🇸", "French": "🇫🇷", "German": "🇩🇪", "Italian": "🇮🇹", "Portuguese": "🇧🇷", "Russian": "🇷🇺",
    "Arabic": "🇸🇦", "Hindi": "🇮🇳", "Bengali": "🇧🇩", "Tamil": "🇮🇳", "Urdu": "🇵🇰", "Persian": "🇮🇷", "Hebrew": "🇮🇱",
    "Turkish": "🇹🇷", "Indonesian": "🇮🇩", "Malay": "🇲🇾", "Filipino": "🇵🇭", "Thai": "🇹🇭", "Vietnamese": "🇻🇳",
    "Dutch": "🇳🇱", "Polish": "🇵🇱", "Ukrainian": "🇺🇦", "Czech": "🇨🇿", "Slovak": "🇸🇰", "Hungarian": "🇭🇺",
    "Romanian": "🇷🇴", "Bulgarian": "🇧🇬", "Greek": "🇬🇷", "Croatian": "🇭🇷", "Serbian": "🇷🇸", "Swedish": "🇸🇪",
    "Norwegian": "🇳🇴", "Danish": "🇩🇰", "Finnish": "🇫🇮", "Swahili": "🇰🇪",
    "Marathi": "🇮🇳", "Telugu": "🇮🇳", "Hausa": "🇳🇬", "Punjabi": "🇮🇳", "Javanese": "🇮🇩", "Gujarati": "🇮🇳", "Amharic": "🇪🇹",
    "Kannada": "🇮🇳", "Burmese": "🇲🇲", "Yoruba": "🇳🇬", "Odia": "🇮🇳", "Malayalam": "🇮🇳", "Sundanese": "🇮🇩", "Zulu": "🇿🇦",
    "Igbo": "🇳🇬", "Uzbek": "🇺🇿", "Sindhi": "🇵🇰", "Nepali": "🇳🇵", "Pashto": "🇦🇫",
}
FLAGS.update(FLAGS_MORE)
# 言語選択の地域の区分（並びはこの順。区分の名前は画面の文言 reg_<キー>）。ここに無い言語は「その他」に入る
_BASE_REGIONS = [
    ("east_asia", ["Japanese", "Chinese (Simplified)", "Chinese (Traditional)", "Korean"]),
    ("southeast_asia", ["Indonesian", "Malay", "Filipino", "Thai", "Vietnamese", "Burmese", "Javanese", "Sundanese"]),
    ("south_asia", ["Hindi", "Bengali", "Tamil", "Urdu", "Marathi", "Telugu", "Punjabi", "Gujarati", "Kannada", "Malayalam", "Odia", "Nepali", "Sindhi"]),
    ("middle_east", ["Arabic", "Persian", "Hebrew", "Turkish", "Pashto", "Uzbek"]),
    ("europe_americas", ["English", "Spanish", "French", "German", "Italian", "Portuguese", "Russian", "Dutch", "Polish", "Ukrainian", "Czech",
                         "Slovak", "Hungarian", "Romanian", "Bulgarian", "Greek", "Croatian", "Serbian", "Swedish", "Norwegian", "Danish",
                         "Finnish", "Catalan"]),
    ("africa", ["Swahili", "Hausa", "Amharic", "Yoruba", "Zulu", "Igbo"]),
]
REGIONS = [(k, names + REGION_MORE.get(k, [])) for k, names in _BASE_REGIONS] + [("beta", BETA)]   # β は方言・クレオールに近い言語で、いちばん最後
REGION_OF = {n: key for key, names in REGIONS for n in names}
REGION_NAMES_EN = {"east_asia": "East Asia", "southeast_asia": "Southeast Asia", "south_asia": "South Asia", "middle_east": "Middle East & Central Asia",
                   "europe_americas": "Europe & the Americas", "africa": "Africa", "beta": "β · Dialects & creoles", "other": "Other"}

# AI が3文字コード・旧コードで返してきたときの対応（最初の41言語ぶん → v1.17.31 の19言語 → language_more.py の分）
EXTRA_CODES = {
    "iw": "Hebrew", "in": "Indonesian", "tl": "Filipino", "no": "Norwegian", "nn": "Norwegian",
    "jpn": "Japanese", "eng": "English", "kor": "Korean", "spa": "Spanish", "fra": "French", "fre": "French",
    "deu": "German", "ger": "German", "ita": "Italian", "por": "Portuguese", "rus": "Russian", "ara": "Arabic",
    "hin": "Hindi", "ben": "Bengali", "tam": "Tamil", "urd": "Urdu", "fas": "Persian", "per": "Persian",
    "heb": "Hebrew", "tur": "Turkish", "ind": "Indonesian", "msa": "Malay", "may": "Malay", "tgl": "Filipino",
    "tha": "Thai", "vie": "Vietnamese", "nld": "Dutch", "dut": "Dutch", "pol": "Polish", "ukr": "Ukrainian",
    "ces": "Czech", "cze": "Czech", "slk": "Slovak", "slo": "Slovak", "hun": "Hungarian", "ron": "Romanian",
    "rum": "Romanian", "bul": "Bulgarian", "ell": "Greek", "gre": "Greek", "hrv": "Croatian", "srp": "Serbian",
    "swe": "Swedish", "nob": "Norwegian", "nor": "Norwegian", "dan": "Danish", "fin": "Finnish", "cat": "Catalan",
    "swa": "Swahili",
    "mar": "Marathi", "tel": "Telugu", "hau": "Hausa", "pan": "Punjabi", "jav": "Javanese", "guj": "Gujarati", "amh": "Amharic",
    "kan": "Kannada", "mya": "Burmese", "bur": "Burmese", "yor": "Yoruba", "ori": "Odia", "ory": "Odia", "mal": "Malayalam",
    "sun": "Sundanese", "zul": "Zulu", "ibo": "Igbo", "uzb": "Uzbek", "uzn": "Uzbek", "snd": "Sindhi", "nep": "Nepali", "npi": "Nepali",
    "pus": "Pashto", "pbt": "Pashto", "pst": "Pashto", "oriya": "Odia"
}
EXTRA_CODES.update(CODES_MORE)
