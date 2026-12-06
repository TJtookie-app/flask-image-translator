"""v1.17.15: レートの表示は有効数字6桁（160.576）。換算結果は、お金の表示のまま"""
import os, shutil, subprocess, re, pytest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JS = open(os.path.join(ROOT, "static", "js", "money.js"), encoding="utf-8").read()

def test_smart_uses_six_significant_digits_without_cutting_integers():
    assert "Math.floor(Math.log10(x))" in JS and "Math.min(12, Math.max(0, 5 - mag))" in JS
    assert "x >= 100 ? 1" not in JS                              # 前の「100以上は1桁」の決め方は、なくした

def test_money_amount_formatting_is_unchanged():
    assert "style: 'currency', currency: cur, maximumFractionDigits: x > 0 && x < 1 ? 4 : undefined" in JS

@pytest.mark.skipif(not shutil.which("node"), reason="node がない")
def test_smart_values_with_node():
    m = re.search(r"function mSmart\(x\) \{.*?\n\}", JS, re.S).group(0)
    code = ("const mNum=(x,d)=>new Intl.NumberFormat('en-US',{maximumFractionDigits:d}).format(x);" + m +
            "const t=[[160.576123,'160.576'],[4.732178,'4.73218'],[1350,'1,350'],[0.00622755,'0.00622755'],[1234567.891,'1,234,568'],[20,'20']];"
            "for(const [x,w] of t){ if(mSmart(x)!==w){console.log('BAD',x,mSmart(x),w);process.exit(1)} } console.log('ok')")
    r = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0 and "ok" in r.stdout, r.stdout + r.stderr
