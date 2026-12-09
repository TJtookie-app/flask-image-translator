"""翻訳まわりの API（文字・PDF・別の言い方・解説）"""

from flask import jsonify, request
from helpers import (
    MAX_TEXT_LEN, SUMMARY_MIN_CHARS, api_error, clean_context, clean_glossary, client_ip,
    get_langs, get_ui, get_ui_lang, guard, read_camera_data, read_pdf_upload,
    track, translate_cached,
)
from limits import limiter
from languages import AUTO, is_supported, normalize_language_name
import translator
from translator import TranslationError


LIVE_MAX_BYTES = 600 * 1024   # ライブ表示で送る1コマの大きさの上限（端末側で小さくして送る）


def register(app):
    def pair_reply(data, text, fail):
        """会話の自動判定（v1.17.25）: 2つの言語（話者A・B）のどちらで話されたかを判定して、もう一方へ訳す。side は 'A' か 'B'（判定できなければ prefer 側）"""
        pair = data.get("pair")
        if not (isinstance(pair, list) and len(pair) == 2 and all(is_supported(p) for p in pair) and pair[0] != pair[1]):
            return fail("err_failed", 400)
        prefer = data.get("prefer") if data.get("prefer") in pair else pair[0]
        try:
            guard()
            result = translator.translate_text(
                text, AUTO, pair[1], context=clean_context(data.get("context")), glossary=clean_glossary(data.get("glossary")),
                formality=translator.clean_formality(data.get("formality")), pronunciation=bool(data.get("pron")),
                pair=(pair[0], pair[1], prefer))
        except TranslationError as e:
            return fail(e.key)
        track("api")
        det = normalize_language_name(result["detected_language"]) or result["detected_language"]
        side = "A" if det == pair[0] else "B" if det == pair[1] else ("A" if prefer == pair[0] else "B")
        return jsonify(translation=result["translation"] or result["source_text"], detected=det, side=side,
                       pronunciation=result.get("pronunciation") or "")

    @app.route("/api/translate-text", methods=["POST"])
    def api_translate_text():
        ui = get_ui()
        data = request.get_json(silent=True) or {}
        text = str(data.get("text") or "").strip()
        source, target = data.get("source"), data.get("target")

        def fail(key, status=None):
            track("api", key) if key not in ("err_empty", "err_too_long") else None
            return api_error(ui, key, status)

        if not text:
            return fail("err_empty", 400)
        if len(text) > MAX_TEXT_LEN:
            return fail("err_too_long", 400)
        if data.get("pair") is not None:
            return pair_reply(data, text, fail)
        if not is_supported(target) or not is_supported(source, allow_auto=True):
            return fail("err_failed", 400)
        try:
            result = translate_cached(
                text, source, target, glossary=clean_glossary(data.get("glossary")),
                formality=translator.clean_formality(data.get("formality")), pronunciation=bool(data.get("pron")),
                context=clean_context(data.get("context")))
        except TranslationError as e:
            return fail(e.key)
        track("api")
        return jsonify(
            translation=result["translation"] or result["source_text"],
            detected=normalize_language_name(result["detected_language"]) or result["detected_language"],
            pronunciation=result.get("pronunciation") or "",
        )

    @app.route("/api/live-translate", methods=["POST"])
    def api_live_translate():
        """ライブ表示（v1.17.27）: カメラの1コマの文字を、位置つきで翻訳して返す（翻訳先は画面で選んでいる言語）。
        文字が無いときはエラーにせず blocks を空で返す。remaining はこの端末の今日の残り回数"""
        ui = get_ui()
        try:
            data, mime = read_camera_data(request.form.get("camera_data"))
            if len(data) > LIVE_MAX_BYTES:
                raise TranslationError("err_image")
            guard()
            target = get_langs()[1]
            result = translator.translate_image_blocks(
                data, mime, target, formality=translator.clean_formality(request.form.get("formality")))
            blocks, detected = result["blocks"], result["detected_language"]
        except TranslationError as e:
            if e.key != "err_no_text":
                track("camera", e.key) if e.key != "err_image" else None
                return api_error(ui, e.key)
            blocks, detected = [], ""
        track("camera")
        return jsonify(blocks=blocks, detected=detected, remaining=limiter.quota(client_ip())["you_remaining"])

    @app.route("/api/translate-pdf", methods=["POST"])
    def api_translate_pdf():
        """PDF を数ページずつ翻訳する。クライアントが start/end をずらして繰り返し呼ぶ"""
        ui = get_ui()

        def fail(key, status=None):
            track("pdf", key) if key not in ("err_pdf", "err_pdf_big") else None
            return api_error(ui, key, status)

        target = request.form.get("target")
        if not is_supported(target):
            return fail("err_failed", 400)
        try:
            start = max(1, int(request.form.get("start") or 1))
            end = int(request.form.get("end") or start + translator.PDF_CHUNK - 1)
        except ValueError:
            return fail("err_failed", 400)
        try:
            data = read_pdf_upload()
            total = translator.pdf_page_count(data)
            limit = min(total, translator.PDF_MAX_PAGES)
            end = min(end, limit, start + translator.PDF_CHUNK - 1)
            if start > end:
                return fail("err_pdf", 400)
            guard()
            pages = translator.translate_pdf_pages(
                data, target, start, end, formality=translator.clean_formality(request.form.get("formality")))
        except TranslationError as e:
            return fail(e.key)
        track("pdf")
        return jsonify(pages=pages, total=total, limit=limit, max_pages=translator.PDF_MAX_PAGES)

    @app.route("/api/alternatives", methods=["POST"])
    def api_alternatives():
        """「別の言い方」: 同じ原文の言い換えを最大3つ返す"""
        ui = get_ui()
        data = request.get_json(silent=True) or {}
        text = str(data.get("text") or "").strip()
        current = str(data.get("translation") or "").strip()
        source, target = data.get("source"), data.get("target")

        def fail(key, status=None):
            track("alt", key) if key not in ("err_empty", "err_too_long") else None
            return api_error(ui, key, status)

        if not text or not current:
            return fail("err_empty", 400)
        if len(text) > MAX_TEXT_LEN or len(current) > MAX_TEXT_LEN:
            return fail("err_too_long", 400)
        if not is_supported(target) or not is_supported(source or AUTO, allow_auto=True):
            return fail("err_failed", 400)
        try:
            guard()
            items = translator.alternative_translations(
                text, current, source or AUTO, target,
                formality=translator.clean_formality(data.get("formality")),
            )
        except TranslationError as e:
            return fail(e.key)
        track("alt")
        return jsonify(alternatives=items)
