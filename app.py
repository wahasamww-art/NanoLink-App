from flask import Flask, render_template_string, request, jsonify, redirect, Response
import psycopg2
import string
import random
import os

app = Flask(__name__)

# ==========================================
# 🔒 نظام الحماية
# ==========================================
# تقدر تغيرهم من هنا لأي حاجة سرية بتاعتك
VALID_USERNAME = 'admin'
VALID_PASSWORD = '123'

def check_auth(username, password):
    return username == VALID_USERNAME and password == VALID_PASSWORD

def authenticate():
    return Response(
        '🔒 منطقة محظورة! يرجى إدخال اسم المستخدم وكلمة المرور الصحيحة.', 401,
        {'WWW-Authenticate': 'Basic realm="URL Shortener Secure Login"'})

@app.before_request
def require_login():
    if request.path.startswith('/api/') or request.path == '/':
        auth = request.authorization
        if not auth or not check_auth(auth.username, auth.password):
            return authenticate()

# ==========================================
# 🗄️ إعداد قاعدة البيانات السحابية
# ==========================================
DATABASE_URL = os.environ.get("DATABASE_URL")

def get_db_connection():
    return psycopg2.connect(DATABASE_URL)

def init_db():
    if not DATABASE_URL:
        return
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS urls
                 (id SERIAL PRIMARY KEY, 
                  original_url TEXT NOT NULL, 
                  short_code TEXT NOT NULL UNIQUE,
                  clicks INTEGER DEFAULT 0)''')
    conn.commit()
    c.close()
    conn.close()

init_db()

def generate_short_code(length=3):
    chars = string.ascii_letters + string.digits
    return ''.join(random.choice(chars) for _ in range(length))

# ==========================================
# 🖥️ واجهة المستخدم (HTML)
# ==========================================
HTML_PAGE = """
<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>NanoLink - Pro Edition</title>
    <style>
        :root { --bg: #0f172a; --panel: #1e293b; --primary: #3b82f6; --text: #f8fafc; --border: #334155; }
        body { font-family: 'Segoe UI', Tahoma, sans-serif; background: var(--bg); color: var(--text); padding: 20px; display: flex; flex-direction: column; align-items: center; }
        .container { max-width: 800px; width: 100%; }
        .box { background: var(--panel); padding: 20px; border-radius: 12px; border: 1px solid var(--border); margin-bottom: 20px; text-align: center; box-shadow: 0 4px 6px rgba(0,0,0,0.3); }
        h1 { color: var(--primary); margin-top: 0; }
        
        textarea { width: 85%; padding: 12px; border-radius: 8px; border: 1px solid var(--border); background: #0b1120; color: #fff; font-size: 14px; direction: ltr; margin-bottom: 15px; outline: none; resize: vertical; line-height: 1.5; }
        textarea:focus { border-color: var(--primary); }
        
        button { background: var(--primary); color: #fff; border: none; padding: 12px 24px; border-radius: 8px; font-size: 16px; cursor: pointer; font-weight: bold; transition: 0.3s; }
        button:hover { filter: brightness(1.2); transform: translateY(-2px); }
        
        #result { margin-top: 20px; padding: 15px; background: rgba(59, 130, 246, 0.1); border: 1px dashed var(--primary); border-radius: 8px; display: none; text-align: right; }
        .short-links-container { max-height: 150px; overflow-y: auto; background: #0b1120; padding: 10px; border-radius: 6px; margin: 10px 0; direction: ltr; text-align: left;}
        .short-link { font-size: 16px; color: #34d399; font-weight: bold; text-decoration: none; display: block; margin-bottom: 5px; }
        .short-link:hover { text-decoration: underline; }
        
        table { width: 100%; border-collapse: collapse; margin-top: 15px; text-align: right; direction: rtl; }
        th, td { padding: 12px; border-bottom: 1px solid var(--border); }
        th { color: var(--primary); }
        tr:hover { background: rgba(255,255,255,0.05); }
        .copy-btn { background: #475569; padding: 5px 10px; font-size: 12px; margin-right: 10px; }
    </style>
</head>
<body>
<div class="container">
    <div class="box">
        <h1>⚡ NanoLink Bulk Shortener</h1>
        <p>ضع روابطك هنا (كل رابط في سطر منفصل) لاختصارها دفعة واحدة.</p>
        
        <textarea id="longUrls" rows="6" placeholder="https://example1.com\nhttps://example2.com\nhttps://example3.com" required></textarea>
        <br>
        <button onclick="shortenUrls()" id="btnShorten">🚀 اختصار المجموعة</button>
        
        <div id="result">
            <p style="margin:0; color: #34d399; text-align:center;">🎉 تم إنشاء الروابط بنجاح!</p>
            <div class="short-links-container" id="shortUrlDisplay"></div>
            <div style="text-align: center;">
                <button class="copy-btn" style="background:#10b981; font-size: 14px; padding: 8px 16px;" onclick="copyAllToClipboard()">📋 نسخ كل الروابط</button>
            </div>
        </div>
    </div>

    <div class="box">
        <h3>📊 إحصائيات آخر الروابط</h3>
        <table>
            <thead>
                <tr>
                    <th>الرابط الأصلي</th>
                    <th>الرابط القصير</th>
                    <th>النقرات 🖱️</th>
                </tr>
            </thead>
            <tbody id="linksTable">
            </tbody>
        </table>
    </div>
</div>

<script>
    window.latestShortLinks = []; // لحفظ الروابط للنسخ السريع

    async function shortenUrls() {
        let text = document.getElementById('longUrls').value;
        // تنظيف النص وتجميع الروابط في مصفوفة
        let urls = text.split('\\n').map(u => u.trim()).filter(u => u.length > 0);
        
        if (urls.length === 0) return alert('الرجاء إدخال رابط واحد على الأقل!');
        if (urls.length > 50) return alert('أقصى عدد في المرة الواحدة هو 50 رابط لتجنب الضغط.');
        
        let btn = document.getElementById('btnShorten');
        btn.disabled = true; btn.innerText = "⏳ جاري العمل...";
        
        try {
            let res = await fetch('/api/shorten_bulk', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ urls: urls })
            });
            let data = await res.json();
            
            if (res.ok) {
                let display = document.getElementById('shortUrlDisplay');
                
                // تحضير الروابط للعرض وللنسخ
                window.latestShortLinks = data.map(item => item.short_url);
                display.innerHTML = data.map(item => `<a href="${item.short_url}" target="_blank" class="short-link">${item.short_url}</a>`).join('');
                
                document.getElementById('result').style.display = 'block';
                document.getElementById('longUrls').value = '';
                loadStats();
            } else {
                alert('خطأ: ' + data.error);
            }
        } catch (e) {
            alert('حدث خطأ في الاتصال بالسيرفر');
        }
        btn.disabled = false; btn.innerText = "🚀 اختصار المجموعة";
    }

    function copyAllToClipboard() {
        if (window.latestShortLinks.length === 0) return;
        let textToCopy = window.latestShortLinks.join('\\n');
        navigator.clipboard.writeText(textToCopy);
        alert('✅ تم نسخ جميع الروابط (' + window.latestShortLinks.length + ' روابط)!');
    }

    async function loadStats() {
        let res = await fetch('/api/stats');
        let data = await res.json();
        let tbody = document.getElementById('linksTable');
        tbody.innerHTML = '';
        
        data.forEach(item => {
            let displayUrl = item.original.length > 40 ? item.original.substring(0, 40) + '...' : item.original;
            tbody.innerHTML += `
                <tr>
                    <td dir="ltr" style="text-align:left; font-size:12px; color:#94a3b8;"><a href="${item.original}" target="_blank" style="color:inherit; text-decoration:none;">${displayUrl}</a></td>
                    <td dir="ltr" style="text-align:left;"><a href="${item.short}" target="_blank" style="color:#3b82f6; font-weight:bold; text-decoration:none;">${item.short}</a></td>
                    <td><span style="background:#475569; padding:2px 8px; border-radius:4px;">${item.clicks}</span></td>
                </tr>
            `;
        });
    }

    window.onload = loadStats;
</script>
</body>
</html>
"""

@app.route("/")
def index():
    return render_template_string(HTML_PAGE)

# مسار جديد لاستقبال مجموعة روابط
@app.route("/api/shorten_bulk", methods=["POST"])
def shorten_bulk():
    data = request.json
    urls = data.get("urls", [])
    
    if not urls or not isinstance(urls, list):
        return jsonify({"error": "قائمة الروابط مطلوبة"}), 400
        
    results = []
    conn = get_db_connection()
    c = conn.cursor()
    
    for original_url in urls:
        original_url = original_url.strip()
        if not original_url: continue
            
        if not original_url.startswith(("http://", "https://")):
            original_url = "https://" + original_url

        short_code = generate_short_code()
        while True:
            try:
                c.execute("INSERT INTO urls (original_url, short_code) VALUES (%s, %s)", (original_url, short_code))
                break
            except psycopg2.IntegrityError:
                conn.rollback() # لو الكود متكرر بالصدفة، نعمل تراجع ونجرب كود تاني
                short_code = generate_short_code()
                
        results.append({
            "original_url": original_url,
            "short_url": request.host_url + short_code
        })
        
    conn.commit()
    c.close()
    conn.close()
    
    return jsonify(results)

@app.route("/<short_code>")
def redirect_to_url(short_code):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT original_url FROM urls WHERE short_code = %s", (short_code,))
    result = c.fetchone()
    
    if result:
        c.execute("UPDATE urls SET clicks = clicks + 1 WHERE short_code = %s", (short_code,))
        conn.commit()
        c.close()
        conn.close()
        return redirect(result[0])
    else:
        c.close()
        conn.close()
        return "<h1>❌ هذا الرابط غير صحيح أو تم حذفه!</h1>", 404

@app.route("/api/stats")
def get_stats():
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT original_url, short_code, clicks FROM urls ORDER BY id DESC LIMIT 15")
    results = [{"original": r[0], "short": request.host_url + r[1], "clicks": r[2]} for r in c.fetchall()]
    c.close()
    conn.close()
    return jsonify(results)

if __name__ == "__main__":
    app.run(debug=True)
