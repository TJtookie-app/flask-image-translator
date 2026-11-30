"""v1.15.1（会話: 送ったあとの原文を直して訳し直す・会話のリセット・開き直したら自動で消す）のブラウザ確認。使い方: python tests/e2e_v1151.py"""
import json, os, sys, threading
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tests"))
import conftest  # noqa: F401
from werkzeug.serving import make_server
from app import app
from playwright.sync_api import sync_playwright

srv = make_server("127.0.0.1", 5122, app, threaded=True)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:5122"
fails, errs, bodies = [], [], []
def check(name, cond, info=""):
    print(("OK   " if cond else "FAIL ") + name + ("" if cond or not info else "  " + str(info)))
    if not cond: fails.append(name)

state = {"fail": False}
def api(route):
    b = json.loads(route.request.post_data); bodies.append(b)
    if state["fail"]:
        route.fulfill(status=500, content_type="application/json", body=json.dumps({"error": "boom"})); return
    route.fulfill(content_type="application/json", body=json.dumps({"translation": "EN:" + b["text"], "pronunciation": "pr:" + b["text"]}))

with sync_playwright() as p:
    br = p.chromium.launch()
    ctx = br.new_context(viewport={"width": 390, "height": 844}, service_workers="block")
    ctx.route("**/api/translate-text", api)
    ctx.request.post(B + "/set-display-language", form={"ui_lang": "Japanese"})
    pg = ctx.new_page(); pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("dialog", lambda d: d.accept())
    pg.goto(B + "/", wait_until="load"); pg.wait_for_timeout(400)
    pg.click("#nav-conversation")
    check("reset button is visible at the top, disabled while empty", pg.is_visible("#conv-reset") and pg.is_disabled("#conv-reset") and "会話をリセット" in pg.inner_text("#conv-reset"))
    check("only one clear button (the old small one is gone)", pg.locator("button[onclick='clearConversation()']").count() == 1)
    # ---- 送る ----
    pg.fill("#conv-input", "おはよう"); pg.press("#conv-input", "Enter")
    pg.wait_for_selector("#conv-log >> text=EN:おはよう"); pg.wait_for_function("loadChat().length === 1")
    pg.fill("#conv-input", "元気？"); pg.press("#conv-input", "Enter")
    pg.wait_for_selector("#conv-log >> text=EN:元気？"); pg.wait_for_function("loadChat().length === 2")
    check("reset button is enabled with messages", not pg.is_disabled("#conv-reset"))
    # ---- 原文を直す（1つ目） ----
    first = pg.locator("#conv-log > div").nth(0)
    first.locator("button.conv-edit-src").click()
    check("an editor appears with the original text; the original line is hidden", pg.locator(".conv-edit textarea").input_value() == "おはよう" and pg.locator(".conv-edit").count() == 1)
    first.locator("button.conv-edit-src").click()
    check("pressing the edit button twice does not open two editors", pg.locator(".conv-edit").count() == 1)
    pg.locator(".conv-edit textarea").fill("おはようございます")
    n = len(bodies); pg.locator(".conv-edit button:has-text('訳し直す')").click()
    pg.wait_for_selector("#conv-log >> text=EN:おはようございます")
    check("the editor closes; the new original and translation are shown", pg.locator(".conv-edit").count() == 0 and "おはようございます" in first.inner_text() and "EN:おはよう" not in first.inner_text().replace("EN:おはようございます", ""))
    sent = bodies[n]
    check(f"the new text is sent with the same languages, and without the later messages as context {sent['text']}", sent["text"] == "おはようございます" and sent["source"] == "Japanese" and sent["target"] == bodies[0]["target"] and sent["context"] == [], sent)
    chat = pg.evaluate("loadChat()")
    check("the stored conversation is updated (text, translation, reading), order kept", chat[0]["src"] == "おはようございます" and chat[0]["out"] == "EN:おはようございます" and chat[0]["pron"] == "pr:おはようございます" and chat[1]["src"] == "元気？")
    check("a history entry is added for the corrected sentence", any(h["src"] == "おはようございます" for h in pg.evaluate("loadHistory()")))
    # 直したあとの保存ボタンは新しい訳を使う
    first.locator("button[title='単語帳に保存']").click(); pg.wait_for_timeout(200)
    check("saving to the vocabulary uses the corrected text", pg.evaluate("loadVocab().some(v => v.src === 'おはようございます' && v.out === 'EN:おはようございます')"))
    # ---- やめる / 同じ文 ----
    n = len(bodies)
    first.locator("button.conv-edit-src").click(); pg.locator(".conv-edit button:has-text('やめる')").click()
    check("cancel closes the editor without sending", pg.locator(".conv-edit").count() == 0 and len(bodies) == n and first.locator("div.whitespace-pre-wrap").first.is_visible())
    first.locator("button.conv-edit-src").click(); pg.locator(".conv-edit button:has-text('訳し直す')").click(); pg.wait_for_timeout(300)
    check("unchanged text sends nothing", len(bodies) == n)
    # ---- 失敗したら元に戻る ----
    state["fail"] = True
    first.locator("button.conv-edit-src").click(); pg.locator(".conv-edit textarea").fill("ダメな文"); pg.locator(".conv-edit button:has-text('訳し直す')").click()
    pg.wait_for_function("document.getElementById('conv-status').textContent.length > 0")
    check("on failure the old original and translation come back, storage unchanged", "おはようございます" in first.inner_text() and "ダメな文" not in first.inner_text() and pg.evaluate("loadChat()[0].src") == "おはようございます")
    state["fail"] = False
    # ---- 2つ目を直すと、文脈は1つ目だけ ----
    second = pg.locator("#conv-log > div").nth(1)
    second.locator("button.conv-edit-src").click(); pg.locator(".conv-edit textarea").fill("元気ですか"); n = len(bodies); pg.locator(".conv-edit button:has-text('訳し直す')").click()
    pg.wait_for_selector("#conv-log >> text=EN:元気ですか")
    check("context of the second message is only the first", [c["text"] for c in bodies[n]["context"]] == ["おはようございます"])
    # ---- リセット ----
    pg.click("#conv-reset")
    check("reset clears the screen and storage, goes to trash, can be undone", pg.evaluate("loadChat().length") == 0 and pg.locator("#conv-log > *").count() == 0 and pg.is_visible("#conv-empty") and pg.is_disabled("#conv-reset") and pg.evaluate("loadTrash()[0].kind") == "chat")
    pg.click("#undo-toast button")
    check("undo brings the conversation back and enables the button", pg.evaluate("loadChat().length") == 2 and pg.locator("#conv-log > *").count() == 2 and not pg.is_disabled("#conv-reset"))
    # ---- 開き直したら消す ----
    check("auto-reset is off by default", not pg.is_checked("#conv-auto-reset"))
    pg.reload(wait_until="load"); pg.wait_for_timeout(300)
    check("a page reload keeps the conversation (setting off)", pg.evaluate("loadChat().length") == 2)
    pg.click("#nav-conversation"); pg.check("#conv-auto-reset")
    check("the setting is saved", pg.evaluate("JSON.parse(localStorage.getItem('tl_chat_prefs_v1')).reset") is True)
    pg.reload(wait_until="load"); pg.wait_for_timeout(300)
    check("setting on, same session: a page reload keeps the conversation", pg.evaluate("loadChat().length") == 2 and pg.locator("#conv-log > *").count() == 2)
    pg.evaluate("sessionStorage.clear()")                      # アプリを閉じて開き直した（新しい起動）のつもり
    pg.reload(wait_until="load"); pg.wait_for_timeout(300)
    check("setting on, new start: the conversation is cleared and kept in the trash", pg.evaluate("loadChat().length") == 0 and pg.locator("#conv-log > *").count() == 0 and pg.evaluate("loadTrash().some(t => t.kind === 'chat')"))
    pg.click("#nav-conversation")
    check("the setting is still on after reopening; reset button disabled", pg.is_checked("#conv-auto-reset") and pg.is_disabled("#conv-reset"))
    check("no page errors", not errs, errs)
    br.close()
print("FAILS:", fails or "none")
sys.exit(1 if fails else 0)
