// 検索できる選択リスト（v1.17.40）: <select> を「検索の入力欄 ＋ ▼ボタン」に置き換える。
//  ・▼を押す（または入力欄を押す）と、これまでの選択リストと同じように、全部の項目が出る
//  ・入力欄に文字を打つと、項目が絞り込まれる（母語名・英語名・コード。<option data-search="..."> があれば、それも対象）
//  ・選ぶと、元の <select> の値を変えて、change を送る（元のコードは、そのまま動く）。元の <select> は、見えない形で残す
// 使い方: ComboSelect.attach(selectEl)。placeholder・「見つかりません」・▼の名前は、<select> の data-cs-placeholder / data-cs-empty / data-cs-label から。
const ComboSelect = (() => {
    let seq = 0;
    function make(tag, cls) { const e = document.createElement(tag); if (cls) e.className = cls; return e; }

    function attach(sel) {
        if (sel.dataset.combo) { if (sel.comboRefresh) sel.comboRefresh(); return; }
        sel.dataset.combo = '1';
        const id = 'cs-' + (++seq);
        const wrap = make('div', 'cs-wrap min-w-0 flex-1'), input = make('input', 'cs-in'), btn = make('button', 'cs-btn'), list = make('div', 'cs-list');
        input.type = 'text'; input.autocomplete = 'off'; input.spellcheck = false; input.setAttribute('role', 'combobox');
        input.setAttribute('aria-autocomplete', 'list'); input.setAttribute('aria-expanded', 'false'); input.setAttribute('aria-controls', id);
        input.placeholder = sel.dataset.csPlaceholder || ''; input.setAttribute('aria-label', sel.getAttribute('aria-label') || '');
        btn.type = 'button'; btn.tabIndex = -1; btn.setAttribute('aria-label', sel.dataset.csLabel || sel.getAttribute('aria-label') || '');
        const ic = make('i', 'fa-solid fa-chevron-down'); ic.setAttribute('aria-hidden', 'true'); btn.appendChild(ic);
        list.id = id; list.setAttribute('role', 'listbox'); list.hidden = true;
        wrap.append(input, btn, list);
        sel.parentNode.insertBefore(wrap, sel);
        sel.classList.add('cs-native'); sel.tabIndex = -1; sel.setAttribute('aria-hidden', 'true');   // 元の <select> は、見えない形で残す（値の元）
        let open = false, shown = [], active = -1;

        const labelOf = () => { const o = sel.options[sel.selectedIndex]; return o ? o.textContent : ''; };
        const all = () => Array.from(sel.options).map((o) => ({ value: o.value, label: o.textContent, key: ((o.dataset.search || '') + ' ' + o.value + ' ' + o.textContent).toLowerCase() }));
        function render(q) {
            const words = q.trim().toLowerCase().split(/\s+/).filter(Boolean);
            shown = all().filter((x) => words.every((w) => x.key.includes(w)));
            list.replaceChildren();
            shown.forEach((x, i) => {
                const d = make('div', 'cs-opt'); d.setAttribute('role', 'option'); d.id = id + '-' + i; d.textContent = x.label; d.dataset.i = i;
                if (x.value === sel.value) d.setAttribute('aria-selected', 'true');
                list.appendChild(d);
            });
            if (!shown.length) { const d = make('div', 'cs-empty'); d.textContent = sel.dataset.csEmpty || '—'; list.appendChild(d); }
            setActive(words.length ? 0 : shown.findIndex((x) => x.value === sel.value), true);
        }
        function setActive(i, center) {
            active = i;
            Array.from(list.children).forEach((c, k) => c.classList.toggle('is-active', k === i));
            const cur = list.children[i];
            if (cur && cur.id) { input.setAttribute('aria-activedescendant', cur.id); cur.scrollIntoView({ block: center ? 'center' : 'nearest' }); } else input.removeAttribute('aria-activedescendant');
        }
        function show(q) { open = true; list.hidden = false; input.setAttribute('aria-expanded', 'true'); wrap.classList.add('is-open'); render(q || ''); }
        function hide() { open = false; list.hidden = true; input.setAttribute('aria-expanded', 'false'); wrap.classList.remove('is-open'); input.value = labelOf(); }
        function choose(i) {
            const x = shown[i]; if (!x) return;
            const changed = sel.value !== x.value;
            sel.value = x.value; hide();
            if (changed) sel.dispatchEvent(new Event('change', { bubbles: true }));
        }

        btn.addEventListener('click', () => (open ? hide() : show('')));
        input.addEventListener('focus', () => { input.select(); if (!open) show(''); });
        input.addEventListener('click', () => { if (!open) show(''); });
        input.addEventListener('input', () => show(input.value));
        input.addEventListener('keydown', (e) => {
            if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); if (!open) { show(''); return; } setActive(Math.max(0, Math.min(shown.length - 1, active + (e.key === 'ArrowDown' ? 1 : -1)))); }
            else if (e.key === 'Enter') { if (open) { e.preventDefault(); choose(active); } }
            else if (e.key === 'Escape') { if (open) { e.preventDefault(); hide(); } }
            else if (e.key === 'Tab') { if (open) hide(); }
        });
        list.addEventListener('pointerdown', (e) => e.preventDefault());   // 項目を押しても、入力欄からフォーカスが外れない
        list.addEventListener('click', (e) => { const o = e.target.closest && e.target.closest('.cs-opt'); if (o) choose(+o.dataset.i); });
        document.addEventListener('pointerdown', (e) => { if (open && !wrap.contains(e.target)) hide(); });
        sel.comboRefresh = () => { input.value = labelOf(); if (open) render(''); };
        input.value = labelOf();
    }
    return { attach };
})();
