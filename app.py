import os
import sqlite3
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, session, flash, g
from werkzeug.security import generate_password_hash, check_password_hash
app = Flask(__name__)
app.secret_key = 'uchebnyy-proekt-chtenie-dlya-umnyh'
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, 'shop.db')
#  База данных
def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db
@app.teardown_appcontext
def close_db(error):
    db = g.pop('db', None)
    if db is not None:
        db.close()
def init_db():
    """Создаёт таблицы и добавляет администратора и первые книги."""
    db = sqlite3.connect(DATABASE)
    db.row_factory = sqlite3.Row
    db.executescript('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'user'
        );
        CREATE TABLE IF NOT EXISTS books (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            author TEXT NOT NULL,
            genre TEXT NOT NULL,
            price INTEGER NOT NULL,
            color TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            total INTEGER NOT NULL,
            status TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            price INTEGER NOT NULL
        );
        CREATE TABLE IF NOT EXISTS favorites (
            user_id INTEGER NOT NULL,
            book_id INTEGER NOT NULL
        );
    ''')
    # администратор
    admin = db.execute('SELECT * FROM users WHERE email = ?', ('admin@cdu.ru',)).fetchone()
    if admin is None:
        db.execute(
            'INSERT INTO users (name, email, password, role) VALUES (?, ?, ?, ?)',
            ('Администратор', 'admin@cdu.ru', generate_password_hash('admin123'), 'admin')
        )
    count = db.execute('SELECT COUNT(*) AS c FROM books').fetchone()['c']
    if count == 0:
        start_books = [
            ('Мастер и Маргарита', 'М. А. Булгаков', 'Роман', 690, '#2c5c47'),
            ('Преступление и наказание', 'Ф. М. Достоевский', 'Роман', 540, '#7a3b2a'),
            ('Война и мир', 'Л. Н. Толстой', 'Роман', 990, '#33465e'),
            ('451 градус по Фаренгейту', 'Р. Брэдбери', 'Фантастика', 450, '#8a5a1e'),
            ('Дюна', 'Ф. Герберт', 'Фантастика', 820, '#5a4a6e'),
            ('Пикник на обочине', 'А. и Б. Стругацкие', 'Фантастика', 520, '#2f5f5a'),
            ('Sapiens. Краткая история человечества', 'Ю. Н. Харари', 'Наука', 760, '#4a4a4a'),
            ('Краткая история времени', 'С. Хокинг', 'Наука', 610, '#1f3f5f'),
            ('Думай медленно, решай быстро', 'Д. Канеман', 'Психология', 700, '#6b4a3a'),
            ('Тихий Дон', 'М. А. Шолохов', 'Роман', 780, '#3f5b3f')
        ]
        db.executemany(
            'INSERT INTO books (title, author, genre, price, color) VALUES (?, ?, ?, ?, ?)',
            start_books
        )
    db.commit()
    db.close()
init_db()
#  Пользователь к текущей сессии 
def current_user():
    user_id = session.get('user_id')
    if user_id is None:
        return None
    db = get_db()
    return db.execute('SELECT * FROM users WHERE id = ?', (user_id,)).fetchone()
@app.context_processor
def add_user_to_templates():
    """Передаёт в шаблоны текущего пользователя и его избранные книги."""
    user = current_user()
    favorites_ids = []
    if user is not None:
        db = get_db()
        rows = db.execute('SELECT book_id FROM favorites WHERE user_id = ?', (user['id'],)).fetchall()
        for row in rows:
            favorites_ids.append(row['book_id'])
    return {'user': user, 'favorites_ids': favorites_ids}
#  Главная страница
@app.route('/')
def index():
    db = get_db()
    books = db.execute('SELECT * FROM books ORDER BY id DESC LIMIT 4').fetchall()
    return render_template('index.html', books=books)
#  Вход и регирстрация
@app.route('/login', methods=['POST'])
def login():
    email = request.form.get('email', '').strip()
    password = request.form.get('password', '')
    db = get_db()
    user = db.execute(
        'SELECT * FROM users WHERE lower(email) = lower(?)', (email,)
    ).fetchone()
    if user is None or not check_password_hash(user['password'], password):
        flash('Неверная почта или пароль')
        return redirect(url_for('index') + '#auth')
    session['user_id'] = user['id']
    flash('Вход выполнен')
    return redirect(url_for('index') + '#auth')
@app.route('/register', methods=['POST'])
def register():
    name = request.form.get('name', '').strip()
    email = request.form.get('email', '').strip()
    password = request.form.get('password', '')
    password2 = request.form.get('password2', '')
    if len(name) < 2:
        flash('Введите имя (хотя бы 2 буквы)')
        return redirect(url_for('index') + '#auth')
    if '@' not in email:
        flash('Почта должна содержать символ @')
        return redirect(url_for('index') + '#auth')
    if len(password) < 5:
        flash('Пароль должен быть не короче 5 символов')
        return redirect(url_for('index') + '#auth')
    if password != password2:
        flash('Пароли не совпадают')
        return redirect(url_for('index') + '#auth')
    db = get_db()
    exist = db.execute(
        'SELECT * FROM users WHERE lower(email) = lower(?)', (email,)
    ).fetchone()
    if exist is not None:
        flash('Такая почта уже зарегистрирована')
        return redirect(url_for('index') + '#auth')
    db.execute(
        'INSERT INTO users (name, email, password, role) VALUES (?, ?, ?, ?)',
        (name, email, generate_password_hash(password), 'user')
    )
    db.commit()
    user = db.execute(
        'SELECT * FROM users WHERE lower(email) = lower(?)', (email,)
    ).fetchone()
    session['user_id'] = user['id']
    flash('Аккаунт создан, вы вошли')
    return redirect(url_for('index') + '#auth')
@app.route('/logout')
def logout():
    session.clear()
    flash('Вы вышли из аккаунта')
    return redirect(url_for('index'))
#  Каталог и корзина
@app.route('/catalog')
def catalog():
    db = get_db()
    search = request.args.get('search', '').strip()
    genre = request.args.get('genre', 'all')
    query = 'SELECT * FROM books WHERE 1 = 1'
    params = []
    if search != '':
        query = query + ' AND (title LIKE ? OR author LIKE ?)'
        params.append('%' + search + '%')
        params.append('%' + search + '%')
    if genre != 'all' and genre != '':
        query = query + ' AND genre = ?'
        params.append(genre)
    query = query + ' ORDER BY id'
    books = db.execute(query, params).fetchall()
    genres = db.execute('SELECT DISTINCT genre FROM books ORDER BY genre').fetchall()
    # Собираем корзину из сессии
    cart_books = []
    total = 0
    for book_id in session.get('cart', []):
        book = db.execute('SELECT * FROM books WHERE id = ?', (book_id,)).fetchone()
        if book is not None:
            cart_books.append(book)
            total = total + book['price']
    return render_template(
        'catalog.html',
        books=books,
        genres=genres,
        search=search,
        genre=genre,
        cart_books=cart_books,
        total=total
    )
@app.route('/cart/add/<int:book_id>', methods=['POST'])
def cart_add(book_id):
    cart = session.get('cart', [])
    if book_id in cart:
        flash('Эта книга уже в корзине')
    else:
        cart.append(book_id)
        session['cart'] = cart
        flash('Книга добавлена в корзину')

    return redirect(request.referrer or url_for('catalog'))
@app.route('/cart/remove/<int:book_id>', methods=['POST'])
def cart_remove(book_id):
    cart = session.get('cart', [])
    new_cart = []
    for item in cart:
        if item != book_id:
            new_cart.append(item)
    session['cart'] = new_cart
    flash('Книга убрана из корзины')
    return redirect(url_for('catalog'))
@app.route('/order', methods=['POST'])
def make_order():
    user = current_user()
    if user is None:
        flash('Сначала войдите в аккаунт')
        return redirect(url_for('catalog'))
    cart = session.get('cart', [])
    if len(cart) == 0:
        flash('Корзина пустая')
        return redirect(url_for('catalog'))
    db = get_db()
    items = []
    total = 0
    for book_id in cart:
        book = db.execute('SELECT * FROM books WHERE id = ?', (book_id,)).fetchone()
        if book is not None:
            items.append(book)
            total = total + book['price']
    date = datetime.now().strftime('%d.%m.%Y')
    cursor = db.execute(
        'INSERT INTO orders (user_id, date, total, status) VALUES (?, ?, ?, ?)',
        (user['id'], date, total, 'Новый')
    )
    order_id = cursor.lastrowid
    for book in items:
        db.execute(
            'INSERT INTO order_items (order_id, title, price) VALUES (?, ?, ?)',
            (order_id, book['title'], book['price'])
        )
    db.commit()
    session['cart'] = []
    flash('Заказ оформлен, смотрите его в личном кабинете')
    return redirect(url_for('account'))
#  Личный кабинет
@app.route('/account')
def account():
    user = current_user()
    if user is None:
        return render_template('account.html', orders=[], favorites=[])
    db = get_db()
    orders_rows = db.execute(
        'SELECT * FROM orders WHERE user_id = ? ORDER BY id DESC', (user['id'],)
    ).fetchall()
    orders = []
    for order in orders_rows:
        items = db.execute(
            'SELECT * FROM order_items WHERE order_id = ?', (order['id'],)
        ).fetchall()
        orders.append({
            'id': order['id'],
            'date': order['date'],
            'total': order['total'],
            'status': order['status'],
            'items': items
        })
    favorites = db.execute(
        'SELECT b.* FROM books b JOIN favorites f ON f.book_id = b.id WHERE f.user_id = ?',
        (user['id'],)
    ).fetchall()
    return render_template('account.html', orders=orders, favorites=favorites)
@app.route('/favorites/toggle/<int:book_id>', methods=['POST'])
def toggle_favorite(book_id):
    user = current_user()
    if user is None:
        flash('Войдите, чтобы добавить книгу в избранное')
        return redirect(request.referrer or url_for('catalog'))
    db = get_db()
    row = db.execute(
        'SELECT * FROM favorites WHERE user_id = ? AND book_id = ?',
        (user['id'], book_id)
    ).fetchone()
    if row is None:
        db.execute(
            'INSERT INTO favorites (user_id, book_id) VALUES (?, ?)',
            (user['id'], book_id)
        )
        flash('Книга добавлена в избранное')
    else:
        db.execute(
            'DELETE FROM favorites WHERE user_id = ? AND book_id = ?',
            (user['id'], book_id)
        )
        flash('Книга убрана из избранного')
    db.commit()
    return redirect(request.referrer or url_for('catalog'))
#  Админ-панель
@app.route('/admin')
def admin():
    user = current_user()
    if user is None or user['role'] != 'admin':
        return render_template('admin.html', deny=True, users=[], books=[], orders=[], statuses=[])
    db = get_db()
    users = db.execute('SELECT * FROM users ORDER BY id').fetchall()
    books = db.execute('SELECT * FROM books ORDER BY id').fetchall()
    orders_rows = db.execute(
        'SELECT o.*, u.name AS user_name, u.email AS user_email '
        'FROM orders o JOIN users u ON u.id = o.user_id ORDER BY o.id DESC'
    ).fetchall()
    orders = []
    for order in orders_rows:
        items = db.execute(
            'SELECT * FROM order_items WHERE order_id = ?', (order['id'],)
        ).fetchall()
        orders.append({
            'id': order['id'],
            'date': order['date'],
            'total': order['total'],
            'status': order['status'],
            'user_name': order['user_name'],
            'user_email': order['user_email'],
            'items': items
        })
    statuses = ['Новый', 'В сборке', 'Отправлен', 'Доставлен']
    return render_template(
        'admin.html',
        deny=False,
        users=users,
        books=books,
        orders=orders,
        statuses=statuses
    )
@app.route('/admin/book/add', methods=['POST'])
def add_book():
    user = current_user()
    if user is None or user['role'] != 'admin':
        return redirect(url_for('index'))
    title = request.form.get('title', '').strip()
    author = request.form.get('author', '').strip()
    genre = request.form.get('genre', '').strip()
    price_text = request.form.get('price', '0')
    color = request.form.get('color', '#2c5c47')
    if title == '' or author == '':
        flash('Заполните название и автора')
        return redirect(url_for('admin'))
    if not price_text.isdigit() or int(price_text) <= 0:
        flash('Цена должна быть больше нуля')
        return redirect(url_for('admin'))
    if genre == '':
        genre = 'Другое'
    db = get_db()
    db.execute(
        'INSERT INTO books (title, author, genre, price, color) VALUES (?, ?, ?, ?, ?)',
        (title, author, genre, int(price_text), color)
    )
    db.commit()
    flash('Книга добавлена')
    return redirect(url_for('admin'))
@app.route('/admin/book/delete/<int:book_id>', methods=['POST'])
def delete_book(book_id):
    user = current_user()
    if user is None or user['role'] != 'admin':
        return redirect(url_for('index'))
    db = get_db()
    db.execute('DELETE FROM books WHERE id = ?', (book_id,))
    db.execute('DELETE FROM favorites WHERE book_id = ?', (book_id,))
    db.commit()
    flash('Книга удалена')
    return redirect(url_for('admin'))
@app.route('/admin/order/<int:order_id>/status', methods=['POST'])
def order_status(order_id):
    user = current_user()
    if user is None or user['role'] != 'admin':
        return redirect(url_for('index'))
    status = request.form.get('status', 'Новый')
    db = get_db()
    db.execute('UPDATE orders SET status = ? WHERE id = ?', (status, order_id))
    db.commit()
    flash('Статус заказа изменён')
    return redirect(url_for('admin'))
if __name__ == '__main__':
    app.run(debug=True)