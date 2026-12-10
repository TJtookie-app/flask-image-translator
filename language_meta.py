"""言語の付属データ（languages.py から読む）: 国旗・地域の区分・3文字の言語コード。言語を足すときは languages.py の _RAW と、ここの FLAGS・REGIONS を更新する"""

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
# 言語選択の地域の区分（並びはこの順。区分の名前は画面の文言 reg_<キー>）。ここに無い言語は「その他」に入る
REGIONS = [
    ("east_asia", ["Japanese", "Chinese (Simplified)", "Chinese (Traditional)", "Korean"]),
    ("southeast_asia", ["Indonesian", "Malay", "Filipino", "Thai", "Vietnamese", "Burmese", "Javanese", "Sundanese"]),
    ("south_asia", ["Hindi", "Bengali", "Tamil", "Urdu", "Marathi", "Telugu", "Punjabi", "Gujarati", "Kannada", "Malayalam", "Odia", "Nepali", "Sindhi"]),
    ("middle_east", ["Arabic", "Persian", "Hebrew", "Turkish", "Pashto", "Uzbek"]),
    ("europe_americas", ["English", "Spanish", "French", "German", "Italian", "Portuguese", "Russian", "Dutch", "Polish", "Ukrainian", "Czech",
                         "Slovak", "Hungarian", "Romanian", "Bulgarian", "Greek", "Croatian", "Serbian", "Swedish", "Norwegian", "Danish",
                         "Finnish", "Catalan"]),
    ("africa", ["Swahili", "Hausa", "Amharic", "Yoruba", "Zulu", "Igbo"]),
]
REGION_OF = {n: key for key, names in REGIONS for n in names}
REGION_NAMES_EN = {"east_asia": "East Asia", "southeast_asia": "Southeast Asia", "south_asia": "South Asia", "middle_east": "Middle East & Central Asia",
                   "europe_americas": "Europe & the Americas", "africa": "Africa", "other": "Other"}

# AI が3文字コード・別名で返してきたときの対応（v1.17.31 の19言語。以前の41言語は languages.py の _BY_CODE）
EXTRA_CODES = {
    "mar": "Marathi", "tel": "Telugu", "hau": "Hausa", "pan": "Punjabi", "jav": "Javanese", "guj": "Gujarati", "amh": "Amharic",
    "kan": "Kannada", "mya": "Burmese", "bur": "Burmese", "yor": "Yoruba", "ori": "Odia", "ory": "Odia", "mal": "Malayalam",
    "sun": "Sundanese", "zul": "Zulu", "ibo": "Igbo", "uzb": "Uzbek", "uzn": "Uzbek", "snd": "Sindhi", "nep": "Nepali", "npi": "Nepali",
    "pus": "Pashto", "pbt": "Pashto", "pst": "Pashto", "oriya": "Odia"
}
