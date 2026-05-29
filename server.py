from flask import Flask, request, redirect, session, render_template_string
import sqlite3, bcrypt, os

app = Flask(__name__, static_folder='.', static_url_path='')
app.secret_key = 'dota-market-secret-2026'
DB = os.path.join(os.path.dirname(__file__), 'users.db')

def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def error_page(message):
    return render_template_string('''<!DOCTYPE html>
<html lang="ru"><head><meta charset="UTF-8">
<title>Ошибка — На созвоне</title>
<link href="https://fonts.googleapis.com/css2?family=Cinzel:wght@700&family=Roboto:wght@400&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/style.css">
</head><body>
<nav class="nav"><div class="nav-inner">
  <a href="/index.html" class="logo">На<em>созвоне</em></a>
</div></nav>
<div style="max-width:460px;margin:6rem auto;padding:0 1.5rem;text-align:center">
  <div style="font-size:3rem;margin-bottom:1rem">⚠️</div>
  <h2 style="font-family:Cinzel,serif;color:#d4a017;margin-bottom:1rem">Ошибка</h2>
  <p style="color:#aaa;margin-bottom:2rem">{{ msg }}</p>
  <a href="/auth.html" class="btn btn-gold">← Назад</a>
</div>
</body></html>''', msg=message), 400

def init_db():
    with get_db() as db:
        db.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                gold INTEGER DEFAULT 500,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        db.execute('''
            CREATE TABLE IF NOT EXISTS posts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                thread_id INTEGER NOT NULL,
                username TEXT NOT NULL,
                text TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

def nav_auth_html():
    if 'username' in session:
        initials = session['username'][:2].upper()
        return (
            f'<li><a href="/dashboard" style="display:flex;align-items:center;gap:.6rem;text-decoration:none">'
            f'<span style="width:32px;height:32px;border-radius:50%;background:linear-gradient(135deg,var(--gold),var(--blue));'
            f'display:flex;align-items:center;justify-content:center;font-size:.72rem;font-weight:700;'
            f'color:#1a1a2e;flex-shrink:0;font-family:Cinzel,serif">{initials}</span>'
            f'<span style="color:var(--gold);font-size:.88rem">{session["username"]}</span>'
            f'</a></li>'
        )
    return '<li><a href="/auth.html">Войти</a></li>'

REPLY_LOGIN_HTML = '<p><a href="/auth.html" style="color:var(--gold)">Войдите</a>, чтобы оставить ответ.</p>'

CTA_LOGGED_HTML = '<a href="/dashboard" class="btn btn-gold">Мой кабинет</a>'
CTA_GUEST_HTML = '<a href="/auth.html#register" class="btn btn-gold">Зарегистрироваться и писать</a>\n      <a href="/auth.html" class="btn btn-outline" style="margin-left:.8rem">Войти</a>'

def reply_block(thread_id):
    with get_db() as db:
        posts = db.execute(
            'SELECT username, text, created_at FROM posts WHERE thread_id=? ORDER BY created_at ASC',
            (thread_id,)
        ).fetchall()

    html = ''
    for p in posts:
        initials = p['username'][:2].upper()
        date = p['created_at'][:16].replace('T', ' ')
        html += f'''<div class="post" style="margin-bottom:.8rem">
          <div class="post-meta">
            <div class="avatar" style="background:linear-gradient(135deg,var(--gold),var(--blue));color:#1a1a2e">{initials}</div>
            <div class="username">{p["username"]}</div>
            <span class="post-date">{date}</span>
          </div>
          <div class="post-text"><p>{p["text"]}</p></div>
        </div>'''

    if 'username' in session:
        html += f'''<form action="/post" method="post" style="display:flex;flex-direction:column;gap:.6rem;margin-top:.5rem">
  <input type="hidden" name="thread_id" value="{thread_id}">
  <textarea name="text" class="form-textarea" placeholder="Написать ответ..." required minlength="3" style="min-height:80px"></textarea>
  <button type="submit" class="btn btn-gold" style="align-self:flex-start;padding:.5rem 1.4rem">Отправить</button>
</form>'''
    else:
        html += REPLY_LOGIN_HTML

    return html

def render_page(filename):
    path = os.path.join(os.path.dirname(__file__), filename)
    with open(path, 'r', encoding='utf-8') as f:
        html = f.read()
    html = html.replace('<!-- NAV_AUTH -->', nav_auth_html())
    if filename == 'forum.html':
        logged_in = 'username' in session
        for i in range(1, 12):
            html = html.replace(f'<!-- REPLY_FORM_{i} -->', reply_block(i))
        cta = CTA_LOGGED_HTML if logged_in else CTA_GUEST_HTML
        html = html.replace('<!-- CTA_AUTH -->', cta)
        notice = '' if logged_in else '<a href="/auth.html" style="color:var(--gold)">Войдите</a>, чтобы оставлять ответы.'
        html = html.replace('<!-- NOTICE_AUTH -->', notice)
    return html

@app.route('/')
@app.route('/index.html')
def index():
    return render_page('index.html')

@app.route('/catalog.html')
def catalog():
    return render_page('catalog.html')

@app.route('/forum.html')
def forum():
    return render_page('forum.html')

@app.route('/auth.html')
@app.route('/auth')
def auth():
    if 'username' in session:
        return redirect('/dashboard')
    return app.send_static_file('auth.html')

@app.route('/register', methods=['POST'])
def register():
    username = request.form.get('username', '').strip()
    email = request.form.get('email', '').strip()
    password = request.form.get('password', '')
    password2 = request.form.get('password2', '')

    if not username or not email or not password:
        return error_page('Заполните все поля')
    if password != password2:
        return error_page('Пароли не совпадают')
    if len(password) < 8:
        return error_page('Пароль минимум 8 символов')

    pw_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

    try:
        with get_db() as db:
            db.execute(
                'INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)',
                (username, email, pw_hash)
            )
        session['username'] = username
        return redirect('/dashboard')
    except sqlite3.IntegrityError:
        return error_page('Такой никнейм или email уже занят')

@app.route('/login', methods=['POST'])
def login():
    login_val = request.form.get('login', '').strip()
    password = request.form.get('password', '')

    with get_db() as db:
        user = db.execute(
            'SELECT * FROM users WHERE username=? OR email=?',
            (login_val, login_val)
        ).fetchone()

    if not user or not bcrypt.checkpw(password.encode(), user['password_hash'].encode()):
        return error_page('Неверный логин или пароль')

    session['username'] = user['username']
    session['gold'] = user['gold']
    return redirect('/dashboard')

@app.route('/dashboard')
def dashboard():
    if 'username' not in session:
        return redirect('/auth.html')

    with get_db() as db:
        user = db.execute('SELECT * FROM users WHERE username=?', (session['username'],)).fetchone()

    return render_template_string(DASHBOARD_HTML, user=user)

@app.route('/post', methods=['POST'])
def post():
    if 'username' not in session:
        return redirect('/auth.html')
    thread_id = request.form.get('thread_id', type=int)
    text = request.form.get('text', '').strip()
    if thread_id and text:
        with get_db() as db:
            db.execute(
                'INSERT INTO posts (thread_id, username, text) VALUES (?, ?, ?)',
                (thread_id, session['username'], text)
            )
    return redirect(f'/forum.html#thread-{thread_id}')

@app.route('/logout')
def logout():
    session.clear()
    return redirect('/auth.html')

DASHBOARD_HTML = '''<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>На созвоне — Личный кабинет</title>
<link href="https://fonts.googleapis.com/css2?family=Cinzel:wght@400;600;700&family=Roboto:wght@300;400;500;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/style.css">
<style>
.dash-wrap{max-width:900px;margin:0 auto;padding:2rem 2rem 4rem}
.dash-header{display:flex;align-items:center;gap:1.5rem;margin-bottom:2.5rem;padding:1.5rem 2rem;background:var(--bg2);border:1px solid var(--border);border-radius:var(--r)}
.dash-avatar{width:64px;height:64px;border-radius:50%;background:linear-gradient(135deg,var(--gold),var(--blue));display:flex;align-items:center;justify-content:center;font-size:1.6rem;font-family:\'Cinzel\',serif;font-weight:700;color:#1a1a2e;flex-shrink:0}
.dash-name{font-family:\'Cinzel\',serif;font-size:1.2rem;color:var(--gold);margin-bottom:.2rem}
.dash-meta{font-size:.84rem;color:var(--dim)}
.dash-actions{display:flex;gap:.8rem;flex-wrap:wrap;margin-left:auto}
.dash-grid{display:grid;grid-template-columns:1fr 1fr;gap:1.5rem;margin-bottom:2.5rem}
.dash-stat{background:var(--bg2);border:1px solid var(--border);border-radius:var(--r);padding:1.3rem 1.5rem}
.dash-stat-num{font-family:\'Cinzel\',serif;font-size:1.5rem;color:var(--gold)}
.dash-stat-label{font-size:.8rem;color:var(--dim)}
@media(max-width:720px){.dash-grid{grid-template-columns:1fr}.dash-header{flex-direction:column;align-items:flex-start}.dash-actions{margin-left:0}}
</style>
</head>
<body>
<nav class="nav">
  <div class="nav-inner">
    <a href="index.html" class="logo">На<em>созвоне</em></a>
    <ul class="nav-links">
      <li><a href="index.html">О нас</a></li>
      <li><a href="forum.html">Форум</a></li>
      <li><a href="catalog.html">Услуги</a></li>
      <li><a href="/logout">Выйти</a></li>
    </ul>
  </div>
</nav>

<div class="dash-wrap">
  <div class="dash-header">
    <div class="dash-avatar">{{ user["username"][:2].upper() }}</div>
    <div>
      <div class="dash-name">Добро пожаловать, {{ user["username"] }}!</div>
      <div class="dash-meta">Личный кабинет клиента · С нами с {{ user["created_at"][:10] }}</div>
      <div style="margin-top:.5rem;display:flex;gap:.5rem;flex-wrap:wrap">
        <span class="badge badge-green">✓ Аккаунт подтверждён</span>
        <span class="badge badge-blue">Клиентский профиль</span>
      </div>
    </div>
    <div class="dash-actions">
      <a href="forum.html" class="btn btn-gold">Форум</a>
      <a href="catalog.html" class="btn btn-outline">Услуги</a>
      <a href="/logout" class="btn btn-outline">Выйти</a>
    </div>
  </div>

  <div class="dash-grid">
    <div class="dash-stat">
      <div class="dash-stat-num">0</div>
      <div class="dash-stat-label">активных заявок</div>
    </div>
    <div class="dash-stat">
      <div class="dash-stat-num">0</div>
      <div class="dash-stat-label">проектов завершено</div>
    </div>
    <div class="dash-stat">
      <div class="dash-stat-num">0</div>
      <div class="dash-stat-label">сообщений на форуме</div>
    </div>
    <div class="dash-stat">
      <div class="dash-stat-num">—</div>
      <div class="dash-stat-label">персональный менеджер</div>
    </div>
  </div>

  <h2 class="sec-title" style="margin-bottom:1.2rem">Быстрые действия</h2>
  <div class="grid-3" style="margin-bottom:2.5rem">
    <a href="forum.html" class="card" style="text-decoration:none;display:block;padding:1.5rem;text-align:center">
      <h3 style="font-family:\'Cinzel\',serif;color:var(--gold);font-size:.95rem;margin-bottom:.3rem">Форум</h3>
      <p style="font-size:.82rem;color:var(--dim)">Обсуждайте вопросы сервиса</p>
    </a>
    <a href="catalog.html" class="card" style="text-decoration:none;display:block;padding:1.5rem;text-align:center">
      <h3 style="font-family:\'Cinzel\',serif;color:var(--gold);font-size:.95rem;margin-bottom:.3rem">Услуги</h3>
      <p style="font-size:.82rem;color:var(--dim)">30 решений для контакт-центра</p>
    </a>
    <a href="/logout" class="card" style="text-decoration:none;display:block;padding:1.5rem;text-align:center">
      <h3 style="font-family:\'Cinzel\',serif;color:var(--gold);font-size:.95rem;margin-bottom:.3rem">Выйти</h3>
      <p style="font-size:.82rem;color:var(--dim)">Завершить сессию</p>
    </a>
  </div>
</div>

<footer class="footer"><strong>На созвоне</strong> © 2020–2026</footer>
</body>
</html>'''

if __name__ == '__main__':
    init_db()
    print('Сервер запущен: http://localhost:5000')
    app.run(debug=True, port=5000)
